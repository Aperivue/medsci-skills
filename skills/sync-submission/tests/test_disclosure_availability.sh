#!/usr/bin/env bash
# Regression/challenge test for check_disclosure_availability.py — deterministic,
# network-free, synthetic fixtures built at runtime.
set -u

HERE="$(cd "$(dirname "$0")" && pwd)"
SCRIPT="$HERE/../scripts/check_disclosure_availability.py"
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
run() { python3 "$SCRIPT" --out "$TMP/r.json" "$@" > /dev/null 2>&1; echo $?; }

# A complete, conformant manuscript tail.
cat > "$TMP/good.md" <<'EOF'
## AI use disclosure
During preparation the authors used Claude 3.5 (Anthropic) via the API in 2026 for
language editing; all output was reviewed by the authors.

## Data Availability
The dataset is available at https://doi.org/10.5281/zenodo.123456.

## Code Availability
Analysis code is at https://github.com/example/repo.

## Funding
Supported by a institutional grant.

## Competing Interests
The authors declare no competing interests.
EOF
ck "complete statements (ai-study) -> clean" 0 "$(run --manuscript "$TMP/good.md" --journal radiology --ai-study --strict)"

# AI disclosure missing the date + responsible-party tokens -> BLOCKER
cat > "$TMP/ai_bad.md" <<'EOF'
## AI use disclosure
The authors used ChatGPT via the web interface.

## Data Availability
Available at https://github.com/example/repo.

## Code Availability
https://github.com/example/repo

## Funding
None.

## Competing Interests
None.
EOF
ck "AI disclosure missing tokens -> blocker" 1 "$(run --manuscript "$TMP/ai_bad.md" --journal radiology --ai-study --strict)"

# AI disclosure with a placeholder -> BLOCKER
cat > "$TMP/ai_ph.md" <<'EOF'
## AI use disclosure
The authors used Claude [version] via the API in 2026; reviewed by the authors.

## Data Availability
https://doi.org/10.5281/zenodo.1

## Funding
None.

## Competing Interests
None.
EOF
ck "AI disclosure placeholder -> blocker" 1 "$(run --manuscript "$TMP/ai_ph.md" --journal npj-digital-medicine --strict)"

# Missing Data Availability on a journal that requires it -> BLOCKER
cat > "$TMP/no_data.md" <<'EOF'
## Funding
None.

## Competing Interests
None.
EOF
ck "missing Data Availability (required journal) -> blocker" 1 "$(run --manuscript "$TMP/no_data.md" --journal radiology)"

# Hollow 'on reasonable request' where a repository is expected -> advisory (exit 0 w/o --strict)
cat > "$TMP/hollow.md" <<'EOF'
## Data Availability
The data are available from the corresponding author on reasonable request.

## Funding
None.

## Competing Interests
None.
EOF
ck "hollow data statement -> advisory (no --strict)" 0 "$(run --manuscript "$TMP/hollow.md" --journal radiology)"
ck "hollow data statement -> blocker under --strict" 1 "$(run --manuscript "$TMP/hollow.md" --journal radiology --strict)"

# No AI tool mentioned at all -> AI disclosure not required (clean if others present)
ck "no AI mention -> no ai-disclosure finding" 0 "$(run --manuscript "$TMP/good.md" --journal lancet-digital-health --strict)"

# --- house style is not optional vocabulary (found by measuring 12 accepted papers) -------------
# Each case below was reported MISSING against a real accepted paper that carried the statement,
# correctly worded for its own journal. A fixture written beside a detector always uses the
# phrasing that detector expects, which is exactly why none of this could surface here before.

cat > "$TMP/jama.md" <<'EOF'
# Trial

## Article Information

Conflict of Interest Disclosures: None reported.

Funding/Support: This trial was funded by a company.

Data Sharing Statement: See Supplement 3.
EOF
ck "JAMA 'Data Sharing Statement' counts as data availability" 0 \
  "$(run --manuscript "$TMP/jama.md" --journal radiology --require data_availability)"

