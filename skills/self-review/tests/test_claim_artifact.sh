#!/usr/bin/env bash
# Regression test for the claim-vs-artifact cross-check (self-review Phase 2.5f).
# Synthetic fixture reproduces: (a) a primary re-designated at manuscript stage,
# (b) an E-value (3.10) that does not recompute from its stated primary HR 1.52,
# (c) a correctly-arithmetic E-value attached to a non-primary (cancer) estimate.
# Stdlib-only (python3).
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT="$HERE/../scripts/check_claim_artifact.py"
MAN="$HERE/fixtures/claim_manuscript.md"
PRE="$HERE/fixtures/claim_prereg.md"
OUT="$(mktemp -t ca_XXXX).json"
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

python3 "$SCRIPT" --manuscript "$MAN" --prereg "$PRE" --out "$OUT" --strict >/dev/null 2>&1
check "exit 1 under --strict (Major present)" test "$?" -eq 1
check "JSON artifact written" test -s "$OUT"
check "PRIMARY_REASSIGNED detected"  has_verdict PRIMARY_REASSIGNED
check "EVALUE_ARITHMETIC detected (3.10 vs HR 1.52)" has_verdict EVALUE_ARITHMETIC
check "EVALUE_NON_PRIMARY detected (cancer sHR)"     has_verdict EVALUE_NON_PRIMARY

# Clean case: primary matches prereg, correct primary E-value, no reassignment.
CLEAN="$(mktemp -t ca_clean_XXXX).md"
trap 'rm -f "$OUT" "$CLEAN"' EXIT
cat > "$CLEAN" <<'EOF'
## Methods
The primary analysis was the association between emphysema and all-cause mortality
in the complete-case multivariable Cox model.
## Results
The E-value for the primary association (HR 1.52) was 2.41.
EOF
python3 "$SCRIPT" --manuscript "$CLEAN" --prereg "$PRE" --strict >/dev/null 2>&1
check "exit 0 on clean manuscript (matching primary, correct E-value)" test "$?" -eq 0

# Advisory case (less-defensive trim): a bare honest manuscript-stage disclosure —
# WITHOUT explicit re-designation/after-results language — is PRIMARY_DISCLOSURE_NOTE
# (advisory), NOT PRIMARY_REASSIGNED (Major). estimand-provenance guidance recommends
# writing this, so it must not fail --strict on its own.
DISC="$(mktemp -t ca_disc_XXXX).md"
trap 'rm -f "$OUT" "$CLEAN" "$DISC"' EXIT
cat > "$DISC" <<'EOF'
## Methods
The primary analysis was the association between emphysema and all-cause mortality
in the complete-case multivariable Cox model. Using the multiple-imputation model as
the estimation approach was a manuscript-stage analytical decision, disclosed here and
reported coequally with the pre-specified complete-case analysis.
## Results
The E-value for the primary association (HR 1.52) was 2.41.
EOF
python3 "$SCRIPT" --manuscript "$DISC" --prereg "$PRE" --out "$OUT" --strict >/dev/null 2>&1
check "exit 0 on honest manuscript-stage disclosure (advisory, not Major)" test "$?" -eq 0
check "PRIMARY_DISCLOSURE_NOTE emitted (advisory)" has_verdict PRIMARY_DISCLOSURE_NOTE
check "no PRIMARY_REASSIGNED on bare disclosure" python3 -c "
import json
d=json.load(open('$OUT'))
raise SystemExit(0 if not any(c['verdict']=='PRIMARY_REASSIGNED' for c in d['claims']) else 1)
"

# Structured-prereg anchor: a project.yaml with explicit primary_* keys + a
# manuscript whose primary is substantively consistent -> the estimand check anchors
# on the structured field VALUES (not a `# PRIMARY — locked` comment or a lexically
# dissimilar free-text paragraph) and does NOT allege ESTIMAND_DRIFT. Regression for
# the false Major at overlap 0.26 on a reconciled estimand.
SMAN="$HERE/fixtures/claim_manuscript_structured.md"
SPRE="$HERE/fixtures/claim_prereg_structured.md"
python3 "$SCRIPT" --manuscript "$SMAN" --prereg "$SPRE" --out "$OUT" >/dev/null 2>&1
check "no ESTIMAND_DRIFT on a structured, consistent prereg" python3 -c "
import json
d=json.load(open('$OUT'))
raise SystemExit(0 if not any(c['verdict']=='ESTIMAND_DRIFT' for c in d['claims']) else 1)
"
python3 "$SCRIPT" --manuscript "$SMAN" --prereg "$SPRE" --strict >/dev/null 2>&1
check "exit 0 on structured consistent prereg (no Major)" test "$?" -eq 0

