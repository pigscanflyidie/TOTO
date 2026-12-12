"""Validate TOTO draws and store them in SQLite.

A draw is accepted only when its date falls in a known format and its numbers
match that format. Rows from different formats stay in different groups.
Nothing in this module trains a model or fills missing draws with invented numbers.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone

from research.formats import FORMATS, Format, format_for_date

SCHEMA = """
CREATE TABLE IF NOT EXISTS formats (
  format_id TEXT PRIMARY KEY,
  main_count INTEGER NOT NULL,
  pool_size INTEGER NOT NULL,
  additional_required INTEGER NOT NULL,
  starts_on TEXT NOT NULL,
  ends_on TEXT,
  notes TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS draws (
  draw_id INTEGER PRIMARY KEY,
  draw_date TEXT NOT NULL UNIQUE,
  format_id TEXT NOT NULL REFERENCES formats(format_id),
  additional INTEGER,
  jackpot INTEGER,
  shares_json TEXT,
  winners_json TEXT,
  cascade INTEGER NOT NULL DEFAULT 0,
  source TEXT NOT NULL,
  imported_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS draw_numbers (
  draw_id INTEGER NOT NULL REFERENCES draws(draw_id),
  slot INTEGER NOT NULL,
  number INTEGER NOT NULL,
  PRIMARY KEY (draw_id, slot)
);

CREATE TABLE IF NOT EXISTS import_log (
  import_id INTEGER PRIMARY KEY AUTOINCREMENT,
  imported_at TEXT NOT NULL,
  source TEXT NOT NULL,
  rows_read INTEGER NOT NULL,
  rows_accepted INTEGER NOT NULL,
  rows_rejected INTEGER NOT NULL,
  notes TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS quality_issues (
  issue_id INTEGER PRIMARY KEY AUTOINCREMENT,
  import_id INTEGER,
  severity TEXT NOT NULL,
  code TEXT NOT NULL,
  draw_id INTEGER,
  detail TEXT NOT NULL
);
"""


@dataclass
class DrawInput:
    draw_id: int
    draw_date: str
    numbers: tuple[int, ...]
    additional: int | None
    source: str
    jackpot: int | None = None
    shares: list[int] | None = None
    winners: list[int] | None = None
    cascade: bool = False


@dataclass
class Issue:
    severity: str
    code: str
    detail: str
    draw_id: int | None = None


@dataclass
class ImportResult:
    source: str
    rows_read: int
    accepted: list[DrawInput] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)

    @property
    def rows_rejected(self) -> int:
        return self.rows_read - len(self.accepted)


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    for item in FORMATS:
        conn.execute(
            """
            INSERT INTO formats (format_id, main_count, pool_size, additional_required, starts_on, ends_on, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(format_id) DO UPDATE SET
              main_count = excluded.main_count,
              pool_size = excluded.pool_size,
              additional_required = excluded.additional_required,
              starts_on = excluded.starts_on,
              ends_on = excluded.ends_on,
              notes = excluded.notes
            """,
            (
                item.format_id,
                item.main_count,
                item.pool_size,
                1 if item.additional_required else 0,
                item.starts_on,
                item.ends_on,
                item.notes,
            ),
        )
    conn.commit()
    return conn


def _date_ok(value: str) -> bool:
    if len(value) != 10 or value[4] != "-" or value[7] != "-":
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def check_draw(row: DrawInput, known_ids: set[int], known_dates: set[str]) -> list[Issue]:
    issues: list[Issue] = []
    if not _date_ok(row.draw_date):
        issues.append(Issue("error", "invalid_date", f"Draw {row.draw_id} has date {row.draw_date!r}.", row.draw_id))
        return issues
    if row.draw_id in known_ids:
        issues.append(Issue("error", "duplicate_draw_id", f"Draw {row.draw_id} is already stored.", row.draw_id))
    if row.draw_date in known_dates:
        issues.append(Issue("error", "duplicate_date", f"{row.draw_date} is already stored on another draw.", row.draw_id))
    fmt = format_for_date(row.draw_date)
    if fmt is None:
        issues.append(
            Issue(
                "error",
                "unknown_format",
                f"Draw {row.draw_id} on {row.draw_date} is before the computerised formats this database records.",
                row.draw_id,
            )
        )
        return issues
    if any(not isinstance(number, int) or isinstance(number, bool) for number in row.numbers):
        issues.append(Issue("error", "invalid_number", f"Draw {row.draw_id} has a non-integer main number.", row.draw_id))
        return issues
    if len(row.numbers) != fmt.main_count:
        issues.append(
            Issue(
                "error",
                "wrong_count",
                f"Draw {row.draw_id} has {len(row.numbers)} main numbers; {fmt.format_id} requires {fmt.main_count}.",
                row.draw_id,
            )
        )
    if len(set(row.numbers)) != len(row.numbers):
        issues.append(Issue("error", "duplicate_number", f"Draw {row.draw_id} repeats a main number.", row.draw_id))
    outside = [number for number in row.numbers if number < 1 or number > fmt.pool_size]
    if outside:
        issues.append(
            Issue(
                "error",
                "out_of_pool",
                f"Draw {row.draw_id} has {outside}, outside 1–{fmt.pool_size} for {fmt.format_id}.",
                row.draw_id,
            )
        )
    if fmt.additional_required and row.additional is None:
        issues.append(Issue("error", "missing_additional", f"Draw {row.draw_id} is {fmt.format_id} and needs an additional number.", row.draw_id))
    if row.additional is not None:
        if not isinstance(row.additional, int) or isinstance(row.additional, bool):
            issues.append(Issue("error", "invalid_number", f"Draw {row.draw_id} has a non-integer additional number.", row.draw_id))
        elif row.additional < 1 or row.additional > fmt.pool_size:
            issues.append(
                Issue(
                    "error",
                    "out_of_pool",
                    f"Draw {row.draw_id} additional {row.additional} is outside 1–{fmt.pool_size}.",
                    row.draw_id,
                )
            )
        elif row.additional in row.numbers:
            issues.append(
                Issue(
                    "error",
                    "additional_in_main",
                    f"Draw {row.draw_id} repeats {row.additional} as both a main number and the additional number.",
                    row.draw_id,
                )
            )
    return issues


def _insert(conn: sqlite3.Connection, row: DrawInput, imported_at: str) -> None:
    fmt = format_for_date(row.draw_date)
    if fmt is None:
        raise RuntimeError(f"refusing to store draw {row.draw_id} without a format")
    conn.execute(
        """
        INSERT INTO draws (
          draw_id, draw_date, format_id, additional, jackpot, shares_json, winners_json, cascade, source, imported_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            row.draw_id,
            row.draw_date,
            fmt.format_id,
            row.additional,
            row.jackpot,
            json.dumps(row.shares) if row.shares is not None else None,
            json.dumps(row.winners) if row.winners is not None else None,
            1 if row.cascade else 0,
            row.source,
            imported_at,
        ),
    )
    for slot, number in enumerate(sorted(row.numbers), start=1):
        conn.execute(
            "INSERT INTO draw_numbers (draw_id, slot, number) VALUES (?, ?, ?)",
            (row.draw_id, slot, number),
        )


def refresh_sequence_issues(conn: sqlite3.Connection, import_id: int | None = None) -> list[Issue]:
    """Replace gap and date-order findings. Does not invent the missing draws."""
    conn.execute("DELETE FROM quality_issues WHERE code IN ('gap', 'date_reversal')")
    issues: list[Issue] = []
    for fmt in FORMATS:
        ids = [
            row["draw_id"]
            for row in conn.execute(
                "SELECT draw_id, draw_date FROM draws WHERE format_id = ? ORDER BY draw_id",
                (fmt.format_id,),
            )
        ]
        dates = {
            row["draw_id"]: row["draw_date"]
            for row in conn.execute("SELECT draw_id, draw_date FROM draws WHERE format_id = ?", (fmt.format_id,))
        }
        if len(ids) < 2:
            continue
        for previous, current in zip(ids, ids[1:]):
            if current != previous + 1:
                missing = list(range(previous + 1, current))
                shown = ", ".join(str(item) for item in missing[:12])
                suffix = "" if len(missing) <= 12 else f" and {len(missing) - 12} more"
                issue = Issue(
                    "warning",
                    "gap",
                    f"{fmt.format_id} jumps from draw {previous} to {current}. Missing ids: {shown}{suffix}.",
                    current,
                )
                issues.append(issue)
            if dates[current] < dates[previous]:
                issues.append(
                    Issue(
                        "error",
                        "date_reversal",
                        f"Draw {current} on {dates[current]} is dated before draw {previous} on {dates[previous]}.",
                        current,
                    )
                )
    for issue in issues:
        conn.execute(
            "INSERT INTO quality_issues (import_id, severity, code, draw_id, detail) VALUES (?, ?, ?, ?, ?)",
            (import_id, issue.severity, issue.code, issue.draw_id, issue.detail),
        )
    return issues


def import_draws(conn: sqlite3.Connection, rows: list[DrawInput], source: str) -> ImportResult:
    known_ids = {row["draw_id"] for row in conn.execute("SELECT draw_id FROM draws")}
    known_dates = {row["draw_date"] for row in conn.execute("SELECT draw_date FROM draws")}
    result = ImportResult(source=source, rows_read=len(rows))
    seen_ids = set(known_ids)
    seen_dates = set(known_dates)
    for row in rows:
        issues = check_draw(row, seen_ids, seen_dates)
        errors = [issue for issue in issues if issue.severity == "error"]
        result.issues.extend(issues)
        if errors:
            continue
        result.accepted.append(row)
        seen_ids.add(row.draw_id)
        seen_dates.add(row.draw_date)
    imported_at = utc_now()
    cursor = conn.execute(
        """
        INSERT INTO import_log (imported_at, source, rows_read, rows_accepted, rows_rejected, notes)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (imported_at, source, result.rows_read, len(result.accepted), result.rows_rejected, ""),
    )
    import_id = int(cursor.lastrowid)
    for row in result.accepted:
        _insert(conn, row, imported_at)
    for issue in result.issues:
        conn.execute(
            "INSERT INTO quality_issues (import_id, severity, code, draw_id, detail) VALUES (?, ?, ?, ?, ?)",
            (import_id, issue.severity, issue.code, issue.draw_id, issue.detail),
        )
    refresh_sequence_issues(conn, import_id)
    conn.commit()
    return result


def load_toto_json(path: str, source: str) -> list[DrawInput]:
    with open(path, encoding="utf-8") as handle:
        payload = json.load(handle)
    rows: list[DrawInput] = []
    for item in payload:
        rows.append(
            DrawInput(
                draw_id=int(item[0]),
                draw_date=str(item[1]),
                numbers=tuple(int(number) for number in item[2]),
                additional=int(item[3]),
                jackpot=int(item[4]) if item[4] is not None else None,
                shares=[int(value) for value in item[5]],
                winners=[int(value) for value in item[6]],
                cascade=bool(item[7]),
                source=source,
            )
        )
    return rows


def export_toto_json(conn: sqlite3.Connection) -> list[list]:
    """Current-format rows in the shape the desk already reads. Other formats are omitted."""
    exported = []
    query = """
      SELECT d.draw_id, d.draw_date, d.additional, d.jackpot, d.shares_json, d.winners_json, d.cascade
      FROM draws d
      WHERE d.format_id = '6/49'
      ORDER BY d.draw_id
    """
    for draw in conn.execute(query):
        numbers = [
            row["number"]
            for row in conn.execute(
                "SELECT number FROM draw_numbers WHERE draw_id = ? ORDER BY slot",
                (draw["draw_id"],),
            )
        ]
        shares = json.loads(draw["shares_json"]) if draw["shares_json"] else [0, 0, 0, 0]
        winners = json.loads(draw["winners_json"]) if draw["winners_json"] else [0, 0, 0, 0, 0, 0, 0]
        exported.append(
            [
                draw["draw_id"],
                draw["draw_date"],
                numbers,
                draw["additional"],
                draw["jackpot"] or 0,
                shares,
                winners,
                draw["cascade"],
            ]
        )
    return exported


def audit_report(conn: sqlite3.Connection, icloud_note: str) -> dict:
    counts = {
        row["format_id"]: row["n"]
        for row in conn.execute("SELECT format_id, COUNT(*) AS n FROM draws GROUP BY format_id")
    }
    by_format = []
    for fmt in FORMATS:
        ids = [row["draw_id"] for row in conn.execute(
            "SELECT draw_id FROM draws WHERE format_id = ? ORDER BY draw_id",
            (fmt.format_id,),
        )]
        by_format.append(
            {
                "format": fmt.format_id,
                "draws": counts.get(fmt.format_id, 0),
                "fromDraw": ids[0] if ids else None,
                "toDraw": ids[-1] if ids else None,
                "fromDate": _date_bound(conn, fmt, "MIN"),
                "toDate": _date_bound(conn, fmt, "MAX"),
                "pool": fmt.pool_size,
                "mainCount": fmt.main_count,
                "startsOn": fmt.starts_on,
                "endsOn": fmt.ends_on,
            }
        )
    issues = [
        {
            "severity": row["severity"],
            "code": row["code"],
            "drawId": row["draw_id"],
            "detail": row["detail"],
        }
        for row in conn.execute(
            "SELECT severity, code, draw_id, detail FROM quality_issues ORDER BY issue_id"
        )
    ]
    current = next(item for item in by_format if item["format"] == "6/49")
    return {
        "phase": 1,
        "icloud": icloud_note,
        "fourdExcluded": True,
        "formats": by_format,
        "current": current,
        "issueCount": len(issues),
        "errorCount": sum(1 for issue in issues if issue["severity"] == "error"),
        "issues": issues,
        "imports": [
            {
                "source": row["source"],
                "importedAt": row["imported_at"],
                "rowsRead": row["rows_read"],
                "rowsAccepted": row["rows_accepted"],
                "rowsRejected": row["rows_rejected"],
            }
            for row in conn.execute(
                "SELECT source, imported_at, rows_read, rows_accepted, rows_rejected FROM import_log ORDER BY import_id"
            )
        ],
    }


def _date_bound(conn: sqlite3.Connection, fmt: Format, which: str) -> str | None:
    row = conn.execute(
        f"SELECT {which}(draw_date) AS value FROM draws WHERE format_id = ?",
        (fmt.format_id,),
    ).fetchone()
    return row["value"] if row else None
