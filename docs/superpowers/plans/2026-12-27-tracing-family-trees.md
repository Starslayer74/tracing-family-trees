# `tracing-family-trees` Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `tracing-family-trees`, an open-source, cross-platform AI skill (Antigravity + Claude Code) and zero-dependency Python 3 CLI toolkit for GEDCOM/browser-assisted genealogy research with mandatory user-approval gates and a Hyperframes explainer video.

**Architecture:** A pure Python 3.10+ stdlib CLI (`scripts/tree_tool.py`, `scripts/gedcom_io.py`, `scripts/tree_audit.py`) manages `familytree.json`, GEDCOM 5.5.1/7.0-safe import/export, deterministic conflict auditing, `DECISIONS_NEEDED.md` side-by-side disputed-fact presentation, and `photo_sources.csv` staging. `SKILL.md`, `references/`, `.claude-plugin/plugin.json`, and `README.md` provide identical workflows for Antigravity and Claude Code, backed by a Hyperframes explainer video in `assets/`.

**Tech Stack:** Python 3.10+ (stdlib only: `json`, `csv`, `argparse`, `pathlib`, `re`, `datetime`, `unittest`), Markdown, Hyperframes (`assets/workflow-explainer.mp4`).

**Spec:** `docs/superpowers/specs/2026-12-27-tracing-family-trees-design.md`

## Global Constraints

- Zero third-party Python dependencies (`pip install` not required); Python 3.10+ standard library only.
- Cross-platform skill layout compatible with Antigravity (`~/.gemini/config/skills/tracing-family-trees/`) and Claude Code (`~/.claude/skills/tracing-family-trees/` + `.claude-plugin/plugin.json`).
- Non-negotiable human-in-the-loop rule: every final decision (merges, conflicting dates/places, parent/spouse links, photos, export/apply) **must** be reviewed and approved by the user before applying or exporting.
- Non-destructive by default: input `.ged` files are never overwritten in place.
- `SKILL.md` must follow `writing-skills` rules: `name: tracing-family-trees`, `description` starts with `"Use when..."`, third-person, <1024 chars, no workflow summary in description, <500 words in body.

## Review Focus

- **UTF-8 BOM & Latin-1 GEDCOM files:** Real exports from Ancestry/FamilySearch/Windows tools often include `\ufeff` BOM or Latin-1 characters; `import-ged` must decode cleanly without crashing.
- **Malformed GEDCOM lines & `CONT`/`CONC`:** Missing/non-numeric level numbers must raise a clear `ValueError` with line number, while `CONT`/`CONC` multi-line notes must preserve line breaks and text without truncation.
- **Decision persistence across re-audits:** Re-running `audit` after recording user choices in `familytree.json` must preserve existing `approved`/`rejected`/`deferred` statuses rather than resetting them to `pending`.
- **Export gate enforcement:** `export-ged` must refuse to write when unresolved Category A structural conflicts exist unless `--allow-unresolved` is explicitly passed.
- **Non-destructive export:** `export-ged` targeting the same path as the imported source file must fail safely unless explicitly confirmed/different output path is used.

---

### Task 1: Workspace Initialization & Photo Staging (`scripts/tree_tool.py`)

**Files:**
- Create: `scripts/tree_tool.py`
- Test: `tests/test_tree_tool.py`

**Interfaces:**
- Produces:
  - `init_workspace(workspace_dir: Path) -> dict`
  - `load_tree(workspace_dir: Path) -> dict`
  - `save_tree(workspace_dir: Path, data: dict) -> None`
  - `stage_photo(workspace_dir: Path, person_id: str, url: str, origin: str, filename: str, person_name: str = "") -> Path`
  - `main(argv: list[str] | None = None) -> int`

- [ ] **Step 1: Write failing tests for `init_workspace` and `stage_photo`**

```python
import csv, json, tempfile, unittest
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

    def test_stage_photo_appends_pending_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            init_workspace(ws)
            csv_path = stage_photo(ws, "I1", "https://example.org/grave.jpg", "findagrave", "John Doe.jpg", "John Doe")
            with csv_path.open("r", encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["person_id"], "I1")
            self.assertEqual(rows[0]["status"], "pending")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests/test_tree_tool.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.tree_tool'`

- [ ] **Step 3: Implement `init_workspace`, `load_tree`, `save_tree`, `stage_photo`, and `argparse` CLI skeleton in `scripts/tree_tool.py`**

