#!/usr/bin/env bash
# Per-publisher fidelity test for the held-out corpus renderer.
#
# WHY PER PUBLISHER AND NOT OVERALL
#   Publishers disagree about WHERE a disclosure lives in JATS. A renderer that knows one
#   publisher's location drops the others' — and a dropped section does not read as a missing
#   signal, it reads as a FIRE. So the corpus acquires a bias correlated with JOURNAL rather than
#   with quality, which for a benchmark is worse than noise: it is systematic, and it aligns with
#   a variable nobody thought to control.
#
#   An "overall" fidelity check passes as soon as one shape works. This one asserts each shape
#   separately, so the failure names the publisher.
#
# Every fixture below is a synthetic JATS document written for this test. Network-free.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
R="$HERE/render_jats.py"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

fail() { echo "FAIL: $*" >&2; exit 1; }

# $1 name, $2 rendered file, $3.. required strings
must_contain() {
  local who="$1" f="$2"; shift 2
  for needle in "$@"; do
    grep -qF -- "$needle" "$f" || fail "$who: renderer dropped \"$needle\""
  done
}
# A label that a line-anchored section finder must be able to see: it has to START a line.
must_start_line() {
  local who="$1" f="$2"; shift 2
  for needle in "$@"; do
    grep -qE "^[*]{0,2}${needle}" "$f" \
      || fail "$who: \"$needle\" exists but not at line start — a line-anchored finder cannot see it"
  done
}

# ---------------------------------------------------------------------------------------------
# JAMA shape: everything lives in <author-notes> as sibling <fn> blocks. Flattening them into one
# paragraph is what put every label mid-line in the first corpus.
# ---------------------------------------------------------------------------------------------
cat > "$TMP/jama.xml" <<'EOF'
<article><front><article-meta>
<title-group><article-title>A Randomized Trial of Something</article-title></title-group>
<contrib-group>
  <contrib contrib-type="author"><name><surname>Guo</surname><given-names>Lixin</given-names></name></contrib>
  <contrib contrib-type="author"><name><surname>Xi</surname><given-names>Yue</given-names></name></contrib>
</contrib-group>
<abstract><sec><title>Question</title><p>Does it work?</p></sec></abstract>
<author-notes>
  <fn><p>Funding/Support: Supported by grant 12345.</p></fn>
  <fn><p>Data Sharing Statement: See Supplement 3.</p></fn>
  <fn><p>Conflict of Interest Disclosures: None reported.</p></fn>
</author-notes>
</article-meta></front>
<body><sec><title>Methods</title><p>We randomized 405 adults<xref ref-type="bibr">12</xref>.</p></sec></body>
<back><ref-list><ref><mixed-citation>Smith J. A paper. J Med. 2024;1:1-9.</mixed-citation></ref></ref-list></back>
</article>
EOF
python3 "$R" --xml "$TMP/jama.xml" --out "$TMP/jama.md" >/dev/null
must_contain "jama" "$TMP/jama.md" \
  "A Randomized Trial of Something" "Lixin Guo, Yue Xi" \
  "Funding/Support:" "Data Sharing Statement:" "Conflict of Interest Disclosures:" \
  "We randomized 405 adults" "Smith J. A paper."
must_start_line "jama" "$TMP/jama.md" \
  "Funding/Support:" "Data Sharing Statement:" "Conflict of Interest Disclosures:"
# The xref number must NOT be inlined into the sentence — that is our converter writing citations.
grep -qF "405 adults12" "$TMP/jama.md" \
  && fail "jama: an <xref> was inlined into the prose — a citation-density check would measure us"

# ---------------------------------------------------------------------------------------------
# PLOS shape: funding in <funding-group>, data availability in <custom-meta>. Neither is a section
# and neither is in <body>, so a body-only renderer reports both as absent.
# ---------------------------------------------------------------------------------------------
cat > "$TMP/plos.xml" <<'EOF'
<article><front><article-meta>
<title-group><article-title>An Open Access Study</article-title></title-group>
<contrib-group><contrib contrib-type="author"><name><surname>Doe</surname><given-names>Jane</given-names></name></contrib></contrib-group>
<abstract><p>Unsectioned abstract text.</p></abstract>
<funding-group><funding-statement>This work was funded by NIH R01.</funding-statement></funding-group>
<custom-meta-group>
  <custom-meta><meta-name>data-availability</meta-name><meta-value>All data are within the manuscript.</meta-value></custom-meta>
  <custom-meta><meta-name>pmc-simple-viewer</meta-name><meta-value>true</meta-value></custom-meta>
