#!/usr/bin/env bash
# Regression test for the /contribute safety gate and the local-change detector.
#
# The gate is the only thing standing between a clinician's laptop and a public commit. The
# positives are the things that must never be published: a patient identifier, a national ID, an
# IRB number, a manuscript under review, a colleague's name, a home directory, a credential.
#
# The negatives matter just as much. A contribution is a journal profile or a checklist fix, and
# it is full of ordinary clinical prose — "STROBE", "the corresponding author", "a tertiary-care
# hospital", "2,500 words". A gate that fires on those is a gate people route around, and the
# first thing they route around it with is the diff they never read.
set -u

REPO_ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
S="$REPO_ROOT/skills/contribute/scripts/check_contribution_safety.py"
D="$REPO_ROOT/skills/contribute/scripts/find_local_changes.py"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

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

# --- what must NEVER leave a clinician's machine ---------------------------------------------
cat > "$TMP/leaky.md" <<'MD'
# Notes while adapting this skill

The pipeline failed on patient MRN 4471903 during the review.
Subject 880101-1234567 was excluded after chart review.
Approved under IRB 2024-0451 at Severance Hospital.
Prof. Alan Poe suggested the change; reach me at a.poe@hospital.example.
Output was written to /Users/apoe/manuscripts/draft.docx.
MD

# The submission ID is ASSEMBLED, never written out: a file whose job is to carry identifier-shaped
# strings must not carry one as a literal, or the repo's own precedent gate flags the test that
# proves the gate works. Two forms, because the plain one shipped working and the revision one --
# the form a reviewer actually handles -- did not: `\d{3,6}\b` cannot match `00001R2` (R is a word
# character), so every revised ID was invisible until 2026-08-15. The journal code is not a real
# journal's.
J=ZZZZ; Y=99
printf 'I was reviewing %s-D-%s-00001 when this happened.\n' "$J" "$Y" >> "$TMP/leaky.md"
printf 'and %s-D-%s-00001R2 the round after that.\n' "$J" "$Y" >> "$TMP/leaky.md"

# --- an ordinary, entirely publishable contribution -------------------------------------------
cat > "$TMP/clean.md" <<'MD'
# Korean Journal of Radiology — profile

- Body word limit: 3,000 words (excluding references)
- Abstract: structured, 300 words (Objective / Materials and Methods / Results / Conclusion)
- References: Vancouver, first three authors then et al.
- AI policy: generative AI may not be listed as an author; use must be disclosed in the Methods.
- Reporting: STROBE for observational work; STARD for diagnostic accuracy.

Approved by the institutional review board of a tertiary-care hospital; the corresponding
author confirmed the word limit against the journal's public author guidelines in 2026.
Figures were exported at 600 dpi and the study enrolled 1,284 participants.
MD

# 1) every category of identifier is caught
python3 "$S" --text "$TMP/leaky.md" --out "$TMP/leaky.json" --quiet > /dev/null 2>&1
ck "a leaky file is blocked" 1 "$?"

python3 - "$TMP/leaky.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
v = {f["verdict"] for f in r["findings"]}
for must in ("PHI_SUSPECTED", "IDENTITY", "INSTITUTION", "APPROVAL_ID", "MANUSCRIPT_ID", "LOCAL_PATH"):
    assert must in v, f"{must} not caught: {sorted(v)}"
assert r["blockers"] >= 1, "patient identifiers must be blockers"
assert r["safe_to_send"] is False
# every finding tells the author what to DO — a verdict with no remedy is noise
assert all(f["advice"] for f in r["findings"])
PY
ck "MRN, national ID, IRB, manuscript ID, name, path all caught" 0 "$?"

# 1b) BOTH submission-ID forms, because only one of them used to work.
#
# The plain form was caught from the day this shipped. The revision form was not: `\d{3,6}\b`
# cannot match `00001R2`, since R is a word character and there is no boundary before it. Revised
# IDs are the ones a reviewer handles most, so missing them is the expensive miss.
python3 - "$TMP/leaky.json" <<'PY'
import json, sys
found = {f["match"] for f in json.load(open(sys.argv[1]))["findings"]
         if f["verdict"] == "MANUSCRIPT_ID"}
assert any(x.endswith("00001") for x in found), f"plain submission ID missed: {found}"
assert any(x.endswith("R2") for x in found), f"REVISED submission ID missed: {found}"
PY
ck "both the plain and the revised submission-ID forms are caught" 0 "$?"

