#!/usr/bin/env bash
# Regression tests for meta-analysis check_pool_consistency.py.

set -uo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
SCRIPT="$REPO_ROOT/skills/meta-analysis/scripts/check_pool_consistency.py"
TMP="$(mktemp -d -t pool_consist.XXXXXX)"
trap 'rm -rf "$TMP"' EXIT

[[ -f "$SCRIPT" ]] || { echo "ENV-ERR: script missing" >&2; exit 2; }
python3 -c "import yaml" 2>/dev/null || { echo "SKIP: pyyaml unavailable"; exit 0; }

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

# --------------------------------------------------------------------------
# Case 1: lock and TSV agree on 3 UIDs => PASS
# --------------------------------------------------------------------------
mkdir -p "$TMP/c1"
cat > "$TMP/c1/lock.yaml" <<'EOF'
freeze_date: "2026-01-01"
final_pool_n: 3
include_count: 3
exclude_count: 0
mixed_count: 0
include_uids: [UID_001, UID_002, UID_003]
exclude_uids: []
mixed_uids: []
EOF
cat > "$TMP/c1/r3.tsv" <<'EOF'
uid	round3_decision	notes
UID_001	INCLUDE	ok
UID_002	INCLUDE	ok
UID_003	INCLUDE	ok
UID_004	EXCLUDE	out of scope
EOF
python3 "$SCRIPT" --lock "$TMP/c1/lock.yaml" \
    --adjudication-tsv "$TMP/c1/r3.tsv" \
    --out "$TMP/c1/report.json" --quiet
assert_exit "case 1: lock and TSV agree" 0 $?

# --------------------------------------------------------------------------
# Case 2: TSV has extra UID => FAIL
# --------------------------------------------------------------------------
mkdir -p "$TMP/c2"
cat > "$TMP/c2/lock.yaml" <<'EOF'
include_uids: [UID_001, UID_002]
exclude_uids: []
mixed_uids: []
EOF
cat > "$TMP/c2/r3.tsv" <<'EOF'
uid	round3_decision
UID_001	INCLUDE
UID_002	INCLUDE
UID_009	INCLUDE
EOF
python3 "$SCRIPT" --lock "$TMP/c2/lock.yaml" \
    --adjudication-tsv "$TMP/c2/r3.tsv" \
    --out "$TMP/c2/report.json" --quiet
assert_exit "case 2: TSV extra UID (FAIL)" 1 $?
python3 - "$TMP/c2/report.json" <<'PY' || fail=$((fail + 1))
import json, sys
with open(sys.argv[1]) as fh: r = json.load(fh)
assert "UID_009" in r["in_tsv_not_lock"], r
assert not r["in_lock_not_tsv"], r
PY

# --------------------------------------------------------------------------
# Case 3: lock has extra UID => FAIL
# --------------------------------------------------------------------------
mkdir -p "$TMP/c3"
cat > "$TMP/c3/lock.yaml" <<'EOF'
include_uids: [UID_001, UID_002, UID_999]
mixed_uids: []
exclude_uids: []
EOF
cat > "$TMP/c3/r3.tsv" <<'EOF'
uid	round3_decision
UID_001	INCLUDE
UID_002	INCLUDE
EOF
python3 "$SCRIPT" --lock "$TMP/c3/lock.yaml" \
    --adjudication-tsv "$TMP/c3/r3.tsv" \
    --out "$TMP/c3/report.json" --quiet
assert_exit "case 3: lock extra UID (FAIL)" 1 $?
python3 - "$TMP/c3/report.json" <<'PY' || fail=$((fail + 1))
import json, sys
with open(sys.argv[1]) as fh: r = json.load(fh)
assert "UID_999" in r["in_lock_not_tsv"], r
PY

# --------------------------------------------------------------------------
# Case 4: missing decision column => exit 2
# --------------------------------------------------------------------------
mkdir -p "$TMP/c4"
cat > "$TMP/c4/lock.yaml" <<'EOF'
include_uids: [UID_001]
mixed_uids: []
exclude_uids: []
EOF
cat > "$TMP/c4/r3.tsv" <<'EOF'
uid	notes
UID_001	whatever
EOF
python3 "$SCRIPT" --lock "$TMP/c4/lock.yaml" \
    --adjudication-tsv "$TMP/c4/r3.tsv" \
    --out "$TMP/c4/report.json" --quiet 2>/dev/null
