# Verification Gates & Disputed-Fact Rules

## 1. Mandatory Human-in-the-Loop Rule

- **Never** auto-merge potential duplicates, overwrite conflicting dates/places, attach unverified parents/spouses, or upload photos without explicit user approval.
- Even if the user asks to "go fast" or "just pick the best one," stage the conflict in `DECISIONS_NEEDED.md`, present the evidence side-by-side, and **stop** until the user chooses an option.

## 2. Disputed-Fact Presentation Format

Every conflict (`A#`, `B#`, `C#`) must show:
1. **ID, Person & Field:** e.g., `[C1] Winnie Fidelia Gillespie (I1) — Birth Date`
2. **Side-by-Side Evidence:** Current value vs. each discovered source (exact value + source citation/URL).
3. **Plain-Language Summary:** Why the sources disagree.
4. **Numbered Choices:** `(1)` Keep current, `(2)` Replace with discovered value, `(3)` Set primary + keep alternate in dated note, `(4)` Defer / unresolved.
5. **Advisory Recommendation:** Clearly labeled as a suggestion; **the user's choice is final**.

## 3. Browser Assist Mode Safety (Opt-In Only)

- Only use Browser Assist when the user explicitly selects Mode B.
- Operate only in the user's own logged-in browser session, keeping at most **one tab per site**.
- Apply **only** items marked `approved` in `familytree.json`.
- Respect living-person privacy: never publish or upload private living-person details to public repositories or shared artifacts.
