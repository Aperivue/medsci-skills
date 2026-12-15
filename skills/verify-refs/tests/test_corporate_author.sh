#!/usr/bin/env bash
# Regression test for verify-refs corporate/collective-author handling (B1).
# Offline (no network): a guideline body double-braced in BibTeX
# (`author = {{EASL} and {EASD}}`, `{{KDIGO CKD Work Group}}`) must be detected as
# a corporate author and EXEMPTED from the personal-name family cross-check — it
# must never be a MISMATCH (which would abort render_pandoc.sh on every
# guideline-citing cohort manuscript). A normal personal-author entry is not
# corporate. Stdlib-only (python3).
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT="$HERE/../scripts/verify_refs.py"
BIB="$HERE/fixtures/corporate_author.bib"
ROOT="$(mktemp -d -t vrc_XXXX)"
trap 'rm -rf "$ROOT"' EXIT

fail=0
check() { local label="$1"; shift
    if "$@" >/dev/null 2>&1; then printf '  PASS  %s\n' "$label"
    else printf '  FAIL  %s\n' "$label"; fail=$((fail+1)); fi
}

[[ -f "$SCRIPT" ]] || { echo "ENV-ERR: script missing" >&2; exit 2; }
[[ -f "$BIB" ]]    || { echo "ENV-ERR: fixture missing" >&2; exit 2; }

python3 "$SCRIPT" "$BIB" --project-root "$ROOT" --offline >/dev/null 2>&1
AUDIT="$ROOT/qc/reference_audit.json"
check "audit JSON written" test -s "$AUDIT"