cat > "$TMP/elsevier.md" <<'EOF'
# Review

## Data availability
No data were generated.

## Declaration of competing interest
The authors declare none.

## Funding sources
None.
EOF
ck "Elsevier 'Declaration of competing interest' counts as COI" 0 \
  "$(run --manuscript "$TMP/elsevier.md" --journal radiology --require coi)"

# A paper whose SUBJECT is AI has not thereby disclosed using AI to write itself. Demanding a
# writing tool's version / channel / date / responsible party from its abstract is a category error.
cat > "$TMP/ai_subject.md" <<'EOF'
# Reader study

## Abstract
We evaluated whether AI-assisted reading with a large language model improves detection.

## Data Availability
Data are at https://zenodo.org/record/1.

## Funding
None.

## Competing Interests
None.
EOF
ck "AI as the study's subject is not an AI-use disclosure" 0 \
  "$(run --manuscript "$TMP/ai_subject.md" --journal radiology --strict)"

# ...but an actual authorial disclosure still owes its tokens.
cat > "$TMP/ai_used.md" <<'EOF'
# Paper

## Data Availability
Data are at https://zenodo.org/record/1.

## Funding
None.

## Competing Interests
None.

## AI Disclosure
The authors used ChatGPT for language editing.
EOF
ck "an authorial AI-use disclosure still owes its tokens" 1 \
  "$(run --manuscript "$TMP/ai_used.md" --journal radiology)"

# Absent statements, asserted by rule name so that an exit code cannot pass for another reason.
rules() { python3 -c 'import json,sys; print(" ".join(sorted(f["severity"]+":"+f["rule"] for f in json.load(open(sys.argv[1]))["findings"])))' "$TMP/r.json"; }
cat > "$TMP/no_ai_no_code.md" <<'EOF'
## Data Availability
Data are at https://zenodo.org/record/1.

## Funding
None.

## Competing Interests
None.
EOF
ck "required AI disclosure and code statement absent -> blocker" 1 \
  "$(run --manuscript "$TMP/no_ai_no_code.md" --journal radiology --ai-study --require ai_disclosure)"
ck "...both absences named" "hard:ai_disclosure_present hard:code_availability_present" "$(rules)"
ck "same text, neither statement required -> clean" 0 "$(run --manuscript "$TMP/no_ai_no_code.md" --journal radiology --strict)"
{ cat "$TMP/no_ai_no_code.md"; printf '\n## Code Availability\nCode is available from the authors.\n'; } > "$TMP/code_nolink.md"
ck "code statement without a link -> advisory" 0 "$(run --manuscript "$TMP/code_nolink.md" --journal radiology --ai-study)"
ck "...named as unresolvable" "soft:code_availability_resolvable" "$(rules)"

# The dates of use, only for a journal that asks for them, however its name is written.
{ cat "$TMP/no_ai_no_code.md"; printf '\n## Acknowledgments\nThe authors used ChatGPT 5 for language editing and take full responsibility.\n'; } > "$TMP/no_date.md"
sed 's/^The authors used/In May 2026 the authors used/' "$TMP/no_date.md" > "$TMP/dated.md"
ck "no date of use, journal does not ask -> clean" 0 "$(run --manuscript "$TMP/no_date.md" --journal radiology --strict)"
for j in jama JAMA_Network_Open "JAMA Surgery"; do
  ck "no date of use, $j -> blocker" 1 "$(run --manuscript "$TMP/no_date.md" --journal "$j")"
done
ck "dated use, jama -> clean" 0 "$(run --manuscript "$TMP/dated.md" --journal jama --strict)"

