"""CLI and workspace management for tracing-family-trees."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

PHOTO_CSV_FIELDS = [
    "person_id",
    "person_name",
    "source_url",
    "origin_type",
    "local_filename",
    "status",
    "notes",
]


def _default_tree() -> dict[str, Any]:
    return {
        "meta": {
            "schema_version": "1.0",
            "mode": "gedcom",
            "source_file": None,
        },
        "people": {},
        "families": {},
        "sources": {},
        "decisions": {},
    }


def init_workspace(workspace_dir: Path) -> dict[str, Any]:
    """Initialize familytree.json, DECISIONS_NEEDED.md, and photo_sources.csv."""
    ws = Path(workspace_dir)
    ws.mkdir(parents=True, exist_ok=True)

    tree_path = ws / "familytree.json"
    if tree_path.exists():
        data = load_tree(ws)
    else:
        data = _default_tree()
        save_tree(ws, data)

    decisions_path = ws / "DECISIONS_NEEDED.md"
    if not decisions_path.exists():
        decisions_path.write_text(
            "# Decisions Needed\n\nNo pending decisions yet. Run `audit` after importing or researching records.\n",
            encoding="utf-8",
        )

    photo_csv = ws / "photo_sources.csv"
    if not photo_csv.exists():
        with photo_csv.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=PHOTO_CSV_FIELDS)
            writer.writeheader()

    return data


def load_tree(workspace_dir: Path) -> dict[str, Any]:
    """Load familytree.json from a workspace directory."""
    tree_path = Path(workspace_dir) / "familytree.json"
    if not tree_path.exists():
        raise FileNotFoundError(f"Workspace not initialized: missing {tree_path}")
    return json.loads(tree_path.read_text(encoding="utf-8"))


def save_tree(workspace_dir: Path, data: dict[str, Any]) -> None:
    """Persist familytree.json to a workspace directory."""
    ws = Path(workspace_dir)
    ws.mkdir(parents=True, exist_ok=True)
    tree_path = ws / "familytree.json"
    tree_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def stage_photo(
    workspace_dir: Path,
    person_id: str,
    url: str,
    origin: str,
    filename: str,
    person_name: str = "",
    notes: str = "",
) -> Path:
    """Append a pending candidate photo row to photo_sources.csv."""
    ws = Path(workspace_dir)
    photo_csv = ws / "photo_sources.csv"
    if not photo_csv.exists():
        init_workspace(ws)

    with photo_csv.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=PHOTO_CSV_FIELDS)
        writer.writerow(
            {
                "person_id": person_id,
                "person_name": person_name,
                "source_url": url,
                "origin_type": origin,
                "local_filename": filename,
                "status": "pending",
                "notes": notes,
            }
        )
    return photo_csv


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tree_tool.py",
        description="Deterministic genealogy workspace, GEDCOM, and decision-gate CLI.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize a research workspace.")
    p_init.add_argument("--dir", required=True, type=Path, help="Workspace directory")

    p_photo = sub.add_parser("stage-photo", help="Stage a candidate photo for user review.")
    p_photo.add_argument("--workspace", required=True, type=Path)
    p_photo.add_argument("--person-id", required=True)
    p_photo.add_argument("--person-name", default="")
    p_photo.add_argument("--url", required=True)
    p_photo.add_argument("--origin", required=True)
    p_photo.add_argument("--file", required=True, dest="filename")
    p_photo.add_argument("--notes", default="")

    p_import = sub.add_parser("import-ged", help="Import a GEDCOM file into familytree.json.")
    p_import.add_argument("input_ged", type=Path)
    p_import.add_argument("--workspace", required=True, type=Path)

    p_audit = sub.add_parser("audit", help="Audit tree for conflicts and update DECISIONS_NEEDED.md.")
    p_audit.add_argument("--workspace", required=True, type=Path)

    p_decide = sub.add_parser("decide", help="Record a user decision for a flagged item.")
    p_decide.add_argument("--workspace", required=True, type=Path)
    p_decide.add_argument("--id", required=True, dest="decision_id")
    p_decide.add_argument("--status", required=True, choices=["approved", "rejected", "deferred"])
    p_decide.add_argument("--choice", default="")
    p_decide.add_argument("--note", default="")

    p_export = sub.add_parser("export-ged", help="Export validated tree to a new GEDCOM file.")
    p_export.add_argument("output_ged", type=Path)
    p_export.add_argument("--workspace", required=True, type=Path)
    p_export.add_argument("--allow-unresolved", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "init":
        init_workspace(args.dir)
        print(f"Initialized workspace at {args.dir}")
        return 0

    if args.command == "stage-photo":
        path = stage_photo(
            args.workspace,
            args.person_id,
            args.url,
            args.origin,
            args.filename,
            args.person_name,
            args.notes,
        )
        print(f"Staged photo for {args.person_id} in {path}")
        return 0

    if args.command == "import-ged":
        from scripts.gedcom_io import read_gedcom_file

        init_workspace(args.workspace)
        tree = load_tree(args.workspace)
        imported = read_gedcom_file(args.input_ged)
        tree["meta"]["source_file"] = str(args.input_ged.resolve())
        tree["people"].update(imported["people"])
        tree["families"].update(imported["families"])
        tree["sources"].update(imported["sources"])
        save_tree(args.workspace, tree)
        print(f"Imported {len(imported['people'])} people and {len(imported['families'])} families.")
        return 0

    if args.command == "audit":
        from scripts.tree_audit import audit_tree, render_decisions_markdown

        tree = load_tree(args.workspace)
        tree = audit_tree(tree)
        save_tree(args.workspace, tree)
        md = render_decisions_markdown(tree)
        (args.workspace / "DECISIONS_NEEDED.md").write_text(md, encoding="utf-8")
        print(f"Audit complete: {len(tree['decisions'])} decision items tracked.")
        return 0

    if args.command == "decide":
        from scripts.tree_audit import record_decision, render_decisions_markdown

        tree = load_tree(args.workspace)
        record_decision(tree, args.decision_id, args.status, choice=args.choice, note=args.note)
        save_tree(args.workspace, tree)
        md = render_decisions_markdown(tree)
        (args.workspace / "DECISIONS_NEEDED.md").write_text(md, encoding="utf-8")
        print(f"Recorded {args.status} for {args.decision_id}.")
        return 0

    if args.command == "export-ged":
        from scripts.gedcom_io import export_gedcom
        from scripts.tree_audit import has_unresolved_structural_conflicts

        tree = load_tree(args.workspace)
        unresolved = has_unresolved_structural_conflicts(tree)
        if unresolved and not args.allow_unresolved:
            print(
                f"Blocked export: unresolved Category A structural conflicts remain: {', '.join(unresolved)}. "
                "Review DECISIONS_NEEDED.md and record user decisions, or pass --allow-unresolved.",
                file=sys.stderr,
            )
            return 2
        src = tree.get("meta", {}).get("source_file")
        out = export_gedcom(tree, args.output_ged, source_path=Path(src) if src else None)
        print(f"Exported GEDCOM to {out}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
