"""How often does the picture net take a near can for another colour? Question of HighLevel 2027-01-01 (two live cases: green at
13-25 cm reported as yellow by v18c@1). Diagnosis without forecast, local only, scores only.

Live runs with raw pictures, truth = overhead camera (at most 60 ms off). Counted: can k known, in view and not covered, not in
the pusher, at most 25 degrees beside the camera axis; near = 13-27 cm, middle = 27-60 cm from the robot's centre. No lying cans known.
  found      net reports k (p > 0.5; S.net returns logits, so > 0 here)
  wrong      net reports ANOTHER colour (p > 0.5) at most 12 cm from can k although that can really stands > 25 cm from k (or is
             off the overhead's list: then not counted)
  beside     another can at most 12 cm (centre to centre) from k, as far as the overhead camera KNOWS it: it often loses cans right at the
             goals, so 'alone' is not proof that nothing stood there (1798737494, steps 166-177: blue beside green, unknown to it)
  goal       can k at most 20 cm from a goal's middle, against elsewhere
All runs were recorded after the training of v18c; 'new' = from 1798368952 on, unseen by evC as well. p: share of runs in which
it happens is given too, because steps of one run are not independent.

Training pictures: the same classes counted in the overhead sets of v18c (v21) and evC (C).
    python scripts/hexa_near_color.py --out results/hexa_near_color.json"""
import argparse, glob, json, sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import torch

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import hexa_even_score as S  # noqa: E402
from netresearch import hexa_percept as hp, hexa_res as R  # noqa: E402

COL, NEW = S.COL, 1798368952
ZONE = {"near": (.13, .27), "middle": (.27, .60)}


def one(f):
    try:
        return S.one(f)
    except Exception as e:                                        # runs without overhead truth, aborted starts
        print("left out", f[-14:-4], type(e).__name__, str(e)[:80], flush=True)


def classes(pos, head, know, cip):
    b, _, v = R.labels(pos, head)
    r = np.hypot(pos[..., 0], pos[..., 1])[:, :4]
    ok = know[:, :4] & v[:, :4] & ~cip & (np.abs(b[:, :4]) <= 25)
    d = np.linalg.norm(pos[:, :4, None] - pos[:, None, :4], axis=-1)
    d = np.where(know[:, None, :4], d, np.nan)
    d[:, range(4), range(4)] = np.nan
    near = np.nanmin(np.where(np.isnan(d), np.inf, d), -1)
    return r, ok, d, near <= .12


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nets", nargs="+", default=["v18c@1", "v18c@0", "evC@0", "evC@1"])
    ap.add_argument("--procs", type=int, default=3)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    torch.set_num_threads(3)
    with Pool(a.procs) as p:
        Q = [q for q in p.map(one, sorted(glob.glob(str(S.LV.RAW / "*.npz"))), chunksize=1) if q is not None]
    D = {k: np.concatenate([q[k] for q in Q]) for k in Q[0]}
    r, ok, d, beside = classes(D["pos"], D["head"], D["know"], D["cip"])
    goal = (np.linalg.norm(D["pos"][:, :4, None] - D["pos"][:, None, 4:6], axis=-1) < .20).any(-1)
    out = {"runs": len(Q), "frames": len(r), "nets": {}}
    sets = {"all": D["run"] > 0, "new": D["run"] >= NEW}
    for n in a.nets:
        P = S.net(n, D)
        hit, pos, row = P["p"][:, :4] > 0, P["pos"][:, :4], {}
        at = np.linalg.norm(pos[:, None, :] - D["pos"][:, :4, None], axis=-1) < .12            # [t, k true, j reported]
        bad = at & hit[:, None, :] & (d > .25)
        for s, m in sets.items():
            for z, (lo, hi) in ZONE.items():
                for w, nb in (("alone", ~beside), ("beside", beside)):
                    for k, c in enumerate(COL):
                        i = m & ok[:, k] & (r[:, k] >= lo) & (r[:, k] < hi) & nb[:, k]
                        if not i.any():
                            continue
                        B = bad[i, k]
                        row[f"{s} {z} {w} {c}"] = {"n": int(i.sum()), "runs": int(len(np.unique(D["run"][i]))), "found%": round(100 * float(hit[i, k].mean()), 1),
                                                   "wrong%": round(100 * float(B.any(1).mean()), 1), "as": {COL[j]: int(B[:, j].sum()) for j in range(4) if B[:, j].any()},
                                                   "runs wrong": int(len(np.unique(D["run"][i][B.any(1)])))}
        for z, g in (("at a goal", goal), ("elsewhere", ~goal)):
            i = ok[:, 1] & g[:, 1] & (r[:, 1] >= .13) & (r[:, 1] < .27) & (d[:, 1, 3] > .25)
            row[f"green near, {z}, yellow reported"] = [int(bad[i, 1, 3].sum()), int(i.sum()), "runs", int(len(np.unique(D["run"][i & bad[:, 1, 3]]))), int(len(np.unique(D["run"][i])))]
            print(n, z, row[f"green near, {z}, yellow reported"])
        out["nets"][n] = row
        if n == "v18c@1":
            for run, lo, hi in ((1798737494, 166, 176), (1798795242, 111, 117)):
                for t in np.flatnonzero((D["run"] == run) & (D["step"] >= lo) & (D["step"] <= hi)):
                    print(run, D["step"][t], "green truth", D["pos"][t, 1].round(2), "v", ok[t, 1], "| p rgby", P["p"][t, :4].round(2), "yellow at", pos[t, 3].round(2))
        else:
            for run, lo, hi in ((1798737494, 166, 176), (1798795242, 111, 117)):
                i = (D["run"] == run) & (D["step"] >= lo) & (D["step"] <= hi)
                print(n, run, "green", P["p"][i, 1].round(2), "yellow", P["p"][i, 3].round(2))
        for k, v in row.items():
            if k.startswith("all near") or k.startswith("new near"):
                print(n, k, v)
        print(n, "middle wrong", {k: (v["n"], v["found%"], v["wrong%"]) for k, v in row.items() if k.startswith("all middle")}, flush=True)
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
