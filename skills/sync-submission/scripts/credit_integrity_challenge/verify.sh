#!/usr/bin/env bash
# Deterministic verifier for the CRediT-integrity challenge card.
#
# CRediT terms are published with the paper and every co-author reads them, but nothing ties a
# term to anything. During one byline negotiation three terms were requested in sequence —
# Visualization, Methodology, Formal analysis — each unsupported by the project record; a
# fourth, Conceptualization, was entirely legitimate and had no repository artifact at all,
# because it lived in email and in a critique that drove a restructure.
#
# That asymmetry is the whole design. The taxonomy is checkable; the work behind it often is
# not. So the manuscript-only verdicts are majors, and corroboration is a prompt that can be
# answered with an attestation.
#
# The positive fixture carries four separable defects:
#   "Statistical analysis" / "Manuscript writing"  -> CREDIT_TERM_INVALID  (not the fourteen)
#   K.W., who is in no byline                      -> CREDIT_INITIALS_UNRESOLVED
#   Sam Poe, credited nowhere                      -> CREDIT_AUTHOR_UNLISTED
#   Visualization on a paper with no figures       -> CREDIT_UNCORROBORATED (prompt)
#
# The negatives are what keep it usable:
#   a correct CRediT section on a paper WITH a figure -> silent
#   a manuscript with no contributions section at all -> exit 2, asserts nothing
#   a byline it cannot resolve -> the author/initials cross-check is SKIPPED, not guessed;
#     a wrong byline would otherwise accuse every author at once
#   author ORDER and equal-contribution are never mentioned by any verdict — they are
#     negotiated, and gating them is what this deliberately does not do
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
DET="$HERE/../check_credit_integrity.py"
FIX="$HERE/fixture"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

pass=0; fail=0
ck() { if [ "$2" = "$3" ]; then printf '  PASS  %-56s exit=%s\n' "$1" "$3"; pass=$((pass+1));
       else printf '  FAIL  %-56s want=%s got=%s\n' "$1" "$2" "$3"; fail=$((fail+1)); fi; }
has() { if grep -q "$3" <<<"$2"; then ck "$1" 0 0; else ck "$1" 0 1; fi; }
hasnt() { if grep -q "$3" <<<"$2"; then ck "$1" 0 1; else ck "$1" 0 0; fi; }

echo "== positive: a taxonomy that does not describe the work =="
python3 "$DET" --manuscript "$FIX/manuscript_bad.md" --quiet >/dev/null 2>&1
ck "a defective CRediT section exits 1" 1 "$?"
OUT="$(python3 "$DET" --manuscript "$FIX/manuscript_bad.md" 2>&1)"
has "a non-CRediT term is named"             "$OUT" "CREDIT_TERM_INVALID"
has "and the right replacement is offered"   "$OUT" "closest is Formal analysis"
has "orphan initials are named"              "$OUT" "CREDIT_INITIALS_UNRESOLVED"
has "an uncredited byline author is named"   "$OUT" "CREDIT_AUTHOR_UNLISTED"
has "Visualization with no figure is queried" "$OUT" "CREDIT_UNCORROBORATED"
# a section that says "CRediT" means the fourteen, so an invalid term there is major
has "an invalid term is MAJOR when CRediT is declared" "$OUT" "major] CREDIT_TERM_INVALID"

echo "== the line this gate must never cross =="
hasnt "author order is never mentioned"      "$OUT" "[Oo]rder"
hasnt "equal contribution is never mentioned" "$OUT" "equal"

echo "== negative: a correct section on a paper that has a figure =="
python3 "$DET" --manuscript "$FIX/manuscript_good.md" --quiet >/dev/null 2>&1
ck "a correct CRediT section -> silent" 0 "$?"
OUT="$(python3 "$DET" --manuscript "$FIX/manuscript_good.md" 2>&1)"
has   "and it really did read the terms"     "$OUT" "7 CRediT term"
hasnt "with nothing invented"                "$OUT" "CREDIT_"

echo "== negative: nothing to check asserts nothing =="
cat > "$TMP/no_credit.md" <<'EOF'
# A manuscript with no contributions section

Jane Doe, Alex Roe

## Methods

