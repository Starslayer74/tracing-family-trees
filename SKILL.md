---
name: tracing-family-trees
description: Use when researching family history, auditing GEDCOM files, resolving conflicting genealogical records, or staging ancestor photos across Antigravity and Claude Code.
---

# Tracing Family Trees

Reduce the tediousness of family tree research while keeping historical accuracy first. **Every final decision must be reviewed and approved by the user** before anything is applied or exported.

## 1. Choose Output Mode First

Ask the user which mode they want at kickoff:
- **Mode A — GEDCOM Export (Default):** Import a `.ged` (or start fresh), research and audit into `familytree.json`, pause for user approval, and export a validated `.ged`.
- **Mode B — Browser Assist (Opt-In):** Same research, audit, and approval gate, then apply *only* user-approved edits and photos in the user's own logged-in Ancestry/FamilySearch browser session (one tab per site).

## 2. Deterministic CLI Workflow

Research and cross-check outside sources (such as **FamilySearch**, **Find A Grave**, state vital records/death certificates, census records, and open-web historical archives) to fill missing dates, places, relatives, and photos—recording every citation in `familytree.json`.

Invoke the bundled Python 3 stdlib scripts from the skill root:

```bash
python scripts/tree_tool.py init --dir <workspace>
python scripts/tree_tool.py import-ged <input.ged> --workspace <workspace>
python scripts/tree_tool.py audit --workspace <workspace>
python scripts/tree_tool.py decide --workspace <workspace> --id A1 --status approved --choice 2
python scripts/tree_tool.py stage-photo --workspace <workspace> --person-id I1 --url <url> --origin findagrave --file "Name.jpg"
python scripts/tree_tool.py export-ged <output.ged> --workspace <workspace>
```

See [references/data-formats.md](references/data-formats.md) for `familytree.json` and `photo_sources.csv` schemas.

## 3. Mandatory User-Approval Gate (Non-Negotiable)

Never auto-merge duplicates, overwrite conflicting dates/places, attach unverified parents/spouses, or upload photos—even if the user asks to "go fast." Always:
1. Run `audit` to populate `DECISIONS_NEEDED.md` with Category `A` (structural/links), `B` (additions/media), and `C` (disputed facts).
2. Present every flagged item side-by-side:
   - **ID, Person & Field** (e.g., `[C1] Winnie Fidelia Gillespie (I1) — Birth Year`)
   - **Side-by-Side Evidence** (current value vs. each discovered source + citation)
   - **Plain-Language Summary** of the conflict
   - **Numbered Choices** `(1)`–`(4)` plus a clearly labeled **Advisory Recommendation**
3. **Stop and wait** for the user's explicit decision by ID. Record choices with `decide` before calling `export-ged` (which blocks unresolved Category `A` conflicts) or applying edits in Browser Assist.

See [references/verification-gates.md](references/verification-gates.md) for full conflict rules and browser safety.

## 4. Privacy & Non-Destructive Rules

- Never overwrite an imported `.ged` file in place.
- Keep `familytree.json`, `DECISIONS_NEEDED.md`, `photo_sources.csv`, and `.ged` exports local; never publish living-person details.
