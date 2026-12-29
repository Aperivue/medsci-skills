#!/usr/bin/env bash
# Deterministic verifier for the DOI-belongs-to-this-record challenge card. Network-free: the
# fixture ships recorded Crossref responses and the detector reads them with --cache.
#
# Six rows, one per way this goes wrong or is falsely accused:
#
#   R-001 the DOI is right                       SILENT
#   R-002 the DOI belongs to another study       DOI_NOT_THIS_RECORD   <- the false "missed paper"
#   R-003 the DOI is a whole abstract supplement DOI_IS_CONTAINER      <- the paper that isn't there
#   R-004 the DOI does not resolve               DOI_UNRESOLVED        <- reported, not dropped
#   R-005 no DOI at all                          SILENT   (nothing to check is not a finding)
#   R-006 same paper, JATS markup + en dash      SILENT   <- the one that would kill this check
#
# R-006 is the load-bearing negative. Crossref returns titles with <i> tags, typographic dashes and
# its own capitalisation; a comparison that does not normalise those calls EVERY row a mismatch,
# and a check that flags everything is switched off within a day.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
DET="$HERE/../check_doi_record_match.py"
FIX="$HERE/fixture"

fail=0
pass() { echo "PASS  $1"; }
bad()  { echo "FAIL  $1"; fail=1; }

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

out="$(python3 "$DET" --table "$FIX/screening.tsv" --cache "$FIX/cache" || true)"

want_verdict() {  # record, verdict, description
  if grep -qE "\[$2\] \($1\)" <<<"$out"; then
    pass "$3"
  else
    bad "$3"
    echo "$out"
  fi
}

want_verdict R-002 DOI_NOT_THIS_RECORD "a DOI belonging to another study is caught"
want_verdict R-003 DOI_IS_CONTAINER    "a DOI resolving to a whole supplement is caught"
want_verdict R-004 DOI_UNRESOLVED      "an unresolvable DOI is reported, not dropped"

for r in R-001 R-005 R-006; do
  if grep -q "($r)" <<<"$out"; then
    bad "$r was flagged and should not have been"
    echo "$out"
  else
    case "$r" in
      R-001) pass "a correct DOI is silent" ;;
      R-005) pass "a row with no DOI is not a finding (there is nothing to check)" ;;
      R-006) pass "JATS markup, an en dash and different capitalisation are the SAME title" ;;
    esac
  fi
done

# The mismatch has to be readable, or nobody can adjudicate it: both titles, and the measured
# similarity that decided it.
if grep -q "resolved title:" <<<"$out" && grep -qE "similarity 0\.[0-9]{2} <" <<<"$out"; then
  pass "...and the mismatch prints both titles and the similarity that decided it"
else
  bad "the mismatch report is not adjudicable"
  echo "$out"
fi

# A cache with no recorded response is UNRESOLVED, never a silent live lookup: a run that is half
# recorded and half network is reproducible in neither direction.
mkdir -p "$WORK/empty"
n_unresolved="$(python3 "$DET" --table "$FIX/screening.tsv" --cache "$WORK/empty" \
                | grep -c '\[DOI_UNRESOLVED\]' || true)"
if [ "$n_unresolved" -eq 5 ]; then
  pass "an empty cache turns all 5 DOIs into UNRESOLVED and never reaches the network"
else
  bad "an empty cache produced $n_unresolved UNRESOLVED, expected 5"
  python3 "$DET" --table "$FIX/screening.tsv" --cache "$WORK/empty" | head -20
fi

# Missing columns must stop the run. Reading a table whose doi column is called something else and
# reporting "0 findings" is the failure mode this whole card exists to prevent, one level up.
set +e
python3 "$DET" --table "$FIX/screening.tsv" --cache "$FIX/cache" --doi-col identifier \
  >/dev/null 2>"$WORK/err"; rc=$?
set -e
if [ "$rc" -eq 2 ] && grep -q "identifier" "$WORK/err"; then
  pass "a wrong --doi-col name exits 2 and names it (not a hollow 'no findings')"
else
  bad "exit was $rc for a column that does not exist"
  cat "$WORK/err"
fi

