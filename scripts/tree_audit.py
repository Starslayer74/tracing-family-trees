"""Deterministic genealogy auditor and human-in-the-loop decision gates."""

from __future__ import annotations

import re
from typing import Any

_YEAR_RE = re.compile(r"\b(1[0-9]{3}|20[0-9]{2})\b")


def _extract_year(date_str: str) -> int | None:
    if not date_str:
        return None
    m = _YEAR_RE.search(date_str)
    return int(m.group(1)) if m else None


def _norm_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()


def _upsert_decision(
    decisions: dict[str, Any],
    by_sig: dict[str, tuple[str, dict[str, Any]]],
    counters: dict[str, int],
    category: str,
    signature: str,
    payload: dict[str, Any],
) -> None:
    if signature in by_sig:
        existing_id, existing = by_sig[signature]
        merged = {**payload, "id": existing_id, "signature": signature}
        merged["status"] = existing.get("status", "pending")
        merged["choice"] = existing.get("choice", "")
        merged["note"] = existing.get("note", "")
        decisions[existing_id] = merged
        return

    while True:
        counters[category] += 1
        candidate_id = f"{category}{counters[category]}"
        if candidate_id not in decisions:
            break

    entry = {
        **payload,
        "id": candidate_id,
        "category": category,
        "signature": signature,
        "status": "pending",
        "choice": "",
        "note": "",
    }
    decisions[candidate_id] = entry
    by_sig[signature] = (candidate_id, entry)


def audit_tree(data: dict[str, Any]) -> dict[str, Any]:
    """Audit people, families, and claims; preserve existing user decisions."""
    people = data.get("people", {})
    families = data.get("families", {})
    old_decisions = data.get("decisions", {})

    by_sig: dict[str, tuple[str, dict[str, Any]]] = {}
    counters = {"A": 0, "B": 0, "C": 0}
    for did, dval in old_decisions.items():
        sig = dval.get("signature")
        if sig:
            by_sig[sig] = (did, dval)
        cat = did[0] if did and did[0] in counters else None
        if cat and did[1:].isdigit():
            counters[cat] = max(counters[cat], int(did[1:]))

    new_decisions: dict[str, Any] = {}

    # Category A1: Birth after death
    for pid, person in sorted(people.items()):
        byear = _extract_year(person.get("birth", {}).get("date", ""))
        dyear = _extract_year(person.get("death", {}).get("date", ""))
        if byear is not None and dyear is not None and byear > dyear:
            _upsert_decision(
                new_decisions,
                by_sig,
                counters,
                "A",
                f"birth_after_death:{pid}",
                {
                    "person_id": pid,
                    "person_name": person.get("name", pid),
                    "field": "Birth / Death Dates",
                    "summary": f"Birth year ({byear}) is after death year ({dyear}).",
                    "claims": [
                        {"value": f"Birth {byear}", "source": "Current tree"},
                        {"value": f"Death {dyear}", "source": "Current tree"},
                    ],
                    "options": [
                        "Keep current dates as-is",
                        "Correct the typo after checking primary vital records",
                        "Remove the unverified date until a primary source is found",
                        "Defer / mark unresolved",
                    ],
                    "recommendation": "Option 2 — verify against primary birth/death records before fixing.",
                },
            )

    # Category A2: Parent younger than 12 at child's birth
    for fid, fam in sorted(families.items()):
        for role in ("husb", "wife"):
            parent_id = fam.get(role, "")
            if not parent_id or parent_id not in people:
                continue
            p_byear = _extract_year(people[parent_id].get("birth", {}).get("date", ""))
            if p_byear is None:
                continue
            for cid in fam.get("children", []):
                if cid not in people:
                    continue
                c_byear = _extract_year(people[cid].get("birth", {}).get("date", ""))
                if c_byear is not None and (c_byear - p_byear) < 12:
                    _upsert_decision(
                        new_decisions,
                        by_sig,
                        counters,
                        "A",
                        f"parent_age:{fid}:{parent_id}:{cid}",
                        {
                            "person_id": cid,
                            "person_name": people[cid].get("name", cid),
                            "field": "Parent-Child Link",
                            "summary": (
                                f"Parent {people[parent_id].get('name', parent_id)} (b. {p_byear}) "
                                f"would be {c_byear - p_byear} years old when child (b. {c_byear}) was born."
                            ),
                            "claims": [
                                {"value": f"Parent b. {p_byear}", "source": f"Family {fid}"},
                                {"value": f"Child b. {c_byear}", "source": f"Family {fid}"},
                            ],
                            "options": [
                                "Keep parent-child link",
                                "Unlink incorrect parent or child",
                                "Correct birth year typo after verifying records",
                                "Defer / mark unresolved",
                            ],
                            "recommendation": "Option 2 or 3 — verify census/vital records before keeping this link.",
                        },
                    )

    # Category A3: Potential duplicate people (exact normalized name + close birth year)
    seen_names: dict[str, list[tuple[str, int | None]]] = {}
    for pid, person in sorted(people.items()):
        nname = _norm_name(person.get("name", ""))
        if not nname:
            continue
        byear = _extract_year(person.get("birth", {}).get("date", ""))
        for other_id, other_byear in seen_names.get(nname, []):
            if byear is None or other_byear is None or abs(byear - other_byear) <= 2:
                _upsert_decision(
                    new_decisions,
                    by_sig,
                    counters,
                    "A",
                    f"duplicate:{min(pid, other_id)}:{max(pid, other_id)}",
                    {
                        "person_id": pid,
                        "person_name": person.get("name", pid),
                        "field": "Potential Duplicate",
                        "summary": f"{pid} and {other_id} share name '{person.get('name', '')}' with compatible birth years.",
                        "claims": [
                            {"value": f"{other_id} (b. {other_byear or 'unknown'})", "source": "Current tree"},
                            {"value": f"{pid} (b. {byear or 'unknown'})", "source": "Current tree"},
                        ],
                        "options": [
                            "Keep as two separate people",
                            "Merge into one profile",
                            "Add distinct middle/suffix note to disambiguate",
                            "Defer / mark unresolved",
                        ],
                        "recommendation": "Option 2 only if parents/spouses/records match; otherwise Option 1.",
                    },
                )
        seen_names.setdefault(nname, []).append((pid, byear))

    # Category B: Staged candidate additions
    for pid, person in sorted(people.items()):
        for idx, cand in enumerate(person.get("candidates", [])):
            _upsert_decision(
                new_decisions,
                by_sig,
                counters,
                "B",
                f"candidate:{pid}:{idx}:{cand.get('field', 'detail')}",
                {
                    "person_id": pid,
                    "person_name": person.get("name", pid),
                    "field": cand.get("field", "Additive Detail"),
                    "summary": cand.get("summary", "New sourced detail found during research."),
                    "claims": [
                        {"value": cand.get("value", ""), "source": cand.get("source", "Research")},
                    ],
                    "options": [
                        "Skip / do not add",
                        "Approve and add to tree",
                        "Add as alternate note only",
                        "Defer / mark unresolved",
                    ],
                    "recommendation": "Option 2 if source matches this individual.",
                },
            )

    # Category C: Disputed facts across multiple sources
    for pid, person in sorted(people.items()):
        claims_map = person.get("claims", {})
        for field_name, claim_list in sorted(claims_map.items()):
            distinct = {str(c.get("value", "")).strip() for c in claim_list if str(c.get("value", "")).strip()}
            if len(distinct) > 1:
                _upsert_decision(
                    new_decisions,
                    by_sig,
                    counters,
                    "C",
                    f"disputed:{pid}:{field_name}",
                    {
                        "person_id": pid,
                        "person_name": person.get("name", pid),
                        "field": field_name.replace("_", " ").title(),
                        "summary": f"Multiple sources disagree on {field_name.replace('_', ' ')} ({', '.join(sorted(distinct))}).",
                        "claims": claim_list,
                        "options": [
                            "Keep current primary value",
                            "Replace with discovered value",
                            "Set primary value and preserve alternate claim in a dated note",
                            "Defer / mark unresolved",
                        ],
                        "recommendation": "Option 3 — err on accuracy by preferring primary vital records and noting discrepancies.",
                    },
                )

    data["decisions"] = new_decisions
    return data


