# Step 7.1 Extension — Classical Manuscript Style QC

A grep-based checklist that automatically verifies the classical manuscript-style conventions (11 items) for senior-MA-reviewer readiness. Run alongside the Step 7.1 AI Pattern Scan.

**Why**: Senior MA mentors routinely flag the § symbol, AI Disclosure boilerplate, prose-form eligibility criteria, em-dash overuse, and AI-style headings as "AI patterns." A manuscript-level automated grep blocks these in advance.

## Automated checks (run together at Phase 7.1 entry)

```bash
MD=manuscript/manuscript.md

# 1. Enforce 0 occurrences of the § symbol
N=$(grep -c "§" "$MD" || true)
[ "$N" -eq 0 ] || echo "FAIL: § symbol ${N} occurrence(s) — remove all or replace with (Methods)/(Results)"

# 2. No AI Disclosure paragraph in the body (only on the journal form / cover letter)
grep -inE "artificial intelligence disclosure|generative ai was not used|ai acknowledg(e)?ment" "$MD" \
    && echo "FAIL: AI Disclosure paragraph present in the body — move it to the cover letter / submission form"

# 3. Heading style — five main sections in uppercase + bold
for H in METHODS RESULTS DISCUSSION INTRODUCTION CONCLUSION; do
    grep -qE "^## \*\*${H}\*\*" "$MD" || echo "WARN: '## **${H}**' heading missing (or a variant)"
done

# 4. Eligibility / Inclusion criteria — numbered list recommended
grep -A 3 -inE "^#{2,4}.*(eligibility|inclusion criteria|exclusion criteria)" "$MD" \
    | grep -qE "\([0-9]+\)|^[0-9]+\." \
    || echo "WARN: Eligibility/Inclusion criteria may be prose — consider converting to a '(1)... (2)...' numbered list"

# 5. No grant-ID placeholder in the Funding section
grep -inE "grant\s*(id|number)?\s*[:#]\s*(TBD|TODO|XXX|\[insert\]|\[grant)" "$MD" \
    && echo "FAIL: Funding grant-ID placeholder remains — ask the senior author to enter it directly"

# 6. No PROSPERO chronology in the body (only the registration number, one line, is allowed)
grep -inE "prospero.*(amendment|chronology|lodged|registered on \d{4}-\d{2}-\d{2}.*amended)" "$MD" \
    && echo "FAIL: PROSPERO chronology / amendment lodging present in the body — move it to the supplementary"

# 7. Em-dash overuse: the script counts prose dashes only (table cells and ORCID or
# affiliation lines excluded), so its EM_DASH_OVERUSE result is the one to use.
CS="${CLAUDE_SKILL_DIR}/../self-review/scripts/check_classical_style.py"
if [ -f "$CS" ]; then
  CSJ="$(mktemp)"
  if ! python3 "$CS" --manuscript "$MD" --out "$CSJ" --quiet || [ ! -s "$CSJ" ]; then
    echo "FAIL: check_classical_style.py did not run; em-dashes not counted"
  elif python3 -c 'import json, sys; sys.exit(0 if any(c.get("verdict") == "EM_DASH_OVERUSE" for c in json.load(open(sys.argv[1])).get("claims", [])) else 1)' "$CSJ"; then
    echo "WARN: EM_DASH_OVERUSE (see $CSJ); use commas or colons"
  fi
elif [ ! -r "$MD" ]; then
  echo "FAIL: cannot read $MD; em-dashes not counted"
else
  # Fallback: grep also counts table cells, so this number is an upper bound.
  N=$(grep -o "—" "$MD" | wc -l | tr -d ' ')
  [ "$N" -le 25 ] || echo "WARN: up to ${N} em-dashes (>25, table cells included); check prose dashes"
fi

# 8. 0 hand-typed reference-list entries
# In-text citations may only be [@bibkey] or [N].
# If the References section has hand-typed entries, the build artifact (.docx) must be verified — delegate to Step 7.6a.
```

## Pass criteria

- FAIL = 0 (must fix).
- WARN ≤ 2 (may be acknowledged after user review).
- Record the result in `qc/_pipeline_log.md` with a timestamp + the raw output.

## Responsibility boundary

This step runs **automated checks only** (the greps above and, for em-dashes, `check_classical_style.py`); it rewrites nothing. The following are separate steps:
- Body rewrite for Patterns 19–21 (§, self-reference, AI Disclosure boilerplate) → `/humanize`
- Hand-typed reference verification → Step 7.6a `check_xref.py` (after the DOCX build)
- PRISMA arithmetic consistency → `/check-reporting prisma` Step 4d
- Entering the actual Funding grant-ID value → direct circulation to the senior author

## Related

- No hand-typed references: `/manage-refs`
- Related skills: `/humanize` (Patterns 19–21), `/check-reporting prisma` (Step 4d)