Nothing here declares who did what.
EOF
python3 "$DET" --manuscript "$TMP/no_credit.md" --quiet >/dev/null 2>&1
ck "no contributions section -> skipped" 2 "$?"

echo "== an unresolvable byline is skipped, not guessed =="
# One name only: the bijection would accuse every initial in the section. It must stand down.
cat > "$TMP/thin_byline.md" <<'EOF'
# A manuscript whose byline cannot be parsed

## Author Contributions

CRediT: J.D. Conceptualization. A.R. Methodology. S.P. Supervision.
EOF
OUT="$(python3 "$DET" --manuscript "$TMP/thin_byline.md" 2>&1)"
has   "it says the cross-check was skipped"  "$OUT" "cross-check skipped"
hasnt "and accuses nobody"                   "$OUT" "CREDIT_INITIALS_UNRESOLVED"
hasnt "nor invents an unlisted author"       "$OUT" "CREDIT_AUTHOR_UNLISTED"

echo "== an optional contribution record, when the project keeps one =="
printf 'J.D.: figures/flow.png, analysis/model.R\nA.R.: analysis/model.R\n' > "$TMP/record.yaml"
OUT="$(python3 "$DET" --manuscript "$FIX/manuscript_good.md" --contribution-record "$TMP/record.yaml" 2>&1)"
has "an author absent from the record is queried" "$OUT" "S.P. is credited"
has "and only as a prompt"                        "$OUT" "minor] CREDIT_UNCORROBORATED"
# without the record that half must not run at all
OUT="$(python3 "$DET" --manuscript "$FIX/manuscript_good.md" 2>&1)"
hasnt "no record -> that half does not run"       "$OUT" "is credited in the manuscript but"

echo "== a contributions paragraph that is not a CRediT block is not graded as one =="
# Found by running this detector over 12 accepted papers. The docstring says the term check is for
# "a section that calls itself CRediT"; the code ran it on any Authors' Contributions heading and
# merely graded the result `minor` — and a minor finding still exits non-zero. So free prose fired:
# "analysis" and "writing" reported as invalid CRediT terms in papers carrying NO CRediT statement.
cat > "$TMP/prose_contrib.md" <<'EOF'
# A manuscript with a plain-prose contributions statement

Jane Doe, Alan Roe

## Author Contributions

Study design, J.D. Data collection, A.R. Statistical analysis, J.D. Manuscript writing, A.R.
Both authors approved the final version.
EOF
OUT="$(python3 "$DET" --manuscript "$TMP/prose_contrib.md" 2>&1)"
hasnt "prose is not scanned for the fourteen terms" "$OUT" "CREDIT_TERM_INVALID"

echo "== ...but a CRediT block that never says CRediT still is =="
# Three official terms is evidence enough. One is not: "Investigation", "Validation" and "Software"
# are ordinary English and turn up in prose by accident.
cat > "$TMP/unnamed_credit.md" <<'EOF'
# A manuscript using the taxonomy without naming it

Jane Doe, Alan Roe

## Author Contributions

Conceptualization, J.D.; Methodology, J.D.; Formal analysis, A.R.; Statistical analysis, A.R.
EOF
OUT="$(python3 "$DET" --manuscript "$TMP/unnamed_credit.md" 2>&1)"
has "a real CRediT block is still graded" "$OUT" "CREDIT_TERM_INVALID"

echo "== the em dash belongs inside the term, not between two of them =="
# MDPI renders the taxonomy as "Writing—original draft preparation". Without U+2014 in the term
# class the phrase was shredded at the dash and the fragment "writing" reported as invalid — twice,
# against accepted papers that had written the term correctly for their publisher.
cat > "$TMP/mdpi.md" <<'EOF'
# A manuscript in MDPI house style

Jane Doe, Alan Roe

## Author Contributions

Conceptualization, J.D. and A.R.; methodology, J.D.; investigation, A.R.;
writing—original draft preparation, J.D.; writing—review and editing, A.R.
EOF
OUT="$(python3 "$DET" --manuscript "$TMP/mdpi.md" 2>&1)"
hasnt "MDPI's em-dash rendering is the official term" "$OUT" "CREDIT_TERM_INVALID"

