"""Run HexaPush simulation work on a remote worker (user 2026-12-05: worker free all weekend, Python packages may be
installed into its venv). The worker only checks out NetResearch; this module brings the public HexaPush repository
(https://github.com/schmiereck/HexaPush) to a fixed commit next to it and installs missing packages (mujoco, pillow)
into the running venv, then runs one task:

    generate   python -m sim.generate <args> --workers W --out <share>/data/hexapush/<--name>
    policy     python -m netresearch.hexa_policy <command> <args> (e.g. reinforce)
    dagger     python -m netresearch.hexa_policy dagger <args> --procs W --outdir <job result folder>
               (HEXAPUSH_DIR points at the checkout; the teacher npz must lie on the share, --teacher <path>)

    python -m netresearch.jobs submit --module hexa_remote --workers 14 gen_real -- \
        --hexapush 8f65329 --task generate --name s1_real_babble_v5 -- --policy babble_head --can-look --real-look ...

Everything after the second "--" goes to the task unchanged. Results: one json line in the job's runs.jsonl.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/schmiereck/HexaPush.git"


def sh(args, cwd=None, env=None):
    print("$", " ".join(map(str, args)), flush=True)
    subprocess.run([str(x) for x in args], cwd=cwd, env=env, check=True)


def checkout(commit):
    hx = Path(os.environ.get("HEXAPUSH_DIR", ROOT.parent / "HexaPush_worker"))
    if not (hx / ".git").exists():
        sh(["git", "clone", "--quiet", REPO, hx])
    sh(["git", "fetch", "--quiet", "origin"], cwd=hx)
    sh(["git", "checkout", "--quiet", "--detach", commit], cwd=hx)
    return hx


def ensure_packages():
    for mod, pkg in (("mujoco", "mujoco"), ("PIL", "pillow")):
        try:
            __import__(mod)
        except ImportError:
            sh([sys.executable, "-m", "pip", "install", "--quiet", pkg])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--hexapush", required=True, help="HexaPush commit")
    ap.add_argument("--task", required=True, choices=["generate", "dagger", "policy"])
    ap.add_argument("--name", default=None, help="generate: data folder name under <share>/data/hexapush")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", required=True)
    argv = sys.argv[1:]
    rest = []
    if "--" in argv:
        i = argv.index("--")
        argv, rest = argv[:i], argv[i + 1:]
        # the worker appends --workers / --out after everything: move them back to our own arguments
        for k in ("--workers", "--out"):
            if k in rest:
                j = rest.index(k)
                argv += rest[j:j + 2]
                del rest[j:j + 2]
    a = ap.parse_args(argv)
    t0 = time.time()
    ensure_packages()
    hx = checkout(a.hexapush)
    env = dict(os.environ, HEXAPUSH_DIR=str(hx), PYTHONUNBUFFERED="1")
    if a.task == "generate":
        from .hexa_percept import share_dir
        out = share_dir() / a.name
        sh([sys.executable, "-m", "sim.generate", *rest, "--workers", a.workers, "--out", out], cwd=hx, env=env)
        n = sum(1 for _ in out.glob("*.npz"))
        row = {"task": "generate", "name": a.name, "episodes_files": n}
    else:                                   # dagger, or policy <hexa_policy command> <args>
        outdir = Path(a.out).parent
        cmd = ["dagger"] if a.task == "dagger" else []
        sh([sys.executable, "-m", "netresearch.hexa_policy", *cmd, *rest, "--procs", a.workers,
            "--outdir", outdir], cwd=ROOT, env=env)
        row = {"task": a.task, "outdir": str(outdir)}
    row.update({"hexapush": a.hexapush, "args": rest, "minutes": round((time.time() - t0) / 60, 1)})
    with open(a.out, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
    print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