</custom-meta-group>
</article-meta></front>
<body><sec><title>Results</title><p>Everything worked.</p></sec></body>
</article>
EOF
python3 "$R" --xml "$TMP/plos.xml" --out "$TMP/plos.md" >/dev/null
must_contain "plos" "$TMP/plos.md" \
  "An Open Access Study" "Jane Doe" "Unsectioned abstract text." \
  "This work was funded by NIH R01." "All data are within the manuscript."
must_start_line "plos" "$TMP/plos.md" "Data Availability:"
grep -qF "pmc-simple-viewer" "$TMP/plos.md" \
  && fail "plos: PMC housekeeping metadata leaked into the corpus — detectors would read our pipeline"

# ---------------------------------------------------------------------------------------------
# Elsevier shape: "Declaration of competing interest" is a BACK SECTION, not author-notes.
# ---------------------------------------------------------------------------------------------
cat > "$TMP/elsevier.xml" <<'EOF'
<article><front><article-meta>
<title-group><article-title>A Systematic Review</article-title></title-group>
<contrib-group><contrib contrib-type="author"><name><surname>Roe</surname><given-names>Richard</given-names></name></contrib></contrib-group>
</article-meta></front>
<body><sec><title>Introduction</title><p>Background prose.</p></sec></body>
<back>
  <sec><title>Declaration of competing interest</title><p>The authors declare none.</p></sec>
  <ack><p>We thank the librarians.</p></ack><ack><title>Funding:</title><p>Grant 7.</p></ack>
  <ref-list><ref><mixed-citation>Roe R. Prior work. 2023.</mixed-citation></ref></ref-list>
</back>
</article>
EOF
python3 "$R" --xml "$TMP/elsevier.xml" --out "$TMP/elsevier.md" >/dev/null
must_contain "elsevier" "$TMP/elsevier.md" \
  "Declaration of competing interest" "The authors declare none." "We thank the librarians." "## Funding:" "Grant 7." \
  "Roe R. Prior work."
must_start_line "elsevier" "$TMP/elsevier.md" "## Declaration of competing interest"

# ---------------------------------------------------------------------------------------------
# MDPI shape: contributions in a back <fn-group>, with an EM DASH inside the CRediT term.
# The dash is ledger C5 — the term scan shredded "Writing—original draft" at the dash.
# ---------------------------------------------------------------------------------------------
cat > "$TMP/mdpi.xml" <<'EOF'
<article><front><article-meta>
<title-group><article-title>A Radiomics Study</article-title></title-group>
<contrib-group>
  <contrib contrib-type="author"><name><surname>Rossi</surname><given-names>Paolo</given-names></name></contrib>
</contrib-group>
</article-meta></front>
<body><sec><title>Methods</title><p>Features were extracted.</p></sec></body>
<back>
  <fn-group>
    <fn><p>Author Contributions: Conceptualization, P.R.; Writing—original draft preparation, P.R.</p></fn>
    <fn><p>Data Availability Statement: Data are available on request.</p></fn>
  </fn-group>
</back>
</article>
EOF
python3 "$R" --xml "$TMP/mdpi.xml" --out "$TMP/mdpi.md" >/dev/null
must_contain "mdpi" "$TMP/mdpi.md" \
  "Author Contributions:" "Writing—original draft preparation" "Data Availability Statement:"
must_start_line "mdpi" "$TMP/mdpi.md" "Author Contributions:" "Data Availability Statement:"
grep -qF "Writing—original draft" "$TMP/mdpi.md" \
  || fail "mdpi: the em dash inside a CRediT term did not survive rendering"

# ---------------------------------------------------------------------------------------------
# BMC / Springer shape: declarations as nested back sections under one parent.
# ---------------------------------------------------------------------------------------------
cat > "$TMP/bmc.xml" <<'EOF'
<article><front><article-meta>
<title-group><article-title>A Cohort Study</article-title></title-group>
<contrib-group>
  <contrib contrib-type="author"><name><surname>Kim</surname><given-names>Minji</given-names></name></contrib>
  <contrib contrib-type="author"><collab>The Consortium Group</collab></contrib>
</contrib-group>
</article-meta></front>
<body><sec><title>Discussion</title><p>Interpretation.</p></sec></body>
<back><sec><title>Declarations</title>
  <sec><title>Availability of data and materials</title><p>Datasets are in the repository.</p></sec>
  <sec><title>Competing interests</title><p>The authors declare no competing interests.</p></sec>
</sec></back>
</article>
EOF
python3 "$R" --xml "$TMP/bmc.xml" --out "$TMP/bmc.md" >/dev/null
must_contain "bmc" "$TMP/bmc.md" \
  "Availability of data and materials" "Datasets are in the repository." \
  "Competing interests" "The Consortium Group"
