#!/usr/bin/env bash
# Regression test for the cohort-arithmetic gate (self-review Phase 2.5 / 2.5b).
# Synthetic, PII-free fixtures reproduce: (a) an incidence rate that does not
# recompute from its events/person-years, (b) a complete-case footnote that does
# not balance (total - missing != complete), (c) an ordinal tier partition whose
# stratum denominators and events sum above the stated total, (d) a reported
# rate over zero or negative events that is not events/person-years*scale.
# Stdlib-only (python3).
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT="$HERE/../scripts/check_cohort_arithmetic.py"
BAD="$HERE/fixtures/cohort_bad.md"
CLEAN="$HERE/fixtures/cohort_clean.md"
PART="$HERE/fixtures/cohort_partition.csv"
OUT="$(mktemp -t coh_XXXX).json"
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

# (1) bad manuscript: all three discrepancies, Major present -> exit 1 under --strict
python3 "$SCRIPT" --manuscript "$BAD" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 1 under --strict (Major present)" test "$?" -eq 1
check "JSON artifact written" test -s "$OUT"
check "RATE_BACKCALC detected (5.0 vs 120/50000*1000=2.4)" has_verdict RATE_BACKCALC
check "CASCADE_SUM detected (4252-583=3669 != 3667)"       has_verdict CASCADE_SUM
check "PARTITION_OVERLAP detected (sum 12498 != 12019)"     has_verdict PARTITION_OVERLAP

# (2) clean manuscript: everything balances -> exit 0
python3 "$SCRIPT" --manuscript "$CLEAN" --strict --quiet >/dev/null 2>&1
check "exit 0 on clean manuscript (all arithmetic balances)" test "$?" -eq 0

# (3) --data CSV partition: stratum n sum above total -> PARTITION_OVERLAP, exit 1
python3 "$SCRIPT" --manuscript "$CLEAN" --data "$PART" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 1 with overlapping --data partition CSV" test "$?" -eq 1
check "PARTITION_OVERLAP from --data CSV" has_verdict PARTITION_OVERLAP
# (3b) a --data file is held to the exact sum, also when the rows are far from the total
FAR="$(mktemp -t cohort_far_XXXX)"; EMPTY="$(mktemp -t cohort_empty_XXXX)"
printf 'stratum,n\nI,400\nII,300\nIII,200\nIV,400\nTotal,200\n' > "$FAR"; echo "# Methods" > "$EMPTY"
python3 "$SCRIPT" --manuscript "$EMPTY" --data "$FAR" --out "$OUT" --quiet >/dev/null 2>&1
check "PARTITION_OVERLAP from --data, rows far from the total" has_verdict PARTITION_OVERLAP
rm -f "$FAR" "$EMPTY"

# (4) analysis-unit: 10 records / 7 subjects + manuscript that discloses neither
#     the analysis unit nor a one-record-per-subject sensitivity -> ANALYSIS_UNIT_
#     UNDISCLOSED (auto-detected 'mockid' column), exit 1.
REPEAT="$HERE/fixtures/cohort_repeat_subjects.csv"
UNDISC="$HERE/fixtures/cohort_unit_undisclosed.md"
DISC="$HERE/fixtures/cohort_unit_disclosed.md"
python3 "$SCRIPT" --manuscript "$UNDISC" --data "$REPEAT" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 1 (analysis unit undisclosed, auto-detect)" test "$?" -eq 1
check "ANALYSIS_UNIT_UNDISCLOSED detected" has_verdict ANALYSIS_UNIT_UNDISCLOSED
check "reconciliation reports 7 unique subjects" python3 -c "
import json
d=json.load(open('$OUT'))
c=next(c for c in d['claims'] if c['verdict']=='ANALYSIS_UNIT_UNDISCLOSED')
assert 'unique_subjects=7' in c['detail'] and 'max_visits=3' in c['detail'], c['detail']
"

# (5) explicit --id-col also fires
python3 "$SCRIPT" --manuscript "$UNDISC" --data "$REPEAT" --id-col mockid --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 1 (analysis unit, explicit --id-col)" test "$?" -eq 1

# (6) disclosed manuscript (states analysis unit + first-visit sensitivity) -> no fire
python3 "$SCRIPT" --manuscript "$DISC" --data "$REPEAT" --strict --quiet >/dev/null 2>&1
check "exit 0 when analysis unit disclosed" test "$?" -eq 0

# (7) a tier label ("stratum 1") and "incident rate" sitting near a small integer
#     must NOT mis-bind the numerator: the rate recomputes from 256 events /
#     9,840 PY -> NO RATE_BACKCALC false positive, exit 0 (regression).
RFP="$HERE/fixtures/cohort_rate_tier_fp.md"
python3 "$SCRIPT" --manuscript "$RFP" --out "$OUT" --quiet >/dev/null 2>&1
check "no RATE_BACKCALC false positive (tier + incident-rate)" python3 -c "
import json
d=json.load(open('$OUT'))
assert not any(c['verdict']=='RATE_BACKCALC' for c in d['claims']), 'numerator mis-bound -> false RATE_BACKCALC'
"
python3 "$SCRIPT" --manuscript "$RFP" --strict --quiet >/dev/null 2>&1
check "exit 0 on correct-rate manuscript" test "$?" -eq 0

# (8) PROSE partition: an in-text exhaustive split whose counts do not sum to the
#     stated total (37 + 185 + 103 = 325 != 289, % = 112.4) -> PARTITION_OVERLAP,
#     exit 1.
PPROSE="$HERE/fixtures/cohort_partition_prose.md"
python3 "$SCRIPT" --manuscript "$PPROSE" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 1 on prose partition that does not reconcile" test "$?" -eq 1
check "PARTITION_OVERLAP from prose enumeration"          has_verdict PARTITION_OVERLAP