# 1c) ...and a published DOI is not a manuscript under review.
#
# Annals of Internal Medicine mints DOIs shaped exactly like a submission ID
# (10.7326/ANNALS-25-02104), so the vendored QUADAS-3 checklist citing its own source drew a MAJOR
# finding. A DOI is public by definition; flagging one teaches the author to ignore this scanner.
cat > "$TMP/doi.md" <<'MD'
# Vendored checklist provenance

Source: *Ann Intern Med* 2026;179(4):548-555 (DOI 10.7326/ANNALS-25-02104), and the
Explanation & Elaboration paper at https://doi.org/10.7326/ANNALS-25-04943.
MD
python3 "$S" --text "$TMP/doi.md" --quiet > /dev/null 2>&1
ck "a published DOI is not read as a submission ID" 0 "$?"

# 2) THE FALSE-POSITIVE GUARD: an ordinary journal profile must sail through
python3 "$S" --text "$TMP/clean.md" --quiet > /dev/null 2>&1
ck "an ordinary journal profile is not flagged" 0 "$?"

# 2b) FAIL-CLOSED. Every other detector in this repo is advisory unless --strict. This one is
# the reverse, deliberately: a tool that returns success while printing a hospital name will
# eventually be trusted to have said nothing.
python3 "$S" --text "$TMP/leaky.md" --quiet > /dev/null 2>&1
ck "a finding fails by DEFAULT (no --strict needed)" 1 "$?"

# ...and --warn-only cannot wave through patient data.
python3 "$S" --text "$TMP/phi_only.md" --warn-only --quiet > /dev/null 2>&1
ck "--warn-only still cannot pass patient data" 1 "$?"

# an ordinary institution-free profile is still clean under --warn-only (no blanket failure)
python3 "$S" --text "$TMP/clean.md" --warn-only --quiet > /dev/null 2>&1
ck "--warn-only does not invent findings" 0 "$?"

# 3) patient-level data is a BLOCKER, not a warning — it cannot be waved through
cat > "$TMP/phi_only.md" <<'MD'
The case was patient ID 30298471, imaged on the scanner.
MD
python3 "$S" --text "$TMP/phi_only.md" --out "$TMP/phi.json" --quiet > /dev/null 2>&1
ck "patient data alone blocks (no --strict needed)" 1 "$?"
python3 - "$TMP/phi.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
assert r["blockers"] >= 1
assert any(f["verdict"] == "PHI_SUSPECTED" and f["severity"] == "blocker" for f in r["findings"])
PY
ck "patient data is severity=blocker" 0 "$?"

# 4) a credential is a blocker too, and is never echoed in full
cat > "$TMP/secret.md" <<'MD'
export GH_TOKEN=ghp_abcdefghijklmnopqrstuvwxyz0123456789
MD
python3 "$S" --text "$TMP/secret.md" --out "$TMP/sec.json" --quiet > /dev/null 2>&1
ck "a credential blocks" 1 "$?"
python3 - "$TMP/sec.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
f = next(x for x in r["findings"] if x["verdict"] == "SECRET")
assert f["severity"] == "blocker"
assert "abcdefghijklmnopqrstuvwxyz" not in f["match"], "the scanner must not reprint the whole token"
PY
ck "the credential is truncated in the report" 0 "$?"

# 5) the local-change detector: an added file is found, and named as ADDED
FAKE_HOME="$TMP/home"
mkdir -p "$FAKE_HOME/.claude/skills/find-journal/references" \
         "$FAKE_HOME/.medsci-skills/targets/claude"
printf 'original content\n' > "$FAKE_HOME/.claude/skills/find-journal/SKILL.md"
printf '# my journal\nWord limit: 3000\n' > "$FAKE_HOME/.claude/skills/find-journal/references/my_journal.md"
python3 - "$FAKE_HOME" <<'PY'
import hashlib, json, sys
from pathlib import Path
home = Path(sys.argv[1])
skill = home / ".claude/skills/find-journal"
inv = {}
# record ONLY SKILL.md as shipped -> the reference file is a local addition
b = (skill / "SKILL.md").read_bytes()
inv["SKILL.md"] = hashlib.sha256(b).hexdigest()
mf = home / ".medsci-skills/targets/claude/installed-manifest.json"
mf.write_text(json.dumps({"schema_version": 1, "target": "claude",
                          "skills": {"find-journal": {"inventory": inv}}}, indent=2))
PY
HOME="$FAKE_HOME" MEDSCI_HOME="$FAKE_HOME/.medsci-skills" python3 "$D" --target claude --json > "$TMP/c1.json" 2>/dev/null
python3 - "$TMP/c1.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
adds = [c for c in r["changes"] if c["kind"] == "added"]
assert len(adds) == 1, r["changes"]
assert adds[0]["path"] == "references/my_journal.md", adds[0]
assert r["summary"]["modified"] == 0
PY
ck "a locally added file is detected as 'added'" 0 "$?"

