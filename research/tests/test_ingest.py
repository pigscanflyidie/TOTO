import json
import tempfile
import unittest
from pathlib import Path

from research.ingest import DrawInput, audit_report, connect, export_toto_json, import_draws, load_toto_json


def row(draw_id: int, draw_date: str, numbers: tuple[int, ...], additional: int | None = 7) -> DrawInput:
    return DrawInput(draw_id, draw_date, numbers, additional, source="test")


class IngestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.db = str(Path(self.directory.name) / "toto.sqlite")
        self.conn = connect(self.db)

    def tearDown(self) -> None:
        self.conn.close()
        self.directory.cleanup()

    def test_current_format_row_is_stored(self) -> None:
        result = import_draws(self.conn, [row(2995, "2014-10-09", (11, 12, 25, 28, 34, 47), 15)], "test")
        self.assertEqual(len(result.accepted), 1)
        stored = self.conn.execute("SELECT format_id, additional FROM draws").fetchone()
        self.assertEqual(stored["format_id"], "6/49")
        self.assertEqual(stored["additional"], 15)
        numbers = [item["number"] for item in self.conn.execute("SELECT number FROM draw_numbers ORDER BY slot")]
        self.assertEqual(numbers, [11, 12, 25, 28, 34, 47])

    def test_duplicate_number_is_rejected(self) -> None:
        result = import_draws(self.conn, [row(3000, "2014-10-13", (1, 1, 3, 4, 5, 6), 7)], "test")
        self.assertEqual(result.accepted, [])
        self.assertIn("duplicate_number", {issue.code for issue in result.issues})
        self.assertEqual(self.conn.execute("SELECT COUNT(*) AS n FROM draws").fetchone()["n"], 0)

    def test_additional_cannot_repeat_a_main_number(self) -> None:
        result = import_draws(self.conn, [row(3000, "2014-10-13", (1, 2, 3, 4, 5, 6), 6)], "test")
        self.assertEqual(result.accepted, [])
        self.assertIn("additional_in_main", {issue.code for issue in result.issues})

    def test_number_above_49_is_rejected(self) -> None:
        result = import_draws(self.conn, [row(3000, "2014-10-13", (1, 2, 3, 4, 5, 50), 7)], "test")
        self.assertEqual(result.accepted, [])
        self.assertIn("out_of_pool", {issue.code for issue in result.issues})

    def test_older_format_rejects_a_number_outside_its_pool(self) -> None:
        result = import_draws(self.conn, [row(2000, "2010-01-04", (1, 2, 3, 4, 5, 46), 7)], "test")
        self.assertEqual(result.accepted, [])
        self.assertIn("out_of_pool", {issue.code for issue in result.issues})

    def test_older_format_is_stored_apart_from_the_current_one(self) -> None:
        import_draws(
            self.conn,
            [
                row(2000, "2010-01-04", (1, 2, 3, 4, 5, 6), 7),
                row(2995, "2014-10-09", (11, 12, 25, 28, 34, 47), 15),
            ],
            "test",
        )
        groups = {
            item["format_id"]: item["n"]
            for item in self.conn.execute("SELECT format_id, COUNT(*) AS n FROM draws GROUP BY format_id")
        }
        self.assertEqual(groups, {"6/45": 1, "6/49": 1})
        exported = export_toto_json(self.conn)
        self.assertEqual([item[0] for item in exported], [2995])

    def test_gap_is_reported_and_not_filled(self) -> None:
        import_draws(
            self.conn,
            [
                row(2995, "2014-10-09", (1, 2, 3, 4, 5, 6), 7),
                row(2997, "2014-10-16", (8, 9, 10, 11, 12, 13), 14),
            ],
            "test",
        )
        gaps = [issue["code"] for issue in audit_report(self.conn, "test")["issues"]]
        self.assertIn("gap", gaps)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) AS n FROM draws").fetchone()["n"], 2)

    def test_second_import_of_the_same_draw_is_rejected(self) -> None:
        draw = row(2995, "2014-10-09", (1, 2, 3, 4, 5, 6), 7)
        import_draws(self.conn, [draw], "first")
        again = import_draws(self.conn, [draw], "second")
        self.assertEqual(again.accepted, [])
        self.assertIn("duplicate_draw_id", {issue.code for issue in again.issues})
        self.assertEqual(self.conn.execute("SELECT COUNT(*) AS n FROM draws").fetchone()["n"], 1)

    def test_date_going_backwards_is_an_error(self) -> None:
        import_draws(
            self.conn,
            [
                row(2995, "2014-10-16", (1, 2, 3, 4, 5, 6), 7),
                row(2996, "2014-10-09", (8, 9, 10, 11, 12, 13), 14),
            ],
            "test",
        )
        codes = {issue["code"] for issue in audit_report(self.conn, "test")["issues"]}
        self.assertIn("date_reversal", codes)

    def test_public_archive_is_a_clean_current_format_run(self) -> None:
        root = Path(__file__).resolve().parents[2]
        rows = load_toto_json(str(root / "src" / "data" / "toto.json"), "archive")
        result = import_draws(self.conn, rows, "archive")
        self.assertEqual(result.rows_rejected, 0, [issue.detail for issue in result.issues])
        report = audit_report(self.conn, "not mounted")
        self.assertEqual(report["errorCount"], 0)
        self.assertEqual(report["current"]["draws"], 1248)
        self.assertEqual(report["current"]["fromDraw"], 2995)
        self.assertEqual(report["current"]["toDraw"], 4242)
        self.assertEqual(report["current"]["fromDate"], "2014-10-09")
        self.assertEqual(report["current"]["toDate"], "2026-12-10")
        for item in report["formats"]:
            if item["format"] != "6/49":
                self.assertEqual(item["draws"], 0)
        exported = export_toto_json(self.conn)
        original = json.loads((root / "src" / "data" / "toto.json").read_text(encoding="utf-8"))
        self.assertEqual(exported, original)

    def test_csv_import_keeps_valid_rows_and_reports_the_rest(self) -> None:
        from research.import_csv import import_file

        folder = Path(self.directory.name)
        csv_path = folder / "new.csv"
        csv_path.write_text(
            "draw,date,n1,n2,n3,n4,n5,n6,additional\n"
            "2995,2014-10-09,1,2,3,4,5,6,7\n"
            "2995,2014-10-13,8,9,10,11,12,13,14\n"
            "2996,2014-10-13,8,9,10,11,12,13,14\n"
            "2997,2014-10-16,1,2,3,4,5,50,16\n",
            encoding="utf-8",
        )
        report = import_file(
            csv_path,
            Path(self.db),
            ui_json=folder / "toto.json",
            audit_path=folder / "audit.json",
        )
        last = report["lastImport"]
        self.assertEqual(last["rowsRead"], 4)
        self.assertEqual(last["rowsAccepted"], 2)
        self.assertEqual(last["rowsRejected"], 2)
        codes = {issue["code"] for issue in last["issues"]}
        self.assertIn("duplicate_draw_id", codes)
        self.assertIn("out_of_pool", codes)
        stored = json.loads((folder / "toto.json").read_text(encoding="utf-8"))
        self.assertEqual([item[0] for item in stored], [2995, 2996])


if __name__ == "__main__":
    unittest.main()
