#!/usr/bin/env bash
# Regression test: an INFERRED denominator must earn its use.
#
# The most common table in clinical research is a Table 1 of independent binary characteristics with
# N stated in the CAPTION. It declares no column `n = N` and has no Total row, so the checker fell
# through to summing the column's counts — 79 + 53 + 40 + 26 = 198 for a study of 132 — and then
# accused all four correct cells of bad arithmetic, each with a specific wrong replacement
# percentage, at MAJOR, exit 1 under --strict. A gate that reds a correct submission and tells the
# author to change a right number to a wrong one is worse than one that stays quiet.
#
# Gating on `is_partition` is NOT the fix and this test pins that: that flag is derived from the
# printed percentages summing to ~100, so a partition containing a wrong percentage stops looking
# like a partition and the check would go silent on the very error it exists to catch. The rule is
# instead that an inferred denominator reconciling NOTHING is the wrong denominator, while a
# denominator the author DECLARED is never second-guessed.
set -u

REPO_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
D="$REPO_ROOT/skills/self-review/scripts/check_table_percentages.py"
WORK="$(mktemp -d -t table_percent_test.XXXXXX)"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ck() {
  local label="$1" expected="$2" actual="$3"
  if [ "$expected" = "$actual" ]; then
    printf '  PASS  %-50s %s\n' "$label" "$actual"
    pass=$((pass + 1))
  else
    printf '  FAIL  %-50s expected=%s actual=%s\n' "$label" "$expected" "$actual"
    fail=$((fail + 1))
  fi
}

rc_of() {  # rc_of <file> -> exit code, no pipe between the command and $?
  python3 "$D" --manuscript "$WORK/$1" --strict > "$WORK/$1.out" 2>&1
  echo $?
}
majors() { grep -c '^\[MAJOR\]' "$WORK/$1.out" || true; }
has_info() { grep -q 'PERCENT_DENOM_UNKNOWN' "$WORK/$1.out" && echo yes || echo no; }

# 1. The real-world false positive: caption N, independent binary rows, every percentage correct.
cat > "$WORK/caption_n.md" <<'EOF'
## Results

**Table 1.** Baseline characteristics of the 132 enrolled patients.

| Characteristic | Value |
|---|---|
| Male sex | 79 (59.8%) |
| Hypertension | 53 (40.2%) |
| Diabetes | 40 (30.3%) |
| Current smoker | 26 (19.7%) |
EOF

# 2. A genuine partition with one wrong percentage. The count-sum IS the denominator here and
#    reconciles 2 of 3 rows, so the wrong one must still be caught.
cat > "$WORK/partition_bad.md" <<'EOF'
## Results

**Table 2.** Tumour stage distribution.

| Stage | n (%) |
|---|---|
| I | 40 (99.0%) |
| II | 30 (30.0%) |
| III | 30 (30.0%) |
EOF

# 3. A correct partition: silent.
cat > "$WORK/partition_ok.md" <<'EOF'
## Results

**Table 3.** Tumour stage distribution.

| Stage | n (%) |
|---|---|
| I | 40 (40.0%) |
| II | 30 (30.0%) |
| III | 30 (30.0%) |
EOF

# 4. A DECLARED denominator that the arithmetic contradicts. Never second-guessed.
cat > "$WORK/declared_bad.md" <<'EOF'
## Results

**Table 4.** Characteristics.

| Characteristic | Value (n = 132) |
|---|---|
| Male sex | 79 (75.0%) |
EOF

echo "==== the false positive this fixes ===="
ck "caption-N Table 1: exit 2, not checked" 2   "$(rc_of caption_n.md)"
ck "caption-N Table 1: zero MAJOR"        0   "$(majors caption_n.md)"
ck "caption-N Table 1: says why (INFO)"   yes "$(has_info caption_n.md)"

echo "==== NEGATIVE CONTROLS — the check must still bite ===="
ck "partition with a wrong %: exit 1"     1   "$(rc_of partition_bad.md)"
ck "partition with a wrong %: 1 MAJOR"    1   "$(majors partition_bad.md)"
ck "declared n= contradicted: exit 1"     1   "$(rc_of declared_bad.md)"
ck "declared n= contradicted: 1 MAJOR"    1   "$(majors declared_bad.md)"
ck "declared n= is never downgraded"      no  "$(has_info declared_bad.md)"