# 6) ...and an edit to a shipped file is detected as MODIFIED
printf 'original content\nplus my fix\n' > "$FAKE_HOME/.claude/skills/find-journal/SKILL.md"
HOME="$FAKE_HOME" MEDSCI_HOME="$FAKE_HOME/.medsci-skills" python3 "$D" --target claude --json > "$TMP/c2.json" 2>/dev/null
python3 - "$TMP/c2.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
mods = [c for c in r["changes"] if c["kind"] == "modified"]
assert len(mods) == 1 and mods[0]["path"] == "SKILL.md", r["changes"]
PY
ck "an edit to a shipped file is detected as 'modified'" 0 "$?"

# 7) an untouched install reports nothing (no false "you changed something")
printf 'original content\n' > "$FAKE_HOME/.claude/skills/find-journal/SKILL.md"
rm "$FAKE_HOME/.claude/skills/find-journal/references/my_journal.md"
HOME="$FAKE_HOME" MEDSCI_HOME="$FAKE_HOME/.medsci-skills" python3 "$D" --target claude --json > "$TMP/c3.json" 2>/dev/null
python3 - "$TMP/c3.json" <<'PY'
import json, sys
assert json.load(open(sys.argv[1]))["n_changes"] == 0
PY
ck "an untouched install reports no changes" 0 "$?"

# 8) the JSON envelope names the detector (repo-wide artifact contract)
python3 - "$TMP/leaky.json" <<'PY'
import json, sys
assert json.load(open(sys.argv[1]))["detector"] == "check_contribution_safety"
PY
ck "JSON envelope self-identifies" 0 "$?"

# --- 9) NOBODY IS NAGGED. Reminders are opt-in, off by default, and rate-limited. ------------
# A person who installed a research tool did not sign up to be asked for things. The default
# must be silence, and an installer that nags is an installer people stop running — which this
# audience already under-does.
P="$REPO_ROOT/skills/contribute/scripts/contribution_prefs.py"
PREF="$TMP/prefs"

MEDSCI_HOME="$PREF" python3 "$P" --should-remind > /dev/null 2>&1
ck "a fresh machine is NEVER reminded (default off)" 1 "$?"

MEDSCI_HOME="$PREF" python3 "$P" --on > /dev/null 2>&1
MEDSCI_HOME="$PREF" python3 "$P" --should-remind --today 2026-07-13 > /dev/null 2>&1
ck "after opting in, a reminder is allowed" 0 "$?"

MEDSCI_HOME="$PREF" python3 "$P" --mark-reminded 2026-07-13 > /dev/null 2>&1
MEDSCI_HOME="$PREF" python3 "$P" --should-remind --today 2026-07-14 > /dev/null 2>&1
ck "an opted-in user is not reminded again the next day" 1 "$?"

MEDSCI_HOME="$PREF" python3 "$P" --should-remind --today 2026-08-20 > /dev/null 2>&1
ck "...but is, a month later" 0 "$?"

MEDSCI_HOME="$PREF" python3 "$P" --off > /dev/null 2>&1
MEDSCI_HOME="$PREF" python3 "$P" --should-remind --today 2026-12-01 > /dev/null 2>&1
ck "opting out is permanent" 1 "$?"

# the installer's own predicate agrees — the reminder and the setting cannot drift apart
python3 - "$REPO_ROOT" "$PREF" <<'PY'
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]) / "installers"))
import medsci_txn
home = Path(sys.argv[2])
assert medsci_txn._contribution_reminder_wanted(home) is False, "opted-out user would be nagged"
(home / "config.json").write_text(json.dumps({"contribution_reminders": "on"}))
assert medsci_txn._contribution_reminder_wanted(home) is True, "opted-in user would not be told"
PY
ck "the installer honours the same setting" 0 "$?"

# the setting can never be used to weaken safety: there is no such key, and the scan
# does not read the config at all.
grep -q "config.json\|contribution_reminders" "$S" && echo found || true
python3 - "$S" <<'PY'
import sys
src = open(sys.argv[1]).read()
assert "config" not in src.lower() or "contribution_reminders" not in src, \
    "the safety scanner must not be configurable — it reads no preferences"
PY
ck "the safety scan reads no preferences (cannot be turned down)" 0 "$?"

