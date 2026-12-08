#!/usr/bin/env bash
# Regression test for skills/revise/scripts/check_response_claims.py — the
# response-letter <-> revised-manuscript verification gate. Confirms an anchored
# claim absent from the body fails under --strict, a present one passes, and the
# false-positive guards (vague claims, reviewer blockquotes) do not fire.
set -u

REPO_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
V="$REPO_ROOT/skills/revise/scripts/check_response_claims.py"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

pass=0
fail=0
ck() {
  local label="$1" expected="$2" actual="$3"
  if [ "$expected" = "$actual" ]; then
    printf '  PASS  %-52s exit=%s\n' "$label" "$actual"
    pass=$((pass + 1))
  else
    printf '  FAIL  %-52s expected=%s actual=%s\n' "$label" "$expected" "$actual"
    fail=$((fail + 1))
  fi
}

# --- manuscript that DOES contain the added sentence + citation ---
cat > "$TMP/body_good.md" <<'MD'
## Methods
Diabetes was defined by a fasting glucose of at least 126 mg/dL or medication use.

## Discussion
Dosing errors are a recognized hazard in this setting, as Tariq et al. [15] reported.
MD

# --- manuscript that is MISSING both ---
cat > "$TMP/body_bad.md" <<'MD'
## Methods
Baseline characteristics were summarized descriptively.

## Discussion
The findings are consistent with prior work.
MD

# --- response letter with an anchored quote claim + a citation claim ---
cat > "$TMP/response.md" <<'MD'
**Comment 1.**
> The Methods do not define diabetes.

**Response 1.** Thank you. We added the sentence "Diabetes was defined by a fasting glucose of at least 126 mg/dL or medication use." to the Methods.

**Comment 2.**
> Please acknowledge dosing-error risk.

**Response 2.** We now cite Tariq et al. [15] in the Discussion.
MD

# --- response with only a VAGUE claim (no quote, no citation) ---
cat > "$TMP/response_vague.md" <<'MD'
**Response.** We clarified the Methods and revised the Introduction for readability.
MD

# --- response whose ONLY unverifiable quote is inside a reviewer blockquote ---
cat > "$TMP/response_reviewerquote.md" <<'MD'
**Comment 1.**
> The authors claim "a mortality reduction of ninety percent" without support.

**Response 1.** We have tempered this statement and now report the observed range only.
MD

# 1) anchored claims absent from body -> exit 1 (--strict)
python3 "$V" --response "$TMP/response.md" --manuscript "$TMP/body_bad.md" --strict > /dev/null 2>&1
ck "missing added quote + citation fails (--strict)" 1 "$?"

# 2) same claims present in body -> exit 0
python3 "$V" --response "$TMP/response.md" --manuscript "$TMP/body_good.md" --strict > /dev/null 2>&1
ck "verified quote + citation passes (--strict)" 0 "$?"

# 3) vague claim (no anchor) -> not flagged, exit 0
python3 "$V" --response "$TMP/response_vague.md" --manuscript "$TMP/body_bad.md" --strict > /dev/null 2>&1
ck "vague unanchored claim not flagged" 0 "$?"

# 4) reviewer-blockquote quote (not an author addition) -> not flagged, exit 0
python3 "$V" --response "$TMP/response_reviewerquote.md" --manuscript "$TMP/body_bad.md" --strict > /dev/null 2>&1
ck "reviewer blockquote quote not flagged" 0 "$?"

# 5) drift reported but tolerated without --strict -> exit 0
python3 "$V" --response "$TMP/response.md" --manuscript "$TMP/body_bad.md" > /dev/null 2>&1
ck "drift tolerated without --strict" 0 "$?"

# 6) the flagged verdicts are the expected two
OUT="$(python3 "$V" --response "$TMP/response.md" --manuscript "$TMP/body_bad.md" 2>&1)"
echo "$OUT" | grep -q RESPONSE_QUOTE_UNVERIFIED && echo "$OUT" | grep -q RESPONSE_CITATION_UNVERIFIED
ck "both expected verdicts present" 0 "$?"

# --- extraction tolerance: a CORRECT quote must survive a dirty extraction ---------------
# Each manuscript below really does contain the claimed sentence; the variants are what an
# extractor emits, not what the author wrote. A contiguous substring test calls every one of
# them "absent" — the false-positive class that once nearly had accurate quotes deleted.
cat > "$TMP/resp_quote.md" <<'MD'
**Response 1.** We added the sentence "learners form independent assessments before seeing AI output" to the Discussion.
MD

# (a) two-column PDF: a reference line bled into the middle of the sentence
cat > "$TMP/body_bleed.md" <<'MD'
## Discussion
We note that learners form independent civile. Rev Med Suisse 2019;15:1122. assessments before seeing AI output.
MD
# (b) line-numbered supplement PDF: line numbers sit inside the sentence
cat > "$TMP/body_linenum.md" <<'MD'
## Discussion
86 We note that learners form 87 independent assessments 88 before seeing AI output.
MD
# (c) a superscript / footnote marker landed mid-clause
cat > "$TMP/body_supersc.md" <<'MD'
## Discussion
learners form independent 3 assessments before seeing AI output
MD
# (d) hyphenation across a line break split one word in two
cat > "$TMP/body_hyphen.md" <<'MD'
## Discussion
learners form independent assess-
ments before seeing AI output
MD

for variant in bleed linenum supersc hyphen; do
  python3 "$V" --response "$TMP/resp_quote.md" --manuscript "$TMP/body_$variant.md" --strict > /dev/null 2>&1
  ck "dirty extraction ($variant) is not drift (--strict)" 0 "$?"
done

# the interleaved variants must SAY so (unresolved), not pass silently
for variant in bleed linenum supersc; do
  python3 "$V" --response "$TMP/resp_quote.md" --manuscript "$TMP/body_$variant.md" 2>&1 \
    | grep -q RESPONSE_QUOTE_UNRESOLVED
  ck "dirty extraction ($variant) reports UNRESOLVED" 0 "$?"
done

# the hyphen split is repaired outright -> no finding at all
python3 "$V" --response "$TMP/resp_quote.md" --manuscript "$TMP/body_hyphen.md" 2>&1 \
  | grep -q RESPONSE_QUOTE
ck "line-break hyphenation repaired (no finding)" 1 "$?"

# PRECISION GUARD: tolerance must not excuse a genuine miss. The words below appear in
# order but scattered a paragraph apart — that is not the claimed sentence.
{
  echo "## Discussion"
  echo "Some learners were enrolled."
  for _ in $(seq 1 12); do echo "The study reported outcomes across sites and years."; done
  echo "We form working groups."
  for _ in $(seq 1 12); do echo "The study reported outcomes across sites and years."; done
  echo "An independent committee met."
  for _ in $(seq 1 12); do echo "The study reported outcomes across sites and years."; done
  echo "Their assessments were filed before seeing AI output."
} > "$TMP/body_scattered.md"
python3 "$V" --response "$TMP/resp_quote.md" --manuscript "$TMP/body_scattered.md" --strict > /dev/null 2>&1
ck "scattered words are still MAJOR drift (--strict)" 1 "$?"

# --- a long quote is checked whole, not dropped at the window edge ----------------------
# The quote below opens right after its claim verb but closes ~440 chars later. Reading a
# fixed 320-char window lost the closing mark, so the quote was never checked at all and a
# stale response passed --strict. Synthetic text only.
LONG_Q="Participants were enrolled consecutively at three synthetic sites between two fixed calendar dates, and every enrolled participant contributed exactly one baseline examination, one follow-up examination at a prespecified interval, and one adjudicated outcome record, so that no participant could contribute more than one observation to any analysis and the unit of analysis was the participant throughout the study rather than the examination"
printf '**Response 3.** We added the sentence "%s." to the Methods.\n' "$LONG_Q" > "$TMP/resp_long.md"
printf '## Methods\nBaseline characteristics were summarized descriptively.\n' > "$TMP/body_long_absent.md"
printf '## Methods\n%s.\n' "$LONG_Q" > "$TMP/body_long_present.md"
python3 "$V" --response "$TMP/resp_long.md" --manuscript "$TMP/body_long_absent.md" --strict > /dev/null 2>&1
ck "long quote absent from body fails (--strict)" 1 "$?"
python3 "$V" --response "$TMP/resp_long.md" --manuscript "$TMP/body_long_present.md" --strict > /dev/null 2>&1
ck "long quote present in body passes (--strict)" 0 "$?"

# --- "Changes to text:" labels anchor their quote --------------------------------------
# Many letters give the new text under a label instead of an edit verb. Without the label
# as an anchor, no claim verb was seen and the quoted text was never checked.
cat > "$TMP/resp_changes.md" <<'MD'
**Response 4.** We agree with the reviewer.

Changes to text: "The index test was interpreted without knowledge of the reference standard." (Methods, page 5)

**Response 5.** Thank you for this suggestion.

