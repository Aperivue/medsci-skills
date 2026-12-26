#!/usr/bin/env bash
# Deterministic verifier for the model-scaffold challenge card — the build->validate
# chain, executed network-free.
#
#   (1) scaffold.py stamps a runnable PyTorch segmentation repo from a synthetic
#       manifest (stdlib + numpy; no torch needed to GENERATE).
#   (2) the emitted split_assignment.csv matches the frozen, deterministic expected
#       split, and is patient-disjoint by construction (proven inline here — no
#       cross-skill dependency).
#   (3) the emitted train.py / evaluate.py pass check_training_hygiene (this skill's
#       own AST linter): all RNGs seeded, cuDNN deterministic, eval()+no_grad().
#   (4) TORCH TIER (self-skipping): if torch is installed, build model.py, assert the
#       forward output shape, that gradients flow, and that the loss is reproducible
#       under a fixed seed. If torch is absent it prints SKIP and exits 0 — this is a
#       documented local/optional check, NEVER counted as CI coverage of runnability.
#
# Synthetic fixture only (no real images, no PII). Exit 0 = build->validate holds.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SCAFFOLD="$HERE/../scaffold.py"
HYGIENE="$HERE/../check_training_hygiene.py"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

# (1) generate
python3 "$SCAFFOLD" --manifest "$HERE/fixture/manifest.csv" --out "$WORK/repo" --seed 42 --quiet

# (2) deterministic split matches frozen expected
if ! diff -u "$HERE/expected/split_assignment.csv" "$WORK/repo/splits/split_assignment.csv"; then
  echo "FAIL: emitted split drifted from expected/split_assignment.csv" >&2; exit 1
fi

# emitted repo shape
for f in model.py dataset.py losses.py train.py evaluate.py config.yaml \
         requirements.txt REPRODUCIBILITY.md methods_stub.md \
         splits/split_assignment.csv splits/split_seed.txt; do
  [ -f "$WORK/repo/$f" ] || { echo "FAIL: scaffold did not emit $f" >&2; exit 1; }