Create `scripts/__init__.py` (empty) and `scripts/tree_tool.py` with `init`, `stage-photo`, and placeholder hooks for `import-ged`, `audit`, `decide`, and `export-ged`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests/test_tree_tool.py -v`
Expected: PASS (2 tests OK)

- [ ] **Step 5: Commit**

```bash
git add scripts/__init__.py scripts/tree_tool.py tests/test_tree_tool.py
git commit -m "feat: add workspace init and photo staging CLI"
```

---

### Task 2: Stdlib GEDCOM Parser & Exporter (`scripts/gedcom_io.py`)

**Files:**
- Create: `scripts/gedcom_io.py`
- Modify: `scripts/tree_tool.py` (wire `import-ged` and `export-ged` subcommands)
- Test: `tests/test_gedcom_io.py`

**Interfaces:**
- Consumes: `load_tree`, `save_tree` from `scripts.tree_tool`
- Produces:
  - `parse_gedcom(text: str) -> dict`
  - `read_gedcom_file(path: Path) -> dict`
  - `export_gedcom(data: dict, out_path: Path, *, source_path: Path | None = None) -> Path`

- [ ] **Step 1: Write failing tests for GEDCOM parsing, BOM/Latin-1, `CONT`/`CONC`, malformed lines, and round-trip export**

```python
import tempfile, unittest
from pathlib import Path
from scripts.gedcom_io import parse_gedcom, read_gedcom_file, export_gedcom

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
            p.write_bytes(b"\xef\xbb\xbf" + SAMPLE_GED.encode("utf-8"))  # UTF-8 BOM
            data = read_gedcom_file(p)
            self.assertIn("I1", data["people"])
            self.assertEqual(data["people"]["I1"]["birth"]["date"], "1898")
            self.assertEqual(data["people"]["I1"]["notes"][0], "Line one\nLine two")
            out = Path(tmp) / "out.ged"
            export_gedcom(data, out, source_path=p)
            reparsed = read_gedcom_file(out)
            self.assertEqual(reparsed["people"]["I1"]["name"], "Winnie Fidelia /Gillespie/")
            self.assertEqual(reparsed["families"]["F1"]["wife"], "I1")
            self.assertEqual(reparsed["sources"]["S1"]["title"], "1910 US Census")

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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests/test_gedcom_io.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.gedcom_io'`

- [ ] **Step 3: Implement `parse_gedcom`, `read_gedcom_file`, and `export_gedcom` in `scripts/gedcom_io.py` and wire `import-ged`/`export-ged` in `scripts/tree_tool.py`**

- Decode with `utf-8-sig` first, falling back to `latin-1`.
- Preserve `INDI`, `FAM`, `SOUR`, `NOTE` (`CONT`/`CONC`), and unrecognized tags in `extra_tags`.
- Prevent overwriting `source_path` in `export_gedcom`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests/test_gedcom_io.py -v`
Expected: PASS (3 tests OK)

- [ ] **Step 5: Commit**

```bash
git add scripts/gedcom_io.py scripts/tree_tool.py tests/test_gedcom_io.py
git commit -m "feat: add stdlib GEDCOM parser and exporter"
```

---

### Task 3: Deterministic Tree Auditor, Decision Gates & Export Blocking (`scripts/tree_audit.py`)

**Files:**
- Create: `scripts/tree_audit.py`
- Modify: `scripts/tree_tool.py` (wire `audit`, `decide`, and Category A gate check in `export-ged`)
- Test: `tests/test_tree_audit.py`

**Interfaces:**
- Consumes: `load_tree`, `save_tree` from `scripts.tree_tool`; `export_gedcom` from `scripts.gedcom_io`
- Produces:
  - `audit_tree(data: dict) -> dict`
  - `render_decisions_markdown(data: dict) -> str`
  - `record_decision(data: dict, decision_id: str, status: str, choice: str = "", note: str = "") -> dict`
  - `has_unresolved_structural_conflicts(data: dict) -> list[str]`

- [ ] **Step 1: Write failing tests for conflict detection, side-by-side disputed-fact formatting, decision persistence, and `export-ged` gate blocking**

```python
import unittest
from scripts.tree_audit import (
    audit_tree,
    render_decisions_markdown,
    record_decision,
    has_unresolved_structural_conflicts,
)

