#!/usr/bin/env bash
# Regression tests for check-reporting prisma_cascade_check.py.

set -uo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
SCRIPT="$REPO_ROOT/skills/check-reporting/scripts/prisma_cascade_check.py"
TMP="$(mktemp -d -t prisma_cas.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT

[[ -f "$SCRIPT" ]] || { echo "ENV-ERR: script missing" >&2; exit 2; }

fail=0
ran=0
assert_exit() {
    local label="$1" expected="$2" actual="$3"
    ran=$((ran + 1))
    if [[ "$expected" == "$actual" ]]; then
        printf '  PASS  %-50s exit=%s\n' "$label" "$actual"
    else
        printf '  FAIL  %-50s expected=%s actual=%s\n' "$label" "$expected" "$actual"
        fail=$((fail + 1))
    fi
}

build_tsv() {
    local out="$1" col="$2"
    shift 2
    {
        printf 'uid\t%s\n' "$col"
        local i=1
        for label in "$@"; do
            printf 'UID_%03d\t%s\n' "$i" "$label"
            i=$((i + 1))
        done
    } > "$out"
}

# build_tsv_n OUT COL N1 LABEL1 N2 LABEL2 ...
build_tsv_n() {
    local out="$1" col="$2"
    shift 2
    {
        printf 'uid\t%s\n' "$col"
        local i=1 n label k
        while [[ $# -ge 2 ]]; do
            n="$1"
            label="$2"
            shift 2
            for ((k = 0; k < n; k++)); do
                printf 'UID_%04d\t%s\n' "$i" "$label"
                i=$((i + 1))
            done
        done
    } > "$out"
}

# --------------------------------------------------------------------------
# Case 1: matching counts (no manuscript) => PASS.
# round 1: 5 INCLUDE, 5 EXCLUDE  (total 10, include 5)
# round 2: 3 INCLUDE, 2 EXCLUDE  (include 3)
# round 3: 2 INCLUDE, 1 EXCLUDE
# Round 1 excluded: round1_total - round1_include = 5.
# Round 2 excluded: this file's own rows minus round2_include = 5 - 3 = 2.
# (Round 2 here is exactly the round-1 includes. A full re-screen is case 9.)
# round3_unadjudicated: 3 - (2 + 1) = 0.
# --------------------------------------------------------------------------
build_tsv "$TMP/c1_r1.tsv" decision INCLUDE INCLUDE INCLUDE INCLUDE INCLUDE EXCLUDE EXCLUDE EXCLUDE EXCLUDE EXCLUDE
build_tsv "$TMP/c1_r2.tsv" decision INCLUDE INCLUDE INCLUDE EXCLUDE EXCLUDE
build_tsv "$TMP/c1_r3.tsv" round3_decision INCLUDE INCLUDE EXCLUDE
python3 "$SCRIPT" --round1 "$TMP/c1_r1.tsv" --round2 "$TMP/c1_r2.tsv" \
    --round3 "$TMP/c1_r3.tsv" --out "$TMP/c1.json" --quiet
assert_exit "case 1: TSV only, no manuscript (PASS)" 0 $?
python3 - "$TMP/c1.json" <<'PY' || fail=$((fail + 1))
import json, sys
r = json.load(open(sys.argv[1]))
sc = r["stage_counts"]
assert sc["round1_total"] == 10, sc
assert sc["round1_include"] == 5, sc
assert sc["round2_include"] == 3, sc
assert sc["round3_include"] == 2, sc
ca = r["cascade_arithmetic"]
assert ca["round1_to_round2"]["excluded"] == 5, ca
assert ca["round2_to_round3"]["excluded"] == 2, ca
assert ca["round3_unadjudicated"]["count"] == 0, ca
PY

# --------------------------------------------------------------------------
# Case 2: manuscript claims correct count => PASS.
# --------------------------------------------------------------------------
cat > "$TMP/c2_manuscript.md" <<'EOF'
## **METHODS**
After title and abstract screening, 3 records were retrieved for full-text review.
Finally included 2 studies in the meta-analysis.
EOF
python3 "$SCRIPT" --round1 "$TMP/c1_r1.tsv" --round2 "$TMP/c1_r2.tsv" \
    --round3 "$TMP/c1_r3.tsv" \
    --manuscript "$TMP/c2_manuscript.md" \
    --out "$TMP/c2.json" --quiet
assert_exit "case 2: manuscript matches (PASS)" 0 $?

# --------------------------------------------------------------------------
# Case 3: manuscript prose off-by-one => FAIL.
# Computed round3_include = 2; manuscript says "3 studies"
# --------------------------------------------------------------------------
cat > "$TMP/c3_manuscript.md" <<'EOF'
## **RESULTS**
Finally included 3 studies in the meta-analysis.
EOF
python3 "$SCRIPT" --round1 "$TMP/c1_r1.tsv" --round2 "$TMP/c1_r2.tsv" \
    --round3 "$TMP/c1_r3.tsv" \
    --manuscript "$TMP/c3_manuscript.md" \
    --out "$TMP/c3.json" --quiet
assert_exit "case 3: off-by-one prose drift (FAIL)" 1 $?
python3 - "$TMP/c3.json" <<'PY' || fail=$((fail + 1))
import json, sys
r = json.load(open(sys.argv[1]))
drifts = r["manuscript_drift"]
assert any(d["stage"] == "round3_include" and d["manuscript"] == 3 for d in drifts), drifts
PY

# --------------------------------------------------------------------------
# Case 4: bad column => exit 2.
# --------------------------------------------------------------------------
build_tsv "$TMP/c4.tsv" notes INCLUDE EXCLUDE
python3 "$SCRIPT" --round1 "$TMP/c4.tsv" --round2 "$TMP/c1_r2.tsv" \
    --round3 "$TMP/c1_r3.tsv" --out "$TMP/c4.json" --quiet 2>/dev/null
assert_exit "case 4: bad column (exit 2)" 2 $?

# --------------------------------------------------------------------------
# Case 5: --manuscript path that does not exist => exit 2 (was a silent PASS).
# --------------------------------------------------------------------------
python3 "$SCRIPT" --round1 "$TMP/c1_r1.tsv" --round2 "$TMP/c1_r2.tsv" \
    --round3 "$TMP/c1_r3.tsv" --manuscript "$TMP/no_such_manuscript.md" \
    --out "$TMP/c5.json" --quiet 2>/dev/null
assert_exit "case 5: missing --manuscript (exit 2)" 2 $?

# --------------------------------------------------------------------------
# Case 6: manuscript states a count in phrasing no stage pattern matches.
# Computed round3_include = 2; prose says 99. The drift check cannot run, so
# the result must say UNVERIFIED and submission_safe false (was PASS / true).
# --------------------------------------------------------------------------
cat > "$TMP/c6_manuscript.md" <<'EOF'
## **RESULTS**
Overall, 99 eligible studies were analysed.
EOF
err="$(python3 "$SCRIPT" --round1 "$TMP/c1_r1.tsv" --round2 "$TMP/c1_r2.tsv" \
    --round3 "$TMP/c1_r3.tsv" --manuscript "$TMP/c6_manuscript.md" \
    --out "$TMP/c6.json" --quiet 2>&1 >/dev/null)"
assert_exit "case 6: unmatched prose, default (exit 0)" 0 $?
ran=$((ran + 1))
if [[ "$err" == *"UNVERIFIED"* ]] && python3 - "$TMP/c6.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
assert r["submission_safe"] is False, r
assert r["manuscript_check"] == "unverifiable", r
assert r["stages_compared"] == [], r
PY
then
    printf '  PASS  %-50s\n' "case 6: UNVERIFIED + submission_safe false"
else
    printf '  FAIL  %-50s\n' "case 6: UNVERIFIED + submission_safe false"
    fail=$((fail + 1))
fi
python3 "$SCRIPT" --round1 "$TMP/c1_r1.tsv" --round2 "$TMP/c1_r2.tsv" \
    --round3 "$TMP/c1_r3.tsv" --manuscript "$TMP/c6_manuscript.md" \
    --out "$TMP/c6s.json" --quiet --strict 2>/dev/null
assert_exit "case 6s: unmatched prose, --strict (exit 1)" 1 $?

# --------------------------------------------------------------------------
# Case 7: negative control - matching manuscript under --strict stays PASS,
# with the matched stages recorded.
# --------------------------------------------------------------------------
python3 "$SCRIPT" --round1 "$TMP/c1_r1.tsv" --round2 "$TMP/c1_r2.tsv" \
    --round3 "$TMP/c1_r3.tsv" --manuscript "$TMP/c2_manuscript.md" \
    --out "$TMP/c7.json" --quiet --strict
assert_exit "case 7: matching manuscript, --strict (PASS)" 0 $?
python3 - "$TMP/c7.json" <<'PY' || fail=$((fail + 1))
import json, sys
r = json.load(open(sys.argv[1]))
assert r["submission_safe"] is True, r
assert r["manuscript_check"] == "compared", r
assert "round3_include" in r["stages_compared"], r
PY

# --------------------------------------------------------------------------
# Case 8: docstring example, with MAYBE counted as a keep.
# round 1: 200 INCLUDE + 20 MAYBE + 238 EXCLUDE = 458 (include 220)
# round 2: the 220 round-1 keeps — 67 INCLUDE + 20 MAYBE + 133 EXCLUDE
#          (include 87; excluded = this file's 220 rows - 87 = 133)
# round 3: 42 INCLUDE + 45 EXCLUDE (every round-2 keep adjudicated)
# --------------------------------------------------------------------------
build_tsv_n "$TMP/c8_r1.tsv" decision 200 INCLUDE 20 MAYBE 238 EXCLUDE
build_tsv_n "$TMP/c8_r2.tsv" decision 67 INCLUDE 20 MAYBE 133 EXCLUDE
build_tsv_n "$TMP/c8_r3.tsv" round3_decision 42 INCLUDE 45 EXCLUDE
python3 "$SCRIPT" --round1 "$TMP/c8_r1.tsv" --round2 "$TMP/c8_r2.tsv" \
    --round3 "$TMP/c8_r3.tsv" --out "$TMP/c8.json" --quiet
assert_exit "case 8: docstring example with MAYBE (PASS)" 0 $?
python3 - "$TMP/c8.json" <<'PY' || fail=$((fail + 1))
import json, sys
r = json.load(open(sys.argv[1]))
sc = r["stage_counts"]
assert sc["round1_total"] == 458, sc
assert sc["round1_include"] == 220, sc
assert sc["round2_include"] == 87, sc
assert sc["round3_include"] == 42, sc
assert sc["round3_exclude"] == 45, sc
ca = r["cascade_arithmetic"]
assert ca["round1_to_round2"]["excluded"] == 238, ca
assert ca["round2_to_round3"]["excluded"] == 133, ca
assert ca["round3_unadjudicated"]["count"] == 0, ca
PY

# --------------------------------------------------------------------------
# Case 9: /meta-analysis layout. Round 2 re-screens every round-1 record
# (round2_tag EXCLUDE only when both reviewers exclude), so the round-2
# file has 458 rows, not the 220 round-1 includes.
# round 1 include 220, round 2 include 250: round1_include - round2_include
# is -30 and must not be the excluded count. Own rows: 458 - 250 = 208.
# --------------------------------------------------------------------------
build_tsv_n "$TMP/c9_r1.tsv" decision 200 INCLUDE 20 MAYBE 238 EXCLUDE
build_tsv_n "$TMP/c9_r2.tsv" round2_tag 180 INCLUDE 70 MAYBE 208 EXCLUDE
build_tsv_n "$TMP/c9_r3.tsv" round3_decision 120 INCLUDE 130 EXCLUDE
python3 "$SCRIPT" --round1 "$TMP/c9_r1.tsv" --round2 "$TMP/c9_r2.tsv" \
    --round3 "$TMP/c9_r3.tsv" --r2-col round2_tag \
    --out "$TMP/c9.json" --quiet
assert_exit "case 9: full re-screen, non-negative excluded (PASS)" 0 $?
python3 - "$TMP/c9.json" <<'PY' || fail=$((fail + 1))
import json, sys
r = json.load(open(sys.argv[1]))
sc = r["stage_counts"]
assert sc["round1_total"] == 458, sc
assert sc["round1_include"] == 220, sc
assert sc["round2_include"] == 250, sc
ca = r["cascade_arithmetic"]
excluded = ca["round2_to_round3"]["excluded"]
assert excluded == 208, ca
assert excluded >= 0, ca
assert ca["round1_to_round2"]["excluded"] == 238, ca
assert ca["round3_unadjudicated"]["count"] == 0, ca
PY

# --------------------------------------------------------------------------
# Case 10: 7 of the 87 round-2 keeps have no round-3 decision.
# That gap is round3_unadjudicated, not round2_to_round3.excluded.
# --------------------------------------------------------------------------
build_tsv_n "$TMP/c10_r3.tsv" round3_decision 42 INCLUDE 38 EXCLUDE
python3 "$SCRIPT" --round1 "$TMP/c8_r1.tsv" --round2 "$TMP/c8_r2.tsv" \
    --round3 "$TMP/c10_r3.tsv" --out "$TMP/c10.json" --quiet
assert_exit "case 10: 7 round-2 keeps missing from round 3 (PASS)" 0 $?
python3 - "$TMP/c10.json" <<'PY' || fail=$((fail + 1))
import json, sys
r = json.load(open(sys.argv[1]))
sc = r["stage_counts"]
assert sc["round2_include"] == 87, sc
assert sc["round3_include"] == 42, sc
assert sc["round3_exclude"] == 38, sc
ca = r["cascade_arithmetic"]
assert "round3_unadjudicated" in ca, ca
assert ca["round3_unadjudicated"]["count"] == 7, ca
assert ca["round2_to_round3"]["excluded"] == 133, ca
PY

# --------------------------------------------------------------------------
# Case 11: a PENDING decision is not an exclusion in either round.
# --------------------------------------------------------------------------
build_tsv_n "$TMP/c11_r1.tsv" decision 5 INCLUDE 3 EXCLUDE 2 PENDING
build_tsv_n "$TMP/c11_r2.tsv" decision 3 INCLUDE 1 EXCLUDE 1 PENDING
build_tsv_n "$TMP/c11_r3.tsv" round3_decision 2 INCLUDE 1 EXCLUDE
python3 "$SCRIPT" --round1 "$TMP/c11_r1.tsv" --round2 "$TMP/c11_r2.tsv" \
    --round3 "$TMP/c11_r3.tsv" --out "$TMP/c11.json" --quiet
assert_exit "case 11: PENDING is not an exclusion (PASS)" 0 $?
python3 - "$TMP/c11.json" <<'PY' || fail=$((fail + 1))
import json, sys
ca = json.load(open(sys.argv[1]))["cascade_arithmetic"]
assert (ca["round1_to_round2"]["excluded"], ca["round1_to_round2"]["other_decisions"]) == (3, 2), ca
assert (ca["round2_to_round3"]["excluded"], ca["round2_to_round3"]["other_decisions"]) == (1, 1), ca
PY

echo ""
echo "ran=$ran fail=$fail"
[[ $fail -eq 0 ]]