Changes to Text (page 7, lines 3-4): "Readers were blinded to all clinical information other than the examination date."
MD
printf '## Methods\nBaseline characteristics were summarized descriptively.\n' > "$TMP/body_changes_absent.md"
printf '## Methods\nThe index test was interpreted without knowledge of the reference standard. Readers were blinded to all clinical information other than the examination date.\n' > "$TMP/body_changes_present.md"
python3 "$V" --response "$TMP/resp_changes.md" --manuscript "$TMP/body_changes_absent.md" --strict > /dev/null 2>&1
ck "'Changes to text:' quote absent fails (--strict)" 1 "$?"
N_UNVER="$(python3 "$V" --response "$TMP/resp_changes.md" --manuscript "$TMP/body_changes_absent.md" 2>&1 | grep -c RESPONSE_QUOTE_UNVERIFIED)"
ck "both labelled quotes (text: / Text (page..):) checked" 2 "$N_UNVER"
python3 "$V" --response "$TMP/resp_changes.md" --manuscript "$TMP/body_changes_present.md" --strict > /dev/null 2>&1
ck "'Changes to text:' quote present passes (--strict)" 0 "$?"

# an apostrophe inside a quote does not end it: the checked text is the whole sentence
cat > "$TMP/resp_apos.md" <<'MD'
**Response 6.** The sentence now reads "the model's threshold was fixed before the test set was opened".
MD
printf '## Methods\nThe model'"'"'s threshold was fixed before the test set was opened.\n' > "$TMP/body_apos.md"
python3 "$V" --response "$TMP/resp_apos.md" --manuscript "$TMP/body_apos.md" --strict > /dev/null 2>&1
ck "apostrophe inside a double-quoted quote is not its end" 0 "$?"
# ...and the words BEFORE the apostrophe are checked too. Cutting the quote at the
# apostrophe checked only "s threshold was fixed ...", which a different sentence
# ("Each reader's threshold ...") also contains, so the claim looked verified.
printf '## Methods\nEach reader'"'"'s threshold was fixed before the test set was opened.\n' > "$TMP/body_apos_other.md"
python3 "$V" --response "$TMP/resp_apos.md" --manuscript "$TMP/body_apos_other.md" 2>&1 | grep -q RESPONSE_QUOTE
ck "a different subject before the apostrophe is not verified" 0 "$?"

# --- quote content is not compared (SKILL.md Known limits) -----------------------------
# The tolerant matcher grades a quote that differs from the body by one number ("0.92" vs
# "0.87") or by a negator as minor UNRESOLVED, and --strict passes. Pinned here so a change to
# that grading is deliberate; the controls below must stay clear whatever is done about it.
# Synthetic text only.
printf '**Response 7.** The sentence now reads "the sensitivity of the model was 0.92 in the external test set".\n' > "$TMP/resp_num.md"
printf '## Results\nThe sensitivity of the model was 0.87 in the external test set.\n' > "$TMP/body_num_changed.md"
python3 "$V" --response "$TMP/resp_num.md" --manuscript "$TMP/body_num_changed.md" --strict > /dev/null 2>&1
ck "known limit: quoted number changed stays minor (exit 0)" 0 "$?"
python3 "$V" --response "$TMP/resp_num.md" --manuscript "$TMP/body_num_changed.md" 2>&1 | grep -q RESPONSE_QUOTE_UNRESOLVED
ck "known limit: quoted number changed reports UNRESOLVED" 0 "$?"
# control: same number, proof line numbers wedged in -> still extraction damage, not drift
printf '## Results\n41 The sensitivity of the model 42 was 0.92 in the external test set.\n' > "$TMP/body_num_linenum.md"
python3 "$V" --response "$TMP/resp_num.md" --manuscript "$TMP/body_num_linenum.md" --strict > /dev/null 2>&1
ck "same number + line numbers is not drift (--strict)" 0 "$?"

printf '**Response 8.** We added the sentence "age was associated with mortality in the adjusted model".\n' > "$TMP/resp_neg_add.md"
printf '## Results\nAge was not associated with mortality in the adjusted model.\n' > "$TMP/body_neg_add.md"
# known limit: a negation added or dropped is not compared; it stays minor UNRESOLVED
python3 "$V" --response "$TMP/resp_neg_add.md" --manuscript "$TMP/body_neg_add.md" --strict > /dev/null 2>&1
ck "known limit: negation added stays minor (exit 0)" 0 "$?"
python3 "$V" --response "$TMP/resp_neg_add.md" --manuscript "$TMP/body_neg_add.md" 2>&1 | grep -q RESPONSE_QUOTE_UNRESOLVED
ck "known limit: negation added reports UNRESOLVED" 0 "$?"
printf '**Response 9.** We added the sentence "age was not associated with mortality in the adjusted model".\n' > "$TMP/resp_neg_drop.md"
printf '## Results\nAge was associated with mortality in the adjusted model.\n' > "$TMP/body_neg_drop.md"
python3 "$V" --response "$TMP/resp_neg_drop.md" --manuscript "$TMP/body_neg_drop.md" --strict > /dev/null 2>&1
ck "known limit: negation dropped stays minor (exit 0)" 0 "$?"
python3 "$V" --response "$TMP/resp_neg_drop.md" --manuscript "$TMP/body_neg_drop.md" 2>&1 | grep -q RESPONSE_QUOTE_UNRESOLVED
ck "known limit: negation dropped reports UNRESOLVED" 0 "$?"
# control: the negated sentence is present as quoted -> passes
python3 "$V" --response "$TMP/resp_neg_drop.md" --manuscript "$TMP/body_neg_add.md" --strict > /dev/null 2>&1
ck "negated quote present as quoted passes (--strict)" 0 "$?"
# control: a bled reference line that happens to contain "not" is still extraction debris
printf '## Results\nAge was associated with civile. Why age is not enough. Rev Med Suisse 2019;15:1122. mortality in the adjusted model.\n' > "$TMP/body_neg_bleed.md"
python3 "$V" --response "$TMP/resp_neg_add.md" --manuscript "$TMP/body_neg_bleed.md" --strict > /dev/null 2>&1
ck "bled reference line containing 'not' is not drift" 0 "$?"

# control: an EARLIER contrast sentence holding a negator is not part of the quote (reviewer
# counterexample against the removed negation comparison; main cleared it as minor).
printf '**Response 14.** We added the sentence "accuracy was high in the test set of the external cohort".\n' > "$TMP/resp_contrast.md"
printf '## Results\nAccuracy was not high in the training set. Accuracy was 112 high in the test set of the external cohort.\n' > "$TMP/body_contrast.md"
python3 "$V" --response "$TMP/resp_contrast.md" --manuscript "$TMP/body_contrast.md" --strict > /dev/null 2>&1
ck "negator in an earlier contrast sentence is not drift" 0 "$?"
python3 "$V" --response "$TMP/resp_contrast.md" --manuscript "$TMP/body_contrast.md" 2>&1 | grep -q RESPONSE_QUOTE_UNVERIFIED
ck "earlier contrast sentence reports no UNVERIFIED" 1 "$?"
# known limit: a body whose only matching sentence is negated is minor, not major
printf '## Results\nAccuracy was not high in the test set of the external cohort.\n' > "$TMP/body_contrast_neg.md"
python3 "$V" --response "$TMP/resp_contrast.md" --manuscript "$TMP/body_contrast_neg.md" 2>&1 | grep -q RESPONSE_QUOTE_UNRESOLVED
ck "known limit: negated test-set sentence is UNRESOLVED" 0 "$?"

# controls: a number written differently, or with a superscript reference glued on in
# extraction, is the same number.
printf '**Response 15.** The sentence now reads "the difference between the two arms was significant with P < 0.001 in the adjusted model".\n' > "$TMP/resp_p.md"
printf '## Results\nThe difference between the two arms was significant with P < .001 in the adjusted 57 model.\n' > "$TMP/body_p.md"
python3 "$V" --response "$TMP/resp_p.md" --manuscript "$TMP/body_p.md" --strict > /dev/null 2>&1
ck "'P < 0.001' vs 'P < .001' is not drift (--strict)" 0 "$?"
printf '**Response 16.** We added "a total of 1234 patients were enrolled at the three participating centres".\n' > "$TMP/resp_thou.md"
printf '## Methods\nA total of 1,234 patients were enrolled at the three 88 participating centres.\n' > "$TMP/body_thou.md"
python3 "$V" --response "$TMP/resp_thou.md" --manuscript "$TMP/body_thou.md" --strict > /dev/null 2>&1
ck "'1234' vs '1,234' is not drift (--strict)" 0 "$?"
printf '**Response 17.** We added "the guideline was last updated in 2019 by the international working group".\n' > "$TMP/resp_sup.md"
printf '## Discussion\nThe guideline was last updated in 2019\xc2\xb2\xc2\xb3 by the international 64 working group.\n' > "$TMP/body_sup.md"
python3 "$V" --response "$TMP/resp_sup.md" --manuscript "$TMP/body_sup.md" --strict > /dev/null 2>&1
ck "superscript reference glued to '2019' is not drift" 0 "$?"

# controls: a negation on BOTH sides, spelled differently, cancels.
printf '**Response 18.** We added "the model cannot be applied to paediatric patients in this setting".\n' > "$TMP/resp_cannot.md"
printf '## Discussion\nThe model can not be applied to paediatric patients in this setting.\n' > "$TMP/body_cannot.md"
python3 "$V" --response "$TMP/resp_cannot.md" --manuscript "$TMP/body_cannot.md" 2>&1 | grep -q RESPONSE_QUOTE_UNVERIFIED
ck "'cannot' vs 'can not' is not a one-sided negation" 1 "$?"
printf '**Response 19.** We added "the association isn'"'"'t explained by age or sex in the cohort".\n' > "$TMP/resp_isnt.md"
printf '## Discussion\nThe association is not explained by age or sex in the cohort.\n' > "$TMP/body_isnt.md"
python3 "$V" --response "$TMP/resp_isnt.md" --manuscript "$TMP/body_isnt.md" 2>&1 | grep -q RESPONSE_QUOTE_UNVERIFIED
ck "\"isn't\" vs 'is not' is not a one-sided negation" 1 "$?"

