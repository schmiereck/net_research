"""Runs an acceptance script of HexaPush (pictures, encoders, command stack; bench/accept_*.py) on the worker PC, unchanged.

    python -m netresearch.jobs submit --module hexa_accept --workers 12 accept -- --hexapush-commit 0c7b0a2 --pose vo \
        --net new=e6_t2r2 old=ppo_e6_s0 [--limit 4]

The nets are .npz files on the share (data/hexapush/rl). The rows are written on the computing machine and copied to the share
(data/hexapush/<script>/[<tag>/]<name>_<pose>[_try].jsonl) when a run is complete. Every acceptance needs its own --tag:
rows that are already there are not driven again, so without it a second acceptance would hand back the rows of the first. Nothing is judged here: that is done by whoever fixed the rules.
A job that was stopped goes on where it was."""
import argparse
import ctypes
import json
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from .hexa_percept import ROOT, share_dir
from .hexa_rl import HEXAPUSH, pin_hexapush, rl_dir


def free_gb():
    """free memory of this machine; None where Windows cannot be asked"""
    if not hasattr(ctypes, "windll"):
        return None

    class S(ctypes.Structure):
        _fields_ = [("n", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in ("total", "free", "tp", "fp", "tv", "fv", "x")]
    s = S()
    s.n = ctypes.sizeof(s)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
    return round(s.free / 2 ** 30, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--script", default="accept_avoid")
    ap.add_argument("--hexapush-commit", required=True)
    ap.add_argument("--pose", default="vo")
    ap.add_argument("--net", nargs="+", required=True, help="name=net, driven one after the other")
    ap.add_argument("--tag", default="", help="own folder of this acceptance")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    from .hexa_remote import ensure_packages
    ensure_packages()
    head = pin_hexapush(a.hexapush_commit)
    here, there = ROOT / "data" / a.script / a.tag, share_dir() / a.script / a.tag
    here.mkdir(parents=True, exist_ok=True)
    there.mkdir(parents=True, exist_ok=True)
    for x in a.net:
        name, net = x.split("=")
        f, t0, low, over = here / f"{name}_{a.pose}{'_try' if a.limit else ''}.jsonl", time.time(), [free_gb()], threading.Event()

        def watch():
            while not over.wait(2):
                low.append(free_gb())
        w = threading.Thread(target=watch, daemon=True)
        w.start()
        rc = subprocess.run([sys.executable, "-m", f"bench.{a.script}", "run", "--net", str(rl_dir() / f"{net}.npz"), "--pose", a.pose, "--procs", str(a.workers),
                             "--netresearch", str(ROOT), "--out", str(f)] + (["--limit", str(a.limit)] if a.limit else []), cwd=HEXAPUSH).returncode
        over.set()
        w.join()
        row = {"task": a.script, "tag": a.tag, "name": name, "net": net, "pose": a.pose, "hexapush": head, "limit": a.limit, "exit": rc, "rows": sum(1 for _ in open(f, encoding="utf-8")) if f.exists() else 0,
               "minutes": round((time.time() - t0) / 60, 1), "procs": a.workers, "free_gb_start_min": [low[0], min(v for v in low if v is not None) if low[0] is not None else None]}
        print(json.dumps(row), flush=True)
        if a.out:
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            with open(a.out, "a", encoding="utf-8") as o:
                o.write(json.dumps(row) + "\n")
        if rc:
            raise SystemExit(rc)
        shutil.copy2(f, there / f.name)


if __name__ == "__main__":
    main()