echo "==== a fraction with its percentage in the text ===="
python3 - "$D" <<'PY'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("d", sys.argv[1]); d = importlib.util.module_from_spec(spec); sys.modules["d"] = d; spec.loader.exec_module(d)
cases = [  # text, mismatches, fractions checked
    ("Events occurred in 27/261 (13.0%) patients.", 1, 1), ("Events occurred in 27/261 (10.3%) patients.", 0, 1),
    ("Events occurred in 13.0% (27/261).", 1, 1), ("27 of 261 patients (13.0%) had events.", 1, 1),
    ("27 of 261 patients (10.3%) had events.", 0, 1), ("5/8 (62%) and 5/8 (63%)", 0, 2),
    ("Reported in approximately 70% (53/80) of trials.", 0, 1), ("Reported in approximately 30% (53/80) of trials.", 1, 1),
    ("Reported in approximately 90% (53/80) of trials.", 1, 1), ("HPV 16/18 (3.0%) was found.", 0, 0),
    ("The weighted share was 13.0% (27/261).", 0, 0), ("27/261 (13.0% versus 15.0%)", 0, 0),
    ("Fine.\n\n## References\n\n1. Events in 27/261 (13.0%).", 0, 0), ("No numbers.", 0, 0),
]
cases += [(t, 0, 0) for t in (  # labels, bounds, and a percentage of something else
    'Grade 1/2 (45%) or 3/4 (12%) neutropenia',
    'NYHA class 3/4 (12%)',
    'PI-RADS 4/5 (12%)',
    'BI-RADS 4/5 (12%)',
    'Deauville 4/5 (12%)',
    'ASA 3/4 (12%)',
    'ECOG 0/1 (90%)',
    'CKD G3/4 (20%)',
    'KRAS G12/13 (30%)',
    'CDK4/6 (30%)',
    'HPV 16/18 (3%)', 'HPV types 6/11 (30%) were identified.', 'Seen in 27/261 (13.0%, 14.0%).', 'Grade 1/2 (30%) and 3/4 (12%) events', 'Grade 3 or 4/5 (12%) toxicity',
    'grade 3 toxicity, grade 3/4 (12%)', 'HPV 6/11 (30%)', 'EGFR exons 18/21 (4%)',
    'Phase 1/2 (30%)',
    '27/261; 50% were men',
    '27/261: 50% women',
    '<20% (27/261)',
    'at least 20% (27/261)',
    'up to 20% (27/261)',
)]
cases += [(t, 1, 1) for t in (
    'Sensitivity was 25% (45/60).',
    '99/100 (0%)',
    'Per-patient sensitivity was 85.0% (45/60)',
    'A median of 5 days, and 27/261 (13.0%) died',
    'mean age 60; events in 27/261 (13.0%)',
    '27/261 participants (13.0%)',
    '13.0% (27/261 patients)',
    '**27/261** (13.0%)',
    'Grade 3 events in 27/261 (13.0%)',
    '(27/261; 13.0%)',
    '(27/261, 13.0%, p = 0.1)',
)]
cases += [("| Group | Total | Responders |\n|---|---|---|\n| A | 100 | 40 (40%) |\n| B | 200 | 50 (25%) |\n", 0, 2)]
wrong_only = [  # what stands in the brackets, the Lancet's decimal point, ranges, and words that no longer hide an error
    ('We enrolled 120 of 150 patients (52% women; median age 61 years).', 0),
    ('120 of the 150 randomised patients (52% women) completed follow-up', 0),
    ('27 of 261 hospitals (13% of beds)', 0),
    ('from 01/2015 to 12/2020 (35% women)', 0),
    ('Visual acuity of 20/40 (62% of eyes)', 0),
    ('Mortality was 10\u00b73% (27/261).', 0),
    ('27/261 (10\u00b73%) died', 0),
    ('27/261 (13\u00b70%) died', 1),
    ('Positive for HPV 27/60 (90%)', 1),
    ('Mortality was 27/261 (13.0%, 95% CI 6.9\u201314.6).', 1),
    ('Mortality was 27/261 (13.0%, 6.9\u201314.6).', 1),
    ('Among patients with stage III cancer, 3/5 (90%) responded.', 1),
    ('Of those with a high score, patients with sepsis died in 3/5 (90%)', 1),
    ('of this type, 27/60 (90%) died', 1),
    ('LVEF between 40% and 49% (30/200) was seen.', 0),
    ('Stenosis of 50% to 69% (20/261)', 0),
    ('The response rate was 45/60 (90.0%), with no increase in toxicity.', 1),
    ('Sensitivity 90.0% (45/60) was estimated on the test set', 1),
    ('13.0% (27/261) [95% CI 9 to 17]', 1),
    ('27/261 (13.0% [95% CI 9-17])', 1),
]
cases += [(t, w, d.audit(t, "t").n_checked) for t, w in wrong_only]
r = d.audit("Overall 27/261 (13.0%) died. Weighted proportions are in the supplement.", "t")
assert (r.verdict, r.n_skipped) == ("NOT_ASSESSED", 1) and "1 fraction(s)" in d.format_report(r, False)
bad = 0
for text, wrong, checked in cases:
    r = d.audit(text, "t")
    if (r.n_mismatch, r.n_checked) != (wrong, checked) or (r.verdict == "NOT_ASSESSED") != (checked == 0):
        bad += 1; print("  FAIL ", repr(text), "expected", (wrong, checked), "got", (r.n_mismatch, r.n_checked, r.verdict))
raise SystemExit(bad)
PY
ck "all prose cases"                      0   "$?"

echo "==== a correct partition stays silent ===="
ck "correct partition: exit 0"            0   "$(rc_of partition_ok.md)"
ck "correct partition: no findings at all" 0  "$(majors partition_ok.md)"
ck "correct partition: no INFO either"    no  "$(has_info partition_ok.md)"

echo
echo "  passed=$pass failed=$fail"
[ "$fail" -eq 0 ] || { for f in caption_n partition_bad declared_bad partition_ok; do
    echo "--- $f"; cat "$WORK/$f.md.out"; done; exit 1; }
echo "OK: an inferred denominator must reconcile something; a declared one is taken at its word."