# Code-label reconciliation (--scripts): a manuscript asserting a SINGLE primary vs an
# analysis script annotating a model 'co-primary' -> PRIMARY_LABEL_CODE_DRIFT (advisory,
# not Major). A consistent scripts dir and the no-flag backward-compatible default.
SP="$HERE/fixtures/claim_manuscript_single_primary.md"
python3 "$SCRIPT" --manuscript "$SP" --scripts "$HERE/fixtures/claim_scripts_coprimary" --out "$OUT" >/dev/null 2>&1
check "PRIMARY_LABEL_CODE_DRIFT on code co-primary vs single-primary manuscript" has_verdict PRIMARY_LABEL_CODE_DRIFT
python3 "$SCRIPT" --manuscript "$SP" --scripts "$HERE/fixtures/claim_scripts_coprimary" --strict >/dev/null 2>&1
check "code-label drift is advisory (exit 0 under --strict)" test "$?" -eq 0
python3 "$SCRIPT" --manuscript "$SP" --scripts "$HERE/fixtures/claim_scripts_consistent" --out "$OUT" >/dev/null 2>&1
check "no drift when scripts carry no co-primary label" python3 -c "
import json
d=json.load(open('$OUT'))
raise SystemExit(0 if not any(c['verdict']=='PRIMARY_LABEL_CODE_DRIFT' for c in d['claims']) else 1)
"

# Registration chronology (manuscript-internal, no --prereg needed): a
# "prospectively registered" claim whose registration date (16 Apr 2026) postdates
# search completion (31 Mar 2026) -> REGISTRATION_CHRONOLOGY (Major), exit 1.
RB="$HERE/fixtures/claim_registration_bad.md"
python3 "$SCRIPT" --manuscript "$RB" --out "$OUT" --strict >/dev/null 2>&1
check "exit 1 on registration after search end under a prospective claim" test "$?" -eq 1
check "REGISTRATION_CHRONOLOGY detected" has_verdict REGISTRATION_CHRONOLOGY
# Silent when registration precedes search-end, and when no "prospective" claim is made. The
# second input is also run with the claim added, so it stays silent only for want of the claim.
RC="$HERE/fixtures/claim_registration_clean.md"
python3 "$SCRIPT" --manuscript "$RC" --strict >/dev/null 2>&1
check "exit 0 when registration precedes the search end" test "$?" -eq 0
RNC="$HERE/fixtures/claim_registration_no_claim.md"
python3 "$SCRIPT" --manuscript "$RNC" --strict >/dev/null 2>&1
check "exit 0 on a late registration that is not called prospective" test "$?" -eq 0
RNCP="$(mktemp -t ca_regclaim_XXXX)"
sed 's/was registered/was prospectively registered/' "$RNC" > "$RNCP"
python3 "$SCRIPT" --manuscript "$RNCP" --strict >/dev/null 2>&1
check "...and exit 1 once the same text calls it prospective" test "$?" -eq 1
# The date is taken after a whole registry number only: a mistyped 16-character token and its
# correction date are not the registration.
RMT="$(mktemp -t ca_regtypo_XXXX)"
printf 'We searched the databases from inception to 31 March 2026.\nAn earlier draft listed CRD4202612345678, which was corrected on 16 April 2026.\nThe review was prospectively recorded as CRD420261234567 on 1 February 2026.\n' > "$RMT"
python3 "$SCRIPT" --manuscript "$RMT" --strict >/dev/null 2>&1
check "exit 0 when only a mistyped registry token precedes a late date" test "$?" -eq 0
# The same with a length that only fits another year: 15 characters for a 2024 record.
printf 'We searched the databases from inception to 31 March 2024.\nAn earlier draft listed CRD420241234567, which was corrected on 16 April 2024.\nThe review was prospectively recorded as CRD42024123456 on 1 February 2024.\n' > "$RMT"
python3 "$SCRIPT" --manuscript "$RMT" --strict >/dev/null 2>&1
check "exit 0 when a 2024 number has the 2026 length before a late date" test "$?" -eq 0
rm -f "$RNCP" "$RMT"
# The registry number alone anchors the claim, at both lengths: 14 characters (a 2024 record)
# and 15 (a 2026 record), each with dates in its own year, and a 2025 record at either length.
# Neither text names PROSPERO or says "registered". Each case writes a fresh JSON, and the
# assertions read that file's fields.
REGDIR="$(mktemp -d -t ca_regid_XXXX)"
for case in CRD42024123456:2024 CRD420261234567:2026 CRD42025123456:2025 CRD420251234567:2025; do
    rid="${case%%:*}"; yr="${case##*:}"
    RN="$REGDIR/$rid.md"; RJ="$REGDIR/$rid.json"
    printf 'We searched the databases from inception to 31 March %s.\nThe review protocol was prospectively lodged as %s on 16 April %s.\n' "$yr" "$rid" "$yr" > "$RN"
    python3 "$SCRIPT" --manuscript "$RN" --out "$RJ" --strict >/dev/null 2>&1
    check "exit 1 when only the registry number $rid anchors a late registration" test "$?" -eq 1
    check "REGISTRATION_CHRONOLOGY for $rid, with its own dates" python3 -c "
