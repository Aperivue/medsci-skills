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

# build_tsv_counts OUT COL LABEL N [LABEL N ...]
build_tsv_counts() {
    local out="$1" col="$2"
    shift 2
    {
        printf 'uid\t%s\n' "$col"
        local i=1 label n k
        while [[ $# -ge 2 ]]; do
            label="$1"
            n="$2"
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
# Handoff excluded: round1_total - round1_include = 5,
#                   round2_total - round2_include = 2
#                   (round 2 has 5 rows, equal to round 1's includes).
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
# Case 8: round 2 re-screens every round-1 record, so it can hold more rows
# and more includes than round 1 passed forward.
# r1 = 4 INCLUDE / 6 EXCLUDE; r2 = 3 INCLUDE / 3 MAYBE / 4 EXCLUDE.
# round1_include - round2_include would be 4 - 6 = -2. Own-row exclusions
# are 10 - 6 = 4, and the stages do not chain.
# --------------------------------------------------------------------------
build_tsv "$TMP/c8_r1.tsv" decision \
    INCLUDE INCLUDE INCLUDE INCLUDE \
    EXCLUDE EXCLUDE EXCLUDE EXCLUDE EXCLUDE EXCLUDE
build_tsv "$TMP/c8_r2.tsv" decision \
    INCLUDE INCLUDE INCLUDE \
    MAYBE MAYBE MAYBE \
    EXCLUDE EXCLUDE EXCLUDE EXCLUDE
build_tsv "$TMP/c8_r3.tsv" round3_decision INCLUDE INCLUDE INCLUDE EXCLUDE EXCLUDE EXCLUDE
python3 "$SCRIPT" --round1 "$TMP/c8_r1.tsv" --round2 "$TMP/c8_r2.tsv" \
    --round3 "$TMP/c8_r3.tsv" --out "$TMP/c8.json" --quiet
assert_exit "case 8: round 2 wider than round 1 includes" 0 $?
python3 - "$TMP/c8.json" <<'PY' || fail=$((fail + 1))
import json, sys
r = json.load(open(sys.argv[1]))
sc = r["stage_counts"]
assert sc["round1_include"] == 4, sc
assert sc["round2_include"] == 6, sc
assert sc["round2_include"] > sc["round1_include"], sc
ca = r["cascade_arithmetic"]
assert ca["round1_to_round2"]["excluded"] == 6, ca
assert ca["round1_to_round2"]["checked"] is True, ca
r2 = ca["round2_to_round3"]
assert r2["excluded"] >= 0, r2
assert r2["excluded"] == 4, r2
assert r2["checked"] is False, r2
PY

# --------------------------------------------------------------------------
# Case 9: a round-2 include that round 3 never adjudicates is unaccounted,
# not an exclusion. r2 include = 4; round 3 decides 2.
# --------------------------------------------------------------------------
build_tsv "$TMP/c9_r1.tsv" decision INCLUDE INCLUDE INCLUDE INCLUDE EXCLUDE EXCLUDE
build_tsv "$TMP/c9_r2.tsv" decision INCLUDE INCLUDE INCLUDE MAYBE
build_tsv "$TMP/c9_r3.tsv" round3_decision INCLUDE EXCLUDE
python3 "$SCRIPT" --round1 "$TMP/c9_r1.tsv" --round2 "$TMP/c9_r2.tsv" \
    --round3 "$TMP/c9_r3.tsv" --out "$TMP/c9.json" --quiet
assert_exit "case 9: round-3 residual (PASS)" 0 $?
python3 - "$TMP/c9.json" <<'PY' || fail=$((fail + 1))
import json, sys
r = json.load(open(sys.argv[1]))
sc = r["stage_counts"]
assert sc["round2_include"] == 4, sc
assert sc["round3_include"] == 1, sc
assert sc["round3_exclude"] == 1, sc
r2 = r["cascade_arithmetic"]["round2_to_round3"]
assert r2["excluded"] == 0, r2
assert r2["checked"] is True, r2
assert r2["unaccounted"] == 2, r2
PY

# --------------------------------------------------------------------------
# Case 10: docstring example. 458 screened, 220 past round 1, 87 past round 2.
# Round 2 holds those 220 rows (87 INCLUDE, 133 EXCLUDE), so the handoffs
# are 238 and 133. Round 3's 42 + 45 accounts for every round-2 include.
# --------------------------------------------------------------------------
build_tsv_counts "$TMP/c10_r1.tsv" decision INCLUDE 220 EXCLUDE 238
build_tsv_counts "$TMP/c10_r2.tsv" decision INCLUDE 87 EXCLUDE 133
build_tsv_counts "$TMP/c10_r3.tsv" round3_decision INCLUDE 42 EXCLUDE 45
python3 "$SCRIPT" --round1 "$TMP/c10_r1.tsv" --round2 "$TMP/c10_r2.tsv" \
    --round3 "$TMP/c10_r3.tsv" --out "$TMP/c10.json" --quiet
assert_exit "case 10: docstring 458/220/87" 0 $?
python3 - "$TMP/c10.json" <<'PY' || fail=$((fail + 1))
import json, sys
r = json.load(open(sys.argv[1]))
sc = r["stage_counts"]
assert sc["round1_total"] == 458, sc
assert sc["round1_include"] == 220, sc
assert sc["round2_include"] == 87, sc
ca = r["cascade_arithmetic"]
assert ca["round1_to_round2"]["excluded"] == 238, ca
assert ca["round2_to_round3"]["excluded"] == 133, ca
assert ca["round2_to_round3"]["checked"] is True, ca
assert ca["round2_to_round3"]["unaccounted"] == 0, ca
assert ca["round1_to_round2"]["checked"] is True, ca
PY

# --------------------------------------------------------------------------
# Case 11: a round-1 label other than INCLUDE / MAYBE / EXCLUDE. Excluded
# stays non-negative (4 rows, 2 includes → 2) but is not the single EXCLUDE
# row, so checked is false.
# --------------------------------------------------------------------------
build_tsv "$TMP/c11_r1.tsv" decision INCLUDE INCLUDE EXCLUDE HOLD
build_tsv "$TMP/c11_r2.tsv" decision INCLUDE INCLUDE
build_tsv "$TMP/c11_r3.tsv" round3_decision INCLUDE INCLUDE
python3 "$SCRIPT" --round1 "$TMP/c11_r1.tsv" --round2 "$TMP/c11_r2.tsv" \
    --round3 "$TMP/c11_r3.tsv" --out "$TMP/c11.json" --quiet
assert_exit "case 11: round 1 other label, checked false" 0 $?
python3 - "$TMP/c11.json" <<'PY' || fail=$((fail + 1))
import json, sys
r = json.load(open(sys.argv[1]))
r1 = r["cascade_arithmetic"]["round1_to_round2"]
assert r1["excluded"] == 2 and r1["excluded"] >= 0, r1
assert r1["checked"] is False, r1
PY

echo ""
echo "ran=$ran fail=$fail"
[[ $fail -eq 0 ]]