# --- number formats: the same value in two journal styles is not a change ---------------
# Reviewer counterexamples against a number comparison: these must stay clear.
# Lancet mid-dot decimal (U+00B7), and the bullet operator (U+2219) used the same way.
printf '## Results\nThe sensitivity of the model was 0\xc2\xb792 in the external test set.\n' > "$TMP/body_middot.md"
python3 "$V" --response "$TMP/resp_num.md" --manuscript "$TMP/body_middot.md" --strict > /dev/null 2>&1
ck "mid-dot '0\xc2\xb792' vs '0.92' is not drift (--strict)" 0 "$?"
printf '## Results\nThe sensitivity of the model was 0\xe2\x88\x9992 in the external test set.\n' > "$TMP/body_bulletop.md"
python3 "$V" --response "$TMP/resp_num.md" --manuscript "$TMP/body_bulletop.md" --strict > /dev/null 2>&1
ck "U+2219 '0.92' is not drift (--strict)" 0 "$?"
# ...and a mid-dot in the LETTER against a plain decimal in the body
printf '**Response 20.** The sentence now reads "the sensitivity of the model was 0\xc2\xb792 in the external test set".\n' > "$TMP/resp_middot.md"
printf '## Results\nThe sensitivity of the model was 0.92 in the 31 external test set.\n' > "$TMP/body_num_plain.md"
python3 "$V" --response "$TMP/resp_middot.md" --manuscript "$TMP/body_num_plain.md" --strict > /dev/null 2>&1
ck "letter mid-dot vs body '.' is not drift (--strict)" 0 "$?"
# space-grouped thousands: plain space, thin space U+2009, narrow no-break space U+202F,
# no-break space U+00A0; letter written '12345' and '12,345'
printf '**Response 21.** We added "a total of 12345 patients were enrolled at the three participating centres".\n' > "$TMP/resp_12345.md"
printf '**Response 22.** We added "a total of 12,345 patients were enrolled at the three participating centres".\n' > "$TMP/resp_12c345.md"
for sp in ' ' '\xe2\x80\x89' '\xe2\x80\xaf' '\xc2\xa0'; do
  printf "## Methods\nA total of 12${sp}345 patients were enrolled at the three participating centres.\n" > "$TMP/body_grp.md"
  for r in 12345 12c345; do
    python3 "$V" --response "$TMP/resp_$r.md" --manuscript "$TMP/body_grp.md" --strict > /dev/null 2>&1
    ck "letter $r vs body space-grouped ($sp) not drift" 0 "$?"
  done
done
# plain-text power of ten in the letter, superscript in the body (NFKC glues '10'+'9')
printf '**Response 25.** We added "patients with a platelet count below 150 x 10^9/L were excluded from the analysis".\n' > "$TMP/resp_pow.md"
printf '## Methods\nPatients with a platelet count below 150 \xc3\x97 10\xe2\x81\xb9/L were excluded from the 88 analysis.\n' > "$TMP/body_pow.md"
python3 "$V" --response "$TMP/resp_pow.md" --manuscript "$TMP/body_pow.md" --strict > /dev/null 2>&1
ck "'x 10^9/L' vs superscript '10\xe2\x81\xb9/L' is not drift (--strict)" 0 "$?"
# a proof line number before a three-digit number is not merged into one number
printf '**Response 23.** We added "a total of 300 patients were enrolled at the three participating centres".\n' > "$TMP/resp_300.md"
printf '## Methods\nA total of 42 300 patients were enrolled at the three participating centres.\n' > "$TMP/body_ln300.md"
python3 "$V" --response "$TMP/resp_300.md" --manuscript "$TMP/body_ln300.md" --strict > /dev/null 2>&1
ck "line number '42' before '300' is not drift (--strict)" 0 "$?"

# known limits (documented in SKILL.md): a replaced number with the old one nearby, and a
# body number that only extends the quoted digits, stay minor UNRESOLVED, exit 0.
printf '## Results\nThe sensitivity of the model was 0.87 (95%% CI 0.80-0.92) in the external test set.\n' > "$TMP/body_ci.md"
python3 "$V" --response "$TMP/resp_num.md" --manuscript "$TMP/body_ci.md" --strict > /dev/null 2>&1
ck "known limit: old value inside the CI clears (exit 0)" 0 "$?"
printf '**Response 24.** The sentence now reads "the sensitivity of the model was 0.9 in the external test set".\n' > "$TMP/resp_09.md"
printf '## Results\nThe sensitivity of the model was 0.95 in the external test set.\n' > "$TMP/body_095.md"
python3 "$V" --response "$TMP/resp_09.md" --manuscript "$TMP/body_095.md" --strict > /dev/null 2>&1
ck "known limit: '0.9' vs '0.95' prefix clears (exit 0)" 0 "$?"

# --- citation intent comes from the claim verb only (SKILL.md Known limits) ----------------
# 'We (have) added' is the leftmost verb alternative, so 'We added the citation [15]' is not
# read as a citation claim. Reading intent words past the verb was tried and withdrawn: a bare
# 'reference' fired on 'reference standard', and a citation in the NEXT sentence was taken as
# the claimed one. These controls pin the clearance. Synthetic text only.
printf '**Response 11.** We have added a reference to Tariq et al. [15] in the Discussion.\n' > "$TMP/resp_ref_added.md"
python3 "$V" --response "$TMP/resp_ref_added.md" --manuscript "$TMP/body_good.md" --strict > /dev/null 2>&1
ck "'We have added a reference to X [15]' present passes" 0 "$?"
# control: an added SENTENCE that merely mentions a cited study is not a citation claim
printf '**Response 12.** We added a limitation paragraph to the Discussion, as Tariq et al. [15] suggested.\n' > "$TMP/resp_not_cit.md"
python3 "$V" --response "$TMP/resp_not_cit.md" --manuscript "$TMP/body_bad.md" --strict > /dev/null 2>&1
ck "added text mentioning a study is not a citation claim" 0 "$?"
# control: 'reference standard' (STARD) is not a citation, and 'Kim et al.' in the next
# sentence is not the claimed citation
printf '**Response 26.** We have added the reference standard for each lesion to Table 2, as requested. The consensus definition of Kim et al. was not adopted, because it requires follow-up imaging that was not available in our cohort.\n' > "$TMP/resp_refstd.md"
printf '## Methods\nHistopathology was the reference standard [12]. The consensus definition [14] needs follow-up imaging, which was not available.\n' > "$TMP/body_refstd.md"
python3 "$V" --response "$TMP/resp_refstd.md" --manuscript "$TMP/body_refstd.md" --strict > /dev/null 2>&1
ck "'added the reference standard' is not a citation claim (--strict)" 0 "$?"
python3 "$V" --response "$TMP/resp_refstd.md" --manuscript "$TMP/body_refstd.md" 2>&1 | grep -q RESPONSE_CITATION
ck "'reference standard' reports no citation finding" 1 "$?"