def record_decision(
    data: dict[str, Any],
    decision_id: str,
    status: str,
    choice: str = "",
    note: str = "",
) -> dict[str, Any]:
    """Record a user's explicit approval/rejection/deferral for a flagged item."""
    decisions = data.get("decisions", {})
    if decision_id not in decisions:
        raise KeyError(f"Unknown decision ID: {decision_id}")
    decisions[decision_id]["status"] = status
    decisions[decision_id]["choice"] = choice
    decisions[decision_id]["note"] = note
    return data


def has_unresolved_structural_conflicts(data: dict[str, Any]) -> list[str]:
    """Return sorted Category A decision IDs that are still pending user review."""
    return sorted(
        did
        for did, dval in data.get("decisions", {}).items()
        if did.startswith("A") and dval.get("status", "pending") == "pending"
    )


def render_decisions_markdown(data: dict[str, Any]) -> str:
    """Render DECISIONS_NEEDED.md with side-by-side disputed facts for user sign-off."""
    decisions = data.get("decisions", {})
    lines = [
        "# Decisions Needed",
        "",
        "> **Human-in-the-Loop Gate:** No changes are applied or exported until you review and approve them. **The user's choice is final.**",
        "",
    ]
    if not decisions:
        lines.append("No conflicts or pending decisions found.")
        return "\n".join(lines) + "\n"

    sections = [
        ("A", "Category A — Structural & Link Conflicts (Must Resolve Before Export)"),
        ("B", "Category B — New Additions & Candidate Media"),
        ("C", "Category C — Disputed Facts & Source Discrepancies"),
    ]
    for cat, heading in sections:
        items = [d for did, d in sorted(decisions.items()) if did.startswith(cat)]
        if not items:
            continue
        lines.append(f"## {heading}")
        lines.append("")
        for item in items:
            lines.append(
                f"### [{item['id']}] {item.get('person_name', '')} ({item.get('person_id', '')}) — {item.get('field', '')}"
            )
            lines.append(f"- **Status:** `{item.get('status', 'pending')}`" + (f" (choice `{item['choice']}`)" if item.get("choice") else ""))
            lines.append(f"- **Summary:** {item.get('summary', '')}")
            lines.append("- **Side-by-Side Evidence:**")
            for claim in item.get("claims", []):
                lines.append(f"  - `{claim.get('value', '')}` — *{claim.get('source', 'Unknown source')}*")
            lines.append("- **Choices:**")
            for idx, opt in enumerate(item.get("options", []), start=1):
                lines.append(f"  - `({idx})` {opt}")
            if item.get("recommendation"):
                lines.append(f"- **Recommendation (Advisory Only):** {item['recommendation']}")
            if item.get("note"):
                lines.append(f"- **User Note:** {item['note']}")
            lines.append("")

    return "\n".join(lines)
