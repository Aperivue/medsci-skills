#!/usr/bin/env bash
# Regression test for the null-calibration gate (self-review §C).
# Synthetic, PII-free fixtures: (a) a headline "no synergy / not associated" null
# in the Abstract + Conclusion with no MDE/power/equivalence/CI-compatibility
# statement (CONFIRM_NULL_NO_MDE), (b) the same null but accompanied by a power
# calculation + CI-compatibility sentence (suppressed).
# Stdlib-only (python3).
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT="$HERE/../scripts/check_null_calibration.py"
BAD="$HERE/fixtures/null_bad.md"
CLEAN="$HERE/fixtures/null_clean.md"
OUT="$(mktemp -t nullcal_XXXX).json"
trap 'rm -f "$OUT"' EXIT

fail=0
check() { local label="$1"; shift
    if "$@" >/dev/null 2>&1; then printf '  PASS  %s\n' "$label"
    else printf '  FAIL  %s\n' "$label"; fail=$((fail+1)); fi
}
has_verdict() { python3 -c "
import json,sys
d=json.load(open('$OUT'))
assert any(c['verdict']=='$1' for c in d['claims']), '$1 not found'
"; }

[[ -f "$SCRIPT" ]] || { echo "ENV-ERR: script missing" >&2; exit 2; }

# (1) headline null with no precision statement -> CONFIRM_NULL_NO_MDE, exit 1
python3 "$SCRIPT" --manuscript "$BAD" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 1 under --strict (Major present)" test "$?" -eq 1
check "JSON artifact written" test -s "$OUT"
check "CONFIRM_NULL_NO_MDE detected" has_verdict CONFIRM_NULL_NO_MDE

# (2) same null but with power + CI-compatibility -> suppressed, exit 0
python3 "$SCRIPT" --manuscript "$CLEAN" --out "$OUT" --quiet >/dev/null 2>&1
check "no CONFIRM_NULL_NO_MDE when precision present" python3 -c "
import json
d=json.load(open('$OUT'))
assert not any(c['verdict']=='CONFIRM_NULL_NO_MDE' for c in d['claims']), 'fired despite a precision statement'
"
python3 "$SCRIPT" --manuscript "$CLEAN" --strict --quiet >/dev/null 2>&1
check "exit 0 on power-aware null" test "$?" -eq 0

# (3) region-blind masking: a power/CI caveat co-located with the Abstract-Results
#     null does NOT license a bare "equivalence within the bound" in a far
#     Conclusion -> CONFIRM_NULL_NO_MDE still fires on the uncaveated claim site.
MASKED="$HERE/fixtures/null_region_masked.md"
python3 "$SCRIPT" --manuscript "$MASKED" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 1: masked equivalence in a far Conclusion still flagged" test "$?" -eq 1
check "CONFIRM_NULL_NO_MDE on the uncaveated claim site" has_verdict CONFIRM_NULL_NO_MDE

# (4) an interval that answers the null, and the same sentence without one
null_case() {  # name, expected exit under --strict, Results sentence
  printf '# T\n\n## Abstract\n\n### Results\n\n%s\n' "$3" > "$OUT.md"
  python3 "$SCRIPT" --manuscript "$OUT.md" --strict --quiet >/dev/null 2>&1
  check "$1" test "$?" -eq "$2"
  rm -f "$OUT.md"
}
null_case "next sentence starts with 'HR was'" 0 "There was no difference in survival. HR was 0.98 (95% CI 0.8-1.2)."
null_case "next sentence starts with 'Hazard ratio'" 0 "There was no difference in survival. Hazard ratio was 0.98 (95% CI, 0.8-1.2)."
null_case "next sentence has no interval" 1 "There was no difference in survival. HR was 0.98."
null_case "the next sentence's interval is another outcome's" 1 "There was no difference in survival. HR of bleeding was 0.98 (95% CI 0.8-1.2)."
null_case "the next sentence names another outcome at its end" 1 "Aspirin had no effect on stroke. OR was 1.50 (95% CI, 1.20-1.90) with respect to bleeding."
null_case "an earlier outcome's interval" 1 "HR for death was 0.5 (95% CI, 0.3-0.8) and aspirin was not associated with stroke."

# (5) "Baseline" excuses a comparison of the groups, not a result about something measured at baseline.
baseline_case() {  # name, expected exit under --strict, Conclusion sentence
  printf '# T\n\n## Conclusion\n\n%s\n' "$3" > "$OUT.md"
  python3 "$SCRIPT" --manuscript "$OUT.md" --out "$OUT" --strict --quiet >/dev/null 2>&1
  check "$1" test "$?" -eq "$2"
  rm -f "$OUT.md"
}
baseline_case "a result about a baseline exposure" 1 "Baseline aspirin use was not associated with mortality."
baseline_case "  the same worded as no difference" 1 "Baseline aspirin use made no difference to mortality."
baseline_case "  the same, the outcome named" 1 "Baseline aspirin users did not differ in overall survival."
baseline_case "an exposure measured 'at baseline'" 1 "Aspirin was not associated with death among adults with diabetes at baseline."
baseline_case "silent: groups alike" 0 "Baseline characteristics did not differ between groups."
baseline_case "silent: no significant difference in baseline age" 0 "There was no significant difference in baseline age."
baseline_case "silent: groups alike at baseline" 0 "There was no evidence of a difference between groups at baseline."
baseline_case "silent: group assignment" 0 "Baseline characteristics were not associated with group assignment."
baseline_case "silent: 'for the two groups'" 0 "Baseline characteristics did not differ for the two groups."
baseline_case "silent: 'no association with treatment allocation'" 0 "Baseline characteristics showed no association with treatment allocation."
baseline_case "silent: 'no significant association with treatment group'" 0 "Baseline characteristics had no significant association with treatment group."
baseline_case "  a result worded as no association" 1 "Baseline aspirin use showed no association with mortality."
baseline_case "  a treatment response is a result" 1 "Baseline lactate showed no association with treatment response."
baseline_case "silent: predicted mortality at baseline" 0 "Baseline risk scores showed no difference in predicted mortality between groups."
baseline_case "silent: a mortality risk score at baseline" 0 "Baseline characteristics showed no difference in mortality risk score."

echo "fail=$fail"; [[ "$fail" -eq 0 ]] && echo "ALL PASS" || echo "FAILURES: $fail"
exit "$fail"
