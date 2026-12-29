#!/usr/bin/env bash
# Regression test for the scope-coherence gate (self-review §D).
# Synthetic, PII-free fixtures reproduce: (a) a cross-sectional design with a
# prognostic/surveillance conclusion (CROSS_SECTIONAL_PROGNOSTIC), (b) a binary
# surrogate endpoint driving a care directive (SURROGATE_CARE_DIRECTIVE). The clean
# fixture is a longitudinal cohort with an association conclusion.
# Stdlib-only (python3).
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT="$HERE/../scripts/check_scope_coherence.py"
BAD="$HERE/fixtures/scope_bad.md"
SURR="$HERE/fixtures/scope_surrogate.md"
CLEAN="$HERE/fixtures/scope_clean.md"
GRAD="$HERE/fixtures/scope_gradient.md"
GRADTEST="$HERE/fixtures/scope_gradient_tested.md"
OUT="$(mktemp -t scope_XXXX).json"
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

# (1) cross-sectional + prognostic conclusion -> CROSS_SECTIONAL_PROGNOSTIC, Minor, exit 0
python3 "$SCRIPT" --manuscript "$BAD" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 0 (cross-sectional prognostic is Minor)" test "$?" -eq 0
check "CROSS_SECTIONAL_PROGNOSTIC detected" has_verdict CROSS_SECTIONAL_PROGNOSTIC

# (2) binary surrogate + care directive -> SURROGATE_CARE_DIRECTIVE, Minor, exit 0
python3 "$SCRIPT" --manuscript "$SURR" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 0 (surrogate care directive is Minor)" test "$?" -eq 0
check "SURROGATE_CARE_DIRECTIVE detected" has_verdict SURROGATE_CARE_DIRECTIVE
# (2b) the same words in unrelated sentences say nothing about care from a surrogate
APART="$(mktemp -t scope_apart_XXXX)"
printf '# Discussion\n\nThe presence of brain metastases was a baseline variable. Misclassification may lead to early discontinuation of systemic treatment.\n' > "$APART"
python3 "$SCRIPT" --manuscript "$APART" --out "$OUT" --quiet >/dev/null 2>&1
check "no SURROGATE_CARE_DIRECTIVE across unrelated sentences" python3 -c "
import json
assert not json.load(open('$OUT'))['claims']"
rm -f "$APART"

# (3) longitudinal cohort + association conclusion -> exit 0
python3 "$SCRIPT" --manuscript "$CLEAN" --strict --quiet >/dev/null 2>&1
check "exit 0 on clean manuscript" test "$?" -eq 0

# (4) cross-sectional + yield/detection-rate language, undefined -> Minor flag
YIELD="$HERE/fixtures/scope_yield.md"
YDEF="$HERE/fixtures/scope_yield_defined.md"
python3 "$SCRIPT" --manuscript "$YIELD" --out "$OUT" --quiet >/dev/null 2>&1
check "CROSS_SECTIONAL_YIELD_LANGUAGE detected" has_verdict CROSS_SECTIONAL_YIELD_LANGUAGE
python3 "$SCRIPT" --manuscript "$YIELD" --strict --quiet >/dev/null 2>&1
check "yield flag is Minor (no Major -> exit 0 under --strict)" test "$?" -eq 0

# (5) yield explicitly defined as cross-sectional prevalence -> suppressed
python3 "$SCRIPT" --manuscript "$YDEF" --out "$OUT" --quiet >/dev/null 2>&1
check "yield definition suppresses the flag" python3 -c "
import json
d=json.load(open('$OUT'))
assert not any(c['verdict']=='CROSS_SECTIONAL_YIELD_LANGUAGE' for c in d['claims'])
"

# (6) cross-sectional design + a DISCLAIMED surveillance/prognostic token
#     ("... rather than surveillance intervals ... which would require prospective
#     data ...") -> NO CROSS_SECTIONAL_PROGNOSTIC, exit 0 (regression).
DISC="$HERE/fixtures/scope_disclaimer.md"
python3 "$SCRIPT" --manuscript "$DISC" --out "$OUT" --quiet >/dev/null 2>&1
check "no CROSS_SECTIONAL_PROGNOSTIC when disclaimed" python3 -c "
import json
d=json.load(open('$OUT'))
assert not any(c['verdict']=='CROSS_SECTIONAL_PROGNOSTIC' for c in d['claims']), 'disclaimer flagged as prognostic claim'
"
python3 "$SCRIPT" --manuscript "$DISC" --strict --quiet >/dev/null 2>&1
check "exit 0 on disclaimer manuscript" test "$?" -eq 0