# (9) PRECISION: the corrected split (37+149+103=289, %=100), a no-% cross-tab,
#     and an overlapping-comorbidity enumeration WITH %s but no partition cue must
#     all stay silent -> exit 0. The last is the case a naive count-sum check
#     would false-fire on.
PPCLEAN="$HERE/fixtures/cohort_partition_prose_clean.md"
python3 "$SCRIPT" --manuscript "$PPCLEAN" --strict --quiet >/dev/null 2>&1
check "exit 0 on corrected + cross-tab + cue-less overlapping prose" test "$?" -eq 0

# (10) FOLLOWUP_VS_CRITERION: reported "median follow-up 102 days" against a ">= 24
#      months stability" criterion with no total-observation window -> Minor flag.
FUC="$HERE/fixtures/cohort_followup_criterion.md"
python3 "$SCRIPT" --manuscript "$FUC" --out "$OUT" --quiet >/dev/null 2>&1
check "FOLLOWUP_VS_CRITERION when follow-up < a criterion duration" has_verdict FOLLOWUP_VS_CRITERION
# (11) silent once the total-observation window is distinctly reported.
FUOK="$HERE/fixtures/cohort_followup_ok.md"
python3 "$SCRIPT" --manuscript "$FUOK" --out "$OUT" --quiet >/dev/null 2>&1
check "no FOLLOWUP_VS_CRITERION when total observation window is reported" python3 -c "
import json
d=json.load(open('$OUT'))
raise SystemExit(0 if not any(c['verdict']=='FOLLOWUP_VS_CRITERION' for c in d['claims']) else 1)
"

# (N) a subgroup rendered twice with divergent CIs: two rows share the SAME estimate AND
#     identical n/events but print different confidence intervals (independent bootstraps)
#     -> SUBGROUP_DUPLICATE_CI (Minor). Two DISTINCT subgroups with a coincidentally equal
#     estimate but different n/events must NOT fire (the precision guard).
DUPCI="$HERE/fixtures/cohort_dup_ci.md"
DUPCICLEAN="$HERE/fixtures/cohort_dup_ci_clean.md"
python3 "$SCRIPT" --manuscript "$DUPCI" --out "$OUT" --quiet >/dev/null 2>&1
check "SUBGROUP_DUPLICATE_CI on same estimate+n+events with divergent CI" has_verdict SUBGROUP_DUPLICATE_CI
python3 "$SCRIPT" --manuscript "$DUPCICLEAN" --out "$OUT" --quiet >/dev/null 2>&1
check "no SUBGROUP_DUPLICATE_CI when n/events differ (distinct subgroups, same OR)" python3 -c "
import json
d=json.load(open('$OUT'))
raise SystemExit(0 if not any(c['verdict']=='SUBGROUP_DUPLICATE_CI' for c in d['claims']) else 1)
"

# (N) nested prediction models all embedding a common covariate set (age + sex) report a
#     C-index but there is no base-model (age+sex-only) row and no incremental deltaC ->
#     NESTED_MODEL_NO_BASELINE (Minor). Adding the base-model row must suppress it.
NEST="$HERE/fixtures/cohort_nested_models.md"
NESTBASE="$HERE/fixtures/cohort_nested_models_base.md"
python3 "$SCRIPT" --manuscript "$NEST" --out "$OUT" --quiet >/dev/null 2>&1
check "NESTED_MODEL_NO_BASELINE when nested models share covariates with no base row" has_verdict NESTED_MODEL_NO_BASELINE
python3 "$SCRIPT" --manuscript "$NESTBASE" --out "$OUT" --quiet >/dev/null 2>&1
check "no NESTED_MODEL_NO_BASELINE when the base-model (age+sex) row is present" python3 -c "
import json
d=json.load(open('$OUT'))
raise SystemExit(0 if not any(c['verdict']=='NESTED_MODEL_NO_BASELINE' for c in d['claims']) else 1)
"

# (12) Zero events still have a rate. expected = 0/PY*scale is 0, not a reason
#      to drop the sentence or the CSV row before comparing it with the reported
#      rate. 0 events reported as 5.0 per 1,000 is RATE_BACKCALC (Major; --strict
#      exits 1) on both the manuscript path and the --data path. 0 events with a
#      reported rate of 0 stays silent. A negative event count that does not
#      match its rate is the same Major claim and must not crash.
ZMD="$(mktemp -t coh_zmd_XXXX).md"
ZOK="$(mktemp -t coh_zok_XXXX).md"
ZCSV="$(mktemp -t coh_zcsv_XXXX).csv"
Z0CSV="$(mktemp -t coh_z0csv_XXXX).csv"
ZNEG="$(mktemp -t coh_zneg_XXXX).csv"
trap 'rm -f "$OUT" "$ZMD" "$ZOK" "$ZCSV" "$Z0CSV" "$ZNEG"' EXIT
printf '%s\n' \
  '# Results' '' '## Incidence' '' \
  'During follow-up there were 0 events over 10,000 person-years, an incidence' \
  'rate of 5.0 per 1,000 person-years.' \
  > "$ZMD"
printf '%s\n' \
  '# Results' '' '## Incidence' '' \
  'During follow-up there were 0 events over 10,000 person-years, an incidence' \
  'rate of 0 per 1,000 person-years.' \
  > "$ZOK"
printf '%s\n' 'events,person_years,rate,scale' '0,10000,5,1000' > "$ZCSV"
printf '%s\n' 'events,person_years,rate,scale' '0,10000,0,1000' > "$Z0CSV"
printf '%s\n' 'events,person_years,rate,scale' '-3,1000,5,1000' > "$ZNEG"

python3 "$SCRIPT" --manuscript "$ZMD" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 1 under --strict (0 events, rate 5.0 per 1,000)" test "$?" -eq 1
check "RATE_BACKCALC on 0 events with a non-zero rate" has_verdict RATE_BACKCALC
check "0-event RATE_BACKCALC is Major" python3 -c "
import json
d=json.load(open('$OUT'))
c=next(c for c in d['claims'] if c['verdict']=='RATE_BACKCALC')
assert c['severity']=='Major', c['severity']
"