import json, sys
d = json.load(open(sys.argv[1]))
c = [c for c in d['claims'] if c['verdict'] == 'REGISTRATION_CHRONOLOGY']
assert len(c) == 1, d['claims']
assert c[0]['prose_value'] == 'registered 16 April ' + sys.argv[2], c[0]
assert c[0]['artifact_source'].startswith('search completed 31 March ' + sys.argv[2]), c[0]
" "$RJ" "$yr"
done
rm -rf "$REGDIR"

# YAML front matter is not body prose. A project that honestly records "the primary
# endpoint was changed ..." in a `changelog:` block was handed PRIMARY_REASSIGNED — a P0 —
# for keeping a good record. The same sentence in the BODY is a real self-admission and
# must still fire, which is what makes the first assertion mean something.
FM="$HERE/fixtures/claim_frontmatter_changelog.md"
python3 "$SCRIPT" --manuscript "$FM" --out "$OUT" --strict >/dev/null 2>&1
check "a changelog in YAML front matter is not a self-admission" test "$?" -eq 0
check "...and no PRIMARY_REASSIGNED is recorded" python3 -c "
import json
d=json.load(open('$OUT'))
raise SystemExit(0 if not any(c['verdict']=='PRIMARY_REASSIGNED' for c in d['claims']) else 1)
"
BR="$HERE/fixtures/claim_body_reassign.md"
python3 "$SCRIPT" --manuscript "$BR" --out "$OUT" --strict >/dev/null 2>&1
check "the same sentence in the body still fires (P0 preserved)" test "$?" -eq 1
check "PRIMARY_REASSIGNED detected in body" has_verdict PRIMARY_REASSIGNED

# Primary outcome vs pre-registration: structured fields with a moderate overlap ask the reader to
# confirm (ESTIMAND_CONFIRM), and a protocol with no primary statement is itself reported.
PRED="$(mktemp -d -t ca_pre_XXXX)"
echo 'The primary outcome was incident hypertension at five years in adults with elevated uric acid.' > "$PRED/m.md"
printf 'primary_exposure: serum uric acid quartile\nprimary_outcome: incident hypertension, office reading\n' > "$PRED/partial.yaml"
printf 'primary_exposure: elevated uric acid\nprimary_outcome: incident hypertension at five years, adults\n' > "$PRED/same.yaml"
echo 'Cohort protocol. Adults will be followed for five years.' > "$PRED/none.md"
est() { python3 "$SCRIPT" --manuscript "$PRED/m.md" --prereg "$PRED/$1" --out "$OUT" --strict >/dev/null 2>&1
    python3 -c "
import json
v=[c['verdict'] for c in json.load(open('$OUT'))['claims'] if c['claim_id']=='EST-primary']
assert v==['$2'], v
"; }
check "partly matching prereg fields -> ESTIMAND_CONFIRM" est partial.yaml ESTIMAND_CONFIRM
check "same outcome worded as fields -> OK (no drift alleged)" est same.yaml OK
check "protocol without a primary statement -> FLAG_NO_PREREG_PRIMARY" est none.md FLAG_NO_PREREG_PRIMARY
rm -rf "$PRED"

echo "fail=$fail"; [[ "$fail" -eq 0 ]] && echo "ALL PASS" || echo "FAILURES: $fail"
exit "$fail"