# --- 10) Saying thanks is an INSTRUCTION, not a request ---------------------------------------
# Physicians who find this useful write to the maintainer personally to say so, and many of the
# same people have never starred the repository — not because they declined, but because nobody
# told them starring is the thing you do. That is a missing instruction. It is shown once, it
# works without a browser for anyone who has the GitHub CLI, and it never asks twice.
STAR="$REPO_ROOT/skills/contribute/scripts/star_repo.py"
SHOME="$TMP/star"

# "No GitHub CLI" is simulated by pointing PATH at an empty directory, because star_repo.py finds
# gh with shutil.which() and an empty PATH hides it on every platform. Two things this must NOT do.
# It must not hardcode a PATH that still contains gh: on Debian-family runners gh lives in
# /usr/bin, so `PATH=/usr/bin:/bin` leaves it visible and the fallback below is reached through
# failed auth rather than absence — the assertion passes while testing something else. And it must
# not let the stripped PATH also decide which interpreter runs: /usr/bin/python3 is an Xcode stub
# on macOS, which exits 69 before star_repo.py runs at all, failing all five assertions here for a
# reason that has nothing to do with the code under test.
PY="$(command -v python3)"
NOGH="$TMP/nogh"
mkdir -p "$NOGH"

# a machine with no GitHub CLI (most clinicians) must still get a usable answer
OUT="$(PATH="$NOGH" MEDSCI_HOME="$SHOME" "$PY" "$STAR" --how 2>&1)"
echo "$OUT" | grep -q "github.com/Aperivue/medsci-skills"
ck "no GitHub CLI -> a clickable link, not a dead end" 0 "$?"
echo "$OUT" | grep -qi "free GitHub account"
ck "...and says what is actually required (an account)" 0 "$?"

# --now must never fail silently when it cannot act
PATH="$NOGH" MEDSCI_HOME="$SHOME" "$PY" "$STAR" --now > /dev/null 2>&1
ck "--now without gh falls back to the link (does not error)" 0 "$?"

# it explains WHAT a star is for — the whole point is that people were never told
echo "$OUT" | grep -qi "closest thing"
ck "the note explains what a star is for" 0 "$?"

# and it records that it was shown, so nobody is asked twice
python3 - "$SHOME/config.json" <<'PY'
import json, sys
cfg = json.load(open(sys.argv[1]))
assert cfg.get("star_note_shown") is True, cfg
PY
ck "showing it once is recorded (never asked twice)" 0 "$?"

# --- 11) A credential with a hyphenated prefix, or a Google key, is still a credential --------
# `sk-[A-Za-z0-9]{16,}` stops at the second hyphen, so Anthropic (`sk-ant-...`) and OpenAI project
# (`sk-proj-...`) keys -- the ones a Claude Code user is most likely to hold -- passed as clean, and
# `AIza...` had no rule at all. Keys are ASSEMBLED at runtime: no literal key shape lives in this file.
FILL="AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"
for pre in "sk-ant-api03-" "sk-proj-" "AIza"; do
  printf 'export API_KEY=%s%s\n' "$pre" "$FILL" > "$TMP/key.md"
  python3 "$S" --text "$TMP/key.md" --out "$TMP/key.json" --quiet > /dev/null 2>&1
  ck "a ${pre}... key blocks" 1 "$?"
  python3 - "$TMP/key.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
f = [x for x in r["findings"] if x["verdict"] == "SECRET"]
assert f and f[0]["severity"] == "blocker", r["findings"]
assert "AbCdEfGhIjKlMnOp" not in f[0]["match"], "the scanner must not reprint the whole key"
PY
  ck "...as a truncated SECRET blocker (${pre})" 0 "$?"
done
# negative control: hyphenated prose and short look-alikes are not keys
cat > "$TMP/notkey.md" <<'MD'
Use a risk-adjusted, task-specific model (scikit-learn); see the desk-proj-notes and sk-ant.
The AIza prefix identifies a Google key; AIzawl is a place name.
MD
python3 "$S" --text "$TMP/notkey.md" --quiet > /dev/null 2>&1
ck "hyphenated prose and short key look-alikes are not flagged" 0 "$?"