# --- numeric citations match whole bracket elements --------------------------------------
printf '**Response 13.** We now cite [5] in the Discussion.\n' > "$TMP/resp_cit5.md"
printf '## Discussion\nPrior work agrees [15].\n' > "$TMP/body_cit15.md"
python3 "$V" --response "$TMP/resp_cit5.md" --manuscript "$TMP/body_cit15.md" --strict > /dev/null 2>&1
ck "claimed [5] is not satisfied by [15] (--strict)" 1 "$?"
printf '## Discussion\nPrior work agrees [25, 31].\n' > "$TMP/body_cit25.md"
python3 "$V" --response "$TMP/resp_cit5.md" --manuscript "$TMP/body_cit25.md" --strict > /dev/null 2>&1
ck "claimed [5] is not satisfied by [25, 31] (--strict)" 1 "$?"
# controls: the number as a later list element, and inside a range, are real citations
printf '## Discussion\nPrior work agrees [2, 3, 5].\n' > "$TMP/body_cit_list.md"
python3 "$V" --response "$TMP/resp_cit5.md" --manuscript "$TMP/body_cit_list.md" --strict > /dev/null 2>&1
ck "claimed [5] found as third list element passes" 0 "$?"
printf '## Discussion\nPrior work agrees [3–7].\n' > "$TMP/body_cit_range.md"
python3 "$V" --response "$TMP/resp_cit5.md" --manuscript "$TMP/body_cit_range.md" --strict > /dev/null 2>&1
ck "claimed [5] found inside range [3-7] passes" 0 "$?"
# reviewer counterexamples: ';' as a list separator, and spaces inside the bracket
printf '## Discussion\nPrior work agrees [5; 7].\n' > "$TMP/body_cit_semi.md"
python3 "$V" --response "$TMP/resp_cit5.md" --manuscript "$TMP/body_cit_semi.md" --strict > /dev/null 2>&1
ck "claimed [5] found in '[5; 7]' passes" 0 "$?"
printf '## Discussion\nPrior work agrees [3; 5].\n' > "$TMP/body_cit_semi2.md"
python3 "$V" --response "$TMP/resp_cit5.md" --manuscript "$TMP/body_cit_semi2.md" --strict > /dev/null 2>&1
ck "claimed [5] found in '[3; 5]' passes" 0 "$?"
printf '## Discussion\nPrior work agrees [ 5 ].\n' > "$TMP/body_cit_space.md"
python3 "$V" --response "$TMP/resp_cit5.md" --manuscript "$TMP/body_cit_space.md" --strict > /dev/null 2>&1
ck "claimed [5] found in '[ 5 ]' passes" 0 "$?"
printf '## Discussion\nPrior work agrees [15; 25].\n' > "$TMP/body_cit_semi15.md"
python3 "$V" --response "$TMP/resp_cit5.md" --manuscript "$TMP/body_cit_semi15.md" --strict > /dev/null 2>&1
ck "claimed [5] is not satisfied by '[15; 25]'" 1 "$?"
# ranges written with a non-breaking hyphen (U+2011) or an em dash (U+2014)
printf '## Discussion\nPrior work agrees [3‑7].\n' > "$TMP/body_cit_nbh.md"
python3 "$V" --response "$TMP/resp_cit5.md" --manuscript "$TMP/body_cit_nbh.md" --strict > /dev/null 2>&1
ck "claimed [5] found inside range '[3‑7]' passes" 0 "$?"
printf '## Discussion\nPrior work agrees [3—7].\n' > "$TMP/body_cit_em.md"
python3 "$V" --response "$TMP/resp_cit5.md" --manuscript "$TMP/body_cit_em.md" --strict > /dev/null 2>&1
ck "claimed [5] found inside range '[3—7]' passes" 0 "$?"
printf '## Discussion\nPrior work agrees [13—17].\n' > "$TMP/body_cit_em15.md"
python3 "$V" --response "$TMP/resp_cit5.md" --manuscript "$TMP/body_cit_em15.md" --strict > /dev/null 2>&1
ck "claimed [5] is not satisfied by '[13—17]'" 1 "$?"
# pandoc's docx-to-markdown output escapes brackets: \[5\]
printf '## Discussion\nPrior work agrees \\[3, 5\\] and \\[8-9\\].\n' > "$TMP/body_cit_esc.md"
python3 "$V" --response "$TMP/resp_cit5.md" --manuscript "$TMP/body_cit_esc.md" --strict > /dev/null 2>&1
ck "claimed [5] found in pandoc-escaped '\\[3, 5\\]' passes" 0 "$?"
printf '## Discussion\nPrior work agrees \\[15\\].\n' > "$TMP/body_cit_esc15.md"
python3 "$V" --response "$TMP/resp_cit5.md" --manuscript "$TMP/body_cit_esc15.md" --strict > /dev/null 2>&1
ck "claimed [5] is not satisfied by pandoc-escaped '\\[15\\]'" 1 "$?"
# pandoc's default markdown writer turns en and em dashes into '--' and '---'
printf '## Discussion\nPrior work agrees \\[3--7\\].\n' > "$TMP/body_cit_dd.md"
python3 "$V" --response "$TMP/resp_cit5.md" --manuscript "$TMP/body_cit_dd.md" --strict > /dev/null 2>&1
ck "claimed [5] found inside pandoc range '\\[3--7\\]' passes" 0 "$?"
printf '## Discussion\nPrior work agrees \\[4---5\\].\n' > "$TMP/body_cit_ddd.md"
python3 "$V" --response "$TMP/resp_cit5.md" --manuscript "$TMP/body_cit_ddd.md" --strict > /dev/null 2>&1
ck "claimed [5] found inside pandoc range '\\[4---5\\]' passes" 0 "$?"
printf '## Discussion\nPrior work agrees \\[13--17\\].\n' > "$TMP/body_cit_dd15.md"
python3 "$V" --response "$TMP/resp_cit5.md" --manuscript "$TMP/body_cit_dd15.md" --strict > /dev/null 2>&1
ck "claimed [5] is not satisfied by '\\[13--17\\]'" 1 "$?"
# a bracket that mixes numbers and words keeps main's prefix match
printf '## Discussion\nPrior work agrees [5, see also 8].\n' > "$TMP/body_cit_mixed.md"
python3 "$V" --response "$TMP/resp_cit5.md" --manuscript "$TMP/body_cit_mixed.md" --strict > /dev/null 2>&1
ck "claimed [5] found in '[5, see also 8]' passes" 0 "$?"

# --- --values: declared numbers checked in the paragraph that holds their anchor ----------
printf 'Response 1. We revised the Results as requested.\n' > "$TMP/resp_v.md"
vbody(){ printf '## Results\n%s\n\n## Discussion\nOther text with 0.50 and 0.60.\n' "$1" > "$TMP/body_v.md"; }
vjson(){ printf '%s' "$1" > "$TMP/v.json"; }
vrun(){ python3 "$V" --response "$TMP/resp_v.md" --manuscript "$TMP/body_v.md" --values "$TMP/v.json" --out "$TMP/v_out.json" --strict > /dev/null 2>&1; }
vhas(){ python3 -c "import json,sys;d=json.load(open('$TMP/v_out.json'));sys.exit(0 if any(f['verdict']=='$1' for f in d['findings']) else 1)"; }
VJ='{"entries":[{"id":"R1-3","anchor":"The area under the ROC curve was","values":[0.92,"0.88-0.95","<0.001"]}]}'
vjson "$VJ"
vbody 'The area under the ROC curve was 0.92 (95% CI 0.88-0.95; P < .001).'
vrun; ck "declared values present -> exit 0" 0 "$?"
vbody 'The area under the ROC curve was 0·92 (95% CI 0·88–0·95; P<0·001).'
vrun; ck "Lancet mid-dot format reads as the same values" 0 "$?"
vbody 'The area under the ROC curve was 0.87 (95% CI 0.88-0.95; P < .001).'
vrun; ck "changed number -> exit 1" 1 "$?"
vhas RESPONSE_VALUE_MISMATCH; ck "  RESPONSE_VALUE_MISMATCH" 0 "$?"
vbody 'The area under the ROC curve was 0.92 (95% CI 0.88-0.95; P = 0.001).'
vrun; ck "'P = 0.001' does not satisfy declared '<0.001'" 1 "$?"
vbody 'Something else entirely is reported in this paragraph.'
vrun; ck "anchor not in the body -> NOT_ASSESSED (minor, exit 0)" 0 "$?"
vhas RESPONSE_VALUE_NOT_ASSESSED; ck "  RESPONSE_VALUE_NOT_ASSESSED" 0 "$?"
vjson '{"entries":[{"id":"R2-1","anchor":"The cohort included a total of","values":[12345, 2019]}]}'
vbody 'The cohort included a total of 12 345 patients enrolled since 2019.'
vrun; ck "thin-space thousands and a year read correctly" 0 "$?"
vbody 'The cohort included a total of 12,345 patients enrolled since 2019.'
vrun; ck "comma thousands read correctly" 0 "$?"
vjson '{"entries":[{"id":"R2-2","anchor":"The platelet count rose to","values":[250]}]}'
vbody 'The platelet count rose to 2.5 × 10⁵ per microlitre.'
vrun; ck "superscript notation -> NOT_ASSESSED, not MISMATCH (exit 0)" 0 "$?"
vhas RESPONSE_VALUE_MISMATCH; ck "  no RESPONSE_VALUE_MISMATCH" 1 "$?"
vjson '{"entries":[{"id":"R2-3","anchor":"The mean difference was","values":[-0.5, "12.5%"]}]}'
vbody 'The mean difference was −0.5 units, affecting 12.5% of patients.'
vrun; ck "Unicode minus and percentage" 0 "$?"
# review round 1: values on a wrapped line, a docx soft break or table cells; minus forms; no pooling
VA='{"entries":[{"id":"R1","anchor":"The area under the curve in the external cohort was","values":[0.92,"0.88-0.95"]}]}'
vjson "$VA"
printf 'The area under the curve in the external cohort was\n0.92 (95%% CI 0.88-0.95).\n' > "$TMP/body_v.md"; vrun
ck "value on the next (hard-wrapped) line" 0 "$?"
printf 'The area under the curve in the external\ncohort was 0.92 (95%% CI\n0.88-0.95).\n' > "$TMP/body_v.md"; vrun
ck "anchor itself wrapped across lines" 0 "$?"
printf 'The area under the curve in the external cohort was 0.87 (0.80-0.90).\n\nElsewhere: 0.92 0.88 0.95.\n' > "$TMP/body_v.md"; vrun
ck "values after a blank line are not borrowed -> exit 1" 1 "$?"
vjson '{"entries":[{"id":"R1","anchor":"Sensitivity in the external validation cohort","values":[85.0,"80.1-89.2"]}]}'
printf 'Table 2\nSensitivity in the external validation cohort\n85.0\n80.1–89.2\n' > "$TMP/body_v.md"; vrun
ck "docx table row: label then value cells" 0 "$?"
vjson '{"entries":[{"id":"R1","anchor":"The mean difference between the two arms was","values":[-2.3,"−4.1 to −0.5"]}]}'
printf 'The mean difference between the two arms was –2.3 points (95%% CI –4.1 to –0.5).\n' > "$TMP/body_v.md"; vrun
ck "en dash used as a minus" 0 "$?"
printf 'The mean difference between the two arms was **−2.3** (95%% CI −4.1–−0.5).\n' > "$TMP/body_v.md"; vrun
ck "bold minus and an en dash between negatives" 0 "$?"
vjson '{"entries":[{"id":"R1","anchor":"The AUC in the external cohort was","values":[0.92]}]}'
printf 'The AUC in the external cohort was 0.87.\n\nThe sensitivity in the external cohort was 0.92.\n' > "$TMP/body_v.md"; vrun
ck "a neighbouring sentence's number is not pooled -> exit 1" 1 "$?"
printf 'The AUC in the extrnal cohrt was 0.87.\n' > "$TMP/body_v.md"; vrun
ck "approximate anchor + missing value -> NOT_ASSESSED (exit 0)" 0 "$?"
vhas RESPONSE_VALUE_NOT_ASSESSED; ck "  RESPONSE_VALUE_NOT_ASSESSED" 0 "$?"
vjson '{"entries":[{"id":"R1","anchor":"The cohort included a total of","values":[12345]}]}'
printf 'The cohort included a total of 12\xe2\x80\x89345 patients.\n' > "$TMP/body_v.md"; vrun
ck "real thin-space thousands (U+2009)" 0 "$?"
printf '\xef\xbb\xbf{"entries":[{"id":"R1","anchor":"The cohort included a total of","values":[12345]}]}' > "$TMP/v.json"; vrun
ck "UTF-8 BOM in the values file is read" 0 "$?"

