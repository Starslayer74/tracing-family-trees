"""Zero-dependency GEDCOM 5.5.1 / 7.0-safe parser and exporter."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_LINE_RE = re.compile(r"^(\d+)\s+(?:(@[^@]+@)\s+)?([A-Za-z0-9_]+)(?:\s(.*))?$")


@dataclass
class _Node:
    level: int
    xref: str | None
    tag: str
    value: str
    children: list[_Node] = field(default_factory=list)


def _strip_xref(val: str) -> str:
    val = val.strip()
    if val.startswith("@") and val.endswith("@") and len(val) > 2:
        return val[1:-1]
    return val


def _parse_nodes(text: str) -> list[_Node]:
    roots: list[_Node] = []
    stack: list[_Node] = []

    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.rstrip("\r\n")
        if not line.strip():
            continue
        match = _LINE_RE.match(line)
        if not match:
            raise ValueError(f"Malformed GEDCOM at line {lineno}: {line!r}")

        level = int(match.group(1))
        xref = _strip_xref(match.group(2)) if match.group(2) else None
        tag = match.group(3).upper()
        value = match.group(4) if match.group(4) is not None else ""

        if level == 0:
            node = _Node(level=level, xref=xref, tag=tag, value=value)
            roots.append(node)
            stack = [node]
            continue

        while stack and stack[-1].level >= level:
            stack.pop()
        if not stack or level > stack[-1].level + 1:
            raise ValueError(f"Malformed GEDCOM hierarchy at line {lineno}: {line!r}")

        node = _Node(level=level, xref=xref, tag=tag, value=value)
        stack[-1].children.append(node)
        stack.append(node)

    return roots


def _collect_text(node: _Node) -> str:
    parts = [node.value] if node.value else []
    for child in node.children:
        if child.tag == "CONT":
            parts.append("\n" + child.value)
        elif child.tag == "CONC":
            parts.append(child.value)
    return "".join(parts)


def _parse_event(node: _Node) -> dict[str, Any]:
    event: dict[str, Any] = {"date": "", "place": "", "sources": [], "notes": []}
    for child in node.children:
        if child.tag == "DATE":
            event["date"] = child.value.strip()
        elif child.tag == "PLAC":
            event["place"] = child.value.strip()
        elif child.tag == "SOUR":
            event["sources"].append(_strip_xref(child.value))
        elif child.tag == "NOTE":
            event["notes"].append(_collect_text(child))
    return event


def _node_to_raw(node: _Node) -> dict[str, Any]:
    return {
        "tag": node.tag,
        "value": node.value,
        "children": [_node_to_raw(c) for c in node.children],
    }


def parse_gedcom(text: str) -> dict[str, Any]:
    """Parse GEDCOM text into a familytree.json-compatible dictionary."""
    roots = _parse_nodes(text)
    people: dict[str, Any] = {}
    families: dict[str, Any] = {}
    sources: dict[str, Any] = {}

    for root in roots:
        if root.tag == "INDI" and root.xref:
            person: dict[str, Any] = {
                "id": root.xref,
                "name": "",
                "sex": "",
                "birth": {"date": "", "place": "", "sources": [], "notes": []},
                "death": {"date": "", "place": "", "sources": [], "notes": []},
                "burial": {"date": "", "place": "", "sources": [], "notes": []},
                "fams": [],
                "famc": [],
                "sources": [],
                "notes": [],
                "claims": {},
                "extra_tags": [],
            }
            for child in root.children:
                if child.tag == "NAME":
                    person["name"] = child.value.strip()
                elif child.tag == "SEX":
                    person["sex"] = child.value.strip()
                elif child.tag == "BIRT":
                    person["birth"] = _parse_event(child)
                elif child.tag == "DEAT":
                    person["death"] = _parse_event(child)
                elif child.tag == "BURI":
                    person["burial"] = _parse_event(child)
                elif child.tag == "FAMS":
                    person["fams"].append(_strip_xref(child.value))
                elif child.tag == "FAMC":
                    person["famc"].append(_strip_xref(child.value))
                elif child.tag == "SOUR":
                    person["sources"].append(_strip_xref(child.value))
                elif child.tag == "NOTE":
                    person["notes"].append(_collect_text(child))
                else:
                    person["extra_tags"].append(_node_to_raw(child))
            people[root.xref] = person

        elif root.tag == "FAM" and root.xref:
            fam: dict[str, Any] = {
                "id": root.xref,
                "husb": "",
                "wife": "",
                "children": [],
                "marriage": {"date": "", "place": "", "sources": [], "notes": []},
                "sources": [],
                "notes": [],
                "extra_tags": [],
            }
            for child in root.children:
                if child.tag == "HUSB":
                    fam["husb"] = _strip_xref(child.value)
                elif child.tag == "WIFE":
                    fam["wife"] = _strip_xref(child.value)
                elif child.tag == "CHIL":
                    fam["children"].append(_strip_xref(child.value))
                elif child.tag == "MARR":
                    fam["marriage"] = _parse_event(child)
                elif child.tag == "SOUR":
                    fam["sources"].append(_strip_xref(child.value))
                elif child.tag == "NOTE":
                    fam["notes"].append(_collect_text(child))
                else:
                    fam["extra_tags"].append(_node_to_raw(child))
            families[root.xref] = fam

        elif root.tag == "SOUR" and root.xref:
            src: dict[str, Any] = {
                "id": root.xref,
                "title": "",
                "author": "",
                "publication": "",
                "notes": [],
                "extra_tags": [],
            }
            for child in root.children:
                if child.tag == "TITL":
                    src["title"] = _collect_text(child)
                elif child.tag == "AUTH":
                    src["author"] = _collect_text(child)
                elif child.tag == "PUBL":
                    src["publication"] = _collect_text(child)
                elif child.tag == "NOTE":
                    src["notes"].append(_collect_text(child))
                else:
                    src["extra_tags"].append(_node_to_raw(child))
            sources[root.xref] = src

    return {
        "people": people,
        "families": families,
        "sources": sources,
        "decisions": {},
    }


def read_gedcom_file(path: Path) -> dict[str, Any]:
    """Read a GEDCOM file using UTF-8 (with BOM support) or Latin-1 fallback."""
    p = Path(path)
    raw = p.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    return parse_gedcom(text)


def _emit_multiline(lines: list[str], level: int, tag: str, text: str) -> None:
    chunks = text.split("\n")
    lines.append(f"{level} {tag} {chunks[0]}" if chunks[0] else f"{level} {tag}")
    for extra in chunks[1:]:
        lines.append(f"{level + 1} CONT {extra}" if extra else f"{level + 1} CONT")


def _emit_event(lines: list[str], tag: str, event: dict[str, Any]) -> None:
    if not event:
        return
    has_data = any(event.get(k) for k in ("date", "place", "sources", "notes"))
    if not has_data:
        return
    lines.append(f"1 {tag}")
    if event.get("date"):
        lines.append(f"2 DATE {event['date']}")
    if event.get("place"):
        lines.append(f"2 PLAC {event['place']}")
    for src in event.get("sources", []):
        lines.append(f"2 SOUR @{src}@")
    for note in event.get("notes", []):
        _emit_multiline(lines, 2, "NOTE", note)


def _emit_raw(lines: list[str], level: int, raw: dict[str, Any]) -> None:
    val = raw.get("value", "")
    lines.append(f"{level} {raw['tag']} {val}".rstrip())
    for child in raw.get("children", []):
        _emit_raw(lines, level + 1, child)


def export_gedcom(
    data: dict[str, Any],
    out_path: Path,
    *,
    source_path: Path | None = None,
) -> Path:
    """Export familytree.json data to a UTF-8 GEDCOM file safely."""
    out = Path(out_path)
    if source_path is not None and out.resolve() == Path(source_path).resolve():
        raise ValueError(
            f"Refusing to overwrite source GEDCOM file {source_path}. Choose a new output path."
        )

    lines: list[str] = [
        "0 HEAD",
        "1 SOUR tracing-family-trees",
        "1 GEDC",
        "2 VERS 5.5.1",
        "2 FORM LINEAGE-LINKED",
        "1 CHAR UTF-8",
    ]

    for pid, person in data.get("people", {}).items():
        lines.append(f"0 @{pid}@ INDI")
        if person.get("name"):
            lines.append(f"1 NAME {person['name']}")
        if person.get("sex"):
            lines.append(f"1 SEX {person['sex']}")
        _emit_event(lines, "BIRT", person.get("birth", {}))
        _emit_event(lines, "DEAT", person.get("death", {}))
        _emit_event(lines, "BURI", person.get("burial", {}))
        for fam_id in person.get("fams", []):
            lines.append(f"1 FAMS @{fam_id}@")
        for fam_id in person.get("famc", []):
            lines.append(f"1 FAMC @{fam_id}@")
        for src in person.get("sources", []):
            lines.append(f"1 SOUR @{src}@")
        for note in person.get("notes", []):
            _emit_multiline(lines, 1, "NOTE", note)
        for raw in person.get("extra_tags", []):
            _emit_raw(lines, 1, raw)

    for fid, fam in data.get("families", {}).items():
        lines.append(f"0 @{fid}@ FAM")
        if fam.get("husb"):
            lines.append(f"1 HUSB @{fam['husb']}@")
        if fam.get("wife"):
            lines.append(f"1 WIFE @{fam['wife']}@")
        for cid in fam.get("children", []):
            lines.append(f"1 CHIL @{cid}@")
        _emit_event(lines, "MARR", fam.get("marriage", {}))
        for src in fam.get("sources", []):
            lines.append(f"1 SOUR @{src}@")
        for note in fam.get("notes", []):
            _emit_multiline(lines, 1, "NOTE", note)
        for raw in fam.get("extra_tags", []):
            _emit_raw(lines, 1, raw)

    for sid, src in data.get("sources", {}).items():
        lines.append(f"0 @{sid}@ SOUR")
        if src.get("title"):
            _emit_multiline(lines, 1, "TITL", src["title"])
        if src.get("author"):
            _emit_multiline(lines, 1, "AUTH", src["author"])
        if src.get("publication"):
            _emit_multiline(lines, 1, "PUBL", src["publication"])
        for note in src.get("notes", []):
            _emit_multiline(lines, 1, "NOTE", note)
        for raw in src.get("extra_tags", []):
            _emit_raw(lines, 1, raw)

    lines.append("0 TRLR")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out