# A heading must never be fused to the paragraph that follows it. This is not hypothetical: the
# throwaway renderer that built the first corpus emitted
#     Competing interestsThe authors declare that they have no competing interests.
# and check_disclosure_availability anchors its section match with \b, which cannot fire between
# "s" and "T". Four of twelve papers were therefore reported as having NO conflict-of-interest
# statement while plainly carrying one — a false positive manufactured by our own converter and
# indistinguishable, at the point of reading, from a detector defect (the Class B trap).
# Found by the metamorphic probe, which is the only thing that ever looked.
for H in "Competing interests" "Availability of data and materials"; do
  grep -qE "^#{2,4} ${H}\s*$" "$TMP/bmc.md" \
    || fail "bmc: \"${H}\" is not a heading on its own line — a fused heading is invisible to a \\b-anchored section finder"
done
# And prove the assertion has teeth. Mutating THIS renderer cannot easily produce a fused heading
# (it joins its parts on newlines), so the check is verified against the defect directly: the exact
# byte sequence the old converter produced must fail the same grep. An assertion never shown to
# fail is an assertion nobody has tested.
printf 'Competing interestsThe authors declare that they have no competing interests.\n' \
  > "$TMP/fused.md"
grep -qE "^#{2,4} Competing interests\s*$" "$TMP/fused.md" \
  && fail "the heading-boundary check passes on a FUSED heading — it detects nothing"

# ---------------------------------------------------------------------------------------------
# BMJ shape: funding and competing interests in <notes><fn-group>, with no title.
# ---------------------------------------------------------------------------------------------
cat > "$TMP/bmj.xml" <<'EOF'
<article><front><article-meta>
<title-group><article-title>A Meta-analysis</article-title></title-group>
<contrib-group><contrib contrib-type="author"><name><surname>Poe</surname><given-names>Ann</given-names></name></contrib></contrib-group>
<custom-meta-group><custom-meta><meta-name>pmc-status-live</meta-name><meta-value>yes</meta-value></custom-meta></custom-meta-group>
</article-meta></front>
<body><sec><title>Methods</title><p>We pooled trials.</p></sec></body>
<back><notes><fn-group>
  <fn><p>Funding: Supported by a public grant.</p></fn>
  <fn><p>Competing interests: None declared.</p></fn>
</fn-group></notes></back>
</article>
EOF
python3 "$R" --xml "$TMP/bmj.xml" --out "$TMP/bmj.md" >/dev/null
must_start_line "bmj" "$TMP/bmj.md" "Funding:" "Competing interests:"
grep -qi "pmc.status" "$TMP/bmj.md" && fail "bmj: PMC housekeeping metadata leaked into the corpus"

# ---------------------------------------------------------------------------------------------
# Citations, tables and floats. Dropping any of them makes a detector speak about the converter
# (no citations in Methods) or leaves it nothing to read (a table check that never saw a table).
# ---------------------------------------------------------------------------------------------
cat > "$TMP/floats.xml" <<'EOF'
<article><front><article-meta>
<title-group><article-title>An Author Manuscript</article-title></title-group>
</article-meta></front>
<body><sec><title>Methods</title>
<p>We enrolled 405 adults<sup><xref rid="R1" ref-type="bibr">1</xref>,<xref rid="R3" ref-type="bibr">3</xref></sup> at 2 sites.<sup><xref rid="R1" ref-type="bibr">1</xref>&#8211;<xref rid="R3" ref-type="bibr">3</xref></sup> Counts were 10<sup>9</sup>/L (<xref ref-type="table" rid="T1">Table 1</xref>).</p>
<p>A bracketed style [<xref rid="R2" ref-type="bibr">2</xref>] and (as in <xref rid="R2" ref-type="bibr">2</xref>).
<table-wrap id="T9"><label>Table 9</label><caption><p>Nested.</p></caption><table><tr><td>nestedcell</td></tr></table></table-wrap> The sentence goes on.</p>
</sec></body>
<back><ref-list>
<ref id="R1"><mixed-citation>A.</mixed-citation></ref><ref id="R2"><mixed-citation>B.</mixed-citation></ref><ref id="R3"><mixed-citation>C.</mixed-citation></ref>
</ref-list></back>
<floats-group><table-wrap id="T1"><label>Table 1</label><caption><p>Baseline.</p></caption>
<table><thead><tr><th rowspan="2">Item</th><th colspan="2">Group</th></tr><tr><th>A (n=20)</th><th>B (n=20)</th></tr></thead>
<tbody><tr><td>Female</td><td>10 (50%)</td><td>5 (25%)</td></tr></tbody></table>
<table-wrap-foot><fn><p>Data are n (%).</p></fn></table-wrap-foot></table-wrap></floats-group>
</article>
EOF
python3 "$R" --xml "$TMP/floats.xml" --out "$TMP/floats.md" >/dev/null
must_contain "floats" "$TMP/floats.md" \
  "405 adults[1,3] at 2 sites.[1–3]" "10^9/L (Table 1)" "bracketed style [2] and (as in [2])." \
  "The sentence goes on." "**Table 1** Baseline." "| Item | Group | Group |" \
  "| Item | A (n=20) | B (n=20) |" "| Female | 10 (50%) | 5 (25%) |" "Data are n (%)." "| nestedcell |"