# review round 2: the block (paragraph / table row) is the unit
VA2='{"entries":[{"id":"R1","anchor":"in the external validation cohort of","values":[0.92,"0.88-0.95"]}]}'
vjson "$VA2"
printf 'The model achieved an area under the curve of 0.92 (95%% CI 0.88-0.95)\nin the external validation cohort of 512 patients.\n' > "$TMP/body_v.md"; vrun
ck "value on an earlier wrapped line of the same paragraph" 0 "$?"
vjson '{"entries":[{"id":"R1","anchor":"External validation cohort (n = 512)","values":[0.92]}]}'
printf '| Cohort | Sensitivity | Specificity | PPV | NPV | AUC |\n|---|---|---|---|---|---|\n| External validation cohort (n = 512) | 85.0 | 90.2 | 70.1 | 95.3 | 0.92 |\n| Internal cohort (n = 300) | 80.0 | 88.0 | 60.0 | 90.0 | 0.95 |\n' > "$TMP/body_v.md"; vrun
ck "six-column md table row" 0 "$?"
vjson '{"entries":[{"id":"R1","anchor":"Internal test cohort (n = 300)","values":[0.92]}]}'
printf '| Cohort | AUC |\n|---|---|\n| Internal test cohort (n = 300) | 0.87 |\n| External cohort (n = 512) | 0.92 |\n' > "$TMP/body_v.md"; vrun
ck "a value from another table row is not borrowed -> exit 1" 1 "$?"
if python3 -c "import docx" 2>/dev/null; then
python3 - "$TMP/wide.docx" <<'PY'
import sys, docx
d = docx.Document(); d.add_paragraph("Table 2. Diagnostic performance.")
t = d.add_table(rows=2, cols=6)
for c, v in zip(t.rows[0].cells, ["Cohort", "Sensitivity", "Specificity", "PPV", "NPV", "AUC"]): c.text = v
for c, v in zip(t.rows[1].cells, ["External validation cohort (n = 512)", "85.0", "90.2", "70.1", "95.3", "0.92"]): c.text = v
t.rows[1].cells[5].add_paragraph("(0.88–0.95)")
p = d.add_paragraph("The hazard ratio for death in the treated group was"); p.add_run().add_break(); p.add_run("0.75 (0.60–0.94).")
d.save(sys.argv[1])
PY
vjson '{"entries":[{"id":"R1","anchor":"External validation cohort (n = 512)","values":[0.92,"0.88-0.95"]},{"id":"R2","anchor":"The hazard ratio for death in the treated group","values":[0.75,"0.60-0.94"]}]}'
python3 "$V" --response "$TMP/resp_v.md" --manuscript "$TMP/wide.docx" --values "$TMP/v.json" --strict > /dev/null 2>&1
ck "docx: six-column row, two-paragraph cell, soft line break" 0 "$?"
python3 - "$TMP/tracked.docx" <<'PY'
import sys, docx
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
d = docx.Document()
p = d.add_paragraph("The area under the curve in the external cohort was ")
def wrap(tag, text, deleted=False):
    w = OxmlElement(tag); w.set(qn("w:id"), "1"); w.set(qn("w:author"), "a")
    r = OxmlElement("w:r"); t = OxmlElement("w:delText" if deleted else "w:t"); t.text = text
    r.append(t); w.append(r); p._p.append(w)
wrap("w:ins", "0.92"); wrap("w:del", "0.87", deleted=True)
p.add_run(" (95% CI 0.88–0.95).")
d.save(sys.argv[1])
PY
vjson '{"entries":[{"id":"R1","anchor":"The area under the curve in the external cohort was","values":[0.92]}]}'
python3 "$V" --response "$TMP/resp_v.md" --manuscript "$TMP/tracked.docx" --values "$TMP/v.json" --strict > /dev/null 2>&1
ck "docx tracked change: inserted value is read" 0 "$?"
vjson '{"entries":[{"id":"R1","anchor":"The area under the curve in the external cohort was","values":[0.87]}]}'
python3 "$V" --response "$TMP/resp_v.md" --manuscript "$TMP/tracked.docx" --values "$TMP/v.json" --strict > /dev/null 2>&1
ck "docx tracked change: deleted value is not read -> exit 1" 1 "$?"
python3 - "$TMP/nbh.docx" <<'PY'
import sys, docx
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
d = docx.Document()
p = d.add_paragraph("The mean difference between the two arms was ")
r = OxmlElement("w:r"); r.append(OxmlElement("w:noBreakHyphen")); t = OxmlElement("w:t"); t.text = "2.3"; r.append(t); p._p.append(r)
p.add_run(" points.")
q = d.add_paragraph("The area under the curve in the external cohort was ")
mf = OxmlElement("w:moveFrom"); mf.set(qn("w:id"), "2"); mf.set(qn("w:author"), "a")
r = OxmlElement("w:r"); t = OxmlElement("w:t"); t.text = "0.87 "; r.append(t); mf.append(r); q._p.append(mf)
q.add_run("0.92.")
d.save(sys.argv[1])
PY
vjson '{"entries":[{"id":"R1","anchor":"The mean difference between the two arms was","values":[-2.3]}]}'
python3 "$V" --response "$TMP/resp_v.md" --manuscript "$TMP/nbh.docx" --values "$TMP/v.json" --strict > /dev/null 2>&1
ck "docx non-breaking hyphen reads as a minus" 0 "$?"
vjson '{"entries":[{"id":"R1","anchor":"The area under the curve in the external cohort was","values":[0.87]}]}'
python3 "$V" --response "$TMP/resp_v.md" --manuscript "$TMP/nbh.docx" --values "$TMP/v.json" --strict > /dev/null 2>&1
ck "docx moved-away text is not read -> exit 1" 1 "$?"
fi
printf '{"entries":[{"id":"R1","anchor":"— — — — ± ± ±","values":[0.92]}]}' > "$TMP/v.json"; vrun
ck "anchor without four Latin/digit words exits 2 (no crash)" 2 "$?"

# malformed values files exit 2
for bad in '{"entries":[]}' '{"entries":[{"id":"R1","anchor":"too short","values":[1]}]}' \
           '{"entries":[{"id":"R1","anchor":"the AUC of the model","values":["1,234"]}]}' \
           '{"entries":[{"id":"R1","anchor":"the AUC of the model","values":[true]}]}' \
           '{"entries":[{"id":"R1","anchor":"the AUC of the model","values":[1],"page":3}]}' \
           '{"entris":[]}' '[1,2]' '{"entries":[{"id":"R1","anchor":"the AUC of the model","values":[Infinity]}]}'; do
  vjson "$bad"; vrun; ck "malformed values file exits 2: $bad" 2 "$?"
done
python3 -c "print('{\"notes\":'+'['*100000+']'*100000+'}')" > "$TMP/v.json"; vrun
ck "deeply nested values file exits 2" 2 "$?"
python3 "$V" --response "$TMP/resp_v.md" --manuscript "$TMP/body_v.md" --values "$TMP/nope.json" > /dev/null 2>&1
ck "missing values file exits 2" 2 "$?"