done
# every emitted .py parses
for f in "$WORK"/repo/*.py; do
  python3 -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" "$f" \
    || { echo "FAIL: emitted $(basename "$f") is not valid Python" >&2; exit 1; }
done

# inline: split is patient-disjoint + seeded (self-contained build->validate proof)
python3 - "$WORK/repo" <<'PY' || exit 1
import csv, sys
from pathlib import Path
repo = Path(sys.argv[1])
seen = {}
with (repo / "splits" / "split_assignment.csv").open() as f:
    for r in csv.DictReader(f):
        seen.setdefault(r["patient_id"], set()).add(r["split"])
overlap = [p for p, s in seen.items() if len(s) > 1]
assert not overlap, f"FAIL: patients in >1 split: {overlap}"
assert (repo / "splits" / "split_seed.txt").read_text().strip() == "42", "FAIL: seed not recorded"
print(f"  disjoint split OK ({len(seen)} patients, seed 42)")
PY

# (3) training hygiene
python3 "$HYGIENE" --repo "$WORK/repo" --strict --quiet \
  || { echo "FAIL: emitted repo failed check_training_hygiene" >&2; exit 1; }
echo "  training hygiene OK"

# (4) torch tier — self-skipping
python3 - "$WORK/repo" <<'PY' || exit 1
import importlib.util, random, sys
from pathlib import Path
try:
    import numpy as np, torch
except Exception:
    print("  SKIP: torch not installed — forward tier is a documented local/optional check"); sys.exit(0)
repo = Path(sys.argv[1])
spec = importlib.util.spec_from_file_location("scaffold_model", repo / "model.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
def seed(s=42): random.seed(s); np.random.seed(s); torch.manual_seed(s)
seed(); net = mod.build_model()
x = torch.randn(2, 1, 32, 32)
y = net(x)
assert tuple(y.shape) == (2, 1, 32, 32), f"FAIL: forward shape {tuple(y.shape)}"
y.pow(2).mean().backward()
assert all(p.grad is not None for p in net.parameters()), "FAIL: gradients did not flow"
def loss_once():
    seed(); n = mod.build_model(); return float(n(torch.randn(2, 1, 32, 32)).pow(2).mean())
assert abs(loss_once() - loss_once()) < 1e-9, "FAIL: loss not reproducible under fixed seed"
print("  torch forward tier OK (shape (2,1,32,32), grads flow, reproducible loss)")
PY

# (5) BREADTH: every task scaffolds to the same (task-independent) frozen split, valid
#     Python, and a hygiene-clean train.py / evaluate.py.
for task in classification detection synthesis ssl finetune; do
  tdir="$WORK/$task"
  extra=""; [ "$task" = finetune ] && extra="--out-channels 2"   # softmax CE head: >= 2 classes
  python3 "$SCAFFOLD" --manifest "$HERE/fixture/manifest.csv" --task "$task" $extra --out "$tdir" --seed 42 --quiet
  diff -q "$HERE/expected/split_assignment.csv" "$tdir/splits/split_assignment.csv" >/dev/null \
    || { echo "FAIL: $task split differs from the frozen (task-independent) split" >&2; exit 1; }
  for f in "$tdir"/*.py; do
    python3 -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" "$f" \
      || { echo "FAIL: $task emitted $(basename "$f") is not valid Python" >&2; exit 1; }
  done
  python3 "$HYGIENE" --repo "$tdir" --strict --quiet \
    || { echo "FAIL: $task repo failed check_training_hygiene" >&2; exit 1; }
  echo "  $task OK (frozen split + valid Python + training hygiene)"
done

# (6) FINE-TUNING PROVENANCE (teeth): the finetune scaffold records pretrained-weight
#     provenance by construction, so it passes; strip the record and the SAME gate fires
#     PRETRAINED_PROVENANCE_MISSING — a hand-rolled fine-tune with no recorded checkpoint.
[ -f "$WORK/finetune/PRETRAINED.md" ] || { echo "FAIL: finetune scaffold did not emit PRETRAINED.md" >&2; exit 1; }
grep -q "^pretrained:" "$WORK/finetune/config.yaml" || { echo "FAIL: finetune config.yaml missing pretrained block" >&2; exit 1; }
cp -r "$WORK/finetune" "$WORK/nopro"
rm -f "$WORK/nopro/PRETRAINED.md"
grep -v '^pretrained:\|^  source:\|^  provenance:' "$WORK/finetune/config.yaml" > "$WORK/nopro/config.yaml"
python3 "$HYGIENE" --repo "$WORK/nopro" --out "$WORK/nopro.json" --quiet
python3 - "$WORK/nopro.json" <<'PY' || exit 1
import json, sys
d = json.load(open(sys.argv[1]))
hit = [c for c in d["claims"] if c["verdict"] == "PRETRAINED_PROVENANCE_MISSING"]
assert hit, "FAIL: provenance-stripped finetune repo did not fire PRETRAINED_PROVENANCE_MISSING"
assert hit[0]["severity"] == "Minor", f"FAIL: expected Minor, got {hit[0]['severity']}"
print("  fine-tuning provenance gate OK (scaffold passes; stripped repo fires Minor)")
PY

# (7) VALUES ARE DATA: the ID column header, the manifest file name and --from-pretrained land
#     inside Python string literals (ID_COL = "..."). Pasted in raw, a `"` or `\` made the
#     generated repo unparseable while scaffold exited 0, and a crafted header became code that
#     runs on import. Each value must parse back out of the emitted AST exactly as given.
python3 - "$SCAFFOLD" "$WORK/values" <<'PY' || exit 1
import ast, csv, subprocess, sys
from pathlib import Path
scaffold, work = sys.argv[1], Path(sys.argv[2])
work.mkdir()
source = 'hf:org/model"v2\\final'
cases = {"quote-and-backslash": 'patient"id\\x',
         "breakout": 'x"; __import__("os").system("exit 3"); y="'}
for label, id_col in cases.items():
    manifest = work / f'{label}"manifest.csv'
    with manifest.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([id_col, "image"])
        w.writerows([f"P{i:02d}", f"img{i}.png"] for i in range(12))
    for task in ("segmentation", "finetune"):
        out = work / f"{label}-{task}"
        r = subprocess.run([sys.executable, scaffold, "--manifest", str(manifest), "--id-col", id_col,
                            "--task", task, "--from-pretrained", source, "--out", str(out),
                            "--out-channels", "2" if task == "finetune" else "1",
                            "--seed", "42", "--quiet"], capture_output=True, text=True)
        assert r.returncode == 0, f"FAIL: {label}/{task}: scaffold exited {r.returncode}: {r.stderr}"
        found = {}
        for py in sorted(out.glob("*.py")):
            try:
                tree = ast.parse(py.read_text(encoding="utf-8"))
            except SyntaxError as e:
                raise SystemExit(f"FAIL: {label}/{task}: emitted {py.name} does not parse: {e}")
            for n in tree.body:
                if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                    found.setdefault(n.targets[0].id, []).append(getattr(n.value, "value", n.value))
        want = {"ID_COL": id_col, "MANIFEST": manifest.name}
        if task == "finetune":
            want["PRETRAINED_SOURCE"] = source
        for name, value in want.items():
            got = found.get(name, [])
            assert got and all(v == value for v in got), f"FAIL: {label}/{task}: {name} = {got!r}, want {value!r}"
        assert "y" not in found, f"FAIL: {label}/{task}: a header value became a statement"
print("  hostile values OK (quote, backslash, breakout header, manifest name, pretrained source)")
PY

# (8) TEST-SET LOG: every evaluate.py calls log_test_use once, after the checkpoint is loaded and before any
#     test case is read. The function is stdlib, so it runs here without torch: one line per call, the
#     checkpoint hash follows the file, and an unwritable log warns instead of stopping the run.
python3 - "$WORK" <<'PY' || exit 1
import ast, csv, os, sys, contextlib, io
from pathlib import Path
work = Path(sys.argv[1])
for task in ("repo", "classification", "detection", "synthesis", "ssl", "finetune"):
    tree = ast.parse((work / task / "evaluate.py").read_text(encoding="utf-8"))
    fns = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    body = fns["main"].body
    where = lambda name: [i for i, s in enumerate(body) for n in ast.walk(s) if isinstance(n, ast.Call)
                          and getattr(n.func, "id", getattr(n.func, "attr", "")) == name]
    loop = [i for i, s in enumerate(body) if isinstance(s, ast.With)]
    assert len(where("log_test_use")) == 1, f"FAIL: {task}: log_test_use is not called exactly once"
    assert where("load_state_dict")[0] < where("log_test_use")[0] < loop[0], f"FAIL: {task}: log_test_use is misplaced"
    for name in ("torch.load", "log_test_use"):
        args = [ast.unparse(n.args[0]) for n in ast.walk(fns["main"]) if isinstance(n, ast.Call)
                and ast.unparse(n.func) == name]
        assert args == ["CHECKPOINT"], f"FAIL: {task}: {name} does not take the one CHECKPOINT constant: {args}"
    # Run it with the script's own stdlib imports, so that a missing import fails here for every task.
    own = [n for n in tree.body if isinstance(n, ast.Import)
           and all(a.name in ("csv", "datetime", "hashlib") for a in n.names)]
    ns = {}
    exec(compile(ast.Module(own + [fns["log_test_use"]], []), "evaluate.py", "exec"), ns)
    os.chdir(work / task)
    with contextlib.redirect_stdout(io.StringIO()):
        ns["log_test_use"]("absent.pt", 1)
    assert "absent.pt,unreadable," in Path("test_set_log.csv").read_text(encoding="utf-8"), f"FAIL: {task}: no log line"
    Path("test_set_log.csv").unlink()
os.chdir(work / "repo")
out = io.StringIO()
with contextlib.redirect_stdout(out):
    for content in (b"a", b"a", b"b"):
        Path("best.pt").write_bytes(content)
        ns["log_test_use"]("best.pt", 3)
        with open("test_set_log.csv", "rb+") as f:   # as if a hand-edited file had lost its last line end
            f.seek(-2, os.SEEK_END)
            f.truncate()
    ns["log_test_use"]("best.pt", 3, log="no_such_dir/log.csv")
rows = list(csv.DictReader(open("test_set_log.csv", encoding="utf-8")))
hashes = [r["checkpoint_sha256_16"] for r in rows]
assert len(rows) == 3 and hashes[0] == hashes[1] != hashes[2], f"FAIL: test-set log rows: {rows}"
assert all(r["n_test_rows"] == "3" and r["split_sha256_16"] != "unreadable" for r in rows), f"FAIL: {rows}"
assert "WARNING" in out.getvalue(), "FAIL: an unwritable log gave no warning"
print("  test-set log OK (6 tasks; one line per use; never stops the run)")
PY

echo "PASS: 6 tasks scaffold to a disjoint+seeded split (frozen) with hygiene-clean code; segmentation forward tier + fine-tuning provenance gate verified; user values stay inside their string literals."