python3 "$SCRIPT" --manuscript "$CLEAN" --data "$ZCSV" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 1 under --strict (CSV 0 events, rate 5)" test "$?" -eq 1
check "RATE_BACKCALC from CSV 0 events with a non-zero rate" has_verdict RATE_BACKCALC

python3 "$SCRIPT" --manuscript "$ZOK" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 0 when 0 events and the reported rate is 0" test "$?" -eq 0
check "no claim when 0 events and the reported rate is 0" python3 -c "
import json
d=json.load(open('$OUT'))
assert d['claims']==[], d['claims']
"

python3 "$SCRIPT" --manuscript "$CLEAN" --data "$Z0CSV" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 0 on CSV 0 events with rate 0" test "$?" -eq 0
check "no RATE_BACKCALC on CSV 0 events with rate 0" python3 -c "
import json
d=json.load(open('$OUT'))
assert not any(c['verdict']=='RATE_BACKCALC' for c in d['claims']), d['claims']
"

python3 "$SCRIPT" --manuscript "$CLEAN" --data "$ZNEG" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 1 under --strict (CSV negative events vs rate 5; no crash)" test "$?" -eq 1
check "RATE_BACKCALC from a negative event count that does not match" has_verdict RATE_BACKCALC

# (13) Zero events with a number that is not that group's rate: silent. The same count with a plain
#      rate still fires, so the guard cannot pass by never running.
zero_case() {  # zero_case LABEL EXPECTED_EXIT SENTENCE
  printf '# Results\n\n%s\n' "$3" > "$ZMD"
  rm -f "$OUT"
  python3 "$SCRIPT" --manuscript "$ZMD" --out "$OUT" --strict --quiet >/dev/null 2>&1
  check "$1" test "$?" -eq "$2"
}
zero_case "silent on an upper confidence bound" 0 "There were 0 events over 10,000 person-years (upper 95% confidence bound for the incidence rate 0.37 per 1,000 person-years)."
zero_case "silent on a CI range" 0 "There were 0 events over 10,000 person-years (95% CI 0 to 0.37 per 1,000 person-years)."
zero_case "silent on a < rate" 0 "There were 0 events over 10,000 person-years (incidence rate <0.1 per 1,000 person-years)."
zero_case "silent on 'below'" 0 "There were 0 events over 10,000 person-years, an incidence rate below 0.1 per 1,000 person-years."
zero_case "silent when the rate is the other arm's" 0 "Group A had 0 events, whereas group B had 50 events over 8,000 person-years (5 per 1,000 person-years)."
zero_case "silent on '0 events ... and 12 in'" 0 "There were 0 events in controls and 12 in the exposed arm over 10,000 person-years (1.2 per 1,000 person-years)."
zero_case "silent on a range with the CI label after it" 0 "There were 0 events over 10,000 person-years (0–0.37 per 1,000 person-years, 95% CI)."
zero_case "silent on '<.1'" 0 "There were 0 events over 10,000 person-years (<.1 per 1,000 person-years)."
zero_case "silent when another group has the rate" 0 "Controls had 0 events over 10,000 person-years and the treated group had a rate of 5 per 1,000 person-years."
zero_case "still fires with 'while' in another sense" 1 "There were 0 events over 10,000 person-years while receiving treatment (5 per 1,000 person-years)."
zero_case "still fires with 'upper' in another sense" 1 "Among patients with upper GI bleeding, 0 events occurred over 10,000 person-years (5 per 1,000 person-years)."
zero_case "silent when treated patients have the rate" 0 "Controls had 0 events over 10,000 person-years, and treated patients had a rate of 5 per 1,000 person-years."
zero_case "silent on 'or less'" 0 "There were 0 events over 10,000 person-years (0.37 per 1,000 person-years or less)."
zero_case "still fires when a CI follows the point estimate" 1 "There were 0 events over 10,000 person-years (5 per 1,000 person-years, 95% CI 0 to 9)."
zero_case "still fires on a plain rate" 1 "There were 0 events over 10,000 person-years (incidence rate 5.0 per 1,000 person-years)."
zero_case "still fires when the bound follows the rate" 1 "There were 0 events over 10,000 person-years, a rate of 5.0 per 1,000 person-years (upper bound 7.1)."
printf '%s\n' 'events,person_years,rate,scale' '0,10000,<0.1,1000' > "$Z0CSV"
rm -f "$OUT"
python3 "$SCRIPT" --manuscript "$CLEAN" --data "$Z0CSV" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "silent on a CSV rate of <0.1 with 0 events" test "$?" -eq 0

