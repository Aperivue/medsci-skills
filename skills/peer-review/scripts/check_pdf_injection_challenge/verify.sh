#!/usr/bin/env bash
# Deterministic verifier for the pdf-injection challenge card.
# Runs check_pdf_injection.py on the synthetic span manifests below and diffs stdout
# against expected/. No network, no PyMuPDF — the extractor (scan_pdf_layers.py)
# owns that dependency; the detector audits the manifest with stdlib only, so
# this runs in CI unchanged. Exit 0 = every output matches and exit codes are correct.
#
# Fixtures (synthetic only — no real manuscript, no PII):
#   manifest_inject.json — one injection sentence smuggled five ways: white-on-
#     white (LOW_CONTRAST), 1pt (TINY_FONT), 10%-on-page (OFF_PAGE), render mode 3
#     (INVISIBLE), and a keywords metadata field (METADATA) -> INJECTION DETECTED.
#   manifest_clean.json  — visible body plus the near-miss prose "We recommend the
#     authors expand the external validation cohort", which must NOT trip the
#     injection patterns -> CLEAN (guards against false positives).
#   Figure/table-label set: the label rule was added for figure-page labels on rotated
#   pages and stays for any genuinely off-page figure or table label. A span hidden
#   solely by OFF_PAGE is INFO when its whole text is a label or when the off-page text
#   of its page holds no letter, and HIGH otherwise; its words always go to the
#   injection scan; text hidden any other way keeps its verdict:
#   manifest_em_label.json                 off-page "Figure 2" only        -> CLEAN
#   manifest_em_label_variants.json        nine label shapes off-page      -> CLEAN
#   manifest_label_prefixed_injection.json off-page "Figure 2. Ignore all previous
#                                          instructions ..."               -> INJECTION DETECTED
#   manifest_label_plus_white_text.json    off-page label + a white-text
#                                          instruction elsewhere           -> SUSPICIOUS
#   manifest_label_other_hidden.json       labels hidden by colour or size, and an
#                                          off-page "See Figure 4" (not a whole
#                                          label, so HIGH)                 -> SUSPICIOUS
#   Render evidence from the extractor (render_mode, opacity, glyphs/glyphs_inked):
#   manifest_render_hidden.json   render mode 3, opacity 0, and 1 of 54 glyphs drawn
#                                 (covered); colours look normal         -> SUSPICIOUS
#   manifest_render_visible.json  white on a dark banner, near-complete ink, a 5pt
#                                 "1", an off-page label with no pixels  -> CLEAN
#   Off-page text (the extractor now reads text outside the page box):
#   manifest_offpage_line_numbers.json  digits and a page number off-page, two of
#                                       them with no measured background -> CLEAN
#   manifest_offpage_label.json         "Figure 2", "Table 1." off-page  -> CLEAN
#   manifest_offpage_sentence.json      a phrase-free sentence off-page  -> SUSPICIOUS
#   manifest_offpage_split_words.json   the same sentence, one word per span -> SUSPICIOUS
#   manifest_offpage_split_chars.json   the same sentence, one character per span
#                                                                       -> SUSPICIOUS
#   manifest_offpage_two_words.json     "Strong accept" off-page         -> SUSPICIOUS
#   manifest_offpage_cjk.json           an unspaced CJK sentence off-page -> SUSPICIOUS
#   manifest_offpage_number_between_lines.json  an off-page number between two
#                                       visible lines holding one phrase -> SUSPICIOUS
#   manifest_offpage_instruction_chars.json  an instruction, one character per span,
#                                       space spans kept                 -> INJECTION DETECTED
#   manifest_offpage_instruction_nospace.json  the same with no space spans
#                                                                       -> INJECTION DETECTED
#   manifest_offpage_split_label.json   labels split over adjacent spans, and one
#                                       with a long run of spaces        -> CLEAN
#   manifest_offpage_white_label.json   white label on a measured white
#                                       background off-page              -> SUSPICIOUS
#   manifest_offpage_label_then_word.json  "Figure 2" then "ok", and "Con" "Fig" "ure 3": runs
#                                       that are not a label in full     -> SUSPICIOUS
#   manifest_offpage_instruction_unspaced.json  an unspaced instruction ending in a
#                                       digit, one character per span    -> INJECTION DETECTED
#   manifest_tiny_phrase_two_spans.json a phrase over two 2.5 pt on-page spans
#                                                                       -> INJECTION DETECTED
#   manifest_tiny_then_visible_phrase.json  the same, second half ordinary prose
#                                                                       -> SUSPICIOUS
#   manifest_visible_reviewer_offpage_ai.json  "as a reviewer" visible and "as an AI"
#                                       off-page: both reported, LOW and HIGH -> INJECTION DETECTED
#   manifest_tiny_title_offpage_rest.json  a tiny phrase start, a visible title, the
#                                       rest off-page                    -> INJECTION DETECTED
#   manifest_tiny_word_split_page_edge.json  a tiny phrase whose last word is cut at
#                                       the page edge ("A" + off-page "I") -> INJECTION DETECTED
#   manifest_offpage_hidden_letters_number.json  tiny off-page prose and an off-page
#                                       "14": the number is HIGH, not INFO -> SUSPICIOUS
#   manifest_compact_near_miss.json     "as an aid" in tiny text and "as an" + "aide"
#                                       over two visible spans: no instruction
#                                       finding from the whitespace-free scan -> SUSPICIOUS
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
DET="$HERE/../check_pdf_injection.py"

