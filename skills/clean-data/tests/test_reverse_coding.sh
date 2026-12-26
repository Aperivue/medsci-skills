#!/usr/bin/env bash
# Regression test for the reverse-coded-item / negative-alpha detector.
# Synthetic fixture: a 3-item scale where E3 is reverse-worded (stored 6-x) so the
# raw alpha is negative and E3 has a negative item-rest correlation; plus a clean
# 3-item scale (G1-G3) that should pass. Stdlib-only (python3).
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT="$HERE/../scripts/check_reverse_coding.py"
FIXTURE="$HERE/fixtures/scale_reverse.csv"
OUT="$(mktemp -t rc_XXXX).json"
trap 'rm -f "$OUT"' EXIT

fail=0
check() { local label="$1"; shift
    if "$@" >/dev/null 2>&1; then printf '  PASS  %s\n' "$label"
    else printf '  FAIL  %s\n' "$label"; fail=$((fail+1)); fi
}

[[ -f "$SCRIPT" ]]  || { echo "ENV-ERR: script missing"  >&2; exit 2; }
[[ -f "$FIXTURE" ]] || { echo "ENV-ERR: fixture missing" >&2; exit 2; }

# Reverse-coded scale: must flag under --strict (exit 1) and write the report.
python3 "$SCRIPT" --data "$FIXTURE" --items E1 E2 E3 --out "$OUT" --strict >/dev/null 2>&1
check "exit 1 under --strict (reverse coding present)" test "$?" -eq 1
check "JSON artifact written" test -s "$OUT"

check "verdict REVERSE_CODING_LIKELY" python3 -c "
import json; d=json.load(open('$OUT'))
assert d['verdict']=='REVERSE_CODING_LIKELY', d['verdict']"
check "alpha_raw is negative" python3 -c "
import json; d=json.load(open('$OUT'))
assert d['alpha_raw'] is not None and d['alpha_raw']<0, d['alpha_raw']"
check "E3 is the sole suspect" python3 -c "
import json; d=json.load(open('$OUT'))
assert d['suspects']==['E3'], d['suspects']"
check "E3 item-rest r is negative" python3 -c "
import json; d=json.load(open('$OUT'))
r={it['item']:it['item_rest_r'] for it in d['per_item']}
assert r['E3']<0 and r['E1']>0 and r['E2']>0, r"
check "n_complete == 8" python3 -c "
import json; d=json.load(open('$OUT'))
assert d['n_complete']==8, d['n_complete']"

# Clean scale: no reverse item -> verdict OK, exit 0 under --strict.
python3 "$SCRIPT" --data "$FIXTURE" --items G1 G2 G3 --out "$OUT" --strict >/dev/null 2>&1
check "exit 0 on a clean (aligned) scale" test "$?" -eq 0
check "verdict OK on clean scale" python3 -c "
import json; d=json.load(open('$OUT'))
assert d['verdict']=='OK' and not d['suspects'], d"

# One reversed item among four aligned ones: alpha stays positive (0.75), so only the item-rest
# correlation shows it -> REVERSE_CODING_SUSPECT. Near-miss: W6 barely correlates with the scale
# (item-rest 0.11) and lowers alpha, but it is weak, not reversed -> OK.
SUS="$(mktemp -t rc_sus_XXXX)"
cat > "$SUS" <<'CSV'
P1,P2,P3,P4,R5,W6
1,1,2,1,4,3
2,2,2,3,3,2
3,2,3,3,4,5
4,4,4,3,3,1
5,4,5,5,2,4
2,3,1,2,4,1
4,5,4,5,3,3
5,5,5,4,2,2
CSV
python3 "$SCRIPT" --data "$SUS" --items P1 P2 P3 P4 R5 --out "$OUT" --strict >/dev/null 2>&1
check "exit 1 on one reversed item under a positive alpha" test "$?" -eq 1
check "verdict REVERSE_CODING_SUSPECT, R5 only" python3 -c "
import json; d=json.load(open('$OUT'))
assert d['verdict']=='REVERSE_CODING_SUSPECT' and d['suspects']==['R5'] and d['alpha_raw']>0, d"
python3 "$SCRIPT" --data "$SUS" --items P1 P2 P3 P4 W6 --out "$OUT" --strict >/dev/null 2>&1
check "exit 0 on a weak but not reversed item" test "$?" -eq 0
check "verdict OK on the weak item" python3 -c "
import json; d=json.load(open('$OUT'))
assert d['verdict']=='OK' and not d['suspects'], d"
rm -f "$SUS"

# Usage guard: a single item is not a scale.
python3 "$SCRIPT" --data "$FIXTURE" --items E1 >/dev/null 2>&1
check "exit 2 on <2 items (usage error)" test "$?" -eq 2

echo "fail=$fail"; [[ "$fail" -eq 0 ]] && echo "ALL PASS" || echo "FAILURES: $fail"
exit "$fail"