assert_exit "case 4: missing decision col (exit 2)" 2 $?

# --------------------------------------------------------------------------
# Cases 5-7: the UID sets agree, but the lock or the TSV contradicts itself.
# Before these checks each case printed "PASS: lock and TSV agree" and exited 0,
# although final_pool_n is the k the manuscript reports (SKILL.md 3f.5).
# --------------------------------------------------------------------------
cat > "$TMP/agree.tsv" <<'EOF'
uid	round3_decision
UID_001	INCLUDE
UID_002	INCLUDE
UID_003	INCLUDE
UID_004	EXCLUDE
EOF

# Case 5: final_pool_n says 10, the lock lists 3 pool UIDs => FAIL
mkdir -p "$TMP/c5"
cat > "$TMP/c5/lock.yaml" <<'EOF'
final_pool_n: 10
include_uids: [UID_001, UID_002, UID_003]
exclude_uids: []
mixed_uids: []
EOF
python3 "$SCRIPT" --lock "$TMP/c5/lock.yaml" --adjudication-tsv "$TMP/agree.tsv" \
    --out "$TMP/c5/report.json" --quiet
assert_exit "case 5: final_pool_n != pool UIDs (FAIL)" 1 $?
python3 - "$TMP/c5/report.json" <<'PY' || fail=$((fail + 1))
import json, sys
with open(sys.argv[1]) as fh: r = json.load(fh)
assert any("final_pool_n" in e for e in r["lock_integrity_errors"]), r
PY

# Case 6: sha256 does not match the UID lists => FAIL
mkdir -p "$TMP/c6"
cat > "$TMP/c6/lock.yaml" <<'EOF'
final_pool_n: 3
include_count: 3
exclude_count: 1
include_uids: [UID_001, UID_002, UID_003]
exclude_uids: [UID_004]
mixed_uids: []
sha256: "0000000000000000000000000000000000000000000000000000000000000000"
EOF
python3 "$SCRIPT" --lock "$TMP/c6/lock.yaml" --adjudication-tsv "$TMP/agree.tsv" \
    --out "$TMP/c6/report.json" --quiet
assert_exit "case 6: sha256 mismatch (FAIL)" 1 $?

# Case 7: UID_003 is both INCLUDE and EXCLUDE in the TSV => FAIL
mkdir -p "$TMP/c7"
cat > "$TMP/c7/lock.yaml" <<'EOF'
include_uids: [UID_001, UID_002, UID_003]
exclude_uids: []
mixed_uids: []
EOF
cat > "$TMP/c7/r3.tsv" <<'EOF'
uid	round3_decision
UID_001	INCLUDE
UID_002	INCLUDE
UID_003	INCLUDE
UID_003	EXCLUDE
EOF
python3 "$SCRIPT" --lock "$TMP/c7/lock.yaml" --adjudication-tsv "$TMP/c7/r3.tsv" \
    --out "$TMP/c7/report.json" --quiet
assert_exit "case 7: conflicting TSV decisions (FAIL)" 1 $?
python3 - "$TMP/c7/report.json" <<'PY' || fail=$((fail + 1))
import json, sys
with open(sys.argv[1]) as fh: r = json.load(fh)
assert r["tsv_conflicting_uids"] == {"UID_003": ["EXCLUDE", "INCLUDE"]}, r
PY

# Case 8 (negative control): counts, hash and a repeated-but-identical TSV row
# are all consistent => PASS
mkdir -p "$TMP/c8"
cat > "$TMP/c8/lock.yaml" <<'EOF'
final_pool_n: 3
include_count: 3
exclude_count: 1
mixed_count: 0
include_uids: [UID_001, UID_002, UID_003]
exclude_uids: [UID_004]
mixed_uids: []
sha256: "c1c4e101d689662e83698f830265a620bd46dedb4e261a7d66bde1f7dc655578"
EOF
cat > "$TMP/c8/r3.tsv" <<'EOF'
uid	round3_decision
UID_001	INCLUDE
UID_002	INCLUDE
UID_002	INCLUDE
UID_003	INCLUDE
UID_004	EXCLUDE
EOF
python3 "$SCRIPT" --lock "$TMP/c8/lock.yaml" --adjudication-tsv "$TMP/c8/r3.tsv" \
    --out "$TMP/c8/report.json" --quiet
