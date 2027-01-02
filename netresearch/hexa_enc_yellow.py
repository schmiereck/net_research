"""Training of PLAN_YELLOW.md: arm P (simulator drives with can pairs added) and arm L (without), all nets at the same time.

The recipe is hexa_percept's own run(); this only starts it once per arm and seed and lets all of them read ONE copy of the
simulator pictures: the episodes are written to plain .npy files first and mapped, six copies would need about 50 GB. Order of the
episodes: pairs, expert, babble. Arm L sees the same arrays without the first folder; both hold out the same last 1600 episodes,
the ones held out in step 6.1. Every other argument goes to hexa_percept unchanged.

    python -m netresearch.jobs submit --module hexa_enc_yellow --workers 14 enc_yellow -- <arguments of e61G, without data, tag, seed>"""
import argparse
import time
from multiprocessing import get_context
from pathlib import Path

import numpy as np

from . import hexa_percept as hp

PICT = ("fov", "per")


def build(root, folders, limit, cache):
    """-> number of frames and episodes of the first folder (pairs)"""
    cache.mkdir(parents=True, exist_ok=True)
    D = hp.load(",".join(str(root / f) for f in folders), limit)
    first = len([f for f in (root / folders[0]).glob("*.npz") if not f.name.endswith(".tmp.npz")][:limit])
    for k, v in D.items():
        np.save(cache / f"{k}.npy", v)
    return int((D["ep"] < first).sum()), first


def mapped(cache, skip_frames, skip_episodes):
    D = {f.stem: np.load(f, mmap_mode="r" if f.stem in PICT else None)[skip_frames:] for f in cache.glob("*.npy")}
    D["ep"] = D["ep"] - skip_episodes
    return D


def one(job):
    arm, seed, cache, skip, threads, rest, out, prefix = job
    t0 = time.time()
    a = hp.parser().parse_args(["run", *rest, "--tag", f"{prefix}{arm}", "--seed", str(seed), "--threads", str(threads), "--out", out])
    a.data = "pairs,expert,babble" if arm == "P" else "expert,babble"
    hp.load = lambda *_: mapped(Path(cache), *(skip if arm == "L" else (0, 0)))
    hp.run(a)
    return arm, seed, round((time.time() - t0) / 60, 1)


def main():
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--arms", default="P,L")
    ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--root", default=str(hp.ROOT / "data" / "hexapush_even"))
    ap.add_argument("--want", default="10000,6000,10000", help="episodes that must be there: pairs, expert, babble")
    ap.add_argument("--prefix", default="yel", help="the nets are called <prefix><arm>; another one for tests")
    ap.add_argument("--workers", type=int, default=14)
    ap.add_argument("--out", required=True)
    a, rest = ap.parse_known_args()
    root, folders = Path(a.root), ("pairs", "expert", "babble")
    have = [sum(1 for f in (root / x).glob("*.npz") if not f.name.endswith(".tmp.npz")) for x in folders]
    if have != [int(x) for x in a.want.split(",")]:
        raise SystemExit(f"episodes {have}, wanted {a.want}")
    hp.FOV_KEY = hp.parser().parse_args(["run", *rest]).fov_key
    cache = root / "mapped_yellow"
    with get_context("spawn").Pool(1) as p:                # own process: its 8 GB are free again before the training
        skip = p.apply(build_in, ((str(root), folders, str(cache), hp.FOV_KEY),))
    print("frames and episodes with pairs", skip, flush=True)
    jobs = [(arm, int(s)) for s in a.seeds.split(",") for arm in a.arms.split(",")]
    par = min(len(jobs), a.workers)
    with get_context("spawn").Pool(par) as p:
        for r in p.imap_unordered(one, [(*j, str(cache), skip, max(1, a.workers // par), rest, a.out, a.prefix) for j in jobs]):
            print("done", *r, "minutes", flush=True)


def build_in(x):
    root, folders, cache, key = x
    hp.FOV_KEY = key
    return build(Path(root), folders, None, Path(cache))


if __name__ == "__main__":
    main()
