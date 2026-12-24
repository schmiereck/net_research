"""Acceptance of the bearing head (netresearch/hexa_bearing.py) against today's position head, on data/bearing_v1.npz.

Goal sightings as in hexa_bearing_slope.py: encoder vis > 0.8, 0.3-1.1 m, head straight (|actual pan| < 5 deg), true
bearing within +-25 deg. Unlike HighLevel's fit, gross errors (> 25 deg) are NOT dropped; 'n_gross' counts them.
  test        vg3 + all runs from vd6 on (never trained on): slope reported / true, mean |error|, rms, sd calibration;
              90 % interval of slope and mean |error| by drawing whole runs
  live_*      the same on test + validation runs (24 runs; validation runs only choose the seed)
  background  on test + validation live runs, only cells of the picture are changed (labels of hexa_goal_bg_test.py):
              other / grey / noise: the ROOM (all beyond table, rails and board) replaced -> error may hardly rise
              board: the board painted in the table colour -> without it the direction should get worse / less certain
              room_only: everything BUT the room painted grey (board edge widened by a cell) -> slope and r2 must be
              about 0; anything else would mean the room gives the direction away
The sightings are chosen on the untouched picture, so every mode is scored on the same frames.

    python scripts/hexa_bearing_head_eval.py --heads position [b1@0 b1@1] --out results/hexa_bearing_head_eval.jsonl
"""
import argparse, json, sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_goal_bg_test as G  # noqa: E402
from hexa_range_eval import load_enc  # noqa: E402
from netresearch import hexa_bearing as hb  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402

wrap = lambda a: (a + 180.0) % 360.0 - 180.0


def grow(M):
    b = M != G.BG
    for ax in (1, 2):
        b = b | np.roll(b, 1, ax) | np.roll(b, -1, ax)
    return b


def change(img, M, mode, rng, perm):
    if mode == "none":
        return img
    if mode == "room_only":
        return np.where(grow(M)[:, None], 128, img).astype(np.uint8)
    return G.perturb(img, M, {"board": "cover"}.get(mode, mode), rng, img[perm], M[perm])


def read(E, H, fov, per, head):
    if H is None:                                                # position head: no uncertainty
        P, _ = [], None
        with torch.no_grad():
            for j in range(0, len(fov), 1024):
                hd = torch.from_numpy(head[j:j + 1024])
                P.append(E.pos_out(E.latent(torch.from_numpy(fov[j:j + 1024]), torch.from_numpy(per[j:j + 1024]), hd), hd).numpy())
        P = np.concatenate(P)
        return np.degrees(np.arctan2(P[..., 1], P[..., 0])), None
    return hb.predict(E, H, fov, per, head)


def score(t, b, s=None):
    if len(t) < 20 or np.std(b) < 1e-6:
        return {"n": len(t)}
    e = wrap(b - t)
    y = t + e
    o = {"n": len(t), "slope": round(float(np.polyfit(t, y, 1)[0]), 2), "mae": round(float(np.abs(e).mean()), 1),
         "med": round(float(np.median(np.abs(e))), 1),
         "rms": round(float(np.sqrt((e ** 2).mean())), 1), "bias": round(float(e.mean()), 1),
         "r2": round(float(np.corrcoef(t, y)[0, 1] ** 2), 2), "n_gross": int((np.abs(e) > 25).sum())}
    if s is not None:
        o.update(sd_med=round(float(np.median(s)), 1), in1sd=round(float((np.abs(e) < s).mean()), 2),
                 in2sd=round(float((np.abs(e) < 2 * s).mean()), 2))
    return o


def interval(t, b, run, n=500):
    rng, us = np.random.default_rng(0), np.unique(run)
    q = [np.flatnonzero(run == u) for u in us]
    v = []
    for _ in range(n):
        i = np.concatenate([q[k] for k in rng.integers(0, len(us), len(us))])
        e = wrap(b[i] - t[i])
        v.append((np.polyfit(t[i], t[i] + e, 1)[0], np.abs(e).mean()))
    return {"slope90": np.percentile(v, (5, 95), axis=0)[:, 0].round(2).tolist(),
            "mae90": np.percentile(v, (5, 95), axis=0)[:, 1].round(1).tolist(), "runs": len(us)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="bearing_v1.npz")
    ap.add_argument("--heads", nargs="+", default=["position"])
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    torch.set_num_threads(4)
    z = np.load(hp.share_dir() / a.data)
    q = np.flatnonzero(z["live"] & (z["split"] >= 1) & (np.abs(z["head"][:, 0]) < 5) & z["m"][:, 4:].any(1))
    D = {k: z[k][q] for k in z.files}
    E, _ = load_enc("v18c", 1)
    with torch.no_grad():
        V = torch.sigmoid(E.vis(E.latent(*(torch.from_numpy(D[k]) for k in ("fov", "per", "head"))))).numpy()
    r = np.linalg.norm(D["pos"], axis=-1)
    tb = np.degrees(np.arctan2(D["pos"][..., 1], D["pos"][..., 0]))
    ok = D["m"] & (V > 0.8) & (r > 0.3) & (r < 1.1) & (np.abs(tb) < 25)
    i, k = np.nonzero(ok[:, 4:])
    k = k + 4
    t, hold, test, run = tb[i, k], D["hold"][i], D["split"][i] == 2, D["run"][i]
    rng = np.random.default_rng(0)
    perm = rng.permutation(len(q))
    pics = {m: (change(D["fov"], D["MF"], m, rng, perm), change(D["per"], D["MP"], m, rng, perm))
            for m in ("none", "other", "grey", "noise", "board", "room_only")}
    print("sightings", len(t), "runs", len(np.unique(run)), "test", int(test.sum()), flush=True)
    for h in a.heads:
        H = None if h == "position" else hb.load_head(h)[0]
        row = {"head": h, "data": a.data}
        for m, (f, p) in pics.items():
            B, S = read(E, H, f, p, D["head"])
            b, s = B[i, k], None if S is None else S[i, k]
            if m == "none":
                b0 = b
                for nm, c in (("test_empty", test & ~hold), ("test_hold", test & hold), ("live_empty", ~hold), ("live_hold", hold)):
                    row[nm] = {**score(t[c], b[c], None if s is None else s[c]), **interval(t[c], b[c], run[c])}
                    print(h, nm, json.dumps(row[nm]), flush=True)
            for nm, c in (("empty", ~hold), ("hold", hold)):
                o = score(t[c], b[c], None if s is None else s[c])
                o["shift_med"] = round(float(np.median(np.abs(wrap(b[c] - b0[c])))), 1)
                row[f"bg_{m}_{nm}"] = o
                print(h, "background", m, nm, json.dumps(o), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