# Help with grammar told in the Methods, where most sentences about a model are about the study.
grammar() {  # Methods text, Results text
  { printf '# Stroke after surgery\n\n## Methods\n\nWe reviewed 200 patients.\n\n%s\n\n## Results\n\n%s\n\n' "$1" "$2"; cat "$TMP/no_ai_no_code.md"; } > "$TMP/grammar.md"
  run --manuscript "$TMP/grammar.md" --journal radiology
}
ck "Methods: ChatGPT was used to improve grammar -> advisory" 0 "$(grammar "ChatGPT was used to improve grammar." "Ten patients died.")"
ck "...named as such" "soft:ai_disclosure_unclear" "$(rules)"
grammar "We used ChatGPT only for grammar and spelling correction." "Ten patients died." >/dev/null; ck "Methods: we used ChatGPT only for grammar and spelling" "soft:ai_disclosure_unclear" "$(rules)"
grammar "ChatGPT (GPT-5, OpenAI) was used to improve grammar, and the authors reviewed the text." "Ten patients died." >/dev/null; ck "Methods: the same with version and authors -> clean" "" "$(rules)"
grammar "ChatGPT was used to improve grammar of the leaflets." "Ten patients died." >/dev/null; ck "Methods: grammar of the leaflets is the study" "" "$(rules)"
grammar "ChatGPT was used to improve readability." "ChatGPT lowered the reading grade by two." >/dev/null; ck "Methods: a study of the tool" "" "$(rules)"

grammar "We collected 50 leaflets. ChatGPT was used to improve readability." "The AI-generated versions had a mean reading grade of 7." >/dev/null; ck "Methods: a study of AI on leaflets" "" "$(rules)"
grammar "Reports were labeled with Llama 3. A dictionary was used to correct spelling." "The model reached an F1 score of 0.91." >/dev/null; ck "Methods: a dictionary corrected the spelling, not the model" "" "$(rules)"
grammar "GPT-4o was used to evaluate student essays for grammar, clarity, and wording." "Ten essays failed." >/dev/null; ck "Methods: a tool that scores essays" "" "$(rules)"
grammar "We used ChatGPT to generate discharge instructions and to improve readability." "Ten patients died." >/dev/null; ck "Methods: another use in the same sentence" "" "$(rules)"
grammar "ChatGPT was used to improve readability. We reviewed the ChatGPT-generated leaflets for accuracy." "Ten patients died." >/dev/null; ck "Methods: the review is of study material" "" "$(rules)"
grammar "ChatGPT was used to improve grammar. The authors reviewed and edited the ChatGPT-generated text and take full responsibility for the content." "Ten patients died." >/dev/null; ck "Methods: the review is of the paper" "hard:ai_disclosure_tokens" "$(rules)"
grammar "Students were asked whether they had used ChatGPT to improve grammar." "Ten had." >/dev/null; ck "Methods: a survey about the tool" "" "$(rules)"
grammar "ChatGPT was used to improve grammar." "Ten patients died." >/dev/null
printf '\n## Acknowledgments\nThe authors used GPT-4o (OpenAI) for language editing and reviewed all output.\n' >> "$TMP/grammar.md"
ck "a full disclosure elsewhere answers for it" 0 "$(run --manuscript "$TMP/grammar.md" --journal radiology)"

grammar "ChatGPT was used to improve grammar." "Ten patients died." >/dev/null
printf '\n## Acknowledgments\nThe authors reviewed and edited the text generated by ChatGPT (GPT-5, OpenAI) and take full responsibility for the content.\n' >> "$TMP/grammar.md"
run --manuscript "$TMP/grammar.md" --journal radiology >/dev/null; ck "version and authors in another section" "" "$(rules)"
grammar "ChatGPT (GPT-5, OpenAI) was used to improve grammar." "Ten patients died." >/dev/null
printf '\n## Acknowledgments\nThe authors take full responsibility for the content.\n' >> "$TMP/grammar.md"
run --manuscript "$TMP/grammar.md" --journal radiology >/dev/null; ck "responsibility taken in another section" "" "$(rules)"
grammar "The questionnaire was drafted by two physicians. We used ChatGPT to improve readability." "Ten patients died." >/dev/null
ck "a text named the sentence before -> never a blocker" "soft:ai_disclosure_unclear" "$(rules)"
grammar "ChatGPT was used to improve grammar." "Ten patients died." >/dev/null
ck "an unclear sentence does not meet --require ai_disclosure" 1 "$(run --manuscript "$TMP/grammar.md" --journal radiology --require ai_disclosure)"