if python3 "$DET" --table "$FIX/screening.tsv" --cache "$FIX/cache" --strict >/dev/null 2>&1; then
  bad "--strict returned 0 on a table with a wrong DOI"
else
  pass "--strict exits non-zero, so a screening pipeline can gate on it"
fi

python3 "$DET" --table "$FIX/screening.tsv" --cache "$FIX/cache" --json "$WORK/o.json" >/dev/null
python3 - "$WORK/o.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
assert d["detector"] == "check_doi_record_match", d.get("detector")
assert d["source"] == "cache", d.get("source")
assert d["rows_with_doi"] == 5, d.get("rows_with_doi")
assert d["findings"] and all(f["detector"] == "check_doi_record_match" for f in d["findings"])
PY
pass "qc JSON self-identifies and records that it read a cache, not the network"

# Update notices. A correction or retraction notice repeats the article's title behind a short
# prefix, so its title similarity clears the bar (0.91 here) and a title-only check called the
# notice's DOI the article's. Crossref marks the notice with a structured `update-to` list; the
# article itself carries `updated-by`, and a new-version update is still the work.
#
#   U-001 article row, DOI of its correction notice      DOI_IS_UPDATE_NOTICE
#   U-002 article row, the article's own (corrected) DOI SILENT
#   U-003 preprint row, a new-version update record      SILENT
#   U-004 the correction notice's own row and DOI         SILENT
un="$(python3 "$DET" --table "$FIX/update_notice.tsv" --cache "$FIX/cache" || true)"
if grep -qE "\[DOI_IS_UPDATE_NOTICE\] \(U-001\)" <<<"$un" && grep -q "correction -> 10.1000/article.008" <<<"$un"; then
  pass "a DOI of the article's correction notice is caught and names the DOI it corrects"
else
  bad "a correction notice's DOI on the article's row was not caught"
  echo "$un"
fi
for r in U-002 U-003 U-004; do
  if grep -q "($r)" <<<"$un"; then
    bad "$r was flagged and should not have been"
    echo "$un"
  else
    case "$r" in
      U-002) pass "an article that has been corrected (updated-by) is silent" ;;
      U-003) pass "a new-version update record is the work itself and is silent" ;;
      U-004) pass "a row that IS the correction notice, with the notice's DOI, is silent" ;;
    esac
  fi
done

# A DOI can end in ")", as older ASCE DOIs do. Cut there it does not resolve, so a right DOI was
# reported as DOI_UNRESOLVED. A bracket the DOI does not open is still the spreadsheet's own.
#
#   B-001 the DOI ends in its own ")"            SILENT
#   B-002 the same DOI in brackets, full stop    SILENT
#   B-003 an ordinary DOI in brackets            SILENT
mkdir -p "$WORK/brackets"
python3 - "$WORK" <<'PY'
import json, sys, urllib.parse
from pathlib import Path
work = Path(sys.argv[1])
own, plain = "10.1000/(SYN)0000-0001(1983)109:6(1460)", "10.1000/article.009"
title = "A synthetic title for a DOI that ends in a closing bracket"
for doi in (own, plain):
    (work / "brackets" / (urllib.parse.quote(doi, safe="") + ".json")).write_text(
        json.dumps({"message": {"DOI": doi, "type": "journal-article", "title": [title]}}), encoding="utf-8")
rows = [("B-001", own), ("B-002", f"(https://doi.org/{own})."), ("B-003", f"(doi:{plain})")]
(work / "brackets.tsv").write_text(
    "record_id\ttitle\tdoi\n" + "".join(f"{r}\t{title}\t{d}\n" for r, d in rows), encoding="utf-8")
PY
br="$(python3 "$DET" --table "$WORK/brackets.tsv" --cache "$WORK/brackets" --json "$WORK/br.json" || true)"
if grep -q '"rows_with_doi": 3' "$WORK/br.json" && ! grep -qE "\(B-00[123]\)" <<<"$br"; then
  pass "a DOI's own closing bracket is kept and a surrounding one is dropped"
else
  bad "a DOI next to or ending in a closing bracket was not read whole"
  echo "$br"
fi

[ "$fail" -eq 0 ] || exit 1
echo "----"
echo "DOI-record-match challenge: all checks passed"
