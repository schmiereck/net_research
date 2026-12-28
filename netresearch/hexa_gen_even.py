"""The simulation episodes of the encoder recipe v18c once more, with the fovea ALSO cut into evenly spread cells (u48),
for the encoder comparison r48 against u48 (LOGBUCH "Laufend", 2026-12-27).

HexaPush's own generator runs unchanged (commit, seeds and split over 14 processes as in 2026-12-11: gen_v7_expert /
gen_v7_babble); only the rendered picture is caught on its way into the retina. It is averaged to 320x240 like the live
picture and cut by hexa_res.fovea(even). Per episode one npz as before plus fovea_u48; both arms learn from THESE files, so
both see the same pictures even where the drive differs from the original (another CPU: some drives part after a while).
Reported: how many episodes repeat the original on the share (same drive; largest grey difference of the r48 fovea).

    python -m netresearch.jobs submit --module hexa_gen_even --workers 14 gen_even -- --hexapush 6b743bb
    python -m netresearch.hexa_gen_even run --set expert --episodes 14 --limit-seeds 2 --workers 2 --root <dir>   (test)

The episodes stay on the computing machine in <repo>/data/hexapush_even/<set>/ (about 8 GB)."""
import argparse
import json
import os
import shutil
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from . import hexa_percept as hp

SPLIT = 14                                           # processes of the original run: fixes seeds and episodes per seed
SETS = {"expert": dict(policy="gt_expert", episodes=6000, max_steps=80, seed=15, old="s1_v7_expert"),
        "babble": dict(policy="babble_head", episodes=10000, max_steps=40, seed=16, old="s1_v7_babble")}
# lying and toppling cans (HexaPush 692293e or later); no originals to compare with. "lie": (can_lying_p, can_topple_p)
LIE = {"expert_lie": dict(policy="gt_expert", episodes=6000, max_steps=80, seed=35, old="none", lie=(0.3, 0.05)),
       "babble_lie": dict(policy="babble_head", episodes=4000, max_steps=40, seed=36, old="none", lie=(0.3, 0.05)),
       "expert_lie_test": dict(policy="gt_expert", episodes=168, max_steps=80, seed=95, old="none", lie=(0.3, 0.05))}     # own seeds, never trained on


def root():
    return hp.ROOT / "data" / "hexapush_even"


def part(job):
    hx, name, i, n, out = job
    c = {**SETS, **LIE}[name]
    sys.path.insert(0, str(hx))
    from . import hexa_res as R
    import sim.generate as G
    import sim.hexapush_sim as H
    if "lie" in c:                                         # scenes otherwise as in v18c's data: no yellow corner (113b69e)
        rand = G.Randomization
        G.Randomization = lambda **k: rand(**{**k, "yellow_corner_p": 0.0})
    old, out = hp.share_dir() / c["old"], Path(out)
    ret, seen = H.extract_retina_v1, []

    def grab(img):
        seen.append(R.fovea(np.rint(img.reshape(240, 2, 320, 2, 3).mean((1, 3))).astype(np.uint8), 48, True))
        return ret(img)
    H.extract_retina_v1 = grab
    save, stat = np.savez_compressed, {"episodes": 0, "frames": 0, "same": 0, "same_moves": 0, "no_old": 0, "maxdiff": 0}

    def store(f, **ep):
        """called by the generator once per episode, with everything it recorded"""
        T = len(ep["action_id"])
        if len(seen) != T:
            raise RuntimeError(f"{f}: {len(seen)} pictures, {T} steps")
        p = old / Path(f).name
        if p.exists():
            with np.load(p) as z:
                mv = z["gt_robot_xy_yaw"].shape == ep["gt_robot_xy_yaw"].shape and np.allclose(z["gt_robot_xy_yaw"], ep["gt_robot_xy_yaw"], atol=1e-5)
                stat["same_moves"] += int(mv)
                if mv:
                    d = int(np.abs(z["fovea_rgb"].astype(int) - ep["fovea_rgb"]).max())
                    stat["same"] += int(d == 0)
                    stat["maxdiff"] = max(stat["maxdiff"], d)
        else:
            stat["no_old"] += 1
        ep["fovea_u48"] = np.stack(seen)
        seen.clear()
        stat["episodes"] += 1
        stat["frames"] += T
        tmp = Path(f).with_suffix(".tmp.npz")
        save(tmp, **ep)
        os.replace(tmp, f)
    G.np = type("NP", (), {"__getattr__": lambda s, k: store if k == "savez_compressed" else getattr(np, k)})()
    G._worker((c["seed"] * 1000 + i, n, c["policy"], str(out), c["max_steps"], True, "sim_s1_v6", "real", False, True, *c.get("lie", ())))
    return stat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", nargs="?", choices=["run"])
    ap.add_argument("--hexapush", default="", help="HexaPush commit (worker only); empty: HEXAPUSH_DIR as it is")
    ap.add_argument("--set", nargs="+", default=list(SETS), choices=[*SETS, *LIE])
    ap.add_argument("--episodes", type=int, default=0, help="test: only the first n episodes per process")
    ap.add_argument("--limit-seeds", type=int, default=SPLIT, help="test: only the first n of the 14 processes")
    ap.add_argument("--workers", type=int, default=14)
    ap.add_argument("--root", default="")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    from . import hexa_rl as RL
    if a.hexapush:
        from .hexa_remote import ensure_packages
        ensure_packages()
    head = RL.pin_hexapush(a.hexapush) if a.hexapush else "as is: " + str(RL.HEXAPUSH)
    base = Path(a.root) if a.root else root()
    base.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(base).free / 1e9
    if free < 25 and not a.episodes:
        raise SystemExit(f"only {free:.0f} GB free on {base}, 25 wanted")
    for name in a.set:
        t0, n = time.time(), {**SETS, **LIE}[name]["episodes"]
        out = base / name
        out.mkdir(parents=True, exist_ok=True)
        per = [n // SPLIT + (i < n % SPLIT) for i in range(SPLIT)]
        jobs = [(RL.HEXAPUSH, name, i, a.episodes or per[i], str(out)) for i in range(a.limit_seeds)]
        with Pool(a.workers) as p:
            st = p.map(part, jobs, chunksize=1)
        row = {"task": "gen_even", "set": name, "hexapush": head, "minutes": round((time.time() - t0) / 60, 1), "files": sum(1 for _ in out.glob("*.npz")),
               **{k: (max if k == "maxdiff" else sum)(s[k] for s in st) for k in st[0]}}
        print(json.dumps(row), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