echo "== a data statement in the Methods, and papers without data of their own =="
data() { printf '# %s\n\n## Methods\n\n%s\n\n%s\n\n## Funding\nNone.\n\n## Conflicts of interest\nNone.\n' "$1" "$2" "${3-## Results

Ten patients died.}" > "$TMP/data.md"; shift 2; run --manuscript "$TMP/data.md" >/dev/null; rules; }
MISS="hard:data_availability_present"
T="Stroke after surgery: a cohort study"
ck "data, methods and materials on request" "" "$(data "$T" "The data, analytic methods (code), and study materials supporting the findings are available from the corresponding author upon reasonable request.")"
ck "not deposited, but from the author" "" "$(data "$T" "The extracted study-level data and analytic code are not publicly deposited but are available from the corresponding author upon request.")"
for offer in "shared upon reasonable request" "provided by email on request" "available from the corresponding author" "shared with other groups on written request"; do
  data "$T" "The data will be $offer." >/dev/null
  ck "  a journal that expects a repository: $offer" "soft:data_availability_hollow" "$(run --manuscript "$TMP/data.md" --journal radiology >/dev/null; rules)"
done
ck "data in the article" "" "$(data "$T" "Data generated in this article are available in the article or in the online supplementary material.")"
ck "an agreement prohibits sharing is not read as a statement" "$MISS" "$(data "$T" "Our data use agreement prohibits sharing subject-level data.")"
ck "only the code is offered" "$MISS" "$(data "$T" "The analytic code used for the analyses is available from the corresponding author upon reasonable request.")"
ck "the code to process the data" "$MISS" "$(data "$T" "The code to process the data is available from the corresponding author upon request.")"
ck "data available for some patients" "$MISS" "$(data "$T" "Follow-up data are available in 80% of patients.")"
ck "additional data in the article" "$MISS" "$(data "$T" "Baseline data are available in the article.")"
ck "no data available" "$MISS" "$(data "$T" "No data are available from the authors.")"
ck "an agreement prohibits contact, not sharing" "$MISS" "$(data "$T" "The registry agreement prohibits contacting patients.")"
ck "a policy that explains the method" "$MISS" "$(data "$T" "Hospital policy prohibits sharing of patient data with external servers, so we used a local model.")"
ck "an agreement that explains the method" "$MISS" "$(data "$T" "The agreement prohibits sharing patient data between hospitals, so we used federated learning.")"
ck "asking other authors for their data" "$MISS" "$(data "$T" "If relevant data are not available in the full text, we will request them; when outcome data are not available in the article, they are requested.")"
ck "  in a sentence of its own" "$MISS" "$(data "$T" "When outcome data are not available in the article, they are requested from the corresponding author.")"
ck "the data of other studies" "$MISS" "$(data "$T" "Published data from previous studies are available from the authors of those studies.")"
ck "  whoever the authors are" "$MISS" "$(data "$T" "The data of Roe et al. are available from the corresponding author on request.")"
ck "an offer in the Introduction" "$MISS" "$(data "$T" "We enrolled 40 patients." "## Introduction

Registry data are available on request.

## Results")"
while read -r line; do
  ck "study logistics: $line" "$MISS" "$(data "$T" "$line")"
done <<'EOL'
We excluded studies if their data use agreement prohibits sharing patient data.
The monitoring board charter prohibits disclosure of interim data.
The data monitoring committee charter does not permit disclosure of unblinded data.
The questionnaire data will be provided to the researchers by the ward staff in sealed envelopes.
The remote monitoring data are available to the researchers in real time.
Laboratory data are available on request in our hospital, so missing values were retrieved by hand.
EOL
ck "an offer under a bold Discussion heading" "$MISS" "$(data "$T" "We enrolled 40 patients." "**Results**

