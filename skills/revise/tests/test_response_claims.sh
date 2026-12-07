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
> The authors have added "a mortality reduction of ninety percent" without support.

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

# --- reviewer text that is NOT blockquoted, introduced by a reviewer or comment label -------
# The reviewer's sentence quotes a claim the reviewer could not find; it is the reviewer's own
# text, not an author addition, and must not be read as one.
cat > "$TMP/body_ext.md" <<'MD'
## Methods
External validation used 120 patients from a second centre.
MD
cat > "$TMP/resp_rev_plain.md" <<'MD'
Reviewer 1, Comment 1. The authors wrote that they have added the sentence "The model was validated on an external cohort of 120 patients." but I cannot find it.

Response 1. Thank you. We have added the sentence "External validation used 120 patients from a second centre." to the Methods.
MD
OUT="$(python3 "$V" --response "$TMP/resp_rev_plain.md" --manuscript "$TMP/body_ext.md" --strict 2>&1)"
ck "plain-text reviewer quote not flagged (--strict)" 0 "$?"
echo "$OUT" | grep -q RESPONSE_QUOTE_UNVERIFIED
ck "plain-text reviewer quote: no RESPONSE_QUOTE_UNVERIFIED" 1 "$?"

# negative control: the author's own added sentence is absent, under the usual label forms.
# The reviewer's text carries a claim verb and a quotation absent from the body, so each
# "...on the author's sentence only" assertion fails if the reviewer-text filter is removed.
# Heading labels stand on their own line, as headings do.
REVTXT='The authors say they have added the sentence "the cohort was recruited at two hospitals in total" but I cannot see it.'
for lab in '**Reviewer 1, Comment 2.**' 'Comment 2:' 'Reviewer #2:' '## Reviewer 2' '- **Comment 2.**' "Reviewer’s comment:"; do
  case "$lab" in '#'*) sep=$'\n' ;; *) sep=' ' ;; esac
  printf '%s%s%s\n\n**Response 2.** We have added the sentence "The external cohort came from a tertiary referral centre in a different region." to the Methods.\n' \
    "$lab" "$sep" "$REVTXT" > "$TMP/resp_rev_neg.md"
  OUT="$(python3 "$V" --response "$TMP/resp_rev_neg.md" --manuscript "$TMP/body_ext.md" --strict 2>&1)"
  ck "absent author sentence after '$lab' fails" 1 "$?"
  echo "$OUT" | grep -q "RESPONSE_QUOTE_UNVERIFIED.*tertiary referral centre" \
    && ! echo "$OUT" | grep -q "recruited at two hospitals"
  ck "  ...on the author's sentence only" 0 "$?"
done

# The one-line format taught in references/r2r_voice.md: label, the reviewer's quoted comment
# and the author's answer share a line with no response label. The quoted comment is the
# reviewer's even when the answer continues the same sentence; the answer is checked (here
# its added sentence is absent). The quoted comment carries its own unverifiable claim, so
# the "...not on the reviewer's quoted comment" assertion fails if the quotation is kept.
cat > "$TMP/resp_r2r.md" <<'MD'
**Comment 1.** *'The introduction is too long.'* We have cut the introduction by roughly a
third. …
**Comment 2.** *'The authors added the sentence "Patients were enrolled at three sites." without
saying where.'* and we have now added to the Methods: 'Eligible
patients were adults with a first contrast-enhanced scan at either centre.' …
**Comment 3.** *'Figure 2 is hard to read.'* We have remade Figure 2 with larger labels. …
MD
OUT="$(python3 "$V" --response "$TMP/resp_r2r.md" --manuscript "$TMP/body_ext.md" --strict 2>&1)"
ck "r2r one-line format: absent added sentence fails (--strict)" 1 "$?"
echo "$OUT" | tr '\n' ' ' | grep -q "RESPONSE_QUOTE_UNVERIFIED.*Eligible patients were adults"
ck "  ...on the author's added sentence" 0 "$?"
echo "$OUT" | grep -q "enrolled at three sites"
ck "  ...not on the reviewer's quoted comment" 1 "$?"

# Comment and reply run together in one paragraph with no response label: the reviewer's
# unquoted text is dropped only up to the first sentence in the authors' voice.
printf '## Methods\nPatients were excluded if imaging was older than 30 days.\n' > "$TMP/body_run.md"
printf '**Comment 1.** The cohort definition is unclear and should be stated. We have added the following sentence to the Methods: "Patients were excluded if imaging was older than 30 days."\n' > "$TMP/resp_run.md"
python3 "$V" --response "$TMP/resp_run.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "run-together comment + reply: absent sentence fails (--strict)" 1 "$?"
python3 "$V" --response "$TMP/resp_run.md" --manuscript "$TMP/body_run.md" --strict > /dev/null 2>&1
ck "run-together comment + reply: present sentence passes (--strict)" 0 "$?"

