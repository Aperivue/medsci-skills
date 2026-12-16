#!/usr/bin/env bash
# Regression test for two precision defects in verify_refs.py's author cross-check.
#
# Both were found on the same clean bibliography, and they fail in opposite directions:
#
#   1. FALSE ALARM. A publisher-supplied Unicode hyphen (U+2010) in a hyphenated surname was
#      DELETED by the normalizer's final `[^a-z\s-]` filter rather than folded, so CrossRef's
#      `Foltyn‐Dumitru` normalized to `foltyndumitru` while the identical ASCII bib entry gave
#      `foltyn-dumitru` — and the audit fired MISMATCH, its loudest verdict, on a correct entry.
#
#   2. FALSE PASS, which is worse. Better BibTeX brace-protects a hyphenated or particle surname
#      (`{Eckel-Passow}, Jeanette E.`) so BibTeX will not re-split it. The corporate-author
#      heuristic treated any brace as an organization and SKIPPED the author cross-check — the
#      one thing this tool exists to do — without the user noticing.
set -u

REPO_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
V="$REPO_ROOT/skills/verify-refs/scripts/verify_refs.py"

pass=0
fail=0
ck() {
  local label="$1" expected="$2" actual="$3"
  if [ "$expected" = "$actual" ]; then
    printf '  PASS  %-56s exit=%s\n' "$label" "$actual"
    pass=$((pass + 1))
  else
    printf '  FAIL  %-56s expected=%s actual=%s\n' "$label" "$expected" "$actual"
    fail=$((fail + 1))
  fi
}

# 1) Unicode dash variants fold to ASCII — no false MISMATCH on a hyphenated surname
python3 -B - "$V" <<'PY'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("vr", sys.argv[1])
m = importlib.util.module_from_spec(spec); sys.modules["vr"] = m; spec.loader.exec_module(m)
n = m._normalize_surname
# every Unicode dash the publishers actually emit
for dash in ("‐", "‑", "‒", "–", "—", "−"):
    assert n(f"Foltyn{dash}Dumitru") == n("Foltyn-Dumitru"), f"U+{ord(dash):04X} not folded"
# the accent coverage that was already there must not regress
assert n("Çolakoğlu") == n("Colakoglu")
assert n("Müller") == n("Muller")
PY
ck "Unicode dashes fold to ASCII (no false MISMATCH)" 0 "$?"

# 2) a genuinely different surname must still MISMATCH — the fix must not blunt the check
python3 -B - "$V" <<'PY'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("vr", sys.argv[1])
m = importlib.util.module_from_spec(spec); sys.modules["vr"] = m; spec.loader.exec_module(m)
n = m._normalize_surname
assert n("Foltyn-Dumitru") != n("Foltyn-Dumitrescu")
assert n("Eckel-Passow") != n("Eckel-Passov")
assert n("Smith") != n("Smyth")
PY
ck "a genuinely different surname still mismatches" 0 "$?"

# 3) BBT brace-protected surnames are PEOPLE — the author check must run, not be skipped
python3 -B - "$V" <<'PY'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("vr", sys.argv[1])
m = importlib.util.module_from_spec(spec); sys.modules["vr"] = m; spec.loader.exec_module(m)
c = m.is_corporate_author_field
assert c("{Eckel-Passow}, Jeanette E. and {Ramos-Fresnedo}, Andres") is False
assert c("{von Deimling}, Andreas") is False
assert c("{Ramos-Fresnedo}, Andres") is False
PY
ck "BBT brace-protected surname is not 'corporate'" 0 "$?"

# 4) real collective authors are STILL skipped — the fix must not open a hole
python3 -B - "$V" <<'PY'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("vr", sys.argv[1])
m = importlib.util.module_from_spec(spec); sys.modules["vr"] = m; spec.loader.exec_module(m)
c = m.is_corporate_author_field
assert c("{{KDIGO Working Group}}") is True
assert c("{{Alzheimer's Disease Neuroimaging Initiative}}") is True
assert c("{{The CRASH-3 Collaborators}}") is True
assert c("{{ADNI}}") is True          # lone braced blob, no name structure -> conservative skip
assert c("Smith, John and Doe, Jane") is False
PY
ck "real collective authors are still skipped" 0 "$?"

# 5) list bullets, surnames spelled like a particle, and quoted BibTeX authors, end to end
python3 -B - "$V" <<'PY'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("vr", sys.argv[1])
m = importlib.util.module_from_spec(spec); sys.modules["vr"] = m; spec.loader.exec_module(m)
TITLE = "Synthetic trial of a very plain intervention"
people = []
def crossref(doi, timeout, titles=None, unstructured=None):
    if titles is not None:
        titles.append(TITLE)
    return "OK", "CrossRef OK", list(people)
m.verify_crossref = crossref
m.verify_openalex = lambda *a, **k: ("UNVERIFIED", "stub", [])
bad = 0
def check(rec, actual, want, **attrs):
    global bad
    people[:] = actual
    got = m.verify_record(rec, False, 1)
    wrong = [k for k, v in attrs.items() if getattr(got, k) != v]
    if got.status != want or wrong:
        bad += 1
        print("    ", rec.raw[:60], "->", got.status, "want", want, wrong)