# (14) An exclusion flow told as a list with one verb. A manuscript with one count changed by 27 passed
#      this gate, because only a count standing beside "excluded" was read. Each defect below has its
#      balanced twin; the silent cases are wordings of published papers with invented numbers.
flow_case() {  # flow_case LABEL EXPECTED_EXIT TEXT [DETAIL]
  printf '# Results\n\n%b\n' "$3" > "$ZMD"
  rm -f "$OUT"
  python3 "$SCRIPT" --manuscript "$ZMD" --out "$OUT" --strict --quiet >/dev/null 2>&1
  check "$1" test "$?" -eq "$2"
  if [[ -n "${4:-}" ]]; then check "  detail: $4" grep -qF -- "$4" "$OUT"; fi
}
LIST="394 for a missing measured BMI, and 165 for a borderline, refused, or unknown diabetes status; no eligible\nparticipant had a non-positive weight. The final analytic sample comprised 5,010 adults, of whom 2,090 (41.7%) were obese."
flow_case "list flow off by 27 fires" 1 "Of 9,254 NHANES 2017-2018 participants, 3,658 were excluded for being younger than 20 years,\n$LIST" "9,254 - (3,658 + 394 + 165) = 5,037, but final stated 5,010"
flow_case "the balanced list flow is silent" 0 "Of 9,254 NHANES 2017-2018 participants, 3,685 were excluded for being younger than 20 years,\n$LIST"
flow_case "a complete-case reading does not fire on a balanced list" 0 "Of 1,000 patients, 100 were excluded for age and 50 for missing data, leaving 850 for analysis."
flow_case "a verb per group, thousands grouped by a space" 1 "Among 26 785 patients who consented, 8761 (32.7%) were excluded because no weight was recorded. An additional 71 patients were excluded because of implausible values. The final sample included 17 935 patients." "= 17,953, but final stated 17,935"
flow_case "the running balance is not an unexplained number" 1 "Of 900 patients screened, 100 were excluded for age, and of the remaining 800 patients, 50 were excluded for missing scans, leaving 740." "800 - (50) = 750, but final stated 740"
flow_case "active voice" 1 "A total of 500 patients were identified. After excluding 40 patients with prior surgery and 25 patients without follow-up, the final cohort comprised 453 patients." "500 - (40 + 25) = 435, but final stated 453"
flow_case "silent: the first count is broken down" 0 "Of 800 patients, 200 were excluded: 120 for age and 80 for missing scans, leaving 600."
flow_case "silent: a bracket breaks the count down" 0 "Of 800 patients, 200 were excluded because of age (n = 120) or missing scans (n = 80). The remaining 600 patients were analysed."
flow_case "silent: overlapping reasons" 0 "Of 800 patients, 120 were excluded for age and 100 for missing scans, with some meeting both criteria, leaving 600."
flow_case "silent: a number in words" 0 "Of 800 patients, 120 were excluded for age, 70 for missing scans, and ten patients for withdrawal, leaving 600."
flow_case "silent: an unexplained count" 0 "Of 800 patients, 120 were excluded for age and 70 for missing scans; 10 could not be reached, leaving 600."
flow_case "silent: the unit changes" 0 "Of 800 patients, 120 were excluded for age and 70 for missing scans, leaving 1220 lesions."
flow_case "silent: fewer lesions than patients" 0 "Of 800 patients, 120 were excluded for age and 70 for missing scans, leaving 400 lesions."
flow_case "silent: the remainder is split" 0 "Of 800 patients, 120 were excluded for age and 80 for missing scans, leaving 320 patients in arm A and 280 in arm B."
flow_case "silent: parallel analyses from one start" 0 "A total of 399 patients were identified. The survival cohort was formed after excluding 15 patients with missing follow-up. The imaging cohort was created by excluding 9 patients with missing scans, resulting in 390 patients."
flow_case "silent: the next stage of a review" 0 "A total of 553 records were retrieved, of which 160 duplicates were removed. Screening of titles resulted in the exclusion of 370."
flow_case "silent: a start and a final from different parts of the text" 0 "In total, 465 patients were screened and 89 were excluded.\n\n## Substudy\n\nThe final sample included 100 patients."
flow_case "silent: three counts of different things" 0 "After removal of 1291 duplicates, 1266 records underwent screening, of which 906 were excluded. Full texts were sought for 360 reports; 5 were not retrieved, and the remaining 355 were read."
flow_case "silent: a step whose count stands only in a bracket" 0 "A total of 1,200 patients were identified. We excluded patients with prior surgery (n = 300) and removed 100 patients with missing data. The final cohort comprised 800 patients."
flow_case "silent: 'and 20 for both'" 0 "Of 1,200 patients, 300 were excluded for age, 100 for missing data, and 20 for both, leaving 820."
flow_case "silent: the overlap stands in a bracket" 0 "Of 1,200 participants, 300 were excluded for missing BMI and 100 for missing HbA1c (20 missing both), leaving 820."
flow_case "silent: only the derivation part is given first" 0 "Of 1,200 patients, 300 were excluded for age and 100 for stroke, leaving 500 patients in the derivation cohort. The validation cohort comprised 300 patients."
flow_case "silent: each arm in its own sentence" 0 "Of 1,200 patients, 300 were excluded for age. In the first group, 450 patients were analyzed; in the second group, 450 patients were analyzed."
flow_case "silent: a later subset is no final count" 0 "Of 1,200 patients, 300 were excluded for age. Follow-up was incomplete in a subset. 640 patients with complete follow-up were analyzed."
flow_case "silent: the complete-case reading of a split remainder" 0 "Of 1,200 patients, 300 were excluded for age, leaving 450 with diabetes and 450 without diabetes."
flow_case "silent: eyes excluded from patients" 0 "Among 1,200 patients, 100 eyes were excluded for poor quality, leaving 1,150 patients."
flow_case "a group left out of the subtraction fires" 1 "Of 1,200 patients screened, 100 were excluded for age and 300 for stroke, leaving 1,100." "= 800, but final stated 1,100"
flow_case "a count repeated in its own bracket still reads" 1 "Of 1,200 patients, 300 (25%) were excluded for age (n = 300) and 100 for stroke, leaving 810." "= 800, but final stated 810"
flow_case "'did not meet criteria and were excluded'" 1 "Of 1,200 patients screened, 300 did not meet the criteria and were excluded; 810 patients were included." "= 900, but final stated 810"
flow_case "silent: later counts can be parts of the first" 0 "Among 1,200 patients, 300 patients were excluded because they did not meet the criteria, 200 because of age, leaving 900."
flow_case "silent: the final number counts men" 0 "Of 500 patients, 40 were excluded for age and 25 for stroke. The final cohort included 300 men (69%)."
flow_case "silent: the final number counts deaths" 0 "Of 1,200 patients, 300 were excluded for age and 100 for stroke. The final cohort experienced 120 deaths."
flow_case "silent: the final number counts hospitals" 0 "Of 1,200 patients, 300 were excluded for age and 100 for stroke, leaving data from 12 hospitals."
flow_case "silent: the final number counts variables" 0 "Of 1,200 patients, 300 were excluded for age. The final analysis included 12 variables."
flow_case "silent: infants from births" 0 "Of 12,000 births, 1,500 were excluded for prematurity and 500 for anomalies, leaving 9,800 infants."
flow_case "silent: matched pairs" 0 "Of 1,200 patients, 300 were excluded for age and 100 for stroke, leaving 640 matched patients."
flow_case "silent: overlap stated in the next sentence" 0 "Of 1,200 participants, 300 were excluded for diabetes and 100 for missing data, leaving 850. Exclusion criteria were not mutually exclusive."
flow_case "a year with a comma does not silence the check" 1 "Among 1,200 patients who underwent CT between January 2015 and December 2019, 300 were excluded for age and 100 for stroke, leaving 820 patients." "= 800, but final stated 820"
flow_case "'we screened' starts a flow" 1 "We screened 1,200 patients; 300 were excluded for age and 100 for stroke. The final cohort comprised 820 patients." "= 800, but final stated 820"
flow_case "silent: a group described, not excluded" 0 "Of 1,200 patients, 100 were excluded for stroke, and 200 had diabetes. The final cohort comprised 1,100 patients."
flow_case "silent: a group kept" 0 "Of 1,200 patients, 100 were excluded for stroke, and 200 with diabetes were analyzed separately. The final cohort comprised 1,100 patients."
flow_case "silent: overlapping parts without a colon" 0 "Of 1,200 patients, 150 were excluded because of missing data, 100 without BMI and 80 without HbA1c, leaving 1,050 patients."
flow_case "silent: a selection without a count" 0 "Among 5,000 patients who underwent CT, we selected patients with cancer. After excluding 200 patients with prior surgery, the final cohort comprised 1,000 patients."
flow_case "silent: 'and those with missing data'" 0 "A total of 1,200 patients were enrolled. After removing 100 patients with stroke and those with missing data, 850 patients were included."
flow_case "silent: listwise deletion without a count" 0 "Of 1,200 patients, 200 were excluded for age. After listwise deletion of missing covariates, the final sample was 850 patients."
flow_case "silent: split for training and testing" 0 "Of 1,200 patients, 200 were excluded for age, leaving 700 for training, 100 for validation, and 200 for testing."
flow_case "silent: the final count is per group" 0 "Of 1,200 patients, 200 were excluded for age, leaving 500 patients in each group."
flow_case "silent: the final sentence names a subset" 0 "Of 1,200 patients, 200 were excluded for age. The final cohort included 640 patients with diabetes."
flow_case "silent: complete-case with an uncounted step" 0 "Among 1,200 participants, 100 had missing glucose, others lacked insulin; the final analysis included 1,000 participants."
flow_case "a final count without a noun" 1 "500 patients were screened, 100 were excluded, and 420 were included."
flow_case "a final count without a noun, 'in the analysis'" 1 "Of 500 participants assessed for eligibility, 100 were excluded and 420 were included in the analysis."
flow_case "silent: its balanced twin" 0 "Of 500 participants assessed for eligibility, 100 were excluded and 400 were included in the analysis."
flow_case "'both arms' is no overlap" 1 "Of 1,200 patients, 200 were excluded for age and 100 for stroke, leaving 910. Both arms were followed."
flow_case "the final sentence says 'with complete data'" 1 "Of 1,200 patients, 200 were excluded for age. The final analysis included 1,010 patients with complete data."
flow_case "silent: a sensitivity analysis" 0 "Of 1,200 patients, 200 were excluded for age and 100 for missing data. In a sensitivity analysis, 850 patients were included."
flow_case "silent: a secondary outcome" 0 "Of 1,200 patients, 200 were excluded for age and 100 for missing data. For the secondary outcome, 850 patients were analyzed."
flow_case "silent: a per-protocol analysis" 0 "Of 1,200 patients, 200 were excluded for age and 100 for missing data. Overall, 850 patients were included in the per-protocol analysis."
flow_case "silent: a substudy" 0 "Of 1,200 patients, 200 were excluded for age and 100 for missing data. Of the remainder, 640 patients were included in the imaging substudy."
flow_case "silent: a breakdown followed by another exclusion" 0 "Of 1,200 patients screened, 300 were excluded because they did not meet criteria, 200 for age and 100 for stroke, and 50 declined, leaving 850 patients."
flow_case "silent: reinstated patients" 0 "Among 1,200 patients, 200 were excluded for age and 100 for missing data; the 30 patients excluded in error were reinstated. The final sample comprised 930 patients."
flow_case "silent: an eligibility step without a count" 0 "Of 5,000 patients in the registry, those with stroke were eligible. We excluded 200 for age, leaving 900 patients."
flow_case "silent: 'we also excluded' without a count" 0 "Among 1,200 patients, 200 were excluded for age. We also excluded patients with missing data. The final sample comprised 850 patients."
flow_case "silent: 'were also excluded' without a count" 0 "Among 1,200 patients, 200 were excluded for age. Patients lost to follow-up were also excluded. The final sample comprised 850 patients."
flow_case "silent: 'after exclusion of outliers'" 0 "Among 1,200 patients, 200 were excluded for age. After exclusion of outliers, the final sample comprised 850 patients."
flow_case "silent: 'after removal of duplicates'" 0 "Among 1,200 patients, 200 were excluded for age. The final sample comprised 880 patients after removal of duplicates."
flow_case "silent: consent after the exclusions" 0 "Among 1,200 patients, 200 were excluded for age. The final sample comprised 640 patients who consented to participate."
flow_case "'after these exclusions' still reads" 1 "Among 1,200 patients, 200 were excluded for age. After these exclusions, the final sample comprised 1,010 patients."
flow_case "one total, broken down after a colon" 1 "1,200 patients were identified. We excluded 300 patients: 200 for age and 100 for stroke. The final cohort comprised 850 patients."
flow_case "silent: its balanced twin" 0 "1,200 patients were identified. We excluded 300 patients: 200 for age and 100 for stroke. The final cohort comprised 900 patients."
flow_case "silent: a breakdown and one more exclusion, balanced" 0 "1,200 patients were identified. We excluded 300 patients: 200 for age and 100 for stroke. Another 50 were excluded for missing data. The final cohort comprised 850 patients."
flow_case "silent: the parts come on top of the first count" 0 "Of 1,200 patients, 300 were excluded for age, 200 for stroke and 100 for cancer, leaving 600 patients."
flow_case "verbs left out" 1 "A total of 1,200 patients were screened, 300 excluded, and 850 patients included in the final analysis."
flow_case "silent: its balanced twin" 0 "A total of 1,200 patients were screened, 300 excluded, and 900 patients included in the final analysis."
flow_case "'comprised the final cohort'" 1 "1,200 patients were enrolled; 300 were excluded and 850 patients comprised the final cohort."
flow_case "silent: its balanced twin" 0 "1,200 patients were enrolled; 300 were excluded and 900 patients comprised the final cohort."
flow_case "one total 'for several reasons'" 1 "1,200 patients were screened; 300 were excluded for several reasons. The final cohort comprised 850 patients."
flow_case "silent: complete-case, eyes counted from patients" 0 "Of 1,200 patients, 300 were excluded for age, leaving 1,800 eyes for analysis."
flow_case "silent: complete-case, a count in words" 0 "Of 1,200 patients, 300 were excluded for age and ten for stroke, leaving 890 patients."
flow_case "silent: complete-case, matched patients" 0 "Of 1,200 patients, 300 were excluded for age, leaving 640 matched patients."
flow_case "complete cases are still people" 1 "Of 4,252 participants, 583 had missing data, leaving 3,667 complete cases."
flow_case "silent: the first count was eliminated, not the start" 0 "A total of 2,747 studies were eliminated after title screening. Subsequently, 109 studies were excluded on full text. Finally, 16 studies were included."
flow_case "silent: MRI available for some of the final analysis" 0 "A total of 1,200 patients were screened and 300 were excluded for age. MRI was available for 450 patients included in the final analysis."
flow_case "silent: some of the included had diabetes" 0 "1,200 patients were screened, 300 were excluded for stroke, and 400 patients included in the final analysis had diabetes."
flow_case "silent: later counts that happen to add up to the first" 0 "Of 1,200 patients, 300 were excluded for age, 200 for stroke, and 100 for cancer, leaving 650 patients."
flow_case "complete-case, 'several variables'" 1 "Of 4,252 patients, 583 had missing data on several variables, leaving 3,667 patients."
flow_case "complete-case, 'randomized'" 1 "Of 4,252 participants randomized, 583 had missing data, leaving 3,667 participants."
flow_case "complete-case, scans throughout" 1 "Of 4,252 CT scans, 583 were excluded, leaving 3,667 scans."
flow_case "complete-case, citations and articles" 1 "Of 4,252 citations, 583 were excluded, leaving 3,667 articles."
flow_case "silent: complete-case, propensity-matched" 0 "Of 1,200 patients, 300 were excluded for age, leaving 640 propensity-matched patients."
flow_case "silent: the final cohort of one subgroup" 0 "Of 1,000 patients, 200 were excluded for missing data. 320 patients formed the final diabetes cohort."
flow_case "silent: another dataset's population" 0 "Of 1,000 patients, 200 were excluded for missing data. In the external dataset, 450 patients comprised the study population."
flow_case "complete-case, 'with images'" 1 "Of 1,000 patients, 200 were missing baseline glucose, leaving 750 with images for analysis."
flow_case "complete-case, 'for matching'" 1 "Of 1,000 patients, 200 were missing covariates, leaving 750 for propensity-score matching."

