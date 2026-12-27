# `tracing-family-trees`

**Open-source, human-in-the-loop genealogy research, GEDCOM auditing, and photo-staging skill for Antigravity and Claude Code.**

![Workflow Explainer: Catching a disputed birth year and pausing for user approval](assets/workflow-explainer.gif)

> **Watch the full explainer:** [assets/workflow-explainer.mp4](assets/workflow-explainer.mp4)

---

## Why This Exists

Genealogy research is full of tedious cross-checking—and AI tools that silently guess dates or auto-merge profiles can corrupt years of work. `tracing-family-trees` does the heavy lifting (parsing GEDCOMs, flagging impossible parent ages, catching conflicting birth years across records, and staging photos) while enforcing one strict rule:

> **Every final decision must be reviewed and approved by the user.**  
> No silent merges. No auto-overwrites. No unverified guesses.

---

## Quick Install

### Claude Code
```bash
npx skills add Starslayer74/tracing-family-trees
```
Or copy/clone into `~/.claude/skills/tracing-family-trees` (includes `.claude-plugin/plugin.json` for plugin installs).

### Antigravity
Clone or copy into your global skills folder:
```bash
git clone https://github.com/Starslayer74/tracing-family-trees.git ~/.gemini/config/skills/tracing-family-trees
```

**Requirements:** Python 3.10+ only (zero third-party `pip` dependencies).

---

## Multi-Source Research

Rather than trusting a single family tree, the workflow researches and cross-checks across outside records—including **FamilySearch**, **Find A Grave**, state vital records and death certificates, census records, and open-web historical archives—to fill in missing dates, places, relatives, and headstone or portrait photos, logging every citation in `familytree.json` and `photo_sources.csv`.

---

## Two User-Chosen Modes

1. **Mode A — GEDCOM Export (Default / Safe):**
   Import an existing `.ged` (or start fresh), research and audit conflicts into `familytree.json`, review `DECISIONS_NEEDED.md`, and export a clean, validated UTF-8 `.ged` for Ancestry, FamilySearch, Gramps, Webtrees, or RootsMagic.
2. **Mode B — Browser Assist (Opt-In):**
   Uses the exact same audit and approval gate, then applies *only* your approved edits and staged photos in your own logged-in Ancestry or FamilySearch browser session.

---

## How Disputed Facts Are Handled

When records disagree, `tree_tool.py audit` generates `DECISIONS_NEEDED.md` with stable IDs (`A#` structural/links, `B#` additions/photos, `C#` disputed facts) and presents them side-by-side:

- **Current value** vs. **discovered source** (with citation/URL)
- **Plain-language explanation** of why they conflict
- **Numbered options `(1)`–`(4)`** (keep, replace, set primary + preserve alternate in dated note, or defer)
- **Advisory recommendation** — clearly labeled, while **your choice is final**

`export-ged` blocks exporting if unresolved Category `A` structural conflicts remain (unless `--allow-unresolved` is explicitly passed).

---

## CLI Reference

```bash
python scripts/tree_tool.py init --dir ./my-tree
python scripts/tree_tool.py import-ged ./export.ged --workspace ./my-tree
python scripts/tree_tool.py audit --workspace ./my-tree
python scripts/tree_tool.py decide --workspace ./my-tree --id C1 --status approved --choice 3
python scripts/tree_tool.py stage-photo --workspace ./my-tree --person-id I1 --url "https://..." --origin findagrave --file "Ancestor.jpg"
python scripts/tree_tool.py export-ged ./validated.ged --workspace ./my-tree
```

---

## Privacy & Living People

- **100% Local Data:** `familytree.json`, `DECISIONS_NEEDED.md`, `photo_sources.csv`, and `.ged` exports stay on your machine.
- **Non-Destructive:** Your original `.ged` file is never overwritten in place.
- **Living People:** The skill is designed to keep living-person details private and never auto-publishes personal records.

---

## Contributing & License

Pull requests, GEDCOM edge-case tests, and improvements are welcome! See [LICENSE](LICENSE) (MIT).