# The reviewer quotes the manuscript, and the quotation holds "we have added"; the authors
# reply after it. The reviewer's quotation stays dropped and the reply is checked.
printf '**Comment 2.** The Methods read "we have added every consecutive patient seen during the study period", which is vague. We have added the sentence "Patients were excluded if imaging was older than 30 days." to the Methods.\n' > "$TMP/resp_run_we.md"
OUT="$(python3 "$V" --response "$TMP/resp_run_we.md" --manuscript "$TMP/body_run.md" --strict 2>&1)"
ck "reviewer quotation holding 'we have added' not flagged" 0 "$?"
OUT="$(python3 "$V" --response "$TMP/resp_run_we.md" --manuscript "$TMP/body_ext.md" --strict 2>&1)"
echo "$OUT" | grep -q "RESPONSE_QUOTE_UNVERIFIED.*older than 30 days" \
  && ! echo "$OUT" | grep -q "every consecutive patient"
ck "  ...the reply after it is checked, the quotation is not" 0 "$?"

# Two such paragraphs in a row: each reply is checked; here the second one's sentence is absent.
cat > "$TMP/resp_run_two.md" <<'MD'
**Comment 1.** The exclusion criteria are incomplete. We have added the sentence "Patients were excluded if imaging was older than 30 days." to the Methods.

**Comment 2.** The reference standard is not described. As suggested, we added "The reference standard was consensus reading by two neuroradiologists." to the Methods.
MD
OUT="$(python3 "$V" --response "$TMP/resp_run_two.md" --manuscript "$TMP/body_run.md" --strict 2>&1)"
ck "two run-together paragraphs: absent second sentence fails" 1 "$?"
echo "$OUT" | grep -q "RESPONSE_QUOTE_UNVERIFIED.*consensus reading" \
  && ! echo "$OUT" | grep -q "RESPONSE_QUOTE_UNVERIFIED.*older than 30 days"
ck "  ...on the second reply only" 0 "$?"

# Below, the authors' sentence is written "As they requested, the Methods now read ...": it
# names "they", so the sentence rules would give it to the reviewer. Only the guard under test
# keeps it checked, so breaking that guard flips the exit code.
X='Eligible patients were adults with a first contrast-enhanced scan at either centre.'
AUTH="As they requested, the Methods now read \"$X\""

# A label word in author prose is not a label: a paragraph that opens with "Reviewer input,"
# and a wrapped line that opens with "Reviewer 2," stay author text and are checked.
printf '**Response 1.** Thank you.\n\nReviewer input, especially on outcomes, was helpful, and the Methods now read "%s", as they requested.\n' "$X" > "$TMP/resp_prose_rev.md"
python3 "$V" --response "$TMP/resp_prose_rev.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "'Reviewer input,' paragraph is author text (absent sentence fails)" 1 "$?"
printf '**Response 1.** Following the suggestion of\nReviewer 2, the Methods now read "%s", as they requested.\n' "$X" > "$TMP/resp_wrap_rev.md"
python3 "$V" --response "$TMP/resp_wrap_rev.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "wrapped 'Reviewer 2,' line is author text (absent sentence fails)" 1 "$?"

# Response labels with either apostrophe end the comment on the very next line (no blank line).
for rl in "Author’s response:" "Authors’ reply:" "Author's response:"; do
  printf 'Comment 1. The authors leave the cohort undefined.\n%s %s.\n' "$rl" "$AUTH" > "$TMP/resp_apos.md"
  python3 "$V" --response "$TMP/resp_apos.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
  ck "'$rl' is a response label (absent sentence fails)" 1 "$?"
done

# A blockquote line is the reviewer's even with a claim verb and a quotation in it; a plain
# "Response 1." on the next line (no colon, no emphasis, no blank line) ends a comment.
printf '> The authors have added the sentence "Patients were enrolled at three sites." but I cannot find it.\n\n**Response 1.** We have added the sentence "External validation used 120 patients from a second centre." to the Methods.\n' > "$TMP/resp_bq.md"
python3 "$V" --response "$TMP/resp_bq.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "blockquoted reviewer claim not flagged" 0 "$?"
printf 'Comment 1. The authors leave the cohort undefined.\nResponse 1. %s.\n' "$AUTH" > "$TMP/resp_plainlabel.md"
python3 "$V" --response "$TMP/resp_plainlabel.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "'Response 1.' on the next line ends the comment" 1 "$?"

