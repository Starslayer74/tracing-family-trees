import tempfile
import unittest
from pathlib import Path

from scripts.gedcom_io import export_gedcom, parse_gedcom, read_gedcom_file

SAMPLE_GED = """0 HEAD
1 CHAR UTF-8
0 @I1@ INDI
1 NAME Winnie Fidelia /Gillespie/
2 GIVN Winnie Fidelia
2 SURN Gillespie
1 SEX F
1 BIRT
2 DATE 1898
2 PLAC West Virginia, USA
2 SOUR @S1@
1 NOTE Line one
2 CONT Line two
2 CONC  continued
1 FAMS @F1@
0 @F1@ FAM
1 WIFE @I1@
0 @S1@ SOUR
1 TITL 1910 US Census
0 TRLR
"""


class TestGedcomIO(unittest.TestCase):
    def test_round_trip_preserves_people_families_sources_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "in.ged"
            p.write_bytes(b"\xef\xbb\xbf" + SAMPLE_GED.encode("utf-8"))
            data = read_gedcom_file(p)
            self.assertIn("I1", data["people"])
            self.assertEqual(data["people"]["I1"]["birth"]["date"], "1898")
            self.assertEqual(data["people"]["I1"]["birth"]["place"], "West Virginia, USA")
            self.assertEqual(data["people"]["I1"]["notes"][0], "Line one\nLine two continued")

            out = Path(tmp) / "out.ged"
            export_gedcom(data, out, source_path=p)
            reparsed = read_gedcom_file(out)
            self.assertEqual(reparsed["people"]["I1"]["name"], "Winnie Fidelia /Gillespie/")
            self.assertEqual(reparsed["people"]["I1"]["notes"][0], "Line one\nLine two continued")
            self.assertEqual(reparsed["families"]["F1"]["wife"], "I1")
            self.assertEqual(reparsed["sources"]["S1"]["title"], "1910 US Census")

    def test_latin1_fallback_decodes_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "latin1.ged"
            content = "0 HEAD\n0 @I1@ INDI\n1 NAME J\xe9r\xf4me /Dupont/\n0 TRLR\n"
            p.write_bytes(content.encode("latin-1"))
            data = read_gedcom_file(p)
            self.assertIn("Jérôme", data["people"]["I1"]["name"])

    def test_malformed_level_raises_value_error_with_line_number(self):
        with self.assertRaises(ValueError) as ctx:
            parse_gedcom("0 HEAD\nBADLINE\n0 TRLR\n")
        self.assertIn("line 2", str(ctx.exception).lower())

    def test_export_refuses_to_overwrite_source_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "same.ged"
            p.write_text(SAMPLE_GED, encoding="utf-8")
            data = read_gedcom_file(p)
            with self.assertRaises(ValueError):
                export_gedcom(data, p, source_path=p)


if __name__ == "__main__":
    unittest.main()
