"""Worker job for the E3a trainings (scripts/hexa_e3a_learn.py), so they can run on the worker PC next to local runs.

    python -m netresearch.jobs submit --module hexa_e3a_job --workers 14 --allow-dirty h8b -- \
        --enc v18c@1 --stack --live2 --headlook --live-all --oversample 6 --pan-max 65 --seeds 0 1 --yvs 1.5 --tag h8b

Everything after "--" goes unchanged to scripts/hexa_e3a_learn.py. --workers sets the torch threads, --out collects
the JSON result lines (fetch them with `jobs fetch <id> --into results/hexa_e3a_learn.jsonl`). The weights land on the
share (data/hexapush) as with a local run. Seeds whose {"tag", "seed"} row is already in --out are skipped (resume).
Needs on the share: the e3a_cache_<enc> folders, the stack exports and data/hexapush/live_fsm (copy of the old live
episodes, scripts/hexa_overhead_export.py falls back to it when the HexaPush data folder is missing).
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def seeds_left(rest, out):
    """Drop seeds of this tag that already have a result row in out."""
    tag = rest[rest.index("--tag") + 1] if "--tag" in rest else "h1"
    done = set()
    if out.exists():
        for ln in out.read_text(encoding="utf-8").splitlines():
            if ln.startswith("{"):
                r = json.loads(ln)
                if r.get("tag") == tag and "seed" in r:
                    done.add(int(r["seed"]))
    if "--seeds" not in rest or not done:
        return rest
    i = rest.index("--seeds") + 1
    j = i
    while j < len(rest) and not rest[j].startswith("--"):
        j += 1
    keep = [s for s in rest[i:j] if int(s) not in done]
    if not keep:
        return None
    return rest[:i] + keep + rest[j:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--workers", type=int, default=14, help="torch threads")
    ap.add_argument("--out", required=True)
    a, rest = ap.parse_known_args()
    out = Path(a.out)
    rest = seeds_left(rest, out)
    if rest is None:
        print("all seeds of this tag are done", flush=True)
        return
    n = str(a.workers)
    env = dict(os.environ, OMP_NUM_THREADS=n, MKL_NUM_THREADS=n, PYTHONUNBUFFERED="1")
    cmd = [sys.executable, "-u", str(ROOT / "scripts" / "hexa_e3a_learn.py"), *rest]
    print("#", " ".join(cmd), flush=True)
    proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace")
    out.parent.mkdir(parents=True, exist_ok=True)
    for line in proc.stdout:
        print(line, end="", flush=True)
        if line.startswith("{"):
            with out.open("a", encoding="utf-8") as f:
                f.write(line.rstrip("\n") + "\n")
    sys.exit(proc.wait())


if __name__ == "__main__":
    main()