echo "== two spellings of the same initials do not tell two authors apart =="
initials_case() {  # byline, contributions
  printf '# T\n\n%s\n\n## Author Contributions\n\n%s\n' "$1" "$2" > "$TMP/initials.md"
  OUT="$(python3 "$DET" --manuscript "$TMP/initials.md" 2>&1)"
}
initials_case "Jane Roe, John Roe" "J.R. designed the study. J.R wrote the draft."
has   "J.R. and J.R for two authors"             "$OUT" "CREDIT_INITIALS_UNRESOLVED"
initials_case "Jane Roe, John Roe" "J.R. designed the study. J. R. wrote the draft."
has   "J.R. and J. R. for two authors"           "$OUT" "CREDIT_INITIALS_UNRESOLVED"
initials_case "Jane Roe, John Roe" "Ja.R. designed the study. Jo.R. wrote the draft."
hasnt "a letter more tells them apart"           "$OUT" "CREDIT_INITIALS_UNRESOLVED"
initials_case "Anna Bergmann, Alan Beyer" "A.B. designed the study. A.Be. wrote the draft."
hasnt "a letter more in one of the two forms"    "$OUT" "CREDIT_INITIALS_UNRESOLVED"
initials_case "Ji-Hoon Kim, Jihoon Kim" "J.-H.K. designed the study. J.H.K. wrote the draft."
hasnt "a hyphen that only one of them has"       "$OUT" "CREDIT_INITIALS_UNRESOLVED"
initials_case "Jane Roe, Alan Doe" "J.R. designed the study. J.R and A.D. wrote the draft."
hasnt "two spellings for one author"             "$OUT" "CREDIT_INITIALS_UNRESOLVED"

echo "== a second family name left out =="
initials_case "Maria Jose Garcia Lopez, Alan Doe" "M.J.G. designed the study. A.D. wrote the draft."
hasnt "M.J.G. for Maria Jose Garcia Lopez"       "$OUT" "CREDIT_INITIALS_UNRESOLVED"
hasnt "  and she is credited"                    "$OUT" "CREDIT_AUTHOR_UNLISTED"
initials_case "María-José García López, Alan Doe" "M.-J.G. designed the study. A.D. wrote the draft."
hasnt "M.-J.G. with a hyphen and accents"        "$OUT" "CREDIT_INITIALS_UNRESOLVED"
initials_case "Maria Jose Garcia Lopez, Alan Doe" "M.J.T. designed the study. A.D. wrote the draft."
has   "M.J.T. is still nobody"                   "$OUT" "CREDIT_INITIALS_UNRESOLVED"
initials_case "Mary Jane Grace Turner, Alan Doe" "M.J.G. designed the study. A.D. wrote the draft."
has   "M.J.G. for Mary Jane Grace Turner"        "$OUT" "CREDIT_INITIALS_UNRESOLVED"
initials_case "Mary Jane Grace Tanaka, Alan Doe" "M.J.G. designed the study. A.D. wrote the draft."
has   "M.J.G. for Mary Jane Grace Tanaka"        "$OUT" "CREDIT_INITIALS_UNRESOLVED"
initials_case "Nguyen Thi Mai Hoa, Alan Doe" "N.T.M. designed the study. A.D. wrote the draft."
has   "N.T.M. for Nguyen Thi Mai Hoa"            "$OUT" "CREDIT_INITIALS_UNRESOLVED"
initials_case "Maria Jose Garcia Lopez, Mark John Green" "M.J.G. designed the study. M.J.G.L. wrote the draft."
hasnt "the author who fits better keeps M.J.G."  "$OUT" "CREDIT_"