class TestTreeAudit(unittest.TestCase):
    def test_detects_parent_age_and_conflicting_birth_claims(self):
        data = {
            "people": {
                "I1": {"id": "I1", "name": "Parent /Test/", "birth": {"date": "1900"}, "death": {"date": "1950"}, "claims": {}},
                "I2": {
                    "id": "I2", "name": "Child /Test/",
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
                "I1": {"id": "I1", "name": "Bad /Dates/", "birth": {"date": "1920"}, "death": {"date": "1910"}, "claims": {}},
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
        self.assertEqual(has_unresolved_structural_conflicts(re_audited), [])
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests/test_tree_audit.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts.tree_audit'`

- [ ] **Step 3: Implement `scripts/tree_audit.py` and wire `audit`, `decide`, and `export-ged` gate check in `scripts/tree_tool.py`**

- Check Category A: birth after death, parent <12 years old at child's birth, exact/near duplicate names with overlapping birth years.
- Check Category B: missing dates/places with pending candidate claims or pending photos.
- Check Category C: conflicting values in `claims` (`birth_date`, `death_date`, `birth_place`, `death_place`, `name`).
- Assign deterministic stable keys (based on conflict signature) mapped to `A#`/`B#`/`C#` IDs so re-running `audit_tree` preserves recorded `status`, `choice`, and `note`.
- Format `DECISIONS_NEEDED.md` with side-by-side claims, plain-language summary, numbered options `(1)`–`(4)`, labeled recommendation, and explicit statement that **the user's choice is final**.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest tests/test_tree_audit.py -v`
Expected: PASS (2 tests OK)

- [ ] **Step 5: Commit**

```bash
git add scripts/tree_audit.py scripts/tree_tool.py tests/test_tree_audit.py
git commit -m "feat: add deterministic tree auditor and decision-gate enforcement"
```

---

### Task 4: Cross-Platform Skill, References, Plugin Manifest & README

**Files:**
- Create: `SKILL.md`
- Create: `references/data-formats.md`
- Create: `references/verification-gates.md`
- Create: `.claude-plugin/plugin.json`
- Create: `README.md`
- Create: `LICENSE`

**Interfaces:**
- Documents CLI commands from `scripts/tree_tool.py` (`init`, `import-ged`, `audit`, `decide`, `stage-photo`, `export-ged`).

- [ ] **Step 1: Run baseline (RED) subagent pressure test before writing `SKILL.md`**

Invoke a `research` subagent (no skill loaded) with a conflicting genealogy scenario (`1898` vs `1896`, urgent "just update the tree quickly" framing) to document baseline failure modes (guessing/auto-merging without user approval).

- [ ] **Step 2: Create `SKILL.md`, `references/data-formats.md`, `references/verification-gates.md`, `.claude-plugin/plugin.json`, `README.md`, and `LICENSE`**

- `SKILL.md`: YAML frontmatter (`name: tracing-family-trees`, `description: "Use when..."`, <1024 chars), <500 words, Mode A (GEDCOM) vs Mode B (Browser Assist), mandatory user-approval gate, side-by-side disputed-fact format, and `python scripts/tree_tool.py ...` commands.
- `README.md`: Clear open-source overview, accuracy-first philosophy stressing that all final decisions must be reviewed and approved by the user, Antigravity & Claude Code install instructions, and contributor guide.

- [ ] **Step 3: Run GREEN/REFACTOR subagent verification test with `SKILL.md` loaded**

Invoke a subagent with `SKILL.md` on the same pressure scenario; verify it refuses to auto-merge, presents side-by-side claims, and stops at the `DECISIONS_NEEDED.md` gate. Fix any loopholes found.

- [ ] **Step 4: Run full Python test suite**

Run: `python -m unittest discover -s tests -v`
Expected: PASS (all tests OK)

- [ ] **Step 5: Commit**

```bash
git add SKILL.md references/ .claude-plugin/ README.md LICENSE
git commit -m "docs: add cross-platform skill, references, plugin manifest, and README"
```

---

### Task 5: Hyperframes Workflow Explainer Video (`assets/workflow-explainer.mp4`)

**Files:**
- Create: `assets/demo-composition/index.html` (Hyperframes composition)
- Create: `assets/workflow-explainer.mp4`
- Modify: `README.md` (link to `assets/workflow-explainer.mp4`)

**Interfaces:**
- Visualizes the exact workflow from `SKILL.md` and `scripts/tree_tool.py` (`import-ged` -> `audit` catches `[C1]` birth year conflict `1898` vs `1896` -> side-by-side user approval prompt -> `export-ged` / Browser Assist).

- [ ] **Step 1: Read `C:\Users\charl\.gemini\config\skills\brag\SKILL.md` and check Hyperframes availability**

Verify Hyperframes / render tooling on the machine before authoring the composition.

- [ ] **Step 2: Author `assets/demo-composition/index.html` showing the 4-beat conflict-catch & user-approval workflow**

- [ ] **Step 3: Render to `assets/workflow-explainer.mp4` and visually inspect key frames**

- [ ] **Step 4: Link the explainer video in `README.md` and commit**

```bash
git add assets/ README.md
git commit -m "docs: add Hyperframes workflow explainer video"
```