# --- the reviewer-text note: it marks a finding, and removes or changes none -----------------
cat > "$TMP/body_n.md" <<'MD'
## Methods
Baseline characteristics were summarized descriptively.
MD
nrun(){ rm -f "$TMP/n_out.json" "$TMP/n_stdout.txt"; python3 "$V" --response "$1" --manuscript "$TMP/body_n.md" --out "$TMP/n_out.json" --strict > "$TMP/n_stdout.txt" 2>/dev/null; }
# nq <python expression over d (the report), F (its findings) and N (the noted ones)> -> exit 0 when true
nq(){ python3 -c "
import json,sys
d=json.load(open('$TMP/n_out.json')); F=d['findings']; N=[f for f in F if f.get('possible_reviewer_text')]
sys.exit(0 if ($1) else 1)"; }
nletter(){ printf '%s\n' "$1" > "$TMP/n.md"; nrun "$TMP/n.md"; }

# the help text still carries the usage lines and the exit codes
# argparse re-wraps the text to the terminal width and may break a line at a hyphen
HELP="$(COLUMNS=200 python3 "$V" --help 2>/dev/null | tr '\n' ' ' | tr -s ' ')"
printf '%s' "$HELP" | grep -q -- '--extra-source title_page.md' && printf '%s' "$HELP" | grep -q 'Exit 2 on a missing file'
ck "help text keeps the usage lines and exit codes" 0 "$?"

# a reviewer comment reproduced as plain text: still a major finding, still exit 1, and noted
nletter 'Comment 3: The authors added the sentence "Patients with prior surgery were excluded from the analysis." but it is not in the Methods.

Response 3: Thank you. This has been corrected.'
ck "labelled reviewer comment still fails --strict" 1 "$?"
nq "len(F)==1 and len(N)==1 and F[0]['verdict']=='RESPONSE_QUOTE_UNVERIFIED' and F[0]['severity']=='major' and isinstance(F[0]['note'],str) and F[0]['note']"
ck "labelled reviewer comment carries the note, verdict and severity unchanged" 0 "$?"
nq "d['summary']['major']==1 and d['submission_safe'] is False"
ck "a noted finding is still counted" 0 "$?"
grep -q '^      note: ' "$TMP/n_stdout.txt" && grep -q '^1 finding(s) above carry a note' "$TMP/n_stdout.txt"
ck "the report prints the note and counts the noted findings" 0 "$?"

# the same comment in a blockquote is skipped as before
nletter '**Comment 3.**
> The authors added the sentence "Patients with prior surgery were excluded from the analysis." but it is not in the Methods.

**Response 3.** Thank you. This has been corrected.'
ck "the same comment in a blockquote is not checked" 0 "$?"

# a citation claim in a labelled comment is noted too
nletter 'Comment 12: The authors now cite Okafor et al. [99] for this statement, which is not in the reference list.'
nq "len(F)==1 and len(N)==1 and F[0]['verdict']=='RESPONSE_CITATION_UNVERIFIED' and F[0]['severity']=='major'"
ck "labelled citation claim is noted and stays major" 0 "$?"

# notes for a bold label inside a paragraph, a list marker, and upper-case US
nletter 'The comments are reproduced below.
**Comment 8.** The authors added the sentence "Readers were blinded to the reference standard throughout." in the Methods, which contradicts Table 2.'
nq "len(F)==1 and len(N)==1"; ck "bold label inside a paragraph opens the note" 0 "$?"
nletter '- Major comment 9: the revised text now reads "Readers were blinded to the reference standard throughout." and that contradicts Table 2.'
nq "len(F)==1 and len(N)==1"; ck "list marker and a qualified label open the note" 0 "$?"
nletter 'Comment 11: On US imaging the authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
nq "len(F)==1 and len(N)==1"; ck "upper-case US is not the authors speaking" 0 "$?"

# a quotation in a labelled comment is noted even when the claim verb that reaches it is the authors'
nletter 'The Methods were revised and we have added the requested definition.

Comment 14: The statement "Readers were blinded to the reference standard throughout." contradicts Table 2.'
nq "len(F)==1 and len(N)==1 and F[0]['severity']=='major'"; ck "quotation in a labelled comment, verb in the paragraph above" 0 "$?"
# a citation claim in a labelled comment that also picks up a citation from the reply below it
nletter 'Comment 15: The authors now cite Okafor et al. [99] for this statement.

The guideline is reference [15] in the revised list.'
nq "len(F)==1 and not N and F[0]['severity']=='major'"; ck "no note: citation claim that reaches into the next paragraph" 0 "$?"

# a label at the start of a line needs no blank line before it, and a new label starts afresh
nletter 'Response 1: Agreed.
Comment 2: The authors have added the sentence "Readers were blinded to the reference standard throughout." but it is not in the Methods.'
nq "len(F)==1 and len(N)==1"; ck "plain label straight after a reply line opens the note" 0 "$?"
nletter 'Comment 1: Please define the cohort, which we could not find.
Comment 2: The authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
nq "len(F)==1 and len(N)==1"; ck "a new label starts a new labelled part" 0 "$?"
nletter 'Comment 1: The authors added the sentence "Readers were blinded to the reference standard throughout." without support.
Comment 2: Please define the cohort.'
nq "len(F)==1 and len(N)==1"; ck "a label on the next line keeps the part before it" 0 "$?"

# labels the skill itself prescribes (E-1 for an editor's comment), and a label before a lower-case word
noted(){ nletter "$2"; rc=$?; nq "len(F)==1 and len(N)==1 and F[0]['severity']=='major'" && [ "$rc" -eq 1 ]; ck "note: $1" 0 "$?"; }
noted "an editor comment label (E-1)" \
'Comment E-1: The authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "a bold editor comment label with a tag, the comment on the next line" \
'**Comment E-1** [MIN]
The authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "a bold label that ends in a period, then a lower-case word" \
'**Comment 2.** the authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "a plain label that ends in a period, then a lower-case word" \
'Comment 3. the revised text now reads "Readers were blinded to the reference standard throughout." and that contradicts Table 2.'
# the word "response" in a comment is not a response label
noted "treatment response. inside a comment" \
'Comment 2: Please explain the treatment response. The authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "a wrapped comment line that ends in response" \
'Comment 3: The Methods do not define pathological complete response
and the authors added the sentence "Readers were blinded to the reference standard throughout." only in the Abstract.'
noted "in response to Reviewer 2 inside a comment" \
'Comment 3: In response to Reviewer 2, the authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "the changes made in the first round, inside a comment" \
'Comment 3: Looking at the changes made in the first round, the authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "(complete or partial response) inside a comment" \
'Comment 3: Outcomes (complete or partial response) are unclear. The authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "a label that ends in a period after a finished sentence" \
'The reviewers raised two points.
Reviewer 1. The authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "a label after a removed blockquote is not a wrapped line" \
'The first point is quoted here
> Please state the inclusion criteria.
Comment 2. The authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "a label straight after a heading" \
'## Point-by-point replies
Comment 1. The authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "a wrapped comment line that ends in a capitalised Reply" \
'Comment 3: The same point was made about the first-round Reply
and the authors added the sentence "Readers were blinded to the reference standard throughout." only in the Abstract.'

# the authors' own claims get no note, and are reported as before
no_note(){ nletter "$2"; rc=$?; nq "len(F)==1 and not N and F[0]['severity']=='major' and 'note' not in F[0] and 'possible_reviewer_text' not in F[0]" && [ "$rc" -eq 1 ]; ck "no note: $1" 0 "$?"; }
no_note "claim after a response label in the labelled paragraph" \
'**Comment 2.** Please define the cohort. **Response.** The Methods now state: "Adults aged 18 years or older were enrolled consecutively."'
no_note "comment and reply on one line, the reply says we" \
'**Comment 2.** *The cohort definition is unclear.* We have added to the Methods: "Adults aged 18 years or older were enrolled consecutively."'
no_note "a reviewer named in prose is not a label" \
'Reviewer 2, the following sentence was inserted in the Methods: "Adults aged 18 years or older were enrolled consecutively."'
no_note "claim in the paragraph after the labelled one" \
'Comment 4: Please state the inclusion criteria.

The following sentence was inserted in the Methods: "Adults aged 18 years or older were enrolled consecutively."'
no_note "a wrapped line that begins with a lower-case comment." \
'The text was revised in answer to this
comment. The Methods now state: "Adults aged 18 years or older were enrolled consecutively."'
no_note "a wrapped line that begins with a lower-case comment and a colon" \
'The change follows the reviewer on this
comment: the Methods now state: "Adults aged 18 years or older were enrolled consecutively."'
no_note "a comment number with a decimal as the subject of a sentence" \
'Comment 3.2 was addressed in the Methods, which now state: "Adults aged 18 years or older were enrolled consecutively."'
no_note "a bold reviewer name as the subject of a sentence" \
'**Reviewer 1** noted that the criteria were unclear; the Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a reply that opens with As suggested" \
'Comment 5. The cohort should be defined. As suggested, the Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a reply that opens with Thank you" \
'Comment 5. The cohort should be defined.
Thank you. The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "text after a removed blockquote" \
'**Comment 6.**
> Please state the inclusion criteria.
The Methods now state: "Adults aged 18 years or older were enrolled consecutively."'
no_note "a comment that says our" \
'Comment 7: In our reading the authors added the sentence "Adults aged 18 years or older were enrolled consecutively." only in the Abstract.'
no_note "a label whose paragraph holds a reply label later on" \
'Comment 13: Please state the inclusion criteria.
Reply: The Methods now state: "Adults aged 18 years or older were enrolled consecutively."'
no_note "a response label with a page in brackets" \
'Comment 2: Please clarify.
Response (page 3): The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a plain capitalised response label inside the line" \
'Comment 2. Please clarify. Response: The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "an underscore-emphasised response label" \
'Comment 2: Please clarify. _Response:_ The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a lower-case response label that opens its line" \
'Comment 2: Please clarify.
response: The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a response label alone on its line" \
'Comment 2: Please clarify.
Response 2
The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a response-to-reviewer label" \
'Comment 2: Please clarify.
Response to Reviewer 1, Comment 2: The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a changes-to-text label with a page in brackets" \
'Comment 4: Please state the inclusion criteria.
Changes to text (page 5): "Adults aged 18 years or older were enrolled consecutively."'
no_note "a revised-text label" \
'Comment 4: Please state the inclusion criteria.
Revised text: The Methods now state "Adults aged 18 years or older were enrolled consecutively."'
no_note "an author-response label" \
'Comment 4: Please state the inclusion criteria.
Author response: The Methods now state "Adults aged 18 years or older were enrolled consecutively."'
no_note "an emphasised lower-case response label" \
'Comment 2: Please clarify. **response:** The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "an emphasised We" \
'Comment 2: Please clarify. _We_ have added the sentence "Adults aged 18 years or older were enrolled consecutively."'
no_note "an upper-case WE" \
'Comment 2: Please clarify. WE have added the sentence "Adults aged 18 years or older were enrolled consecutively."'
no_note "an upper-case OUR" \
'Comment 2: Please clarify. In OUR revision the Methods now state "Adults aged 18 years or older were enrolled consecutively."'
no_note "a wrapped reply line that begins with Reviewer 1." \
'The wording was changed after the point raised by
Reviewer 1. The Methods now state: "Adults aged 18 years or older were enrolled consecutively."'
no_note "a wrapped reply line that begins with Editor." \
'The wording follows the advice of the Associate
Editor. The Methods now state: "Adults aged 18 years or older were enrolled consecutively."'
no_note "a wrapped reply line that begins with Comment 2)." \
'The same change answers the point above (see
Comment 2). The Methods now state: "Adults aged 18 years or older were enrolled consecutively."'