grep -E "bracketed style" "$TMP/floats.md" | grep -q "nestedcell" \
  && fail "floats: a table inside a paragraph was fused into its sentence"

# Layouts that lose or fuse content in a renderer that handles only the simple case above.
cat > "$TMP/layouts.xml" <<'EOF'
<article><front><article-meta>
<title-group><article-title>Layouts</article-title></title-group>
</article-meta></front>
<body><sec><title>Methods</title>
<p>One link to three papers <xref rid="R1 R2 S1" ref-type="bibr">1-3</xref>. Pretty-printed [
  <xref rid="R1" ref-type="bibr">1</xref>,
  <xref rid="R2" ref-type="bibr">2</xref>
]. Dose 10<sup><italic>9</italic></sup>.</p>
<p><xref rid="R2" ref-type="bibr">Smith et al. (2020)</xref> agreed, <xref rid="lost" ref-type="bibr">Jones 2020</xref> did not. See <xref rid="t1">Video 1</xref>. Hyphens [<xref rid="R1" ref-type="bibr">1</xref>&#8208;<xref rid="S1" ref-type="bibr">3</xref>].</p>
<p>One link, first paper only<sup><xref rid="R1" ref-type="bibr">1,2</xref></sup> or a range<sup><xref rid="R1" ref-type="bibr">1-3</xref></sup>. Repeated <xref rid="R1" ref-type="bibr">1-3</xref><xref rid="R2" ref-type="bibr">2</xref>. Too far <xref rid="R1" ref-type="bibr">1-345</xref>. Shifted <xref rid="R2" ref-type="bibr">1,2</xref>.</p>
<p>Before.<boxed-text><label>Box 1</label><caption><title>Key points</title></caption><p>In box.</p></boxed-text> After.</p>
<list><list-item><p>An item.</p><table-wrap><label>Table 2</label><table><tr><td>listcell</td></tr></table></table-wrap></list-item></list>
<table-wrap-group><label>Table 3</label><caption><p>Group caption.</p></caption><table-wrap><table>
<tr><td>10<break/>20</td><td><p>12 (30)</p><p>15 (40)</p></td></tr></table></table-wrap></table-wrap-group>
</sec></body>
<back><ref-list><ref id="R1"><mixed-citation>First.</mixed-citation></ref><ref id="R2"><mixed-citation>Second.</mixed-citation></ref></ref-list>
<notes><title>Compliance</title><notes><title>Conflict of interest</title><p>None declared.</p></notes></notes>
<sec><title>Appendix</title><ref-list><ref id="S1"><mixed-citation>Third.</mixed-citation></ref></ref-list></sec></back>
<floats-group><boxed-text><p>Boxed words.</p></boxed-text></floats-group>
</article>
EOF
python3 "$R" --xml "$TMP/layouts.xml" --out "$TMP/layouts.md" >/dev/null
must_contain "layouts" "$TMP/layouts.md" \
  "three papers [1,2,3]." "Pretty-printed [1,2]." "Dose 10^9." "| listcell |" \
  "**Table 3** Group caption." "| 10 20 | 12 (30) 15 (40) |" "2. Second." "3. Third." "Boxed words." \
  "Smith et al. (2020) [2] agreed, Jones 2020 did not. See Video 1. Hyphens [1–3]." \
  "first paper only[1,2] or a range[1,2,3]. Repeated [1,2,3]. Too far [1]. Shifted [2,3]." "### Conflict of interest" "None declared." \
  "Before. After." "**Box 1** Key points" "In box."

# ---------------------------------------------------------------------------------------------
# The regression that started it: a <body>-only renderer must FAIL this suite, not squeak through.
# Proven by rendering a JAMA fixture and asserting the disclosure block is what carries the labels
# — if a future refactor drops <author-notes>, every assertion above fires, naming the publisher.
# ---------------------------------------------------------------------------------------------
python3 - "$TMP/jama.md" <<'PY' || exit 1
import sys
md = open(sys.argv[1]).read()
labels = ["Funding/Support:", "Data Sharing Statement:", "Conflict of Interest Disclosures:"]
lines = [ln for ln in md.splitlines() if any(ln.startswith(x) for x in labels)]
assert len(lines) == 3, \
    "author-notes were flattened: %d of 3 labels start their own line" % len(lines)
PY

echo "PASS: renderer preserves byline, abstract, body, author-notes (unflattened), funding-group,"
echo "      custom-meta, back sections, fn-groups and references across 6 publisher shapes,"
echo "      and citations, tables and floats."