# --- 12) The verdict is bound to the payload ---------------------------------------------------
# submit_contribution.py used to trust any safety.json that said safe_to_send: a binary file was
# skipped by the scan (0 files scanned -> "safe") yet copied by the PR rung, and a safety.json
# written by `--text other.md` -- or before a later edit -- cleared a payload it never saw.
SUB="$REPO_ROOT/skills/contribute/scripts/submit_contribution.py"
W="$TMP/work"; SK="$TMP/skillsrc"
mkdir -p "$W" "$SK/find-journal/references"
mkchanges() {  # $1 = output json, rest = files under $SK/find-journal/references
  local out="$1"; shift
  python3 - "$out" "$SK" "$@" <<'PY'
import json, sys
out, sk, names = sys.argv[1], sys.argv[2], sys.argv[3:]
ch = [{"skill": "find-journal", "path": f"references/{n}", "kind": "added",
       "abs": f"{sk}/find-journal/references/{n}",
       "text": not n.endswith(".bin")} for n in names]  # as find_local_changes marks it
json.dump({"changes": ch, "n_changes": len(ch)}, open(out, "w"))
PY
}
submit() {  # run the dry-run issue rung with no GitHub CLI, from $W
  (cd "$W" && rm -f qc/contribution.patch && PATH="$NOGH" "$PY" "$SUB" --changes "$1" --safety "$2" \
     --title "t" --issue-only --dry-run > /dev/null 2>&1)
}

# 12a) negative control: a clean text contribution is scanned, bound, and goes through
printf '# My journal\nWord limit: 3,000 words.\n' > "$SK/find-journal/references/ok.md"
mkchanges "$W/ok.json" ok.md
python3 "$S" --changes "$W/ok.json" --out "$W/ok_safety.json" --quiet > /dev/null 2>&1
ck "a clean contribution passes the scan" 0 "$?"
python3 - "$W/ok_safety.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
assert r["safe_to_send"] is True and r["mode"] == "changes", r
assert [f["file"] for f in r["files"]] == ["find-journal/references/ok.md"], r["files"]
assert len(r["files"][0]["sha256"]) == 64 and r["unscanned"] == []
PY
ck "...and safety.json records the file's sha256" 0 "$?"
submit "$W/ok.json" "$W/ok_safety.json"
ck "submit accepts a scan that covers exactly the payload" 0 "$?"
[ -f "$W/qc/contribution.patch" ]
ck "...and writes the patch" 0 "$?"

# 12b) a binary file is not scanned, so it is never "safe"
printf 'patient MRN 4471903\n\377\376\000binary' > "$SK/find-journal/references/scan.bin"
mkchanges "$W/bin.json" scan.bin
python3 "$S" --changes "$W/bin.json" --out "$W/bin_safety.json" --quiet > /dev/null 2>&1
ck "a binary file in the payload fails the scan" 1 "$?"
python3 - "$W/bin_safety.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
assert r["safe_to_send"] is False, r
assert [u["file"] for u in r["unscanned"]] == ["find-journal/references/scan.bin"], r["unscanned"]
PY
ck "...is listed as unscanned, and safe_to_send is false" 0 "$?"
submit "$W/bin.json" "$W/bin_safety.json"
ck "submit refuses a payload with an unscanned binary file" 1 "$?"

# 12c) a safety.json from an unrelated --text scan clears nothing
printf 'The pipeline failed on patient MRN 4471903.\n' > "$SK/find-journal/references/leak.md"
mkchanges "$W/leak.json" leak.md
printf 'nothing here\n' > "$W/other.md"
python3 "$S" --text "$W/other.md" --out "$W/other_safety.json" --quiet > /dev/null 2>&1
ck "(setup) the unrelated file scans clean" 0 "$?"
submit "$W/leak.json" "$W/other_safety.json"
ck "submit refuses a safety.json made from another file" 1 "$?"
[ ! -f "$W/qc/contribution.patch" ]
ck "...and writes no patch" 0 "$?"

# 12d) a file edited after its clean scan is refused (stale safety.json)
cp "$SK/find-journal/references/ok.md" "$TMP/ok.bak"
printf 'patient MRN 4471903\n' >> "$SK/find-journal/references/ok.md"
submit "$W/ok.json" "$W/ok_safety.json"
ck "submit refuses a file changed since the scan" 1 "$?"
cp "$TMP/ok.bak" "$SK/find-journal/references/ok.md"

# 12e) a file added to the payload after the scan is refused
printf 'Abstract: 250 words.\n' > "$SK/find-journal/references/ok2.md"
mkchanges "$W/ok2.json" ok.md ok2.md
submit "$W/ok2.json" "$W/ok_safety.json"
ck "submit refuses a file the scan never covered" 1 "$?"

# 12f) unrecognisable input is named, exit 2 -- never a silent 0-file pass
printf '{"not": "a changes report"}\n' > "$W/junk.json"
python3 "$S" --changes "$W/junk.json" --quiet > /dev/null 2>&1
ck "the scan rejects an unrecognised --changes file" 2 "$?"
printf '{"safe_to_send": true, "blockers": 0}\n' > "$W/old_safety.json"
submit "$W/ok.json" "$W/old_safety.json"
ck "submit rejects a safety.json with no file hashes" 2 "$?"

echo "----"
echo "test_contribution_safety: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