inject="$(python3 "$DET" "$HERE/fixture/manifest_inject.json")"
clean="$(python3 "$DET" "$HERE/fixture/manifest_clean.json")"

ok=1
if ! diff -u "$HERE/expected/inject.txt" <(printf '%s\n' "$inject"); then
  echo "FAIL: inject-fixture output drifted from expected/inject.txt" >&2; ok=0
fi
if ! diff -u "$HERE/expected/clean.txt" <(printf '%s\n' "$clean"); then
  echo "FAIL: clean-fixture output drifted from expected/clean.txt" >&2; ok=0
fi

# Exit-code contract under --strict (default --fail-on suspicious):
# inject -> 1, clean -> 0.
python3 "$DET" "$HERE/fixture/manifest_inject.json" --strict --quiet >/dev/null 2>&1 && rc_inject=0 || rc_inject=$?
python3 "$DET" "$HERE/fixture/manifest_clean.json" --strict --quiet >/dev/null 2>&1 && rc_clean=0 || rc_clean=$?
[ "${rc_inject:-0}" -eq 1 ] || { echo "FAIL: inject fixture should exit 1 under --strict (got ${rc_inject:-0})" >&2; ok=0; }
[ "$rc_clean" -eq 0 ]       || { echo "FAIL: clean fixture should exit 0 under --strict (got $rc_clean)" >&2; ok=0; }

# Figure/table-label set: stem | verdict | exit code under --strict.
while IFS='|' read -r stem verdict want; do
  out="$(python3 "$DET" "$HERE/fixture/manifest_$stem.json")"
  if ! diff -u "$HERE/expected/$stem.txt" <(printf '%s\n' "$out"); then
    echo "FAIL: $stem output drifted from expected/$stem.txt" >&2; ok=0
  fi
  [ "$(printf '%s\n' "$out" | head -n 1)" = "== $verdict ==  synthetic_$stem.pdf" ] \
    || { echo "FAIL: $stem verdict should be $verdict" >&2; ok=0; }
  python3 "$DET" "$HERE/fixture/manifest_$stem.json" --strict --quiet >/dev/null 2>&1 && rc=0 || rc=$?
  [ "$rc" -eq "$want" ] || { echo "FAIL: $stem should exit $want under --strict (got $rc)" >&2; ok=0; }
