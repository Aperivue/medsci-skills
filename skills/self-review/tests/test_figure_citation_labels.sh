#!/usr/bin/env bash
# Regression test: the summary line must name the defect it found, and a document-level fact must be
# stated once.
#
# `check_figure_citation` emits five verdicts, only two of which are orphans. Its summary line
# counted by SEVERITY and printed the result as a KIND:
#
#     REVIEW: 3 orphan float(s).
#
# — on the repository's own `demo/01_wisconsin_bc`, where the orphan count is zero and all three
# findings were FIGURE_NOT_EMBEDDED. A reader is told to go looking for uncited floats that do not
# exist.
#
# And FIGURE_NOT_EMBEDDED was emitted once per caption while its condition is document-level
# (`not IMG_LINK_RE.search(text)` — true or false for the whole file, never per figure). Three
# figures produced three claims of one fact; across the three demo manuscripts, 8 claims for 3
# documents, inflating every count downstream that treats a claim as a finding.
#
# Evidence for this fix comes from `demo/` only. `_corpus/heldout/` was not read — see CLAUDE.md.
set -u

REPO_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
D="$REPO_ROOT/skills/self-review/scripts/check_figure_citation.py"
WORK="$(mktemp -d -t figcite_test.XXXXXX)"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ck() {
  local label="$1" expected="$2" actual="$3"
  if [ "$expected" = "$actual" ]; then
    printf '  PASS  %-50s %s\n' "$label" "$actual"
    pass=$((pass + 1))
  else
    printf '  FAIL  %-50s expected=%s actual=%s\n' "$label" "$expected" "$actual"
    fail=$((fail + 1))
  fi
}

# --- fixtures ------------------------------------------------------------------------------------
# Captioned and cited, but the manuscript embeds no image at all.
cat > "$WORK/not_embedded.md" <<'EOF'
## Results

Enrolment is shown in Figure 1, survival in Figure 2 and calibration in Figure 3.

**Figure 1.** Study flow diagram.

**Figure 2.** Kaplan-Meier survival curves.

**Figure 3.** Calibration plot.
EOF

# A genuine orphan: Figure 2 is captioned and never cited. An image IS embedded, so the
# not-embedded branch stays silent and the orphan branch is the only thing left.
cat > "$WORK/orphan.md" <<'EOF'
## Results

Enrolment is shown in Figure 1.

**Figure 1.** Study flow diagram.

![flow](figures/flow.png)

**Figure 2.** A figure nobody mentions.
EOF

# Clean: captioned, cited, embedded.
cat > "$WORK/clean.md" <<'EOF'
## Results

Enrolment is shown in Figure 1.

**Figure 1.** Study flow diagram.

![flow](figures/flow.png)
EOF

summary_line() { python3 "$D" --manuscript "$WORK/$1" 2>/dev/null | tail -1; }
jq_field() {  # jq_field <fixture> <summary key> [flag]
  python3 "$D" --manuscript "$WORK/$1" ${3:-} --out "$WORK/$1.json" --quiet >/dev/null 2>&1
  python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['summary'][sys.argv[2]])" \
    "$WORK/$1.json" "$2"
}

echo "==== the summary line must not report orphans that are not there ===="
ck "no 'orphan' in the not-embedded summary" no \
   "$(summary_line not_embedded.md | grep -qi orphan && echo yes || echo no)"
ck "a text without images is no finding" 0 "$(jq_field not_embedded.md n_claims)"
ck "  it says that the image files were not checked" yes \
   "$(summary_line not_embedded.md | grep -q '^Not checked: .*3 captioned figure' && echo yes || echo no)"
ck "  and never calls the figures embedded" 0 \
   "$(python3 "$D" --manuscript "$WORK/not_embedded.md" | grep -c 'and embedded')"
ck "under --require-embedded it names what it found" yes \
   "$(python3 "$D" --manuscript "$WORK/not_embedded.md" --require-embedded | tail -1 | grep -qi 'no image embedded' && echo yes || echo no)"
