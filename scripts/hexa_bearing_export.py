"""Data for the bearing head (netresearch/hexa_bearing.py): 48x48 / 16x16 frames with the true bearing of every object
and a label per cell (board / table / room, hexa_goal_bg_test.py) for the background swap and the background tests.

Live: all runs with overhead truth from FIRST on. split 2 = test, never trained on: vg3 and every run from vd6 on
(HighLevel 2026-12-24); split 1 = validation, every 8th remaining run; split 0 = training. Sim: the three e3a stacks
(v7, push, headlook), every 10th episode validation. No raw images, only the 48x48 / 16x16 frames as in earlier exports.

    python scripts/hexa_bearing_export.py --out bearing_v1.npz          # onto the share
"""
import argparse, glob, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_e3a_turn_diag as D  # noqa: E402
import hexa_goal_bg_test as G  # noqa: E402
from hexa_e3a_bench import epfile  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402

FIRST = 1797526464                                              # vs1, first push series of the stack
VG3 = (1797689419, 1797690043, 1797690441, 1797690659)
VD6_FROM = 1798106266
SIMS = ("e3a_stack_sim_v7", "e3a_stack_sim_v7_push", "e3a_stack_sim_v7_headlook")
GOALS = np.array([[-0.75, 0.0], [0.75, 0.0]])


def items():
    out = []
    st = sorted(int(Path(f).stem.split("_")[-1]) for f in glob.glob(D.EP))
    n = 0
    for s in (s for s in st if s >= FIRST):
        if s in VG3 or s >= VD6_FROM:
            out.append((str(s), 1, 2))
        else:
            out.append((str(s), 1, 1 if n % 8 == 7 else 0))
            n += 1
    for d in SIMS:
        out += [(f, 0, 1 if i % 10 == 9 else 0) for i, f in enumerate(sorted(glob.glob(str(hp.share_dir() / d / "*.npz"))))]
    return out


def one(a):
    j, (st, live, split) = a
    e = D.load(st)
    if "gt_valid" not in e or "gt_cans_xy" not in e or not D.ok_steps(e).any():
        return None
    z = np.load(epfile(st))
    g, T = e["gt_robot_xy_yaw"].astype(float), len(e["gt_robot_xy_yaw"])
    head = hp.live_head(np.stack([z["head_pan_deg"], z["head_tilt_deg"]], -1).astype(np.float32))   # sim v7: gain ~0.6, too
    pos = np.zeros((T, 6, 2), np.float32)
    vis = np.zeros((T, 6), bool)
    ok = D.ok_steps(e)
    for t in np.flatnonzero(ok):
        pos[t, :4], pos[t, 4:] = hp.to_robot(e["gt_cans_xy"][t], g[t]), hp.to_robot(GOALS, g[t])
        for k in range(6):
            vis[t, k] = hp.in_view(pos[t, k], head[t, 0], head[t, 1], 0.0, 0.11 if k < 4 else 0.15)
    vis[:, :4] &= e["gt_cans_valid"][:, :4].astype(bool)
    r = np.linalg.norm(pos, axis=-1)
    m = vis & (r > 0.15) & (r < 1.4)
    keep = ok & m.any(1)
    if not live:                                                 # neighbouring sim frames are nearly the same
        keep[1::2] = False
    t = np.flatnonzero(keep)
    if not len(t):
        return None
    (fu, fv), (pu, pv) = G.cell_centres()
    lab = lambda uv: np.stack([G.label_cells(uv, pos[i, 4], pos[i, 5], head[i, 0], head[i, 1]) for i in t]).astype(np.uint8)
    run = int(st) if live else j
    n = len(t)
    return {"fov": z["fovea_rgb"][t], "per": z["periph_rgb"][t], "head": head[t], "pos": pos[t], "m": m[t],
            "hold": D.in_pusher(e)[t], "MF": lab((fu, fv)), "MP": lab((pu, pv)), "run": np.full(n, run, np.int64),
            "live": np.full(n, bool(live)), "split": np.full(n, split, np.uint8), "step": t.astype(np.int64)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--procs", type=int, default=5)
    a = ap.parse_args()
    import multiprocessing as mp
    with mp.Pool(a.procs) as pool:
        got = [q for q in pool.imap(one, list(enumerate(items())), chunksize=8) if q is not None]
    out = {k: np.concatenate([q[k] for q in got]) for k in got[0]}
    g = out["m"][:, 4:].any(1)
    for nm, liv in (("live", True), ("sim", False)):
        for s in (0, 1, 2):
            q = (out["live"] == liv) & (out["split"] == s)
            print(nm, ("train", "val", "test")[s], "runs", len(np.unique(out["run"][q])), "frames", int(q.sum()), "goal in view",
                  int((q & g).sum()), "with can in the pusher", int((q & g & out["hold"]).sum()), flush=True)
    p = Path(a.out) if Path(a.out).is_absolute() else hp.share_dir() / a.out
    np.savez_compressed(p, **out)
    print(p, round(p.stat().st_size / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