# (15) Codex review of PRs 831-833.
flow_case "a later count that equals the difference explains nothing" 1 "Of 1,200 patients, 200 were excluded for age, leaving 980 patients. There were 20 deaths during follow-up." "= 1,000, but final stated 980"
flow_case "  the same in the final count's own sentence" 1 "Of 1,200 patients, 200 were excluded for age, leaving 980 patients, with 20 deaths during follow-up."
flow_case "  the same with patients who died" 1 "Of 1,200 patients, 200 were excluded for age, leaving 980 patients. During follow-up, 20 patients died."
flow_case "  the same in one arm" 1 "Of 1,200 patients, 200 were excluded for age, leaving 980 patients. The control group had 20 deaths."
flow_case "  the same with a loss to follow-up" 1 "Of 1,200 patients, 200 were excluded for age, leaving 980 patients. A total of 20 patients were lost to follow-up."
flow_case "  the same in an exclusion list" 1 "Of 1,200 patients, 150 were excluded for age and 50 for stroke, leaving 980 patients. There were 20 deaths during follow-up." "= 1,000, but final stated 980"
flow_case "the right remainder as another count explains nothing" 1 "Of 1,200 patients, 200 were excluded for age, leaving 980 patients. We drew 1,000 bootstrap samples."
flow_case "silent: the other part stands in the same sentence" 0 "Of 1,200 patients, 200 were excluded for age, leaving 700 patients who received aspirin and 300 patients who received placebo."
flow_case "silent: the other part stands in the next sentence" 0 "Of 1,200 patients, 200 were excluded for age, leaving 700 patients in the first group. The second group comprised 300 patients."
flow_case "silent: 'the other 300 patients'" 0 "Of 1,200 patients, 200 were excluded for age, leaving 700 patients. The other 300 patients had MRI."
flow_case "a wrong statement in a paragraph of its own fires beside a balanced list" 1 "Of 1,000 patients, 100 were excluded for age and 50 for missing data, leaving 850 for analysis.\n\nOf 1,000 patients, 100 had missing data, leaving 850 for analysis." "1,000 - 100 = 900, but text states 850"
flow_case "  the same in the next sentence" 1 "Of 1,000 patients, 100 were excluded for age and 50 for missing data, leaving 850 for analysis. Of 1,000 patients, 100 had missing data, leaving 850 for analysis."
flow_case "silent: a balanced list over two lines" 0 "Of 1,000 patients, 100 were excluded for age and 50 for missing data,\nleaving 850 for analysis."
flow_case "silent: another dataset's final cohort" 0 "Of 1,000 patients, 200 were excluded for missing data. In the external dataset, 450 patients comprised the final cohort."
flow_case "silent: a named database" 0 "Of 1,000 patients, 200 were excluded for missing data. In the MIMIC-IV database, 450 patients comprised the final cohort."
flow_case "silent: for external validation" 0 "Of 1,000 patients, 200 were excluded for missing data. For external validation, 450 patients comprised the final cohort."
flow_case "silent: included from another hospital" 0 "Of 1,000 patients, 200 were excluded for missing data. The final cohort included 450 patients from another hospital."
flow_case "the external dataset throughout" 1 "Of 1,000 patients in the external dataset, 200 were excluded for missing data. In the external dataset, 450 patients comprised the final cohort." "= 800, but final stated 450"
flow_case "the main dataset's final cohort" 1 "Of 1,000 patients, 200 were excluded for missing data. In our study cohort, 450 patients comprised the final cohort."
flow_case "another hospital as a reason" 1 "Of 1,000 patients, 100 were excluded for treatment at another hospital, leaving 860 patients."
flow_case "another hospital as a reason after a semicolon" 1 "Of 1,000 patients, 100 were excluded for the following reasons; transferred to another hospital, no consent. The final cohort comprised 860 patients."
flow_case "silent: split, 320 women (53%) and 280 men (47%)" 0 "Of 1,000 patients, 400 were excluded for missing data, leaving 320 women (53%) and 280 men (47%)."
flow_case "silent: split, 320 to receive drug and 280 to receive placebo" 0 "Of 1,000 patients, 400 were excluded for missing data, leaving 320 to receive drug and 280 to receive placebo."
flow_case "silent: split, 320 patients with stroke and 280 stroke-free patients" 0 "Of 1,000 patients, 400 were excluded for missing data, leaving 320 patients with stroke and 280 stroke-free patients."
flow_case "silent: split, 320 patients in group 1 (group 2: 280)" 0 "Of 1,000 patients, 400 were excluded for missing data, leaving 320 patients in group 1 (group 2: 280)."
flow_case "silent: split, 320 patients in the surgery group. Medical therapy was given to 280 patients" 0 "Of 1,000 patients, 400 were excluded for missing data, leaving 320 patients in the surgery group. Medical therapy was given to 280 patients."
flow_case "silent: split, 320 patients treated surgically. Another 280 were treated conservatively" 0 "Of 1,000 patients, 400 were excluded for missing data, leaving 320 patients treated surgically. Another 280 were treated conservatively."
flow_case "a subset is no split" 1 "Of 1,200 patients, 200 were excluded for age, leaving 980 patients, of whom 20 had diabetes."
flow_case "the retrospective cohort is the study's own" 1 "Of 1,000 patients, 200 were excluded for missing data. In the retrospective cohort, 700 patients were included in the final analysis."
flow_case "the second hospital, then the second cohort" 1 "Of 1,000 patients in the second hospital, 200 were excluded for missing data. In the second cohort, 700 patients were included in the final analysis."
flow_case "a database named without its noun first" 1 "Of 1,000 patients in MIMIC-IV, 200 were excluded for missing data. In the MIMIC-IV database, 700 patients comprised the final cohort."
flow_case "a database named in a bracket first" 1 "Of 1,000 patients in a public database (MIMIC-IV), 200 were excluded for missing data. In the MIMIC IV cohort, 700 patients comprised the final cohort."
flow_case "silent: from one named database to another" 0 "Of 1,000 patients in MIMIC-IV, 200 were excluded for missing data. In the eICU database, 450 patients comprised the final cohort."
flow_case "silent: split, Placebo was used in 300 patients" 0 "Of 1,200 patients, 200 were excluded for age, leaving 700 patients receiving aspirin. Placebo was used in 300 patients."
flow_case "silent: split, Placebo was received by 300 patients" 0 "Of 1,200 patients, 200 were excluded for age, leaving 700 patients receiving aspirin. Placebo was received by 300 patients."
flow_case "silent: split, Another drug was prescribed for 300" 0 "Of 1,200 patients, 200 were excluded for age, leaving 700 patients receiving aspirin. Another drug was prescribed for 300."
flow_case "silent: split, 300 patients underwent surgery" 0 "Of 1,200 patients, 200 were excluded for age, leaving 700 patients receiving aspirin. 300 patients underwent surgery."
flow_case "silent: split, 320 stroke-free patients and 280 stroke cases" 0 "Of 1,000 patients, 400 were excluded for missing data, leaving 320 stroke-free patients and 280 stroke cases."
flow_case "silent: split, 320 women. There were 280 men" 0 "Of 1,000 patients, 400 were excluded for missing data, leaving 320 women. There were 280 men."
flow_case "silent: split, 320 patients with stroke. We also had 280 patients without stroke" 0 "Of 1,000 patients, 400 were excluded for missing data, leaving 320 patients with stroke. We also had 280 patients without stroke."
flow_case "There were 20 stroke cases during follow-up" 1 "Of 1,200 patients, 200 were excluded for age, leaving 980 patients. There were 20 stroke cases during follow-up."
flow_case "Of these, 20 patients had diabetes" 1 "Of 1,200 patients, 200 were excluded for age, leaving 980 patients. Of these, 20 patients had diabetes."
flow_case "There were 20 patients who died" 1 "Of 1,200 patients, 200 were excluded for age, leaving 980 patients. There were 20 patients who died."
flow_case "In all, 20 patients died" 1 "Of 1,200 patients, 200 were excluded for age, leaving 980 patients. In all, 20 patients died."
flow_case "silent: split, 320 cases. There were 280 controls" 0 "Of 1,000 patients, 400 were excluded for missing data, leaving 320 cases. There were 280 controls."
flow_case "silent: split, 320 men (53%). Women accounted for 280 (47%)" 0 "Of 1,000 patients, 400 were excluded for missing data, leaving 320 men (53%). Women accounted for 280 (47%)."
flow_case "silent: split, 320 responders. Non-responders numbered 280" 0 "Of 1,000 patients, 400 were excluded for missing data, leaving 320 responders. Non-responders numbered 280."
flow_case "The number of deaths was 20" 1 "Of 1,200 patients, 200 were excluded for age, leaving 980 patients. The number of deaths was 20."
flow_case "They came from 20 hospitals" 1 "Of 1,200 patients, 200 were excluded for age, leaving 980 patients. They came from 20 hospitals."
flow_case "Images were read by 20 radiologists" 1 "Of 1,200 patients, 200 were excluded for age, leaving 980 patients. Images were read by 20 radiologists."
flow_case "the dataset is named in the sentence before" 1 "The study used the MIMIC-IV database. Of 1,000 patients, 200 were excluded for missing data. In the MIMIC-IV database, 700 patients comprised the final cohort."
flow_case "silent: the sentence before names two datasets" 0 "The study used the MIMIC-IV and eICU databases. Of 1,000 patients, 200 were excluded for missing data. In the eICU database, 450 patients comprised the final cohort."
flow_case "silent: the sentence before names an external dataset too" 0 "We used our registry and an external dataset. Of 1,000 patients, 200 were excluded for missing data. In the external dataset, 450 patients comprised the final cohort."
flow_case "silent: split, 280 men who had complete data" 0 "Of 1,000 patients, 400 were excluded for missing data, leaving 320 women. There were 280 men who had complete data."
flow_case "silent: split, a sentence in between" 0 "Of 1,000 patients, 400 were excluded for missing data, leaving 320 women. All women had complete imaging. There were 280 men."
flow_case "deaths after a sentence in between" 1 "Of 1,200 patients, 200 were excluded for age, leaving 980 patients. Median follow-up was 5 years. There were 20 deaths."

