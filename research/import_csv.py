"""Append new official TOTO results from a CSV file.

Required columns: draw, date, n1, n2, n3, n4, n5, n6, additional.
Optional: jackpot, cascade, and group1_winners through group7_winners.

The file is checked before anything is written. A bad row is reported and
skipped. An accepted row is stored under the format that was in force on its
date, so a 6-out-of-45 file cannot land in the current 6-out-of-49 group.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from research.build_db import AUDIT_PATH, DB_PATH, ICLOUD_NOTE, ROOT
from research.ingest import DrawInput, audit_report, connect, export_toto_json, import_draws

UI_JSON = ROOT / "src" / "data" / "toto.json"


def rows_from_csv(path: Path, source: str) -> list[DrawInput]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise SystemExit(f"{path} has no header row")
        missing = [name for name in ("draw", "date", "n1", "n2", "n3", "n4", "n5", "n6", "additional") if name not in reader.fieldnames]
        if missing:
            raise SystemExit(f"{path} is missing columns: {', '.join(missing)}")
        rows: list[DrawInput] = []
        for raw in reader:
            winners = None
            if "group1_winners" in (reader.fieldnames or []):
                winners = [int(raw.get(f"group{group}_winners") or 0) for group in range(1, 8)]
            shares = None
            if "group1_share" in (reader.fieldnames or []):
                shares = [int(raw.get(f"group{group}_share") or 0) for group in range(1, 5)]
            rows.append(
                DrawInput(
                    draw_id=int(raw["draw"]),
                    draw_date=raw["date"].strip(),
                    numbers=tuple(int(raw[f"n{slot}"]) for slot in range(1, 7)),
                    additional=int(raw["additional"]),
                    source=source,
                    jackpot=int(raw["jackpot"]) if raw.get("jackpot") else None,
                    shares=shares,
                    winners=winners,
                    cascade=(raw.get("cascade") or "").strip() in {"1", "true", "cascade"},
                )
            )
    return rows


def import_file(
    csv_path: Path,
    db_path: Path = DB_PATH,
    ui_json: Path = UI_JSON,
    audit_path: Path = AUDIT_PATH,
) -> dict:
    conn = connect(str(db_path))
    try:
        result = import_draws(conn, rows_from_csv(csv_path, source=csv_path.name), source=csv_path.name)
        ui_json.write_text(json.dumps(export_toto_json(conn), separators=(",", ":")), encoding="utf-8")
        report = audit_report(conn, ICLOUD_NOTE)
    finally:
        conn.close()
    report["database"] = str(db_path.relative_to(ROOT)) if db_path.is_relative_to(ROOT) else str(db_path)
    report["drawCount"] = sum(item["draws"] for item in report["formats"])
    report["lastImport"] = {
        "source": result.source,
        "rowsRead": result.rows_read,
        "rowsAccepted": len(result.accepted),
        "rowsRejected": result.rows_rejected,
        "issues": [
            {"severity": issue.severity, "code": issue.code, "drawId": issue.draw_id, "detail": issue.detail}
            for issue in result.issues
        ],
    }
    audit_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Import official TOTO results into the research database.")
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--db", type=Path, default=DB_PATH)
    args = parser.parse_args()
    report = import_file(args.csv_path, args.db)
    last = report["lastImport"]
    print(
        f"Read {last['rowsRead']}, accepted {last['rowsAccepted']}, rejected {last['rowsRejected']}."
    )
    for issue in last["issues"]:
        print(f"  {issue['severity']} {issue['code']}: {issue['detail']}")


if __name__ == "__main__":
    main()
