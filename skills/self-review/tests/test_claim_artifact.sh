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

# Prospective registration against the start of recruitment, or the end of the search.
python3 - "$SCRIPT" <<'PY'
import importlib.util, os, sys
sys.path.insert(0, os.path.dirname(sys.argv[1]))
spec = importlib.util.spec_from_file_location("d", sys.argv[1]); d = importlib.util.module_from_spec(spec); sys.modules["d"] = d; spec.loader.exec_module(d)
REG = "The trial was prospectively registered at ClinicalTrials.gov on 14 June 2022. "
cases = [
    (REG + "Participants were recruited between March 2022 and May 2023.", 1),
    (REG + "Participants were recruited between July 2022 and May 2023.", 0),
    (REG + "Participants were recruited from June 2022 to May 2023.", 0),
    (REG + "Recruitment stopped on 3 March 2022.", 0),
    (REG + "A pilot study was conducted in March 2021.", 0),
    (REG + "Records were taken from a database; patients were enrolled from March 2010.", 0),
    (REG.replace("prospectively", "retrospectively") + "Participants were recruited between March 2022 and May 2023.", 0),
    (REG.replace("prospectively ", "") + "Participants were recruited between March 2022 and May 2023.", 0),
    ("The protocol was prospectively registered in PROSPERO on 5 August 2024. We searched MEDLINE from inception to January 2024.", 1),
    ("The protocol was prospectively registered in PROSPERO on 5 August 2024. We searched MEDLINE from inception to September 2024.", 0),
    ("The protocol was prospectively registered in PROSPERO on 5 August 2024.\n\n| Roe 2021 | databases were searched in September 2019 |", 0),
    ('This secondary analysis was prospectively registered on the Open Science Framework on 14 June 2022. The parent trial recruited patients between March 2018 and May 2020.', 0),
    ('The trial was prospectively registered at ClinicalTrials.gov (NCT05412345) on 14 June 2022. Historical controls were enrolled from January 2017 to December 2019.', 0),
    ('The trial was prospectively registered at ClinicalTrials.gov (NCT05412345) on 14 June 2022. The UK Biobank recruited participants aged 40-69 years between March 2006 and October 2010.', 0),
    ('The trial was prospectively registered at ClinicalTrials.gov (NCT05412345) on 14 June 2022. The original study was conducted from March 2018 to May 2020.', 0),
    ('The trial was prospectively registered at ClinicalTrials.gov (NCT05412345) on 14 June 2022. Participants were recruited from people who had been vaccinated in March 2021.', 0),
    ('Consecutive patients with stroke were prospectively registered in the hospital registry. Patients were enrolled between March 2015 and May 2017. The study protocol was registered with UMIN-CTR on 14 June 2019.', 0),
    ('The trial was registered prospectively (ChiCTR2200061234; June 14, 2022). Patients were enrolled from March 2022 to May 2023.', 1),
    ('The trial was prospectively registered at ClinicalTrials.gov (NCT05412345) on 14 June 2022. Patients were consecutively included from March 2022.', 1),
    ("It was prospectively registered in PROSPERO. We searched MEDLINE to 31 January 2024. We searched the web by registration "
     "identifier (e.g. an NCT number) or acronym between July 19 and August 5, 2024.", 0),
    ('The trial was not prospectively registered; it was registered on 14 June 2022. Participants were recruited from March 2022.', 0),
    ('Because the trial was registered on 14 June 2022, after recruitment began in March 2022, it could not be prospectively registered.', 0),
    ('We checked whether trials were prospectively registered. This analysis was registered on 5 August 2024. Data collection took place from May 2023.', 0),
    (REG + 'The study was conducted in accordance with the Declaration of Helsinki, as revised in October 2013.', 0),
    (REG + 'Recruitment was approved by the ethics committee on 3 March 2022.', 0),
    (REG + 'Patients were recruited after ethics approval on 3 March 2022.', 0),
    (REG + 'Participants were recruited from a cohort established in March 2015.', 0),
    (REG + 'Data collection forms were developed in March 2021.', 0),
    (REG + 'Smith et al. recruited patients in March 2018.', 0),
    (REG + 'Our prior trial recruited patients from March 2018 to May 2019.', 0),
    ('The review was prospectively registered on 5 August 2024. The included trials recruited patients from March 2010 to May 2015. We searched MEDLINE to September 2024.', 0),
    ('The trial was prospectively registered with ClinicalTrials.gov, NCT012 (accessed 3 May 2023). Patients were enrolled from 10 March 2021.', 0),
    ('The trial was prospectively registered (NCT012) and ethics approval was granted on 3 May 2021. Patients were enrolled from 10 March 2021.', 0),
    ('The review was prospectively registered in PROSPERO on 5 August 2024. We searched MEDLINE for studies published in January 2020 through September 2024.', 0),
    ('The review was prospectively registered in PROSPERO on 5 August 2024. We searched MEDLINE for studies published in January 2020 through March 2024.', 1),
    ('The review was prospectively registered in PROSPERO on 5 August 2024. We searched MEDLINE in March 2024.', 1),
    ('The review was prospectively registered in PROSPERO on 5 August 2024. The search strategy was developed in January 2024.', 0),
    ('The review was prospectively registered in PROSPERO on 5 August 2024. The search began in January 2024.', 0),
    ('The review was prospectively registered in PROSPERO on 5 August 2024. The search strategy, developed by a librarian, was run in January 2024.', 1),
    ('The review was prospectively registered in PROSPERO on 5 August 2024. We searched PubMed for reviews of validated and tested models to January 2024.', 1),
    (REG + 'Patients were included if they were diagnosed in January 2020.', 0),
    (REG + 'Recruitment materials were prepared in March 2022.', 0),
    (REG + 'Recruitment staff joined the unit in March 2022.', 0),
    (REG + 'Data collection was prepared in March 2022.', 0),
    (REG + 'The recruitment period ran from March 2022 to May 2023.', 1),
    (REG + 'Data collection at both sites started in March 2022.', 1),
    ('The trial was prospectively registered, and follow-up ended in June 2022. Recruitment began in March 2022.', 0),
    ('The trial was prospectively registered while the study site was opened in June 2022. Recruitment began in March 2022.', 0),
    ('The trial was prospectively registered at ClinicalTrials.gov and first posted on 14 June 2022. Recruitment began in March 2022.', 1),
    ('On 14 June 2022, the trial was prospectively registered. Recruitment began in March 2022.', 1),
    (REG + 'Recruitment did not begin in March 2022; it began in September 2022.', 0),
    (REG + "Recruitment didn't begin in March 2022.", 0),
    (REG + 'Recruitment had not started in March 2022.', 0),
    (REG + 'No patients were recruited in March 2022.', 0),
    (REG + 'Patients were not enrolled in March 2022.', 0),
    (REG + 'Recruitment was suspended in March 2022.', 0),
    (REG + 'Recruitment of participants who did not have diabetes began in March 2022.', 1),
    ('The review was prospectively registered in PROSPERO on 5 August 2024. The search was not completed in January 2024.', 0),
    ('The trial was not registered prospectively; it was registered on 14 June 2022. Participants were recruited from March 2022.', 0),
    ("The trial wasn't prospectively registered; it was registered on 14 June 2022. Participants were recruited from March 2022.", 0),
    ('The trial was not registered before enrolment; it was registered on 14 June 2022. Participants were recruited from March 2022.', 0),
    ('The trial was registered prospectively on 14 June 2022. Participants were recruited from March 2022.', 1),
    (REG + 'Recruitment was scheduled to begin in March 2022, but was postponed.', 0),
    (REG + 'Planned recruitment started in March 2022.', 0),
    (REG + 'Recruitment began in March 2022 and was planned to last a year.', 1),
    (REG + 'Patients were included if they were aged 18 or older. Patients were included from January 2020.', 1),
    (REG + 'From March 2022 to May 2023, participants were recruited.', 1),
    (REG + 'Between March 2022 and May 2023, we enrolled 100 patients.', 1),
    (REG + 'Between July 2022 and May 2023, we enrolled 100 patients.', 0),
]
bad = 0
for text, want in cases:
    got = len(d.check_registration_start(text))
    if got != want:
        bad += 1; print("  FAIL ", repr(text[-90:]), "expected", want, "got", got)
raise SystemExit(bad)
PY
check "registration date against recruitment and search dates" test "$?" -eq 0

echo "fail=$fail"; [[ "$fail" -eq 0 ]] && echo "ALL PASS" || echo "FAILURES: $fail"
exit "$fail"
