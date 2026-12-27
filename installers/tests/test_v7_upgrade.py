#!/usr/bin/env python3
"""v5 -> v7 and v6 -> v7 upgrade: a merged skill becomes its alias stub, a retired alias is pruned.

v7.0 merged four skills into others and keeps the four old names as SKILL.md-only alias stubs until
v8. It also drops the eight names that v6.0 had turned into stubs. The installer prunes a skill the
new release no longer owns, after backing up a user-modified copy. A v5 user still has those eight
as full skills, a v6 user has them as stubs, so both upgrades are driven end to end:

  1. a synthetic older install into a temp HOME, by this checkout's own installer from a source tree
     of that shape;
  2. the user edits one merged and one retired skill in place;
  3. the candidate tree (this repository) is installed into the same HOME with installers/install.py.

Asserted: the new skill is installed; every merged name is now the stub the candidate ships (its
scripts are gone, not merged); every retired name is gone; both edited copies are in the permanent
backup, byte for byte, and nothing else is; a skill the user wrote is untouched; and a second run is
idempotent (no new backup, identical tree and manifest).

The same runs also pin what an installer run does outside the skills folder: the old install runs
from a read-only package dir and must still exit 0, with its log under ~/.medsci-skills/logs; the
candidate counts skills and renamed-skill aliases separately, as the README does, and in English;
and --dry-run writes nothing anywhere.

Deterministic, network-free, touches only a temp HOME. Run: python3 installers/tests/test_v7_upgrade.py
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
INSTALL = REPO / "installers" / "install.py"

NEW = ["extend-cohort-study"]
MERGED = {
    "replicate-study": "extend-cohort-study", "cross-national": "extend-cohort-study",
    "batch-cohort": "extend-cohort-study", "intake-project": "manage-project",
}
RETIRED = {
    "architecture-zoo": "model-selection", "model-sourcing": "model-selection",
    "profile-imaging": "imaging-data", "preprocess-imaging": "imaging-data",
    "model-validation": "model-assessment", "model-evaluation": "model-assessment",
    "uncertainty-imaging": "model-assessment", "explainability": "model-assessment",
}
UNCHANGED = ["manage-project", "model-scaffold", "model-card", "radiomics-ml", "mllm-eval"]
OLD = list(MERGED) + list(RETIRED) + UNCHANGED
EDITED = ["cross-national", "model-evaluation"]
OWN = "my-department-notes"
USER_LINE = "\n<!-- local edit: our department reports NSD at 2 mm, not 1 mm -->\n"

PASS = 0
FAIL = 0


def check(label: str, cond: bool) -> None:
    global PASS, FAIL
    print(f"  {'PASS' if cond else 'FAIL'}  {label}")
    if cond:
        PASS += 1
    else:
        FAIL += 1


def tree(root: Path) -> dict[str, bytes]:
    return {str(p.relative_to(root)): p.read_bytes()
            for p in sorted(root.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


def make_old_repo(root: Path, shape: str) -> None:
    """A source checkout of that major version: this repo's installers and the skills this test
    follows, as full skills (SKILL.md + a script). In v6 the retired names are stubs."""
    shutil.copytree(REPO / "installers", root / "installers",
                    ignore=shutil.ignore_patterns("tests", "__pycache__", ".logs"))
    for name in OLD:
        d = root / "skills" / name
        d.mkdir(parents=True)
        if shape == "v6" and name in RETIRED:
            (d / "SKILL.md").write_text(
                f"---\nname: {name}\ndescription: Renamed to /{RETIRED[name]} in v6 (removed in v7).\n"
                f"disable-model-invocation: true\n---\n\nRun `/{RETIRED[name]}` now.\n", encoding="utf-8")
            continue
        (d / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: {shape} {name}.\n---\n\n# {name} ({shape})\n", encoding="utf-8")
        (d / "scripts").mkdir()
        (d / "scripts" / "check_old.py").write_text("print('old')\n", encoding="utf-8")
    (root / "metadata").mkdir()
    (root / "metadata" / "distribution_manifest.json").write_text(json.dumps(
        {"schema_version": 1, "version": {"v5": "5.29.0", "v6": "6.9.1"}[shape], "owned_skills": sorted(OLD)}
    ) + "\n", encoding="utf-8")


def run_install(installer: Path, home: Path, *flags: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env.pop("MEDSCI_HOME", None)  # default state home under the temp HOME, as a real user has
    env.pop("MEDSCI_CLAUDE_SETTINGS", None)
    env.update({"HOME": str(home), "USERPROFILE": str(home), "PYTHONDONTWRITEBYTECODE": "1"})
    return subprocess.run([sys.executable, str(installer), "--target", "claude", *flags],
                          env=env, capture_output=True, text=True, timeout=600)


def backups(home: Path) -> list[Path]:
    root = home / ".medsci-skills" / "backups"
    return sorted(p for p in root.glob("*/claude/*") if p.is_dir()) if root.is_dir() else []


def upgrade(shape: str) -> None:
    print(f"{shape} -> v7")
    with tempfile.TemporaryDirectory(prefix=f"medsci-{shape}-v7-upgrade-") as tmp:
        base = Path(tmp)
        home = base / "home"
        home.mkdir()
        dest = home / ".claude" / "skills"
        manifest = home / ".medsci-skills" / "targets" / "claude" / "installed-manifest.json"

        # 1. the old install -- from a package directory the user cannot write to, as after an
        #    administrator's global `npm i -g`. The log used to go beside the installer, so the
        #    install finished, printed "Done." and then died with a PermissionError (exit 1).
        old = base / "old"
        make_old_repo(old, shape)
        pkg = old / "installers"
        read_only = os.name == "posix" and os.geteuid() != 0
        if read_only:
            os.chmod(pkg, 0o555)
        try:
            r = run_install(pkg / "install.py", home)
        finally:
            os.chmod(pkg, 0o755)
        check("old install exits 0" + (" from a read-only package dir" if read_only else ""), r.returncode == 0)
        logs = home / ".medsci-skills" / "logs"
        check("the install log is saved under ~/.medsci-skills/logs, not beside the installer",
              len(list(logs.glob("*-medsci-skills-install-log.txt"))) == 1 and not (pkg / ".logs").exists())
        check("old install placed every skill",
              all(tree(dest / n) == tree(old / "skills" / n) for n in OLD))

        # 2. the user edits a merged and a retired skill in place, and has one of their own
        edited: dict[str, dict[str, bytes]] = {}
        for n in EDITED:
            f = dest / n / "SKILL.md"
            f.write_text(f.read_text(encoding="utf-8") + USER_LINE, encoding="utf-8")
            edited[n] = tree(dest / n)
        (dest / OWN).mkdir()
        (dest / OWN / "SKILL.md").write_text(f"---\nname: {OWN}\ndescription: mine.\n---\n", encoding="utf-8")
        own = tree(dest / OWN)

        # 3. the candidate (this checkout) into the same HOME
        r = run_install(INSTALL, home)
        check("v7 install exits 0", r.returncode == 0)
        if r.returncode != 0:
            print(r.stdout[-3000:], r.stderr[-3000:], sep="\n")

        for n in NEW + UNCHANGED:
            check(f"installed as shipped: {n}",
                  (dest / n / "SKILL.md").is_file() and tree(dest / n) == tree(REPO / "skills" / n))
        for name, new in sorted(MERGED.items()):
            d = dest / name
            check(f"{name}: replaced by the shipped stub (-> /{new}), old scripts gone",
                  tree(d) == tree(REPO / "skills" / name) and list(tree(d)) == ["SKILL.md"]
                  and f"Renamed to /{new} in v7" in (d / "SKILL.md").read_text(encoding="utf-8"))
        for name in sorted(RETIRED):
            check(f"{name}: removed", not (dest / name).exists())
        check("the user's own skill is untouched", tree(dest / OWN) == own)

        b = backups(home)
        check("only the two edited skills were backed up", sorted(p.name for p in b) == EDITED)
        check("the backups are the edited copies, byte for byte", {p.name: tree(p) for p in b} == edited)

        owned = json.loads(manifest.read_text(encoding="utf-8"))["skills"]
        shipped = sorted(p.name for p in (REPO / "skills").iterdir() if (p / "SKILL.md").is_file())
        check("installed set == the candidate's skills", sorted(owned) == shipped)

        # 4. idempotent re-run
        before_tree, before_manifest, before_backups = tree(dest), manifest.read_text(encoding="utf-8"), backups(home)
        r = run_install(INSTALL, home)
        check("second v7 install exits 0", r.returncode == 0)
        check("second run: installed tree unchanged", tree(dest) == before_tree)
        check("second run: manifest unchanged", manifest.read_text(encoding="utf-8") == before_manifest)
        check("second run: no new backup", backups(home) == before_backups)
        check("no transaction left behind", not (dest / ".medsci-txn").exists())

        # 5. what the candidate tells the person installing it: the README counts canonical skills,
        #    so the installer does too and names the renamed-skill stubs as such, in English.
        aliases = [n for n in shipped
                   if "Renamed to /" in (REPO / "skills" / n / "SKILL.md").read_text(encoding="utf-8")]
        said = f"installing {len(shipped) - len(aliases)} skills (+ {len(aliases)} renamed-skill aliases)"
        check(f"reports '{said}'", said in r.stdout)
        check("the installer's output is English (no Hangul)", not re.search("[가-힣]", r.stdout))


def dry_run() -> None:
    """--dry-run writes nothing: not the skills, not the preference file, not a log, and not the
    update-notice opt-in it was asked to show."""
    print("--dry-run")
    with tempfile.TemporaryDirectory(prefix="medsci-dry-run-") as tmp:
        dry = Path(tmp)
        pkg_logs = REPO / "installers" / ".logs"
        logs_before = sorted(pkg_logs.glob("*")) if pkg_logs.is_dir() else []
        r = run_install(INSTALL, dry, "--dry-run", "--enable-update-notify")
        check("--dry-run exits 0", r.returncode == 0)
        check("--dry-run left the home folder empty", sorted(p.name for p in dry.iterdir()) == [])
        check("--dry-run wrote no log in the package either",
              (sorted(pkg_logs.glob("*")) if pkg_logs.is_dir() else []) == logs_before)


def main() -> int:
    upgrade("v5")
    upgrade("v6")
    dry_run()
    print(f"\ntest_v7_upgrade: {PASS} passed, {FAIL} failed")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