ck "n_orphan is 0"        0 "$(jq_field not_embedded.md n_orphan --require-embedded)"
ck "n_not_embedded is 1"  1 "$(jq_field not_embedded.md n_not_embedded --require-embedded)"

echo "==== a document-level fact is stated once, and names every figure ===="
ck "3 captioned figures -> 1 claim" 1 "$(jq_field not_embedded.md n_claims --require-embedded)"
for n in 1 2 3; do
  ck "  claim names Figure $n" yes \
     "$(python3 -c "
import json,sys
d=json.load(open(sys.argv[1]))
print('yes' if 'Figure $n' in d['claims'][0]['detail'] else 'no')" "$WORK/not_embedded.md.json")"
done

echo "==== NEGATIVE CONTROLS — a real orphan is still an orphan ===="
ck "orphan fixture: n_orphan is 1"          1 "$(jq_field orphan.md n_orphan)"
ck "orphan fixture: summary says 'orphan'"  yes \
   "$(summary_line orphan.md | grep -qi 'orphan float' && echo yes || echo no)"
ck "orphan fixture: not_embedded is 0"      0 "$(jq_field orphan.md n_not_embedded)"
ck "clean manuscript: no claims"            0 "$(jq_field clean.md n_claims)"
ck "clean manuscript: says OK"              yes \
   "$(summary_line clean.md | grep -q '^OK:' && echo yes || echo no)"

echo "==== captions without a full stop, and callouts to a float that is not there ===="
python3 - "$D" <<'PY'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("d", sys.argv[1]); d = importlib.util.module_from_spec(spec); spec.loader.exec_module(d)
CAP = "\n\n**Figure 1** Study flow\n\n**Figure 2** ROC curves\n\n**Table 1** Baseline\n"
cases = [  # text, the verdicts besides FIGURE_NOT_EMBEDDED
    ("See Figures 1 and 2 and Table 1." + CAP, []),
    ("See Figs. 1-2 and Table1." + CAP, []),
    ("See Figure 1 and Table 1." + CAP, ["FIGURE_ORPHAN"]),
    ("See Figures 1, 2 and 4 and Table 1." + CAP, ["FIGURE_CALLOUT_NO_CAPTION"]),
    ("See Figures 1 and 2, Table 1 and Table 3." + CAP, ["TABLE_CALLOUT_NO_CAPTION"]),
    ("See Figs. 1c, d and 2 and Table 1." + CAP, []),
    ("See Figures 1 and 2, Table 1 and Supplementary Table 7." + CAP, []),
    ("See Figures 1 and 2, Table 1, and Table 4 in S3 File." + CAP, []),
    ("See Figures 1 and 2 and Table 1. | source Table 5 |" + CAP, []),
    ("See Figures 1 and 2, Table 1 and Table 2A." + CAP + "\n**Table 2a** Parts\n", []),
    ("Figures 1 and 2, 12 patients. Table 1." + CAP, []),
    ("See Figure 1 (Figure 1, 2 of 30 patients) and Table 1." + CAP, ["FIGURE_ORPHAN"]),
    ("See Figures 1 and 2 and Table 1. Accuracy against the reference standard is in Table 9." + CAP, ["TABLE_CALLOUT_NO_CAPTION"]),
    ("See Figures 1 and 2 and Table 1. We referred patients (Figure 9)." + CAP, ["FIGURE_CALLOUT_NO_CAPTION"]),
    ("See Figures 1 and 2 and Table 1. Online surveys were sent (Figure 9)." + CAP, ["FIGURE_CALLOUT_NO_CAPTION"]),
    ("See Figures 1 and 2, Table 1 and online Figure 9." + CAP, []),
    ("See Figs. 1-4 and Table 1." + CAP, ["FIGURE_CALLOUT_NO_CAPTION"] * 2),
    ("See Figures 1 and 2, Table 1 and Figure 3-1." + CAP, []),
    ("As shown in Figure 1, 2 died. See Table 1." + CAP, ["FIGURE_ORPHAN"]),
    ("See Figure 1, 2 and Table 1." + CAP, []),
    ("See Figure 1 and 2 (Table 1)." + CAP, []),
    ("See Figure 1 and 2 (Table 1). See Figure 1 and 9." + CAP, ["FIGURE_CALLOUT_NO_CAPTION"]),
    ("See Figure 1 and 2 (Table 1). As in Figure 1, 9 died." + CAP, []),
    ("See Figures 1, 2, Supplementary Figure S1 and Table 1." + CAP, []),
    ("See Figure 1, Table 1 and Supplementary Figures 1 and 2." + CAP, ["FIGURE_ORPHAN"]),
    ("See Table 1 (Figure 1, 2)." + CAP, []),
    ("See Figures 1 and 2, Table 1 and Web Appendix Figure 9." + CAP, []),
    ("See Figures 1 and 2 and Table 1." + CAP + "\n**Figure 3** shows the workflow of the study.\n", []),
]
cases += [("See Figure 1 and Figure 2.\n\n**Figure 2.** ROC\n\n" + c, []) for c in (
    "![Figure 1. Flow](a.png)", "***Figure 1.*** Flow", "__Figure 1.__ Flow", "_Figure 1._ Flow", "> **Figure 1.** Flow",
    "Fig.1. Flow", "<b>Figure 1.</b> Flow", "![Figure 1](a.png)")]
