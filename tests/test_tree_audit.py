import tempfile
import unittest
from pathlib import Path

from scripts.tree_audit import (
    audit_tree,
    has_unresolved_structural_conflicts,
    record_decision,
    render_decisions_markdown,
)
from scripts.tree_tool import init_workspace, main, save_tree


class TestTreeAudit(unittest.TestCase):
    def test_detects_parent_age_and_conflicting_birth_claims(self):
        data = {
            "people": {
                "I1": {
                    "id": "I1",
                    "name": "Parent /Test/",
                    "birth": {"date": "1900"},
                    "death": {"date": "1950"},
                    "claims": {},
                },
                "I2": {
                    "id": "I2",
                    "name": "Child /Test/",
                    "birth": {"date": "1905"},
                    "death": {"date": "1980"},
                    "claims": {
                        "birth_date": [
                            {"value": "1905", "source": "Imported Tree"},
                            {"value": "1925", "source": "Death Certificate #12"},
                        ]
                    },
                },
            },
            "families": {"F1": {"id": "F1", "husb": "I1", "children": ["I2"]}},
            "sources": {},
            "decisions": {},
        }
        audited = audit_tree(data)
        ids = list(audited["decisions"].keys())
        self.assertTrue(any(i.startswith("A") for i in ids))
        self.assertTrue(any(i.startswith("C") for i in ids))

        md = render_decisions_markdown(audited)
        self.assertIn("Imported Tree", md)
        self.assertIn("Death Certificate #12", md)
        self.assertIn("user's choice is final", md.lower())

    def test_re_audit_preserves_existing_decision_and_blocks_unresolved_a(self):
        data = {
            "people": {
                "I1": {
                    "id": "I1",
                    "name": "Bad /Dates/",
                    "birth": {"date": "1920"},
                    "death": {"date": "1910"},
                    "claims": {},
                },
            },
            "families": {},
            "sources": {},
            "decisions": {},
        }
        audited = audit_tree(data)
        a_id = next(k for k in audited["decisions"] if k.startswith("A"))
        self.assertEqual(has_unresolved_structural_conflicts(audited), [a_id])

        record_decision(audited, a_id, "approved", choice="2", note="Confirmed typo")
        re_audited = audit_tree(audited)
        self.assertEqual(re_audited["decisions"][a_id]["status"], "approved")
        self.assertEqual(re_audited["decisions"][a_id]["note"], "Confirmed typo")
        self.assertEqual(has_unresolved_structural_conflicts(re_audited), [])

    def test_cli_export_ged_blocks_unresolved_category_a_until_decided(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            data = init_workspace(ws)
            data["people"]["I1"] = {
                "id": "I1",
                "name": "Bad /Dates/",
                "birth": {"date": "1920"},
                "death": {"date": "1910"},
                "claims": {},
            }
            save_tree(ws, data)
            self.assertEqual(main(["audit", "--workspace", str(ws)]), 0)
            out_ged = ws / "out.ged"
            self.assertEqual(main(["export-ged", str(out_ged), "--workspace", str(ws)]), 2)
            self.assertFalse(out_ged.exists())

            self.assertEqual(
                main(["decide", "--workspace", str(ws), "--id", "A1", "--status", "approved", "--choice", "2"]),
                0,
            )
            self.assertEqual(main(["export-ged", str(out_ged), "--workspace", str(ws)]), 0)
            self.assertTrue(out_ged.exists())


if __name__ == "__main__":
    unittest.main()