# (16) A place that opens the sentence, by its label or its name, without "cohort" or "database" after it.
flow_case "silent: At Hospital B" 0 "Of 1,000 patients, 200 were excluded for missing data. At Hospital B, 450 patients comprised the final cohort."
flow_case "silent: In Center 2" 0 "Of 1,000 patients, 200 were excluded for missing data. In Center 2, 450 patients comprised the final cohort."
flow_case "silent: At the University of Tokyo" 0 "Of 1,000 patients, 200 were excluded for missing data. At the University of Tokyo, 450 patients comprised the final cohort."
flow_case "silent: from Hospital A to Hospital B" 0 "Of 1,000 patients at Hospital A, 200 were excluded for missing data. At Hospital B, 450 patients comprised the final cohort."
flow_case "Hospital B throughout" 1 "Of 1,000 patients at Hospital B, 200 were excluded for missing data. At Hospital B, 450 patients comprised the final cohort." "= 800, but final stated 450"
flow_case "Hospital B in the sentence before" 1 "The study ran at Hospital B. Of 1,000 patients, 200 were excluded for missing data. At Hospital B, 450 patients comprised the final cohort."
flow_case "At Baseline is a time" 1 "Of 1,000 patients, 200 were excluded for missing data. At Baseline, 450 patients comprised the final cohort."
flow_case "At Study Completion is a time" 1 "Of 1,000 patients, 200 were excluded for missing data. At Study Completion, 450 patients comprised the final cohort."
flow_case "a place that opens an exclusion step" 1 "Of 1,000 patients, 200 were excluded for missing data. At Hospital B, 50 were excluded for prior surgery. The final cohort comprised 700 patients."
flow_case "a place that opens another sentence" 1 "Of 1,000 patients, 200 were excluded for missing data. At Hospital B, scans were read centrally. The final cohort comprised 700 patients."
flow_case "a place inside the list of reasons" 1 "Of 1,000 patients, 200 were excluded for age at Hospital A and at Hospital B, 50 were excluded for prior surgery, leaving 700 patients."
flow_case "the one place, named two sentences before" 1 "The study ran at Hospital B. Records were searched by two readers. Of 1,000 patients, 200 were excluded for missing data. At Hospital B, 450 patients comprised the final cohort."
flow_case "all patients placed there between the counts" 1 "Of 1,000 patients, 200 were excluded for missing data. All patients were enrolled at Hospital B. At Hospital B, 450 patients comprised the final cohort." "= 800, but final stated 450"
flow_case "silent: other patients placed there between the counts" 0 "Of 1,000 patients, 200 were excluded for missing data. The validation patients were enrolled at Hospital B. At Hospital B, 450 patients comprised the final cohort."
flow_case "enrolled there, without 'all'" 1 "Of 1,000 patients, 200 were excluded for missing data. Patients were enrolled at Hospital B. At Hospital B, 450 patients comprised the final cohort."
flow_case "missing data at Hospital B" 1 "Of 1,000 patients, 200 were excluded for missing data at Hospital B. At Hospital B, 450 patients comprised the final cohort."
flow_case "the one place, named a paragraph before" 1 "Patients were recruited at Hospital B.