echo "== initials without points =="
initials_case "Jane Roe, Alan Doe, Maria Silva" "JR and AD designed the study. MS wrote the draft."
hasnt "JR, AD and MS are the three authors" "$OUT" "CREDIT_"
has   "  and they were compared" "$OUT" "^OK"
initials_case "Jane Roe, Alan Doe, Maria Silva" "JR and AD designed the study. BQ wrote the draft."
has   "BQ is nobody" "$OUT" "CREDIT_INITIALS_UNRESOLVED"
has   "  and Maria Silva is not credited" "$OUT" "Maria Silva"
initials_case "Jane Roe, Alan Doe" "JR and AD read the CT and MRI images."
hasnt "CT and MRI are not initials" "$OUT" "CREDIT_"
initials_case "Emma van der Gaag, Alan Doe" "EvdG: design; AD: draft."
hasnt "EvdG with its particles" "$OUT" "CREDIT_"
initials_case "Yajuan Liu, Yiwei Li, Alan Doe" "YL1 and AD designed the study. YL2 wrote the draft."
hasnt "YL1 and YL2 are two authors" "$OUT" "CREDIT_"
initials_case "Yajuan Liu, Yiwei Li, Alan Doe" "YL and AD designed the study."
has   "YL alone could be either" "$OUT" "CREDIT_INITIALS_UNRESOLVED"
initials_case "Jane Roe, Alan Doe, Maria Silva" "Design: JR AD MS; draft: JR"
hasnt "a list with spaces only" "$OUT" "CREDIT_"
initials_case "Jane Roe, Alan Doe, Maria Silva" "JR: design, review and editing.AD: draft.MS: review."
hasnt "no space after the full stop" "$OUT" "CREDIT_"
initials_case "Sofia K. Forslund-Startceva, Alan Doe" "SKF and AD designed the study."
hasnt "one letter for a family name with a hyphen" "$OUT" "CREDIT_"
initials_case "John Smith, Jane Smith-Jones" "JS designed the study. JSJ wrote the draft."
hasnt "  JS stays John Smith beside her" "$OUT" "CREDIT_"
initials_case "Jane Roe, Alan Doe, Maria Silva" "JR designed the study, AD collected the data and MS wrote the paper."
hasnt "in running text, 1" "$OUT" "CREDIT_"
initials_case "Jane Roe, Alan Doe, Maria Silva" "JR and MS drafted the paper and AD revised it."
hasnt "in running text, 2" "$OUT" "CREDIT_"
initials_case "Jane Roe, Alan Doe, Maria Silva" "JR designed the study and AD collected MRI data. PET was read by MS."
hasnt "in running text, 3" "$OUT" "CREDIT_"
initials_case "Jane Roe, Alan Doe, Maria Silva" "JR*, AD*: design; MS: draft"
hasnt "in running text, 4" "$OUT" "CREDIT_"
initials_case "Jane Roe, Alan Doe, Maria Silva" "JR and AD had access to REDCap. MS used MATLAB. NHS provided data. NRF funded it."
hasnt "in running text, 5" "$OUT" "CREDIT_"
initials_case "Jane Roe, Alan Doe, Maria Silva" "Conceptualization: JR, AD. Supervision: XY. Validation: MS."
has   "XY after a term and a colon is nobody" "$OUT" '"XY" in the contributions'
initials_case "Jane Roe, Alan Doe, Maria Silva" "Conceptualization, JR and AD; methodology, XY; validation, MS."
has   "XY after a term and a comma is nobody" "$OUT" '"XY" in the contributions'
initials_case "Jane Roe, Alan Doe, Maria Silva" "Design (JR, AD), drafting (XY) and review (MS)."
has   "XY in brackets is nobody" "$OUT" '"XY" in the contributions'
initials_case "Jane Roe, Alan Doe, Maria Silva" "JR and AD designed the study, XY collected the data, and MS wrote the draft."
has   "XY after a comma, before the work, is nobody" "$OUT" '"XY" in the contributions'
initials_case "Jane Roe, Alan Doe, Maria Silva" "JR and AD designed the study, MS wrote it, and XY drafted the figures."
has   "XY after and, before the work, is nobody" "$OUT" '"XY" in the contributions'
initials_case "Jane Roe, Alan Doe, Maria Silva" "JR and AD performed PCR and IHC, MS drafted. Expression was confirmed by PCR."
hasnt "PCR is not a contributor" "$OUT" "CREDIT_"
initials_case "Jane Roe, Alan Doe, Maria Silva" "JR and AD designed the study. MS drafted. GSK provided the drug. QZX funded the study."
hasnt "a company is not a contributor" "$OUT" "CREDIT_"
printf '# T\n\nJane Roe, Alan Doe\n\n## Contributors\n\nThe ABC Study Group: P. Black.\n\n## Author contributions\n\nJ.R. and A.D. designed. B.Q. wrote.\n' > "$TMP/two.md"
has   "Author contributions goes before a list of Contributors" "$(python3 "$DET" --manuscript "$TMP/two.md" 2>&1)" '"B.Q." in the contributions'
initials_case "Maria Silva, Maximilian Schmidt, Alan Doe" "M.S. (Maximilian Schmidt): Conceptualization. A.D.: Investigation."
has   "a name beside M.S. credits only him"      "$OUT" "Maria Silva (M.S.) is in the byline"
hasnt "  and M.S. is settled"                    "$OUT" "CREDIT_INITIALS_UNRESOLVED"
initials_case "Maria Silva, Maximilian Schmidt" "M.S. (Maximilian Schmidt): design. M.S. (Maria Silva): draft."
hasnt "M.S. with each of the two names"          "$OUT" "CREDIT_"
for s in "contributed to final approval of the manuscript" "contributed to the approval of the submitted work" "participated in reading and approving the manuscript" "did not contribute to the study" "didn't participate in data collection" "made no contribution to the design"; do
  initials_case "Jane Roe, Alan Doe, Maria Silva" "J.R. and A.D. designed the study. All other authors $s."
  has "all other authors $s: not a contribution" "$OUT" "Maria Silva (M.S.) is in the byline"