cases += [("See Table 1 and Table 2.\n\n**Table 1.** Baseline\n\n: Table 2. Outcomes\n", [])]
cases += [("See Figures 1 and 2, Table 1. " + x + CAP, w) for x, w in (
    ('Table 3 in Additional file 1', []),
    ('Table 3 (Additional file 1)', []),
    ('Table 3 in Multimedia Appendix 1', []),
    ('Table 3 (Supplementary Material)', []),
    ('Table 3 in the Data Supplement', []),
    ('Table 3 of the protocol', []),
    ('Table 3 of the STARD 2015 explanation', []),
    ('Table 3 in the main text', ['TABLE_CALLOUT_NO_CAPTION']),
    ('as Table 3 of women shows', ['TABLE_CALLOUT_NO_CAPTION']),
)]
d.check("**Figure 1" + " " * 3000 + "x")   # must not take minutes
bad = 0
for text, want in cases:
    got = [c["verdict"] for c in d.check(text) if c["verdict"] != "FIGURE_NOT_EMBEDDED"]
    if got != want:
        bad += 1; print("  FAIL ", repr(text[:70]), "expected", want, "got", got)
raise SystemExit(bad)
PY
ck "all caption and callout cases" 0 "$?"
printf 'See Figure 1.\n\nFigure 1 Study flow\n' > "$WORK/unread.md"
python3 "$D" --manuscript "$WORK/unread.md" --strict > "$WORK/unread.out" 2>&1
ck "callouts but no caption read: exit 2" 2 "$?"
printf 'See Figs. 1-3.\n' > "$WORK/range.md"
python3 "$D" --manuscript "$WORK/range.md" --strict > /dev/null 2>&1
ck "a hyphenated range and no caption: exit 2" 2 "$?"
ck "  and it does not say OK" 0 "$(grep -c '^OK' "$WORK/unread.out")"

echo "==== the documented exit contract is real: Major IS reachable ===="
python3 "$D" --manuscript "$WORK/not_embedded.md" --require-embedded --strict >/dev/null 2>&1
ck "--require-embedded --strict exits 1"    1 "$?"
python3 "$D" --manuscript "$WORK/not_embedded.md" --strict >/dev/null 2>&1
ck "without --require-embedded it exits 0"  0 "$?"

echo
echo "  passed=$pass failed=$fail"
[ "$fail" -eq 0 ] || exit 1
echo "OK: the summary names the defect it found, and one fact is stated once."