**Discussion**

The registry data are available on request.")"
ck "interviews that cite a narrative review" "$MISS" "$(data "Why surgeons delay consent" "We interviewed 24 surgeons. This narrative review by Roe et al. informed the topic guide." "## Themes")"
ck "a guide taken from a narrative review" "$MISS" "$(data "Why surgeons delay consent" "Forty surgeons were asked in semistructured interviews. We adapted the interview guide from this narrative review." "## Themes")"
ck "a narrative account" "$MISS" "$(data "Why surgeons delay consent" "This paper is a narrative account of what 24 surgeons said." "## Themes")"
ck "a narrative review of charts" "$MISS" "$(data "Delayed diagnosis: a narrative review of 312 hospital charts" "The charts came from one hospital." "")"
printf '# %s\n\n## Methods\n\nWe enrolled 40 patients.\n\n## Data Availability\n\nSequencing data have been deposited in the Gene Expression Omnibus under accession GSE000000 and are freely available to all researchers; the forms are available from the authors.\n\n## Funding\nNone.\n\n## Conflicts of interest\nNone.\n' "$T" > "$TMP/data.md"
ck "deposited data, named without a link" "" "$(run --manuscript "$TMP/data.md" --journal radiology >/dev/null; rules)"
while IFS='|' read -r want line; do
  printf '# %s\n\n## Methods\n\nWe enrolled 40 patients.\n\n## Data Availability\n\n%s\n\n## Funding\nNone.\n\n## Conflicts of interest\nNone.\n' "$T" "$line" > "$TMP/data.md"
  ck "offer or refusal: $line" "$want" "$(run --manuscript "$TMP/data.md" --journal radiology >/dev/null; rules)"
done <<'EOL'
|The patient data cannot be provided on request because participant consent prohibits external sharing.
|The data are not available from the authors.
|All data are in the article. No data were provided on request.
|All study data are included in the supplementary tables. The analysis code will be shared upon reasonable request.
soft:data_availability_hollow|The data are available on reasonable request.
EOL
ck "how a registry gets its data" "$MISS" "$(data "$T" "The registry data are provided by hospitals on request of the national board.")"
ck "a survey that cites a narrative review" "$MISS" "$(data "Opioid use after surgery" "We surveyed 312 surgeons. Our narrative review of earlier surveys informed the items." "## Survey responses")"
ck "a case report and mini-review" "$MISS" "$(data "Amyloidosis: a case report and mini-review" "A 60-year-old man had a stroke." "")"
ck "a plain Results line" "$MISS" "$(data "Stroke in the young" "This narrative review was combined with a registry." "**Results**")"
ck "a narrative review" "" "$(data "AI in liver imaging: a narrative literature review" "We searched PubMed." "")"
ck "a review that calls itself narrative" "" "$(data "AI in liver imaging" "This article is a narrative review rather than a systematic review." "")"
ck "  and it says so" 1 "$(python3 "$SCRIPT" --manuscript "$TMP/data.md" --out "$TMP/r.json" | grep -c 'note: no Data Availability')"
ck "  but a named journal still asks" 1 "$(run --manuscript "$TMP/data.md" --journal radiology)"
ck "  and so does --require" 1 "$(run --manuscript "$TMP/data.md" --require data_availability)"
ck "a narrative review with Results" "$MISS" "$(data "AI in liver imaging: a narrative review" "We searched PubMed.")"
ck "a systematic review" "$MISS" "$(data "AI in liver imaging: a systematic review" "Unlike this narrative review, others pooled." "")"
ck "a trial of a lecture" "$MISS" "$(data "Effect of a lecture on anxiety" "We enrolled 40 patients." "")"

echo "----"
echo "test_disclosure_availability: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