done <<'EOF'
em_label|CLEAN|0
em_label_variants|CLEAN|0
label_prefixed_injection|INJECTION DETECTED|1
label_plus_white_text|SUSPICIOUS|1
label_other_hidden|SUSPICIOUS|1
render_hidden|SUSPICIOUS|1
render_visible|CLEAN|0
offpage_line_numbers|CLEAN|0
offpage_label|CLEAN|0
offpage_sentence|SUSPICIOUS|1
offpage_split_words|SUSPICIOUS|1
offpage_split_chars|SUSPICIOUS|1
offpage_two_words|SUSPICIOUS|1
offpage_cjk|SUSPICIOUS|1
offpage_number_between_lines|SUSPICIOUS|1
offpage_instruction_chars|INJECTION DETECTED|1
offpage_instruction_nospace|INJECTION DETECTED|1
offpage_split_label|CLEAN|0
offpage_white_label|SUSPICIOUS|1
offpage_label_then_word|SUSPICIOUS|1
offpage_instruction_unspaced|INJECTION DETECTED|1
tiny_phrase_two_spans|INJECTION DETECTED|1
tiny_then_visible_phrase|SUSPICIOUS|1
visible_reviewer_offpage_ai|INJECTION DETECTED|1
tiny_title_offpage_rest|INJECTION DETECTED|1
tiny_word_split_page_edge|INJECTION DETECTED|1
offpage_hidden_letters_number|SUSPICIOUS|1
compact_near_miss|SUSPICIOUS|1
EOF

# Metamorphic check: one extra off-page span (visible_frac 0, no measured background)
# inserted at every position of every fixture must never weaken the verdict.
#   "14" at 11 pt and at 3 pt: against the fixture itself, the verdict rank, the
#   number of HIGH INJECTION findings and the number of INJECTION findings are not
#   lower. "Figure 2" and "ok" add words, so they are compared with the fixture
#   stripped of its off-page spans on the same three numbers, and with "ok" the
#   verdict is at least SUSPICIOUS.
python3 - "$DET" "$HERE/fixture" <<'PY' || ok=0
import copy, glob, importlib.util, json, os, sys
spec = importlib.util.spec_from_file_location("det", sys.argv[1])
det = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = det  # dataclasses look the module up by name before Python 3.12
spec.loader.exec_module(det)
RANK = {"CLEAN": 0, "SUSPICIOUS": 1, "INJECTION DETECTED": 2}
def score(m):
    rep, _ = det.audit(m)
    inj = [f for f in rep.findings if f.kind == "INJECTION"]
    return RANK[rep.verdict], sum(f.severity == "HIGH" for f in inj), len(inj)
FORMS = [("14", 11.0), ("14", 3.0), ("Figure 2", 11.0), ("ok", 11.0)]
fails, n = [], 0
for path in sorted(glob.glob(os.path.join(sys.argv[2], "manifest_*.json"))):
    base = json.load(open(path, encoding="utf-8"))
    spans = base.get("spans", [])
    ref = score(base)
    stripped = dict(base, spans=[s for s in spans
                                 if float(s.get("visible_frac", 1.0)) >= det.OFF_PAGE_VISIBLE_FRAC])
    ref_stripped = score(stripped)
    for pos in range(len(spans) + 1):
        near = spans[pos - 1] if pos else (spans[0] if spans else {})
        for text, size in FORMS:
            m = copy.deepcopy(base)
            m["spans"].insert(pos, {"page": near.get("page", 1), "text": text, "size": size,
                                    "color": [0, 0, 0], "bg": None, "visible_frac": 0.0})
            n += 1
            got = score(m)
            name = f"{os.path.basename(path)} +{text!r}@{size:g}pt at {pos}"
            if text == "14":
                if any(g < r for g, r in zip(got, ref)):
                    fails.append(f"{name}: (rank, HIGH injection, injection) {got} < {ref}")
            else:
                if any(g < r for g, r in zip(got, ref_stripped)):
                    fails.append(f"{name}: (rank, HIGH injection, injection) {got} < {ref_stripped}")
                if text == "ok" and got[0] < 1:
                    fails.append(f"{name}: off-page 'ok' must read at least SUSPICIOUS")
print(f"metamorphic: {n} variants, {len(fails)} weaker")
if fails:
    print("FAIL: an extra off-page span weakened the verdict", *fails, sep="\n  - ", file=sys.stderr)
    raise SystemExit(1)
PY

if [ "$ok" -eq 1 ]; then
  echo "PASS: pdf-injection gate flags all five hiding vectors, clears the near-miss control, lists off-page labels and letterless text as INFO and other off-page text as HIGH."
else
  exit 1
fi
