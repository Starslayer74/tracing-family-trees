# Design Spec: `tracing-family-trees`

**Date:** 2026-12-27  
**Location:** `C:\Users\charl\Downloads\tracing-family-trees`  
**Target Platforms:** Antigravity (`~/.gemini/config/skills/tracing-family-trees/`) and Claude Code (`~/.claude/skills/tracing-family-trees/` + `.claude-plugin/plugin.json`)  
**License:** MIT (open-source)

---

## 1. Purpose & Core Principle

`tracing-family-trees` is an open-source, cross-platform AI skill and zero-dependency Python 3 toolkit that reduces the tediousness of genealogical research while keeping historical accuracy first.

**Non-Negotiable Rule:** Every final decision—merging duplicates, resolving conflicting dates or places, attaching parents/spouses, adding photos, or exporting/applying changes—**must be reviewed and approved by the user**. The agent researches, audits, and stages evidence; the user makes every final call.

---

## 2. User-Chosen Output Modes

At the start of a project, the user explicitly chooses how approved changes are delivered:

1. **Mode A — GEDCOM Export (Default / Safe):**
   - Imports an existing `.ged` file (or initializes a blank workspace), tracks research and citations in `familytree.json`, runs deterministic audits, pauses at `DECISIONS_NEEDED.md` for user sign-off, and exports a clean, validated UTF-8 `.ged` file (plus `familytree.json` and `photo_sources.csv`).
   - Safe for any genealogy software (Ancestry, FamilySearch, Gramps, MyHeritage, RootsMagic) with zero risk to a live online tree.

2. **Mode B — Browser Assist (Opt-In):**
   - Runs the exact same research, audit, and mandatory user-approval gate.
   - After explicit user approval, applies *only* the approved edits and staged photos in the user's own logged-in Ancestry or FamilySearch browser session, using one tab per site.

---

## 3. Repository Structure

```text
tracing-family-trees/
├── SKILL.md                      # Cross-platform skill instructions (Antigravity + Claude Code)
├── .claude-plugin/
│   └── plugin.json               # Claude Code plugin manifest
├── README.md                     # Overview, accuracy-first philosophy, install & usage guide
├── LICENSE                       # MIT License
├── docs/
│   └── superpowers/
│       └── specs/
│           └── 2026-12-27-tracing-family-trees-design.md
├── references/
│   ├── data-formats.md           # Schemas for familytree.json, DECISIONS_NEEDED.md, photo_sources.csv
│   └── verification-gates.md     # Category A/B/C rules, disputed-fact format, browser safety
├── scripts/
│   ├── tree_tool.py              # CLI entrypoint
│   ├── gedcom_io.py              # Stdlib GEDCOM 5.5.1 / 7.0-safe parser & exporter
│   └── tree_audit.py             # Deterministic date, relationship, duplicate & photo auditor
├── tests/
│   ├── test_gedcom_io.py         # GEDCOM round-trip, encoding & edge-case tests
│   └── test_tree_audit.py        # Conflict detection & approval-gate enforcement tests
└── assets/
    ├── demo-composition/         # Hyperframes HTML/CSS/JS explainer composition
    └── workflow-explainer.mp4    # Rendered explainer video showing conflict catch + user approval
```

---

## 4. Workflow & Disputed-Fact Presentation

### Step 1: Workspace Initialization
- User provides a `.ged` export or a starting ancestor/branch and chooses **Mode A (GEDCOM)** or **Mode B (Browser Assist)**.
- `tree_tool.py init` (or `import-ged`) creates `familytree.json`, `DECISIONS_NEEDED.md`, and `photo_sources.csv`.

### Step 2: Research & Staging (Read-Only First)
- The agent gathers records and stores every claim in `familytree.json` with source metadata (`source_title`, `source_url`, `record_type`, `accessed_date`, `confidence`).
- No live tree edits and no final `.ged` export occur during research.