assert_exit "case 8: consistent counts + hash (PASS)" 0 $?

# Case 9 (negative control): two TSV rows for one UID that differ only in
# wording on the same side of the pool ("EXCLUDE" / "EXCLUDE (duplicate)") are
# not a conflicting decision => PASS
mkdir -p "$TMP/c9"
cat > "$TMP/c9/lock.yaml" <<'EOF'
include_uids: [UID_001, UID_002]
exclude_uids: [UID_004]
mixed_uids: []
EOF
cat > "$TMP/c9/r3.tsv" <<'EOF'
uid	round3_decision
UID_001	INCLUDE
UID_002	INCLUDE
UID_004	EXCLUDE
UID_004	EXCLUDE (duplicate)
EOF
python3 "$SCRIPT" --lock "$TMP/c9/lock.yaml" --adjudication-tsv "$TMP/c9/r3.tsv" \
    --out "$TMP/c9/report.json" --quiet
assert_exit "case 9: same-side wording difference (PASS)" 0 $?

# Cases 10-12: the lock contradicts itself in one way only. The agreeing TSV would
# pass on its own, so each FAIL can come only from the named lock check.
assert_only_lock_error() {
    python3 - "$1" "$2" <<'PY' || fail=$((fail + 1))
import json, sys
with open(sys.argv[1], encoding="utf-8") as fh: r = json.load(fh)
assert r["lock_integrity_errors"] == [sys.argv[2]], r
assert not r["in_lock_not_tsv"] and not r["in_tsv_not_lock"] and not r["tsv_conflicting_uids"], r
PY
}

# Case 10: a per-list count disagrees with its list => FAIL
mkdir -p "$TMP/c10"
cat > "$TMP/c10/lock.yaml" <<'EOF'
final_pool_n: 3
include_count: 5
include_uids: [UID_001, UID_002, UID_003]
exclude_uids: [UID_004]
mixed_uids: []
EOF
python3 "$SCRIPT" --lock "$TMP/c10/lock.yaml" --adjudication-tsv "$TMP/agree.tsv" \
    --out "$TMP/c10/report.json" --quiet
assert_exit "case 10: include_count mismatch (FAIL)" 1 $?
assert_only_lock_error "$TMP/c10/report.json" "include_count is 5 but include_uids lists 3 UID(s)"

# Case 11: one UID is listed twice in the same list => FAIL
mkdir -p "$TMP/c11"
cat > "$TMP/c11/lock.yaml" <<'EOF'
final_pool_n: 3
include_uids: [UID_001, UID_002, UID_003, UID_003]
exclude_uids: [UID_004]
mixed_uids: []
EOF
python3 "$SCRIPT" --lock "$TMP/c11/lock.yaml" --adjudication-tsv "$TMP/agree.tsv" \
    --out "$TMP/c11/report.json" --quiet
assert_exit "case 11: UID repeated in one list (FAIL)" 1 $?
assert_only_lock_error "$TMP/c11/report.json" "include_uids lists UID(s) more than once: UID_003"

# Case 12: one UID is filed under two decisions => FAIL
mkdir -p "$TMP/c12"
cat > "$TMP/c12/lock.yaml" <<'EOF'
final_pool_n: 3
include_uids: [UID_001, UID_002, UID_003]
exclude_uids: [UID_003, UID_004]
mixed_uids: []
EOF
python3 "$SCRIPT" --lock "$TMP/c12/lock.yaml" --adjudication-tsv "$TMP/agree.tsv" \
    --out "$TMP/c12/report.json" --quiet
assert_exit "case 12: UID in two lists (FAIL)" 1 $?
assert_only_lock_error "$TMP/c12/report.json" "UID(s) in both exclude_uids and include_uids: UID_003"

echo ""
echo "ran=$ran fail=$fail"
[[ $fail -eq 0 ]]
