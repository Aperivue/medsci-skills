#!/usr/bin/env bash
# Regression test for the duplicate-bibliography gate (manage-refs / sync-submission).
# Synthetic, PII-free fixtures: a rendered manuscript with TWO reference lists
# (a hand-typed list + a second list concatenated after the figure legends, the
# pandoc-citeproc-duplication pattern) vs a clean single-list manuscript.
# Stdlib-only (python3).
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT="$HERE/../scripts/check_reference_duplication.py"
DUP="$HERE/fixtures/refdup_text.md"
CLEAN="$HERE/fixtures/refclean_text.md"
OUT="$(mktemp -t refdup_XXXX).json"
trap 'rm -f "$OUT"' EXIT

fail=0
check() { local label="$1"; shift
    if "$@" >/dev/null 2>&1; then printf '  PASS  %s\n' "$label"
    else printf '  FAIL  %s\n' "$label"; fail=$((fail+1)); fi
}
has_verdict() { python3 -c "
import json
d=json.load(open('$OUT'))
assert any(c['verdict']=='$1' for c in d['claims']), '$1 not found'
"; }

[[ -f "$SCRIPT" ]] || { echo "ENV-ERR: script missing" >&2; exit 2; }

echo "test_reference_duplication:"

# (1) duplicated bibliography -> Major -> exit 1 under --strict
python3 "$SCRIPT" --text "$DUP" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 1 under --strict (Major present)" test "$?" -eq 1
check "JSON artifact written" test -s "$OUT"
check "DUP_REF_HEADING detected (two References headings)" has_verdict DUP_REF_HEADING
check "REF_NUMBER_RESTART detected (entry '1.' twice)"     has_verdict REF_NUMBER_RESTART
check "REF_SIGNATURE_DUP detected (whole list repeated)"   has_verdict REF_SIGNATURE_DUP

# (2) single bibliography -> exit 0, no claim
python3 "$SCRIPT" --text "$CLEAN" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 0 on single reference list" test "$?" -eq 0
check "no claims on clean fixture" bash -c "
python3 -c \"import json; d=json.load(open('$OUT')); assert not d['claims']\"
"

# (3) every entry counts: a surname with a lowercase particle ("van der ...", "de ...")
#     and a year-leading guideline entry used to fail ENTRY_RE, so a 4-entry list was
#     reported as 1 entry.
PART="$HERE/fixtures/refcount_particles.md"
python3 "$SCRIPT" --text "$PART" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 0 on a single particle/guideline list" test "$?" -eq 0
check "4-entry list with particle + year-leading entries counts 4" python3 -c "
import json; d=json.load(open('$OUT')); assert d['ref_entries']==4, d['ref_entries']
"

# (4) the same list duplicated (no second heading) -> the entries the old regex dropped
#     are what carry the restart/signature evidence, so the duplication must now be Major.
PDUP="$HERE/fixtures/refdup_particles.md"
python3 "$SCRIPT" --text "$PDUP" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 1 under --strict on a duplicated particle/guideline list" test "$?" -eq 1
check "REF_SIGNATURE_DUP on a duplicated particle/guideline list" has_verdict REF_SIGNATURE_DUP

# (5) near-miss: the same first author in different years, and different first authors in the same
#     year, are distinct papers -> silent. The same entry listed twice -> DUP_REF_ENTRY (Minor).
TMPR="$(mktemp -d)"
cat > "$TMPR/near.md" <<'EOF'
## References

1. Kim J, Lee S. Outcomes after ablation. J Test. 2019;1:1-9.
2. Kim J, Park H. Outcomes after resection. J Test. 2021;3:1-9.
3. Lee S, Kim J. Imaging follow-up. J Test. 2019;4:10-19.
4. Park H, Choi D. A third study. J Test. 2021;5:1-7.
EOF
{ cat "$TMPR/near.md"; echo '5. Kim J, Lee S. Outcomes after ablation. J Test. 2019;1:1-9.'; } > "$TMPR/twice.md"
python3 "$SCRIPT" --text "$TMPR/near.md" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "no claim on repeated surnames in different years" python3 -c "
import json; d=json.load(open('$OUT')); assert d['ref_entries']==4 and not d['claims'], d
"
python3 "$SCRIPT" --text "$TMPR/twice.md" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "exit 0 on one repeated entry (Minor)" test "$?" -eq 0
check "DUP_REF_ENTRY alone for one repeated entry" python3 -c "
import json; d=json.load(open('$OUT')); assert [c['verdict'] for c in d['claims']]==['DUP_REF_ENTRY'], d['claims']
"
# (6) three pairs of different papers whose first authors share a common surname and a year ->
#     silent; the same three papers each listed twice, in two citation styles -> still Major.
cat > "$TMPR/common.md" <<'EOF'
## References

1. Kim J, Lee S. Outcomes after thermal ablation of small tumours. J Test. 2019;1:1-9. doi:10.1000/a1
2. Kim H, Park H. Radiation dose in paediatric chest imaging. J Rad. 2019;3:1-9. doi:10.1000/b2
3. Lee S, Choi D. Deep learning triage of head examinations. J Test. 2020;5:1-7. doi:10.1000/c3
4. Lee D, Kim J. Contrast reactions in an outpatient cohort. J Test. 2020;5:8-15. doi:10.1000/d4
5. Park D, Lee S. Interval cancers after negative screening. J Test. 2021;6:1-7.
6. Park K, Kim J. Reader agreement for nodule volumetry. J Rad. 2021;6:9-17.
EOF
{ grep -E '^[0-9]' "$TMPR/common.md" | sed -n '1p;3p;5p'
  echo 'Kim, J.; Lee, S. Outcomes After Thermal Ablation of Small Tumours. Journal of Testing 2019, 1, 1-9.'
  echo 'Lee, S.; Choi, D. Deep Learning Triage of Head Examinations. Journal of Testing 2020, 5, 1-7.'
  echo 'Park, D.; Lee, S. Interval Cancers After Negative Screening. Journal of Testing 2021, 6, 1-7.'; } > "$TMPR/styles.md"
python3 "$SCRIPT" --text "$TMPR/common.md" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "no claim on six papers sharing three surname-year pairs" python3 -c "
import json; d=json.load(open('$OUT')); assert d['ref_entries']==6 and not d['claims'], d
"
python3 "$SCRIPT" --text "$TMPR/styles.md" --out "$OUT" --strict --quiet >/dev/null 2>&1
check "REF_SIGNATURE_DUP on three papers listed in two styles" python3 -c "
import json; d=json.load(open('$OUT')); assert d['ref_entries']==6 and [c['verdict'] for c in d['claims']]==['REF_SIGNATURE_DUP'], d
"
# (7) similar titles in one journal with different DOIs, or different volume and pages -> silent;
#     a short title whose journal is abbreviated in one list only -> still Major.
cat > "$TMPR/similar.md" <<'EOF'
1. Kim J. Deep learning for CT detection of liver tumours. J Test Radiol. 2019;20:101-110. doi:10.1000/a.
2. Kim H. Deep learning for MRI detection of liver metastases. J Test Radiol. 2019;20:201-210. doi:10.1000/b.
3. Lee S. Deep learning for CT detection of renal tumours. J Test Radiol. 2020;21:11-20.
4. Lee D. Deep learning for MRI detection of renal masses. J Test Radiol. 2020;22:31-40.
5. Park D. Radiomics for CT grading of liver tumours. J Test Radiol. 2021;23:51-60. doi:10.1000/c
6. Park K. Radiomics for MRI grading of liver tumours. J Test Radiol. 2021;23:71-80. doi:10.1000/d
EOF
cat > "$TMPR/short.md" <<'EOF'
1. Kim J. CT of HCC. J Vasc Interv Test. 2019;1:1-9.
2. Lee S. MRI of HCC. J Vasc Interv Test. 2020;2:1-9.
3. Park D. US of HCC. J Vasc Interv Test. 2021;3:1-9.
Kim J. CT of HCC. Journal of Vascular and Interventional Testing. 2019;1:1-9.
Lee S. MRI of HCC. Journal of Vascular and Interventional Testing. 2020;2:1-9.
Park D. US of HCC. Journal of Vascular and Interventional Testing. 2021;3:1-9.
EOF
for c in similar: short:REF_SIGNATURE_DUP; do
    python3 "$SCRIPT" --text "$TMPR/${c%%:*}.md" --out "$OUT" --quiet >/dev/null 2>&1
    check "${c%%:*} titles -> ${c##*:}(6 entries read)" python3 -c "
import json; d=json.load(open('$OUT')); assert d['ref_entries']==6 and ''.join(c['verdict'] for c in d['claims'])=='${c##*:}', d
"
done
# (8) one list repeated with its DOIs written as markdown links -> still Major
python3 - "$TMPR/doi.md" <<'EOF'
import sys
refs = [("Kim J", "Outcomes after ablation of small tumours", 2019, "10.1000/a"),
        ("Lee S", "Triage of head examinations", 2020, "10.1000/s0140-1(20)30-5"),
        ("Park D", "Interval cancers after screening", 2021, "10.1000/c")]
with open(sys.argv[1], "w") as f:
    for a, t, y, d in refs:
        f.write(f"{a}. {t}. J Test. {y};1:1-9. doi:{d}.\n")
    for a, t, y, d in refs:
        f.write(f"{a}. {t}. J Test. {y};1:1-9. [{d}](https://doi.org/{d})\n")
EOF
python3 "$SCRIPT" --text "$TMPR/doi.md" --out "$OUT" --quiet >/dev/null 2>&1
check "DOI as text and as a link -> one reference" python3 -c "
import json; d=json.load(open('$OUT')); assert d['ref_entries']==6 and any(c['verdict']=='REF_SIGNATURE_DUP' and c['severity']=='Major' for c in d['claims']), d
"
rm -rf "$TMPR"

if [[ "$fail" -eq 0 ]]; then echo "  ALL PASS"; else echo "  $fail FAILED"; fi
exit "$fail"
