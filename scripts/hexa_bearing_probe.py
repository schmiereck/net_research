"""Diagnosis (no forecast) to hexa_bearing_slope.py: is the goal bearing in the frozen v18c@1 features, better than its
position head reads it out? Ridge regression to the true bearing of the visible goal (vis > 0.8, 0.3-1.1 m, head
straight) from (a) the 128-d latent, (b) the CNN features before the bottleneck (fovea 128x3x3 + periphery 96x4x4);
extra bias for a can in the pusher via features x hold. Fit on the sim stacks plus 4/5 of the live runs after the
encoder training, test on the remaining live runs (5 folds by run), and fit on the sim stacks ONLY, test on all those
live runs: the background test, the probe has then never seen the live room. Nothing is stored as weights.

    python scripts/hexa_bearing_probe.py --out results/hexa_bearing_probe.json
"""
import argparse, json, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_bearing_slope as B  # noqa: E402
import hexa_e3a_turn_diag as D  # noqa: E402
from hexa_e3a_bench import epfile  # noqa: E402
from hexa_range_eval import load_enc  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402


def frames(files, E, i0=0, step=1):
    import torch
    X, H, M = [], [], []
    for i, f in enumerate(files):
        e = D.load(f)
        if "gt_valid" not in e or "gt_cans_xy" not in e or not D.ok_steps(e).any():
            continue
        g, hold = e["gt_robot_xy_yaw"].astype(float), D.in_pusher(e)
        o = B.cache(B.ENC, f)
        base = D.ok_steps(e) & (np.abs(e["head_pan_deg"].astype(float)) < 7.5)
        rows = []
        for k in (4, 5):
            d = B.GOALS[k - 4] - g[:, :2]
            r, tb = np.hypot(*d.T), B.wrap(np.degrees(np.arctan2(d[:, 1], d[:, 0])) - np.degrees(g[:, 2]))
            sb = np.degrees(np.arctan2(o["pos"][:, k, 1], o["pos"][:, k, 0]))
            m = base & (o["vis"][:, k] > 0.8) & (r > 0.3) & (r < 1.1) & (np.abs(tb) < 25) & (np.abs(B.wrap(sb - tb)) < 25)
            rows += [(t, 1.0, hold[t], 0.0, tb[t], sb[t], r[t], i0 + i * step) for t in np.flatnonzero(m)]
        if not rows:
            continue
        t = np.array([q[0] for q in rows], int)
        z = np.load(epfile(f))
        head = hp.live_head(np.stack([z["head_pan_deg"], z["head_tilt_deg"]], -1).astype(np.float32))[t]
        with torch.no_grad():
            h, a, b = E.feats(torch.from_numpy(z["fovea_rgb"][t]), torch.from_numpy(z["periph_rgb"][t]), torch.from_numpy(head))
        H.append(h.numpy()); X.append(np.concatenate([a.numpy(), b.numpy()], -1)); M.append(np.array(rows, float)[:, 1:])
    M = np.concatenate(M)
    return np.concatenate(H), np.concatenate(X), np.c_[M]          # columns as in hexa_bearing_slope.rows_of


def part(sel):
    """(set name, slice i of n) -> frames(...) in its own process"""
    import torch
    torch.set_num_threads(2)
    name, i, n = sel
    return name, frames(B.files_of(name, 120)[i::n], load_enc("v18c", 1)[0], i, n)


def ridge(Xa, ya, Xb, lam):
    mu, sd = Xa.mean(0), Xa.std(0) + 1e-6
    A, Bq = (Xa - mu) / sd, (Xb - mu) / sd
    if len(A) < A.shape[1]:                                        # dual form, same solution
        return Bq @ (A.T @ np.linalg.solve(A @ A.T + lam * np.eye(len(A)), ya - ya.mean())) + ya.mean()
    w = np.linalg.solve(A.T @ A + lam * np.eye(A.shape[1]), A.T @ (ya - ya.mean()))
    return Bq @ w + ya.mean()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    import multiprocessing as mp
    with mp.Pool(4) as pool:
        got = pool.map(part, [("live", 0, 2), ("live", 1, 2), ("sim_push", 0, 1), ("sim_v7", 0, 1)], chunksize=1)
    get = lambda s: tuple(np.concatenate(q) for q in zip(*[g[1] for g in got if g[0] == s]))
    live, sim = get("live"), [get("sim_push"), get("sim_v7")]
    print("frames live", len(live[2]), "sim", [len(s[2]) for s in sim], flush=True)
    M = live[2]
    fold = np.random.default_rng(0).permutation(int(M[:, 6].max()) + 1)[M[:, 6].astype(int)] % 5
    ex = lambda F, m: np.c_[F, F * m[:, 1:2], m[:, 1]]
    out = {"n_live": len(M), "n_sim": [len(s[2]) for s in sim]}
    def rep(name, pred):
        R = M.copy()
        R[:, 4] = pred
        row = {}
        for q, m in (("goal_empty", M[:, 1] == 0), ("goal_hold", M[:, 1] == 1)):
            row[q] = {k: v for k, v in B.fit(R[m]).items() if k in ("n", "fwd", "sd", "rev", "r2", "mae")}
            print(f"{name:26s} {q:11s}", json.dumps(row[q]), flush=True)
        out[name] = row
    rep("position head", M[:, 4])
    for j, (nm, lams) in enumerate((("latent", (100, 1000)), ("cnn", (3000, 30000)))):
        simX, simy = np.concatenate([ex(s[j], s[2]) for s in sim]), np.concatenate([s[2][:, 3] for s in sim])
        L = ex(live[j], M)
        for lam in lams:
            p = np.zeros(len(M))
            for q in range(5):
                tr = fold != q
                p[~tr] = ridge(np.r_[simX, L[tr]].astype(np.float64), np.r_[simy, M[tr, 3]], L[~tr].astype(np.float64), lam)
            rep(f"ridge {nm} lam {lam}", p)
            rep(f"ridge {nm} lam {lam} SIM ONLY", ridge(simX.astype(np.float64), simy, L.astype(np.float64), lam))
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