def line(start):
    return m.parse_reference_lines(f"## References\n\n{start}. {TITLE}. J Test. 2010;1:1. doi:10.1000/x\n")[0]
def bib(author):
    return m.parse_bib("@article{a,\n  title = {%s},\n  doi = {10.1000/x},\n  author = %s\n}\n" % (TITLE, author))[0]
for mark in ("-", "*", "\u2022", "1.", "[1]", "- 1.", "- [1]"):
    check(line(f"{mark} Alder A, Birch B"), ["Alder", "Birch"], "OK", first_author_guess="Alder")
    check(line(f"{mark} Venn J, Birch B"), ["Alder", "Birch"], "MISMATCH")
for who, family in (("Du J", "Du"), ("Le QH", "Le"), ("Du J-P", "Du"), ("Du J.-P.", "Du"), ("LE QH", "LE"),
                    ("Van J. A.", "Van")):
    check(line(f"1. {who}, Birch B"), [family, "Birch"], "OK", first_author_guess=family)
    check(line(f"1. {who}"), [family], "OK", first_author_guess=family)
    check(line(f"1. {who}, Birch B"), ["Alder", "Birch"], "MISMATCH")
for who, family in (("von Elm E", "von Elm"), ("de Groot JA", "de Groot"), ("VAN DAM J", "van Dam"), ("Van Dam J", "Van Dam"),
                    ("VAN DE WALLE S", "van de Walle"), ("DE LA CRUZ J", "de la Cruz"), ("Van DAM J", "Van Dam"), ("Van ES J", "Van Es")):
    check(line(f"1. {who}, Birch B"), [family, "Birch"], "OK")
check(bib('"Alder, A and Birch, B"'), ["Alder", "Birch"], "OK", cited_author_count=2)
check(bib('"Venn, J and Birch, B"'), ["Alder", "Birch"], "MISMATCH")
check(bib('"Alder, A and Venn, J"'), ["Alder", "Birch"], "MISMATCH")
check(bib('"M{\\"u}ller, A and {Birch}, B",'), ["M\u00fcller", "Birch"], "OK", cited_author_count=2)
check(bib('"Alder, A" # " and Birch, B"'), ["Alder", "Birch"], "OK", cited_author_count=0)
check(bib('"Alder, A AND Birch, B"'), ["Alder", "Birch"], "OK", cited_author_count=2)
check(bib('{Alder, A And Birch, B}'), ["Alder", "Birch"], "OK", cited_author_count=2)
note = m.parse_bib('@article{a,\n title = {%s},\n doi = {10.1000/x},\n note = {Example: author = "Venn, J"},\n author = "Alder, A"\n}' % TITLE)[0]
check(note, ["Alder"], "OK", cited_author_count=1)
note = m.parse_bib('@article{a,\n title = {%s},\n doi = {10.1000/x},\n note = {Example: author = {Alder, A}},\n author = "Venn, J"\n}' % TITLE)[0]
check(note, ["Alder"], "MISMATCH", cited_author_count=1)
for tex, name in ((r'{\v{S}}imek', "\u0160imek"), (r'Fran{\c{c}}ois', "Fran\u00e7ois"), (r'S{\o}rensen', "S\u00f8rensen"),
                  (r'Erd{\H o}s', "Erd\u0151s"), (r'Wei{\ss}', "Wei\u00df"), (r'{\L}uczak', "\u0141uczak"), (r"Garc{\'\i}a", "Garc\u00eda"),
                  (r'M{\"u}ller', "M\u00fcller"), (r'Mu{\~n}oz', "Mu\u00f1oz")):
    check(bib('"%s, Jan"' % tex), [name], "OK", cited_author_count=1)
    check(bib('{%s, Jan}' % tex), [name], "OK", cited_author_count=1)
paren = m.parse_bib('@article(a,\n title = {%s},\n doi = {10.1000/x},\n author = "Venn, J"\n)' % TITLE)[0]
check(paren, ["Alder"], "MISMATCH", cited_author_count=1)
for who in ("Du J et al", "Du J for the ELM Group", "Du J. A new trial", "Du J (2021)", "Du J\u2011P, Birch B"):
    check(line(f"1. {who}"), ["Du"], "OK", first_author_guess="Du")
wrapped = m.parse_reference_lines("## References\n\n1. Alder A. Treatment A\n+ treatment B. doi:10.1000/y\n2. Birch B. C. doi:10.1000/x\n")
bad += len(wrapped) != 2
two = m.parse_reference_lines("## References\n\n* Alder A. First. doi:10.1000/x\n* Birch B. Second. doi:10.1000/y\n")
bad += [r.first_author_guess for r in two] != ["Alder", "Birch"]
sys.exit(1 if bad else 0)
PY
ck "bullets, particle-like surnames, quoted BibTeX authors" 0 "$?"

echo "----"
echo "test_author_normalization: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
