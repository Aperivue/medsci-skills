#!/usr/bin/env bash
# Deterministic verifier for the normaliser-domain challenge card.
# Runs check_normalizer_domain.py on two synthetic profiles against one synthetic CT contract and
# diffs stdout against expected/. No network, no imaging library, no pixels — every verdict is
# decided by comparing five summary numbers per case against the contract. Exit 0 = both match and
# both exit codes are correct.
#
# Fixtures (synthetic only — no real patients, no PII):
#   profile_hu.json         12 cases, every one with an air floor near -1024. Under a CT contract
#                           this MUST be clean: it is exactly the cohort the contract was fit on,
#                           and a check that rejects its own training domain is worse than none.
#   profile_arbitrary.json  10 cases with no negative voxel at all (NORMALIZER_DOMAIN_MISMATCH,
#                           Major) plus a pool where 6 of 10 bottom out near air and the rest do
#                           not (NORMALIZER_SPLIT_DIVERGENCE, Flag).
#   plan_ct.json            an nnU-Net-shaped plan declaring CTNormalization.
#
# Near-misses built at run time from the two profiles: the arbitrary-unit MR split under a z-score
# contract (nothing assumes Hounsfield units), and CT whose floor varies by scanner (-870 to the
# -3024 padding value) or that is partly cropped to soft tissue. None may raise anything.
#
# The third case this card guards is the contract loader: an unreadable contract must FAIL rather
# than score as "assumes arbitrary" and return OK. A gate that passes on input it could not read
# looks exactly like a gate that passed.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
DET="$HERE/../check_normalizer_domain.py"

clean="$(python3 "$DET" --profile "$HERE/fixture/profile_hu.json"        --contract "$HERE/fixture/plan_ct.json")"
bad="$(  python3 "$DET" --profile "$HERE/fixture/profile_arbitrary.json" --contract "$HERE/fixture/plan_ct.json")"

ok=1
diff -u "$HERE/expected/hu_clean.txt"            <(printf '%s\n' "$clean") || { echo "FAIL: HU fixture drifted" >&2; ok=0; }
diff -u "$HERE/expected/arbitrary_mismatch.txt"  <(printf '%s\n' "$bad")   || { echo "FAIL: mismatch fixture drifted" >&2; ok=0; }

python3 "$DET" --profile "$HERE/fixture/profile_hu.json"        --contract "$HERE/fixture/plan_ct.json" --strict >/dev/null 2>&1 && rc_clean=0 || rc_clean=$?
python3 "$DET" --profile "$HERE/fixture/profile_arbitrary.json" --contract "$HERE/fixture/plan_ct.json" --strict >/dev/null 2>&1 && rc_bad=0   || rc_bad=$?
[ "$rc_clean" -eq 0 ]     || { echo "FAIL: the contract's own CT domain must exit 0 (got $rc_clean)" >&2; ok=0; }
[ "${rc_bad:-0}" -eq 1 ]  || { echo "FAIL: the domain mismatch must exit 1 under --strict (got ${rc_bad:-0})" >&2; ok=0; }

# an unreadable contract must refuse, not quietly pass
echo '{"not_a_contract": true}' > "$HERE/.tmp_bad_contract.json"
python3 "$DET" --profile "$HERE/fixture/profile_hu.json" --contract "$HERE/.tmp_bad_contract.json" >/dev/null 2>&1 && rc_unread=0 || rc_unread=$?
rm -f "$HERE/.tmp_bad_contract.json"
[ "${rc_unread:-0}" -ne 0 ] || { echo "FAIL: an unreadable contract must not return success" >&2; ok=0; }

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
python3 - "$HERE/fixture" "$TMP" <<'PY'
import json, sys
src, dst = sys.argv[1:]
mr = json.load(open(src + "/profile_arbitrary.json"))
mr["cases"] = [c for c in mr["cases"] if c["split"] == "external_mri"]
assert mr["cases"]
json.dump(mr, open(dst + "/mr.json", "w"))
json.dump({"scheme": "ZScoreNormalization"}, open(dst + "/zscore.json", "w"))
ct = json.load(open(src + "/profile_hu.json"))
for i, c in enumerate(ct["cases"]):
    c["intensity"]["min"] = (-1024.0, -998.0, -870.0, -3024.0)[i % 4]
json.dump(ct, open(dst + "/ct_floors.json", "w"))
for i, c in enumerate(ct["cases"]):
    c["intensity"]["min"] = (-120.0, -95.0, -1024.0)[i % 3]
json.dump(ct, open(dst + "/ct_cropped.json", "w"))
for i, c in enumerate(ct["cases"]):
    c["intensity"]["min"] = (0.0, -4.0)[i % 2]
json.dump(ct, open(dst + "/undershoot.json", "w"))
PY
near() {  # label profile contract
  python3 "$DET" --profile "$2" --contract "$3" --out "$TMP/r.json" --strict >/dev/null 2>&1 \
    && python3 -c 'import json,sys; sys.exit(bool(json.load(open(sys.argv[1]))["claims"]))' "$TMP/r.json" \
    || { echo "FAIL: near-miss raised a claim: $1" >&2; ok=0; }
}
near "MR under a z-score contract" "$TMP/mr.json" "$TMP/zscore.json"
near "CT with scanner-dependent floors" "$TMP/ct_floors.json" "$HERE/fixture/plan_ct.json"
near "CT partly cropped to soft tissue" "$TMP/ct_cropped.json" "$HERE/fixture/plan_ct.json"
# interpolation undershoot around zero is not Hounsfield units
python3 "$DET" --profile "$TMP/undershoot.json" --contract "$HERE/fixture/plan_ct.json" --strict >/dev/null 2>&1 && rc_us=0 || rc_us=$?
[ "$rc_us" -eq 1 ] || { echo "FAIL: a cohort with minima of 0 and -4 should exit 1 (got $rc_us)" >&2; ok=0; }

if [ "$ok" -eq 1 ]; then
  echo "PASS: the gate clears its own CT domain, flags an arbitrary-unit cohort and a mixed split, and refuses an unreadable contract."
else
  exit 1
fi