assert_py() { python3 -c "
import json
d = json.load(open('$AUDIT'))
recs = {r['ref_id']: r for r in d['records']}
$1
"; }

# Double-braced guideline bodies detected as corporate, annotated, never MISMATCH.
for ref in easl2024masld kdigo2024ckd; do
    check "$ref corporate_author True" \
        assert_py "assert recs['$ref']['corporate_author'] is True, recs['$ref']"
    check "$ref annotated corporate (note)" \
        assert_py "assert 'corporate' in recs['$ref'].get('note','').lower(), recs['$ref']"
    check "$ref NOT a MISMATCH / no author-mismatch" \
        assert_py "assert recs['$ref']['status'] != 'MISMATCH' and 'AUTHOR MISMATCH' not in recs['$ref'].get('evidence',''), recs['$ref']"
done

# A normal personal-author entry must NOT be flagged corporate.
check "personal-author entry corporate_author False" \
    assert_py "assert recs['smith2024cohort']['corporate_author'] is False, recs['smith2024cohort']"

# A group beside named people leaves only the group out: the people are still compared.
# CrossRef and PubMed are stubbed, so no network is used.
if python3 - "$HERE/../scripts" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
import verify_refs as v

v.time.sleep = lambda _s: None
TITLE = "Reporting guidelines for parallel group trials"
AUTHORS = []
PUBMED = []

def http_fetch(url, timeout):
    return 200, {"status": "ok", "message": {"title": [TITLE], "author": AUTHORS}}

def efetch(pmid, timeout, titles=None):
    titles.append(TITLE)
    return "OK", "PubMed efetch OK", list(PUBMED), [""] * len(PUBMED)

def esummary(pmid, timeout, titles=None):
    return "OK", "PubMed PMID OK", list(PUBMED)

v.http_fetch, v.verify_pubmed_efetch, v.verify_pubmed_pmid = http_fetch, efetch, esummary
fails = 0

def check(label, rec, want, exempt=None):
    global fails
    v.verify_record(rec, False, 1, use_openalex=False)
    ok = rec.status == want and (exempt is None or ("cross-check skipped" in rec.note) is exempt)
    fails += not ok
    print(("  PASS  " if ok else "  FAIL  ") + label + ("" if ok else f": {rec.status} {rec.note} {rec.evidence}"))

def bib(authors, ident="doi={10.1000/x}"):
    return v.parse_bib("@article{k, author={%s}, title={%s}, %s}" % (authors, TITLE, ident))[0]

def text(authors):
    return v.parse_reference_lines(f"## References\n\n1. {authors}. {TITLE}. J Test. 2010;1:1. doi:10.1000/x\n")[0]

def person(family):
    return {"family": family, "given": "A"}

AUTHORS[:] = [person("Alder"), person("Birch"), person("Cedar"), {"name": "for the ELM Group"}]
check("invented people beside a source group -> MISMATCH", bib("Harlow, P and Venn, Q"), "MISMATCH", False)
check("invented people plus the real group -> MISMATCH",
      bib("Harlow, P and Venn, Q and Reed, S and {ELM Group}"), "MISMATCH", False)
check("invented second author -> MISMATCH", bib("Alder, A and Venn, Q and Cedar, A and {ELM Group}"), "MISMATCH", False)
check("invented extra author -> MISMATCH", bib("Alder, A and Birch, A and Cedar, A and Venn, Q"), "MISMATCH", False)
check("plain text, invented first author -> MISMATCH", text("Harlow PT, Venn QR"), "MISMATCH", False)
check("right people with the group -> OK", bib("Alder, A and Birch, A and Cedar, A and {ELM Group}"), "OK", False)
check("right people, group named without its keyword -> OK", bib("Alder, A and Birch, A and Cedar, A and {ELM}"), "OK", False)
check("right people, group first -> OK", bib("{ELM Group} and Alder, A and Birch, A and Cedar, A"), "OK", False)
check("right people without the group -> OK", bib("Alder, A and Birch, A and Cedar, A"), "OK", False)
check("shorter cited list -> OK", bib("Alder, A and Birch, A and {ELM Group}"), "OK", False)
check("and others -> OK", bib("Alder, A and others"), "OK", False)
check("cited by the group alone -> OK, skipped", bib("{ELM Group}"), "OK", True)
check("plain text cited by the group -> OK, skipped", text("ELM Group"), "OK", True)
check("plain text, right first author -> OK", text("Alder A, Birch A"), "OK", False)

AUTHORS[:] = [{"name": "Oak Genome Acquisition Lab"}, {"name": "Ash Consortium"}, person("Alder"), {"name": "Ben Birch"}]
check("group without a keyword is left out too -> OK", bib("Alder, A and Birch, B"), "OK", False)
check("... and invented people are still caught", bib("Harlow, P and Venn, Q"), "MISMATCH", False)

AUTHORS[:] = [{"name": "ELM Group"}]
check("source lists only the group -> OK, skipped", bib("Alder, A"), "OK", True)

PUBMED[:] = ["Alder", "Birch"]
check("PubMed people, cited group and invented people -> MISMATCH",
      bib("Harlow, P and {ELM Group}", "pmid={12345678}"), "MISMATCH", False)
check("PubMed people, cited group and right people -> OK",
      bib("Alder, A and Birch, A and {Elm and Oak Study Group}", "pmid={12345678}"), "OK", False)
check("PubMed people, guideline cited by its body -> OK, skipped",
      bib("{KDIGO CKD Work Group}", "pmid={12345678}"), "OK", True)
check("a group name with several 'and's stays whole -> OK",
      bib("Alder, A and {Research and Development and Evaluation Group}", "pmid={12345678}"), "OK", False)

AUTHORS[:] = [person("White"), person("Alder"), {"name": "White Matter Study Group"}]
check("a surname that is also a word of the group is kept -> OK",
      bib("White, J and Alder, A and {White Matter Study Group}"), "OK", False)
AUTHORS[:] = [person("Alder"), {"name": "White Matter Study Group"}]
check("... and is caught when invented -> MISMATCH",
      bib("Alder, A and White, J and {White Matter Study Group}"), "MISMATCH", False)
check("... also in plain text -> MISMATCH", text("White J, Alder A"), "MISMATCH", False)

PUBMED[:], AUTHORS[:] = ["Alder"], [{"name": "Alder"}]
check("CrossRef's unstructured names do not thin out PubMed's list -> MISMATCH",
      bib("Venn, J and {ELM Group}", "doi={10.1000/x}, pmid={12345678}"), "MISMATCH", False)

def tsv(author, people):
    AUTHORS[:] = people
    return v.parse_tsv(f"title\tdoi\tauthor\n{TITLE}\t10.1000/x\t{author}\n")[0]

check("TSV, group in the author column -> OK, skipped", tsv("ELM Group", [person("Alder")]), "OK", True)
check("TSV, invented author beside a source group -> MISMATCH",
      tsv("Venn, J", [person("Alder"), {"name": "ELM Group"}]), "MISMATCH", False)

check("TSV, 'White, J' is not the White Matter Study Group -> MISMATCH",
      tsv("White, J", [person("Alder"), {"name": "White Matter Study Group"}]), "MISMATCH", False)
check("TSV, abbreviation in the group's name -> OK, skipped",
      tsv("U.S. Preventive Services Task Force", [person("Alder")]), "OK", True)

AUTHORS[:] = [person("Alder"), person("Birch"), {"name": "ELM Group"}]
def line(start):
    return v.parse_reference_lines(f"## References\n\n{start}. {TITLE}. J Test. 2010;1:1. doi:10.1000/x\n")[0]
check("bulleted reference, right first author -> OK", line("- Alder A, Birch A"), "OK", False)
check("bulleted reference, invented first author -> MISMATCH", line("- Venn J, Birch A"), "MISMATCH", False)
check("invented person 'for the' group -> MISMATCH", line("1. Venn J for the ELM Group"), "MISMATCH", False)
check("right person 'for the' group -> OK", line("1. Alder A for the ELM Group"), "OK", False)
check("group with initials-like tail -> OK, skipped", line("1. ELM Study Group UK"), "OK", True)
check("separately braced name parts are a person -> OK", bib("{A} {Alder} and Birch, A"), "OK", False)
check("... and an invented one is caught -> MISMATCH", bib("{J} {Venn} and {ELM Group}"), "MISMATCH", False)
check("initials that spell a society -> MISMATCH", bib("Alder, A and Venn, ACC and {ELM Group}"), "MISMATCH", False)
check("plain text, initials before the surname -> OK, skipped", line("1. A. Alder, A. Birch, for the ELM Group"), "OK", True)
AUTHORS[:] = [{"name": "Alzheimer's Disease Neuroimaging Initiative"}, person("Alder"), person("Birch")]
check("plain text opening with a group's acronym -> OK, skipped", line("1. ADNI, Alder A, Birch A"), "OK", True)
AUTHORS[:] = [person("Alder"), {"name": "David Alder"}, {"name": "ELM Group"}]
check("two people share a surname, one unstructured -> OK", bib("Alder, A and Alder, D and {ELM Group}"), "OK", False)
OFFICE = "U.S. Department of Health and Human Services, Office of Disease Prevention and Health Promotion"
AUTHORS[:] = [person("Alder"), {"name": OFFICE}, {"name": "ELM Group"}]
check("a braced body with a comma and 'and' stays whole -> OK", bib("Alder, A and {%s} and {ELM Group}" % OFFICE), "OK", False)
AUTHORS[:] = [person("Alder"), person("Birch"), {"name": "ELM Group"}]
check("a braced 'Last, First' is a person -> OK", bib("{Alder, A} and Birch, A"), "OK", False)
AUTHORS[:] = [person("\uae40"), person("Alder"), person("Birch"), {"name": "ELM Group"}]
check("a surname in Hangul is not dropped -> OK", bib("\uae40, \ucca0\uc218 and Alder, A and Birch, A"), "OK", False)
AUTHORS[:] = [person("Alder"), {"name": "Alder Research Lab"}, person("Birch"), {"name": "ELM Group"}]
check("a lab that shares an author's surname stays out -> OK",
      bib("Alder, A and {Alder Research Lab} and Birch, A and {ELM Group}"), "OK", False)

AUTHORS[:] = []
v.verify_openalex = lambda doi, title, timeout, titles=None: ("OK", "OpenAlex OK", ["Alice Alder"])
for who, want in (("Venn, J and {ELM Group}", "MISMATCH"), ("Alder, A and {ELM Group}", "OK")):
    rec = v.verify_record(bib(who), False, 1)
    fails += rec.status != want
    print(("  PASS  " if rec.status == want else "  FAIL  ") + f"OpenAlex list, {who} -> {want}")
sys.exit(1 if fails else 0)
PY
then :; else fail=$((fail+1)); fi

echo "fail=$fail"; [[ "$fail" -eq 0 ]] && echo "ALL PASS" || echo "FAILURES: $fail"
exit "$fail"