done
for s in "contributed to critical revision and final approval of the manuscript" "contributed to final approval and data collection" "contributed equally" "contributed to data collection and did not receive payment"; do
  initials_case "Jane Roe, Alan Doe, Maria Silva" "J.R. and A.D. designed the study. All other authors $s."
  hasnt "all other authors $s" "$OUT" "CREDIT_"
done
initials_case "Mustafa Seyyar, Mustafa Şahbazlar" "M.S. (Mustafa Seyyar): design. M.Ş.: draft."
hasnt "M.Ş. beside a named M.S."                 "$OUT" "CREDIT_"
initials_case "Ji-Hoon Kim, Jihoon Kim" "J-HK: Conceptualization. JHK: Investigation."
hasnt "a hyphen tells J-HK from JHK"             "$OUT" "CREDIT_"
initials_case "Sook-hyun Roe, Alan Doe" "S-hR: design. AD: draft."
hasnt "S-hR for Sook-hyun Roe"                   "$OUT" "CREDIT_"
echo "== names written out =="
initials_case "Dan Roe, Alan Doe" "Daniel Roe: design. Alan Doe: draft."
hasnt "Daniel for Dan" "$OUT" "CREDIT_"
initials_case "Jan Robert Roe, Alan Doe" "Roe Jan: design. Alan Doe: draft."
hasnt "the family name first" "$OUT" "CREDIT_"
initials_case "Jane Roe, Alan Doe, Maria Silva" "JR and AD designed the study. All other authors provided critical revision."
hasnt "all other authors revised it" "$OUT" "CREDIT_"
initials_case "Jane Roe, Alan Doe, Maria Silva" "JR and AD designed the study. All other authors approved the manuscript."
has   "all other authors only approved it" "$OUT" "CREDIT_AUTHOR_UNLISTED"
initials_case "Le-le Roe, Alan Doe, Luiz Vinicius de Alcantara Sousa" "Lele Roe: design; Alan Doe: draft. Luiz Vinicius: review."
hasnt "a hyphen, and a long name cut short"      "$OUT" "CREDIT_"
initials_case "Isabel del-Cura-Gonzalez, Alan Doe" "IDCG and AD designed the study."
hasnt "a family name that starts small"          "$OUT" "CREDIT_"
echo "== short forms that tell authors apart =="
initials_case "Hisato Yoshida, Hitoshi Yoshimura, Jane Roe" "HYoshid and JR designed the study. HYoshim drafted."
hasnt "HYoshid and HYoshim"                      "$OUT" "CREDIT_"
initials_case "Jiantao Wang, Jun Wang, Jane Roe" "JianW, JunW and JR enrolled patients."
hasnt "JianW beside JunW"                        "$OUT" "CREDIT_"
initials_case "Guligeina Abudu, Guzhanuer Abuli, Jane Roe" "GulAbud: design. JR and RJ: draft."
has   "GulAbud is not Guzhanuer Abuli"           "$OUT" "Guzhanuer Abuli (G.A.) is in the byline"
hasnt "  and it is Guligeina Abudu"              "$OUT" "Guligeina Abudu (G.A.) is in the byline"
initials_case "Hannah Norman–Bruce, Alan Doe" "HNB and AD designed the study."
hasnt "a family name with an en dash"            "$OUT" "CREDIT_"
initials_case "Hisato Yoshida, Jane Roe, Alan Doe" "HYoshid and JR designed the study. HYoshim and AD collected the data."
has   "HYoshim is nobody in this byline"        "$OUT" "\"HYoshim\" in the contributions section matches no author"
initials_case "Jian Wang, Jun Wang, Jane Roe" "JianW and JR designed the study. JunW and JianX wrote the code on GitHub."
has   "JianX is nobody in this byline"          "$OUT" "\"JianX\" in the contributions section matches no author"
hasnt "  and GitHub is no author entry"         "$OUT" "GitHub"
initials_case "Xiao Wang, Jane Roe, Alan Torres" "Xiao Wang (XiaoW), J.R. and A.T. designed the study. A.T. implemented the model in PyTorch. TorchVision was used by J.R. and A.T."
hasnt "PyTorch is not Alan Torres"              "$OUT" "CREDIT_"
while IFS='|' read -r who what; do
  initials_case "Yun Shen, Hong Zhang, $who" "$what"
  hasnt "a tool name: $who"                     "$OUT" "CREDIT_"