# (7) a methods/QC/detector paper whose SUBJECT is this anti-pattern NAMES the
#     cross-sectional+prognostic pattern rather than committing it -> no fire.
METADOC="$HERE/fixtures/scope_metadoc.md"
python3 "$SCRIPT" --manuscript "$METADOC" --out "$OUT" --quiet >/dev/null 2>&1
check "no CROSS_SECTIONAL_PROGNOSTIC on a meta-document" python3 -c "
import json
d=json.load(open('$OUT'))
assert not any(c['verdict']=='CROSS_SECTIONAL_PROGNOSTIC' for c in d['claims']), 'meta-document flagged as prognostic overclaim'
"
python3 "$SCRIPT" --manuscript "$METADOC" --strict --quiet >/dev/null 2>&1
check "exit 0 on meta-document" test "$?" -eq 0

# (8) an enumerated-defect list ("... flags ..., an unsupported prognostic claim
#     in a cross-sectional study, a fabricated citation, ...") LABELS the anti-pattern
#     as a defect rather than committing it. META_DOC_FRAME misses it (the framing
#     verb sits far from the match); ANTIPATTERN_LABEL suppresses it. -> no fire.
APLIST="$HERE/fixtures/scope_antipattern_list.md"
python3 "$SCRIPT" --manuscript "$APLIST" --out "$OUT" --quiet >/dev/null 2>&1
check "no CROSS_SECTIONAL_PROGNOSTIC on an enumerated-defect list" python3 -c "
import json
d=json.load(open('$OUT'))
assert not any(c['verdict']=='CROSS_SECTIONAL_PROGNOSTIC' for c in d['claims']), 'enumerated-defect label flagged as prognostic overclaim'
"
python3 "$SCRIPT" --manuscript "$APLIST" --strict --quiet >/dev/null 2>&1
check "exit 0 on enumerated-defect list" test "$?" -eq 0

# UNIVERSAL_NEGATIVE_UNSCOPED: a "no published system … first study to quantify"
# claim with no named discipline-scope qualifier.
UN="$HERE/fixtures/scope_universal_negative.md"
python3 "$SCRIPT" --manuscript "$UN" --out "$OUT" --quiet >/dev/null 2>&1
check "UNIVERSAL_NEGATIVE_UNSCOPED on an unscoped novelty claim" has_verdict UNIVERSAL_NEGATIVE_UNSCOPED
# a discipline-scope qualifier ("clinically published … in the radiology literature") suppresses it
UNOK="$HERE/fixtures/scope_universal_negative_ok.md"
python3 "$SCRIPT" --manuscript "$UNOK" --out "$OUT" --quiet >/dev/null 2>&1
check "no UNIVERSAL_NEGATIVE_UNSCOPED when a discipline-scope qualifier is present" python3 -c "
import json
d=json.load(open('$OUT'))
raise SystemExit(0 if not any(c['verdict']=='UNIVERSAL_NEGATIVE_UNSCOPED' for c in d['claims']) else 1)
"

# (N) cross-strata directional claim ("shortest in the high-risk tertile", "monotonically
#     across the age strata") with a stratification context but NO interaction test ->
#     GRADIENT_WITHOUT_INTERACTION (Minor). The SAME claim with an interaction test reported
#     (LRT / p-interaction) must NOT fire (the suppression guard).
python3 "$SCRIPT" --manuscript "$GRAD" --out "$OUT" --quiet >/dev/null 2>&1
check "GRADIENT_WITHOUT_INTERACTION on gradient-across-strata, no interaction test" has_verdict GRADIENT_WITHOUT_INTERACTION
python3 "$SCRIPT" --manuscript "$GRADTEST" --out "$OUT" --quiet >/dev/null 2>&1
check "no GRADIENT_WITHOUT_INTERACTION when the interaction is tested (LRT / p-interaction)" python3 -c "
import json
d=json.load(open('$OUT'))
raise SystemExit(0 if not any(c['verdict']=='GRADIENT_WITHOUT_INTERACTION' for c in d['claims']) else 1)
"

echo "fail=$fail"; [[ "$fail" -eq 0 ]] && echo "ALL PASS" || echo "FAILURES: $fail"
exit "$fail"
