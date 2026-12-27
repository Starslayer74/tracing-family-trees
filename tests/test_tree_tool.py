import csv
import tempfile
import unittest
from pathlib import Path

from scripts.tree_tool import init_workspace, load_tree, stage_photo


class TestTreeToolWorkspace(unittest.TestCase):
    def test_init_creates_expected_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            data = init_workspace(ws)
            self.assertTrue((ws / "familytree.json").exists())
            self.assertTrue((ws / "DECISIONS_NEEDED.md").exists())
            self.assertTrue((ws / "photo_sources.csv").exists())
            self.assertEqual(data["people"], {})
            self.assertEqual(data["families"], {})
            self.assertEqual(data["decisions"], {})

            reloaded = load_tree(ws)
            self.assertEqual(reloaded["people"], {})

    def test_stage_photo_appends_pending_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            init_workspace(ws)
            csv_path = stage_photo(
                ws,
                "I1",
                "https://example.org/grave.jpg",
                "findagrave",
                "John Doe.jpg",
                "John Doe",
            )
            with csv_path.open("r", encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["person_id"], "I1")
            self.assertEqual(rows[0]["person_name"], "John Doe")
            self.assertEqual(rows[0]["origin_type"], "findagrave")
            self.assertEqual(rows[0]["local_filename"], "John Doe.jpg")
            self.assertEqual(rows[0]["status"], "pending")


if __name__ == "__main__":
    unittest.main()