done <<'EOL'
Carla Mancini|YShen and HZhang designed the study. RevMan analyses were run by CMancini.
Luis Medina|YShen, HZhang and LMedina designed the review. PubMed and Embase were searched by YShen.
Deepak Sharma|YShen, HZhang and DSharma designed the study. DeepL and Grammarly were used for language editing.
EOL
initials_case "Lucas de Oliveira Santos, Jian Wang, Jane Roe" "LucasO, JianW and JaneR designed the study."
hasnt "LucasO is Lucas de Oliveira Santos"      "$OUT" "CREDIT_"
initials_case "Eva van der Berg, Jian Wang, Jun Wang" "EvaV and JianW designed the study. JunW drafted."
hasnt "EvaV is Eva van der Berg"                "$OUT" "CREDIT_"
initials_case "Deepak Lal, Jane Roe, Alan Doe" "J.R. and A.D. designed the study. The text was translated with DeepL."
has   "DeepL is not Deepak Lal"                 "$OUT" "Deepak Lal (D.L.) is in the byline"
initials_case "Hisato Yoshida, Jane Roe, Alan Doe" "Design: HYoshid, JR. Data were collected by AD and HYoshim."
has   "HYoshim after by"                        "$OUT" "\"HYoshim\" in the contributions section matches no author"
initials_case "Jane Roe, Mary Ann Smith, Alan Doe" "JR: design. MA: data. AD: draft."
has   "MA may be somebody who left the byline"  "$OUT" "CREDIT_INITIALS_UNRESOLVED"
echo "== nothing compared is not OK =="
initials_case "Jane Roe, Alan Doe" "Both of us did the work."
hasnt "no OK for a section that names nobody" "$OUT" "^OK"
has   "  it says so" "$OUT" "NOT ASSESSED"
python3 "$DET" --manuscript "$TMP/initials.md" >/dev/null 2>&1; ck "  and exits 2" 2 "$?"
printf '# T\n\nJane Roe, Alan Doe\n\n## Contributors\n\nJR designed the study. AD and BQ wrote the draft.\n' > "$TMP/c.md"
has   "a Contributors heading is read" "$(python3 "$DET" --manuscript "$TMP/c.md" 2>&1)" "CREDIT_INITIALS_UNRESOLVED"

echo "== the artifact names its own author =="
python3 "$DET" --manuscript "$FIX/manuscript_bad.md" --out "$TMP/r.json" >/dev/null 2>&1
has "qc JSON carries the detector key" "$(cat "$TMP/r.json")" '"detector": "check_credit_integrity"'

echo
printf 'credit-integrity challenge: %d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ] || exit 1