# reply labels the skill itself prescribes, table rows, and a reviewer named in the authors' prose
no_note "a two-column row without its outer pipes" \
'Comment 2: Please clarify. | The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a table row after an open comment" \
'Comment 2: Please clarify the criteria
and the wording | The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a manuscript-change label" \
'Comment 2: Please clarify.
**Manuscript change:** The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "an action-taken label" \
'Comment 2: Please clarify.
Action taken in the revised manuscript: The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a changes-made-to-the-manuscript label" \
'Comment 2: Please clarify.
Changes made to the manuscript: The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a response label that names a comment by its number only" \
'Comment 2: Please clarify.
Response to R1-1: The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a response label that names the reviewer in the possessive" \
'Comment 2: Please clarify the inclusion criteria.
Response to Reviewer 1'"'"'s comment: The Methods now state "Adults aged 18 years or older were enrolled consecutively."'
no_note "a changes-to-text label split over two lines" \
'Comment 2: Please clarify.
Changes to
text: "Adults aged 18 years or older were enrolled consecutively."'
no_note "a lower-case response label after the end of a sentence" \
'Comment 2: Please clarify. response: The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "an emphasised lower-case response label that ends in a period" \
'Comment 2: Please clarify. **response.** The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "an emphasised lower-case response label with the colon after the emphasis" \
'Comment 2: Please clarify the criteria *response*: The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "an emphasised capitalised response label with no other sign" \
'Comment 2: Please clarify the criteria **Response** The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a capitalised response label after an unpunctuated comment" \
'Comment 2: Please clarify the criteria Response: The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a capitalised response label that ends in a period after a sentence" \
'Comment 2: Please clarify. Response 2. The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a response label in square brackets that opens its line" \
'Comment 2: Please clarify.
[Response] The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a bold reviewer name, a comma and a sentence" \
'**Reviewer 2**, the following sentence was inserted in the Methods: "Adults aged 18 years or older were enrolled consecutively."'
no_note "a bold reviewer name in the possessive" \
'**Reviewer 1**'"'"'s point was addressed in the Methods, which now state "Adults aged 18 years or older were enrolled consecutively."'
no_note "a bold reviewer name, a bracket and a verb" \
'**Reviewer 2** (the statistician) asked for the criteria. The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a bold comment label, a comma and a clause" \
'**Comment 2**, which asked about inclusion, was addressed; the Methods now read "Adults aged 18 years or older were enrolled consecutively."'
# a compact table, a label that the next line turns into prose, and more reply labels
no_note "a compact table row after a delimiter row" \
'Comment|Reply
---|---
Comment 2: Clarify.|The Methods now state "Adults aged 18 years or older were enrolled consecutively."'
no_note "a reviewer name alone on a line, the sentence going on below" \
'Reviewer 1
requested clarification. The Methods now state "Adults aged 18 years or older were enrolled consecutively."'
no_note "an emphasised original and revised pair" \
'Comment 2: What changed?
*Original:* Adults were enrolled.
*Revised:* The Methods now state "Adults aged 18 years or older were enrolled consecutively."'
no_note "a revised-sentence label with a page in brackets" \
'Comment 2: What changed?
Revised sentence (page 4): The Methods now state "Adults aged 18 years or older were enrolled consecutively."'
no_note "a lower-case response label in brackets, the colon after the bracket" \
'Comment 2: Please clarify.
[response]: The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a possessive after emphasis is not an opening quotation mark" \
'Comment 2: Regarding **Reviewer 1**'"'"'s point, we revised the authors'"'"' definition and added the sentence "Adults aged 18 years or older were enrolled consecutively." to the Methods.'
no_note "a wrapped reply line that begins with a bold Reviewer 1." \
'The wording was changed after the point raised by
**Reviewer 1**. The Methods now state: "Adults aged 18 years or older were enrolled consecutively."'
nletter 'Comment 1: The authors now cite "We followed Okafor et al. [99]." in the Methods.'
nq "len(F)==2 and len(N)==2 and sorted(f['verdict'] for f in F)==['RESPONSE_CITATION_UNVERIFIED','RESPONSE_QUOTE_UNVERIFIED']"
ck "note: a citation claim inside a quotation that says We" 0 "$?"
nletter 'Comment 2: The authors added the sentence "Readers were blinded to the reference standard throughout." without support.

Item|Status
---|---
Baseline|Done

Comment 3: The authors added the sentence "Scans were read in random order by two radiologists." without support.'
nq "len(F)==2 and len(N)==2"; ck "note: comments before and after a table keep their notes" 0 "$?"
no_note "an original label with a page in brackets" \
'Comment 2: What changed?
Original (page 3): the sentence now reads "Adults aged 18 years or older were enrolled consecutively."'
# the words of a response label inside a comment are prose
noted "a bold label with a tag, the comment below in lower case" \
'**Comment 2** [MIN]
the authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "a response number with a decimal inside a comment" \
'Comment 2: Response 3.2 did not address masking. The authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "an emphasised lower-case response inside a comment" \
'Comment 3: Please define *response* in the Methods; the authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "(Complete Response or Partial Response) inside a comment" \
'Comment 3: Outcomes (Complete Response or Partial Response) are unclear. The authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "Complete Response (CR). inside a comment" \
'Comment 3: Please define Complete Response (CR). The authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "(see Response 2) inside a comment" \
'Comment 3: The earlier explanation (see Response 2) is not enough. The authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "in the Revised Manuscript. inside a comment" \
'Comment 3: Nothing changed in the Revised Manuscript. The authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "a bold label with a word in brackets, the comment on the next line" \
'**Comment 2** (minor)
The authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "a bold reviewer label, a comma and a comment label" \
'**Reviewer 2**, Comment 3: The authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "a capitalised response word that ends a wrapped line after a sentence" \
'Comment 3: The definition was unclear. Response
rates were not reported and the authors added the sentence "Readers were blinded to the reference standard throughout." only in the Abstract.'
# the authors' wording inside a quotation says nothing about who is speaking
nletter 'Comment 2: The authors added the sentence "We enrolled all eligible participants." and the sentence "Readers were blinded to the reference standard throughout." without support.'
nq "len(F)==2 and len(N)==2"; ck "note: authors wording only inside an earlier quotation" 0 "$?"
nletter 'Comment 2: Please clarify. We added the sentence "We enrolled all eligible participants." and the sentence "Adults aged 18 years or older were enrolled consecutively."'
nq "len(F)==2 and not N"; ck "no note: authors wording outside the quotations" 0 "$?"
no_note "an unmatched quotation mark before the authors wording" \
'Comment 2: The term "response is not defined. We added the sentence "Adults aged 18 years or older were enrolled consecutively."'

# a label whose colon follows its closing emphasis, a heading label, brackets that are prose
noted "a bold label with the colon after the emphasis, on a wrapped line" \
'Prior questions
**Comment 2**: The authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "an italic reviewer label with the colon after the emphasis, on a wrapped line" \
'Point-by-point response
*Reviewer 1*: The authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "a heading label, the comment below in lower case" \
'## Comment 2
the authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "a heading label, the comment below as a lettered item" \
'## Comment 2
(a) the authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "(see Response 2): with a colon, inside a comment" \
'Comment 3: Two points about the earlier explanation (see Response 2): the authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "(Complete Response or Partial Response): with a colon, inside a comment" \
'Comment 3: Define the two categories (Complete Response or Partial Response): the authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "a comment with a pipe after a compact table and a removed blockquote" \
'Item|Status
---|---
Baseline|Done
> Please clarify P(A|B).
Comment 2: For P(A|B), the authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
noted "a bold label and a dash, the comment below in lower case" \
'**Comment 2** -
please clarify. The authors added the sentence "Readers were blinded to the reference standard throughout." without support.'
no_note "a bold reviewer name and a comma at the end of a line, the sentence going on below" \
'**Reviewer 2**,
whose question prompted this change, requested details. The Methods now state "Adults aged 18 years or older were enrolled consecutively."'
no_note "the header row of a compact table" \
'Comment 2: Clarify.|The Methods now state "Adults aged 18 years or older were enrolled consecutively."
---|---'
no_note "a compact table with a one-hyphen delimiter row" \
'Comment|Reply
-|-
Comment 2: Clarify.|The Methods now state "Adults aged 18 years or older were enrolled consecutively."'
no_note "a Revised: label on its own under a comment" \
'Comment 2: What changed?
*Revised:* The Methods now state "Adults aged 18 years or older were enrolled consecutively."'
no_note "an Original: label on its own under a comment" \
'Comment 2: What changed?
*Original:* The Methods now state "Adults aged 18 years or older were enrolled consecutively."'
no_note "(Response): after a bold reviewer name" \
'**Reviewer 2** (Response): The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "[Response]: inside the line" \
'Comment 2: Please clarify [Response]: The Methods now read "Adults aged 18 years or older were enrolled consecutively."'
no_note "a lower-case response label in brackets inside the line, emphasis inside the brackets" \
'Comment 2: Please clarify [**response**]: The Methods now read "Adults aged 18 years or older were enrolled consecutively."'