### Step 3: Deterministic Audit (`tree_tool.py audit`)
`tree_audit.py` flags issues deterministically into three categories with stable IDs:
- **Category A — Structural / Link Conflicts (`A1`, `A2`, ...):** Potential duplicate people, parent-child age impossibilities (e.g., parent < 12 years old at child's birth), birth-after-death dates, or conflicting spouse/parent links.
- **Category B — Additive Details & Media (`B1`, `B2`, ...):** Newly discovered relatives, missing dates/places with citations, or candidate photos staged in `photo_sources.csv` (with `person_id`, `person_name`, `source_url`, `origin_type`, `local_filename`, `status`).
- **Category C — Disputed Facts & Dead Ends (`C1`, `C2`, ...):** Conflicting dates, places, or name spellings across sources, or unverified lineage claims.

### Step 4: How Disputed Facts Are Presented to the User
Every disputed fact in `DECISIONS_NEEDED.md` (and summarized in chat) follows a mandatory side-by-side format:
1. **ID, Person & Field:** e.g., `[C2] Winnie Fidelia Gillespie (I14) — Birth Year`
2. **Side-by-Side Claims:**
   - *Current value:* `1898` (from imported tree / FamilySearch profile)
   - *Discovered source(s):* `1896` (from WV Death Certificate #4412, URL/citation)
3. **Plain-Language Summary:** Brief explanation of why the sources disagree.
4. **Numbered Choices for the User:**
   - `(1)` Keep current value
   - `(2)` Replace with discovered value
   - `(3)` Set primary value and preserve the alternate claim in a dated research note
   - `(4)` Defer / mark unresolved
5. **Labeled Recommendation:** Clearly marked as an accuracy-first suggestion (e.g., *"Recommendation: Option 3 — prefer vital record, keep census discrepancy in notes"*), explicitly stating that **no change is applied until the user decides**.

### Step 5: Mandatory Approval Gate & Execution
- The agent stops and waits for the user's explicit decisions by ID (e.g., `A1 merge`, `C2 option 3`, `B4 skip`).
- `tree_tool.py decisions` records `approved`, `rejected`, or `deferred` states in `familytree.json`.
- **Mode A:** `tree_tool.py export-ged` refuses to export if unresolved Category A structural conflicts remain unless `--allow-unresolved` is explicitly passed.
- **Mode B:** The agent applies *only* approved items in the user's logged-in browser, never inventing unspecified details.

---

## 5. Python CLI Design (`scripts/`)

All scripts use Python 3.10+ standard library only (zero third-party dependencies).

- `python scripts/tree_tool.py init --dir <workspace>` — Initializes `familytree.json`, `DECISIONS_NEEDED.md`, and `photo_sources.csv`.
- `python scripts/tree_tool.py import-ged <input.ged> --workspace <dir>` — Parses GEDCOM (`INDI`, `FAM`, `NAME`, `SEX`, `BIRT`, `DEAT`, `MARR`, `DATE`, `PLAC`, `SOUR`, `NOTE`, `CONT`/`CONC`) into `familytree.json`, preserving unrecognized tags in `extra_tags` for lossless round-tripping.
- `python scripts/tree_tool.py audit --workspace <dir>` — Runs all deterministic checks and regenerates `DECISIONS_NEEDED.md` while preserving any already-recorded user decisions.
- `python scripts/tree_tool.py decide --workspace <dir> --id <A1|B1|C1> --status <approved|rejected|deferred> [--choice <1|2|3|4>] [--note <text>]` — Records a user decision in `familytree.json`.
- `python scripts/tree_tool.py stage-photo --workspace <dir> --person-id <id> --url <url> --origin <type> --file <filename>` — Appends/updates `photo_sources.csv` with `status=pending`.
- `python scripts/tree_tool.py export-ged <output.ged> --workspace <dir> [--allow-unresolved]` — Validates gate status and writes a clean UTF-8 GEDCOM file (never overwriting the original input file unless explicitly targeted).

### Error Handling
- Handles UTF-8 with BOM (`utf-8-sig`) and Latin-1 fallback when reading external `.ged` files, reporting line numbers on malformed GEDCOM level numbers.
- Non-destructive by default: input `.ged` files are never modified in place.

---

## 6. Testing & Verification

1. **Python Unit Tests (`unittest`):**
   - `tests/test_gedcom_io.py`: Round-trip `INDI`/`FAM`/`SOUR`/`NOTE` preservation, `CONT`/`CONC` handling, UTF-8 BOM parsing, non-destructive export.
   - `tests/test_tree_audit.py`: Detection of impossible parent ages, birth-after-death, conflicting multi-source dates, duplicate candidates, decision persistence across re-audits, and `export-ged` blocking when unresolved Category A items exist.
2. **Skill TDD (`writing-skills`):**
   - Baseline pressure test (RED) verifying how an agent behaves without `SKILL.md` when given conflicting records and asked to "just update the tree quickly."
   - Post-`SKILL.md` verification (GREEN + REFACTOR) confirming the agent stops at the `DECISIONS_NEEDED.md` gate and presents disputed facts side-by-side.
3. **Explainer Video (`assets/workflow-explainer.mp4`):**
   - Built with Hyperframes (`brag` workflow) demonstrating: GEDCOM/research intake -> conflict caught (`1898` vs `1896`) -> side-by-side user decision prompt -> approved GEDCOM export / browser apply.