Of 1,000 patients, 200 were excluded for missing data. At Hospital B, 450 patients comprised the final cohort."
flow_case "the sentence with the screened count names it" 1 "Hospital A contributed 500 patients. At Hospital B, 1,000 patients were screened. Of these 1,000 patients, 200 were excluded for missing data. At Hospital B, 450 patients comprised the final cohort."
flow_case "a care setting is no other place" 1 "Of 1,000 patients, 200 were excluded for missing data. At the Follow-Up Clinic, 450 patients comprised the final cohort."
flow_case "silent: two places named two sentences before" 0 "Hospital A and Hospital B took part. Records were searched by two readers. Of 1,000 patients, 200 were excluded for missing data. At Hospital B, 450 patients comprised the final cohort."
flow_case "silent: 'hospital because' is not Hospital B" 0 "Of 1,000 patients admitted to our hospital because of stroke, 200 were excluded for missing data. At Hospital B, 450 patients comprised the final cohort."
flow_case "At Month 6 is a time" 1 "Of 1,000 patients, 200 were excluded for missing data. At Month 6, 450 patients comprised the final cohort."
flow_case "Hospital B as a reason" 1 "Of 1,000 patients, 100 were excluded for transfer to Hospital B, leaving 860 patients."

echo "fail=$fail"; [[ "$fail" -eq 0 ]] && echo "ALL PASS" || echo "FAILURES: $fail"
exit "$fail"