# a noted finding that is minor does not fail --strict: the note changes no exit code
printf '%s\n' 'The title page was revised. Readers were blinded to the reference standard throughout.' > "$TMP/n_extra.md"
printf '%s\n' 'Comment 9: The authors added the sentence "Readers were blinded to the reference standard throughout." on the title page.' > "$TMP/n.md"
rm -f "$TMP/n_out.json"
python3 "$V" --response "$TMP/n.md" --manuscript "$TMP/body_n.md" --extra-source "$TMP/n_extra.md" --out "$TMP/n_out.json" --strict > /dev/null 2>&1
ck "a noted minor finding does not fail --strict" 0 "$?"
nq "len(F)==1 and len(N)==1 and F[0]['verdict']=='RESPONSE_QUOTE_IN_EXTRA_SOURCE' and F[0]['severity']=='minor'"
ck "an extra-source finding keeps its verdict and carries the note" 0 "$?"

# the note adds two keys and nothing else: with it forced off or on, every other field is identical
# The comment's verb is the first one that reaches both quotations, so both are paired with it; the
# second quotation sits in the reply and must not be noted. The reply's citation claim also picks
# up the citation in the comment below it and must not be noted either.
cat > "$TMP/n_mix.md" <<'MD'
Comment 1: The authors added the sentence "Patients with prior surgery were excluded from the analysis." but it is not in the Methods.

**Response 1.** We added the sentence "Adults aged 18 years or older were enrolled consecutively." to the Methods.

**Response 2.** We now cite Tariq et al. [15] in the Discussion.

Comment 3: The authors now cite Okafor et al. [99] for this statement.
MD
python3 -B - "$V" "$TMP/n_mix.md" "$TMP/body_n.md" <<'PY'
import importlib.util, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("crc", sys.argv[1])
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
letter, body = Path(sys.argv[2]), Path(sys.argv[3])
KEYS = ("possible_reviewer_text", "note")
def bare(r):
    return dict(r, findings=[{k: v for k, v in f.items() if k not in KEYS} for f in r["findings"]])
real = m.build_report(letter, body)
m.may_be_reviewer_text = lambda *a, **k: False
off = m.build_report(letter, body)
m.may_be_reviewer_text = lambda *a, **k: True
on = m.build_report(letter, body)
noted = [f for f in real["findings"] if f.get("possible_reviewer_text")]
where = sorted(f.get("claimed_text") or ",".join(f["claimed_citation"]) for f in noted)
# What the checker reported for this letter before the note existed, in order: comparing the three
# runs above with one another would not see a change that all three share.
C1 = ('ment 1: The authors added the sentence "Patients with prior surgery were excluded from the '
      'analysis." but it is not in the Methods. **Respo')
PIN = [
    ("RESPONSE_QUOTE_UNVERIFIED", "Patients with prior surgery were excluded from the analysis.", C1),
    ("RESPONSE_QUOTE_UNVERIFIED", "Adults aged 18 years or older were enrolled consecutively.", C1),
    ("RESPONSE_CITATION_UNVERIFIED", ["15", "99", "Tariq", "Okafor"],
     "s. **Response 2.** We now cite Tariq et al. [15] in the Discussion. Comment 3: The authors "
     "now cite Okafor et al. [99] for this statement."),
    ("RESPONSE_CITATION_UNVERIFIED", ["99", "Okafor"],
     "ment 3: The authors now cite Okafor et al. [99] for this statement."),
]
got = [(f["verdict"], f.get("claimed_text") or f["claimed_citation"], f["context"]) for f in real["findings"]]
pinned = (got == PIN and all(f["severity"] == "major" for f in real["findings"])
          and real["summary"] == {"major": 4, "unresolved": 0, "in_extra_source": 0}
          and real["submission_safe"] is False
          and [bool(f.get("possible_reviewer_text")) for f in real["findings"]] == [True, False, False, True])
ok = (pinned and bare(real) == off == bare(on) and len(real["findings"]) == 4 and len(noted) == 2
      and where[0].startswith("99,") and "Tariq" not in where[0] and where[1].startswith("Patients with prior")
      and not any(k in f for f in off["findings"] for k in KEYS)
      and all(f.get("possible_reviewer_text") for f in on["findings"])
      and real["summary"]["major"] == 4
      and [(k, a if k == "quote" else [v for _, v in a], c)
           for k, a, c in m.extract_claims(letter.read_text(encoding="utf-8"))]
      == [("quote" if v == "RESPONSE_QUOTE_UNVERIFIED" else "citation", a, c) for v, a, c in PIN])
sys.exit(0 if ok else 1)
PY
ck "the note adds two keys and changes nothing else" 0 "$?"

# a --values finding never carries the note
printf '{"entries":[{"id":"R1","anchor":"The area under the curve in the external cohort was","values":[0.92]}]}' > "$TMP/n_v.json"
rm -f "$TMP/n_out.json"
python3 "$V" --response "$TMP/n_mix.md" --manuscript "$TMP/body_n.md" --values "$TMP/n_v.json" --out "$TMP/n_out.json" --strict > /dev/null 2>&1
nq "any(f['verdict'].startswith('RESPONSE_VALUE') for f in F) and not any(f.get('possible_reviewer_text') for f in F if f['verdict'].startswith('RESPONSE_VALUE')) and len(N)==2"
ck "a values finding carries no note" 0 "$?"

if python3 -c "import docx" 2>/dev/null; then
python3 - "$TMP/n.docx" <<'PY'
import sys, docx
d = docx.Document()
d.add_paragraph("Reviewer 1")
d.add_paragraph('Comment 10: The authors added the sentence "Patients with prior surgery were excluded from the analysis." but it is not in the Methods.')
d.add_paragraph('The Methods now state: "Adults aged 18 years or older were enrolled consecutively."')
d.save(sys.argv[1])
PY
nrun "$TMP/n.docx"
ck "docx: labelled comment still fails --strict" 1 "$?"
nq "len(F)==2 and len(N)==1 and 'prior surgery' in N[0]['claimed_text'] and all(f['severity']=='major' for f in F)"
ck "docx: the note stays inside the labelled Word paragraph" 0 "$?"
# a manual line break stays inside its Word paragraph, and each table cell paragraph stands alone
python3 - "$TMP/n2.docx" <<'PY'
import sys, docx
d = docx.Document()
p = d.add_paragraph(); p.add_run("Comment 1:"); p.add_run().add_break()
p.add_run('The authors added the sentence "Patients with prior surgery were excluded from the analysis."')
p = d.add_paragraph(); p.add_run("Comment 2: Please clarify."); p.add_run().add_break()
p.add_run('Response: The Methods now state: "Adults aged 18 years or older were enrolled consecutively."')
d.add_paragraph("Reviewer comments")
d.add_paragraph('Comment 4. The authors added the sentence "Scans were read in random order by two radiologists."')
t = d.add_table(rows=1, cols=2)
t.rows[0].cells[0].paragraphs[0].add_run('Comment 3: The authors added the sentence "Readers were blinded to the reference standard throughout."')
t.rows[0].cells[1].paragraphs[0].add_run('The Methods now state: "Follow-up ended at 12 months for every participant."')
d.save(sys.argv[1])
PY
nrun "$TMP/n2.docx"
nq "[(f['claimed_text'].split()[0], bool(f.get('possible_reviewer_text'))) for f in F] == [('Patients', True), ('Adults', False), ('Scans', True), ('Readers', True), ('Follow-up', False)]"
ck "docx: manual line break, a label after an unpunctuated paragraph, and table cells" 0 "$?"
# Word emphasis is not read: a bold lower-case label counts by its colon and the sentence before it
python3 - "$TMP/n3.docx" <<'PY'
import sys, docx
d = docx.Document()
p = d.add_paragraph(); p.add_run("Comment 2: Please clarify. "); p.add_run("response:").bold = True
p.add_run(' The Methods now read "Adults aged 18 years or older were enrolled consecutively."')
d.add_paragraph('Comment 3: Please clarify. | The Methods now read "Follow-up ended at 12 months for every participant."')
d.add_paragraph('Comment 4: The authors added the sentence "Scans were read in random order by two radiologists."')
d.save(sys.argv[1])
PY
nrun "$TMP/n3.docx"
nq "[(f['claimed_text'].split()[0], bool(f.get('possible_reviewer_text'))) for f in F] == [('Adults', False), ('Follow-up', False), ('Scans', True)]"
ck "docx: a bold lower-case response label and a paragraph with a pipe" 0 "$?"
fi

echo "----"
echo "test_response_claims: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