# Sentence rules after a reviewer label (quotations masked): first person wins; naming the
# authors makes it the reviewer's; "their" is not a reviewer marker; first person "I" is not
# an authors' marker (reviewers write "I cannot find it").
printf 'Comment: Please clarify. To protect their privacy, we added the sentence "%s"\n' "$X" > "$TMP/resp_s1.md"
python3 "$V" --response "$TMP/resp_s1.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "'their' + first person: authors' sentence is checked" 1 "$?"
printf 'Comment: The sentence the authors have added, "%s", is misleading.\n' "$X" > "$TMP/resp_s2.md"
python3 "$V" --response "$TMP/resp_s2.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "'The sentence the authors have added' stays the reviewer's" 0 "$?"
printf 'Comment 1. The text states that the authors have added "%s" in Methods, which I cannot find.\n' "$X" > "$TMP/resp_s3.md"
python3 "$V" --response "$TMP/resp_s3.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "reviewer sentence with 'I' and 'the authors' stays the reviewer's" 0 "$?"

# A line start is a sentence start; a full stop before a lower-case word is not a sentence end.
printf 'Comment 2: The authors do not explain the eligibility rule\nAs suggested, the Methods now read "%s"\n' "$X" > "$TMP/resp_line.md"
python3 "$V" --response "$TMP/resp_line.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "authors' line after an unpunctuated comment line is checked" 1 "$?"
printf 'Comment 3: The authors cite Smith et al. and now state "%s"\n' "$X" > "$TMP/resp_etal.md"
python3 "$V" --response "$TMP/resp_etal.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "'et al. and now state' stays one reviewer sentence" 0 "$?"

printf 'Comment 4. The authors refer to Fig. 2 where the text now reads "%s", which I cannot find.\n' "$X" > "$TMP/resp_fig.md"
python3 "$V" --response "$TMP/resp_fig.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "'Fig. 2' does not end the reviewer's sentence" 0 "$?"

# One rule each: first person beats naming the authors; "their" alone is not the reviewer's;
# an opener starts the authors' answer even when the next sentence names "the authors";
# a quotation right after the label is the reviewer's and the text after it is checked.
printf 'Comment 3: Is the cohort defined? As they noted, we have now added "%s" to the Methods.\n' "$X" > "$TMP/resp_fp.md"
python3 "$V" --response "$TMP/resp_fp.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "first person wins over 'they'" 1 "$?"
printf 'Comment 2: Please describe consent. Their consent statement was amended in Methods to read "%s".\n' "$X" > "$TMP/resp_their.md"
python3 "$V" --response "$TMP/resp_their.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "'their' without first person is still checked" 1 "$?"
printf 'Comment 1. Define the cohort. Thank you. The authors have added the sentence "%s" to the Methods.\n' "$X" > "$TMP/resp_open.md"
python3 "$V" --response "$TMP/resp_open.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "opener starts the authors' answer before a third-person reply" 1 "$?"
printf 'Reviewer 2: "Please define the cohort."\nThe authors have added the sentence "%s" to the Methods.\n' "$X" > "$TMP/resp_lq.md"
python3 "$V" --response "$TMP/resp_lq.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "text after the label's quotation is checked" 1 "$?"
# A citation in the next reply is not the object of a claim verb in this one.
printf 'Response 1. We now cite the guideline.\n\nResponse 2. This point is discussed in earlier work [99].\n' > "$TMP/resp_wcit.md"
python3 "$V" --response "$TMP/resp_wcit.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "citation window does not cross into the next response" 0 "$?"

printf 'Comment 5: The authors cite the cohort (approx. three sites) and now state "%s"\n' "$X" > "$TMP/resp_abbr.md"
python3 "$V" --response "$TMP/resp_abbr.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "'approx. three' stays one reviewer sentence" 0 "$?"

# Labels: a response label mid-line in emphasis ends the comment; a numbered or colon comment
# label at a line start opens a comment without a blank line before it.
printf 'Comment: Please explain their eligibility **Response:** %s.\n' "$AUTH" > "$TMP/resp_mid.md"
python3 "$V" --response "$TMP/resp_mid.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "mid-line '**Response:**' ends the comment" 1 "$?"
printf 'Response 1: Agreed.\nComment 2: The authors have added the sentence "%s"\n' "$X" > "$TMP/resp_noblank.md"
python3 "$V" --response "$TMP/resp_noblank.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "'Comment 2:' on the next line opens a comment" 0 "$?"

