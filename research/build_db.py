"""Build data/toto.sqlite from the consolidated public TOTO file.

The iCloud folder named TOTO is not available in this environment. The input
is the public 6-out-of-49 archive already saved at src/data/toto.json.
4D files are not read.
"""

from __future__ import annotations

import json
from pathlib import Path

from research.ingest import audit_report, connect, export_toto_json, import_draws, load_toto_json

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "toto.sqlite"
SOURCE_JSON = ROOT / "src" / "data" / "toto.json"
AUDIT_PATH = ROOT / "src" / "data" / "audit.json"
ICLOUD_NOTE = (
    "No iCloud folder named TOTO is mounted in this environment. "
    "The database was built from the public results archive already on disk "
    "(every 6-out-of-49 draw from draw 2995 on 9 October 2014). "
    "Older format files were not in that archive, so those format groups are empty."
)


def build(db_path: Path = DB_PATH, source_path: Path = SOURCE_JSON) -> dict:
    if db_path.exists():
        db_path.unlink()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    rows = load_toto_json(str(source_path), source="public-6-of-49-archive")
    conn = connect(str(db_path))
    try:
        import_draws(conn, rows, source=str(source_path.name))
        report = audit_report(conn, ICLOUD_NOTE)
        exported = export_toto_json(conn)
    finally:
        conn.close()
    if exported != json.loads(source_path.read_text(encoding="utf-8")):
        raise SystemExit("database export does not match the TOTO archive it was built from")
    report["database"] = str(db_path.relative_to(ROOT))
    report["drawCount"] = sum(item["draws"] for item in report["formats"])
    AUDIT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    report = build()
    current = report["current"]
    print(
        f"Stored {report['drawCount']} TOTO draws in {report['database']}. "
        f"Current format {current['format']}: draws {current['fromDraw']}–{current['toDraw']}."
    )
    print(f"Errors: {report['errorCount']}. Quality issues: {report['issueCount']}.")
    for item in report["formats"]:
        print(f"  {item['format']}: {item['draws']} draws")


if __name__ == "__main__":
    main()