# The quotation after a label may start on the next line; when it does not close before the
# next label, the author's quotation in the following response is still checked.
printf '**Comment 4.**\n"The cohort definition is unclear\n**Response 4.** %s.\n' "$AUTH" > "$TMP/resp_openq.md"
python3 "$V" --response "$TMP/resp_openq.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "unclosed comment quotation does not swallow the response" 1 "$?"

# A claim's window stops at the next response: the verb in Response 1 is not tied to the
# quotation the author declines in Response 2.
cat > "$TMP/resp_window.md" <<'MD'
Response 1. We have added a limitation paragraph.

Comment 2. Please add a statement on children.

Response 2. We respectfully decline: "The model will not generalise to paediatric patients in any setting" is not supported by our data.
MD
python3 "$V" --response "$TMP/resp_window.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "claim window does not cross into the next response" 0 "$?"

# Tables: a cell that opens with a reviewer label goes through the same rules (it is not dropped
# whole), and a column whose header names the comments is the reviewer's in every row.
cat > "$TMP/resp_table.md" <<'MD'
| Comment | Response |
|---|---|
| Comment 1: The authors state they added the sentence "Patients under eighteen were excluded from every analysis." but I cannot find it. | Response 1: We have added the sentence "External validation used 120 patients from a second centre." to the Methods. |
MD
python3 "$V" --response "$TMP/resp_table.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "table: reviewer cell quote not flagged" 0 "$?"
sed 's/External validation used 120 patients from a second centre./The cohort excluded every patient under eighteen./' "$TMP/resp_table.md" > "$TMP/resp_table_bad.md"
python3 "$V" --response "$TMP/resp_table_bad.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "table: absent sentence in the response cell fails" 1 "$?"
printf '| Comment: Please clarify. We added the sentence "%s" | |\n' "$X" > "$TMP/resp_cell1.md"
python3 "$V" --response "$TMP/resp_cell1.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "table: authors' answer inside a labelled comment cell is checked" 1 "$?"
printf '| 1 | **Reviewer 1** asked us to clarify the cohort. We have added the sentence "%s" to the Methods. |\n' "$X" > "$TMP/resp_cell2.md"
python3 "$V" --response "$TMP/resp_cell2.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "table: '**Reviewer 1** asked us ...' cell is checked" 1 "$?"
cat > "$TMP/resp_cols.md" <<'MD'
| Comment | Response |
|---|---|
| The authors added the sentence "Patients were enrolled at three sites." but I cannot find it. | As requested, the Methods now read "External validation used 120 patients from a second centre." |
MD
python3 "$V" --response "$TMP/resp_cols.md" --manuscript "$TMP/body_ext.md" --strict > /dev/null 2>&1
ck "table: the 'Comment' column is the reviewer's in every row" 0 "$?"

# A .docx letter keeps its Word paragraphs: the same letter as Markdown and as .docx yields the
# same claims. Joined with one newline, the authors' paragraph would fall inside the comment.
printf 'Comment 1. The authors leave the cohort undefined.\n\n%s.\n' "$AUTH" > "$TMP/resp_para.md"
python3 - "$TMP/resp_para.docx" "$AUTH" <<'PY'
import sys
from docx import Document
d = Document()
d.add_paragraph("Comment 1. The authors leave the cohort undefined.")
d.add_paragraph(sys.argv[2] + ".")
d.save(sys.argv[1])
PY
python3 "$V" --response "$TMP/resp_para.md" --manuscript "$TMP/body_ext.md" --out "$TMP/para_md.json" > /dev/null 2>&1
python3 "$V" --response "$TMP/resp_para.docx" --manuscript "$TMP/body_ext.md" --strict --out "$TMP/para_docx.json" > /dev/null 2>&1
ck ".docx letter: authors' paragraph is checked (absent sentence fails)" 1 "$?"
python3 - "$TMP/para_md.json" "$TMP/para_docx.json" <<'PY'
import json, sys
a, b = (json.load(open(p)) for p in sys.argv[1:3])
key = lambda d: sorted((f["verdict"], f.get("claimed_text")) for f in d["findings"])
assert key(a) == key(b) and key(a), (key(a), key(b))
PY
ck "  ...and finds the same claims as the Markdown form" 0 "$?"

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

echo "----"
echo "test_response_claims: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
