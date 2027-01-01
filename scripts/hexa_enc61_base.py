"""Step 6.1, before any training: what the present nets reach on the runs kept apart for the new encoder (PLAN_ENCODER_61.md).
Scores only, local. val = vd16, test = all runs with raw pictures from vd17 on (2026-12-30 to 2027-01-01).

  right     a can in view, not covered, not in the pusher, <= 25 deg beside the axis: reported as its own colour (p > 0.5) AND no
            other colour reported <= 12 cm from it although that can stands > 25 cm away
  near / middle = 13-27 / 27-60 cm from the robot's centre; per colour, mean of the four colours, and per run
  place     median distance error of the cans found, and share of steps with a colour reported > 25 cm from its can
  bear      hexa_res.score, as in hexa_even_score
    python scripts/hexa_enc61_base.py --nets v18c@1 evC@0 evC@1 --out results/hexa_enc61_base.json"""
import argparse, glob, json, sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import torch

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import hexa_near_color as N  # noqa: E402

S, R, VAL0, TEST0 = N.S, N.R, 1798410783, 1798607450
LYING = {1798413317: 35}
pc = lambda x: round(100 * float(np.mean(x)), 1) if len(x) else None


def score(n, D, M):
    P = S.net(n, D)
    r, ok, d, _ = N.classes(D["pos"], D["head"], D["know"], D["cip"])
    hit, pos = P["p"][:, :4] > 0, P["pos"][:, :4]
    bad = ((np.linalg.norm(pos[:, None] - D["pos"][:, :4, None], axis=-1) < .12) & hit[:, None] & (d > .25)).any(-1)
    right, row = hit & ~bad, {}
    for z, (lo, hi) in N.ZONE.items():
        m = ok & (r >= lo) & (r < hi)
        c = {N.COL[k]: [pc(right[m[:, k], k]), int(m[:, k].sum()), int(len(np.unique(D["run"][m[:, k]])))] for k in range(4)}
        row[z] = {"right%, steps, runs": c, "mean of colours": round(float(np.mean([v[0] for v in c.values() if v[0] is not None])), 1),
                  "green as yellow": [int(bad[m[:, 1], 1].sum()), int(m[:, 1].sum())],
                  "per run": {str(u): [int((right & m)[D["run"] == u].sum()), int(m[D["run"] == u].sum())] for u in np.unique(D["run"]) if m[D["run"] == u].any()}}
    e = np.linalg.norm(pos - D["pos"][:, :4], axis=-1)
    row["place"] = {"median cm": [round(100 * float(np.median(e[(ok & hit)[:, k], k])), 1) for k in range(4)], "far off % of steps": [pc((hit & D["know"][:, :4] & (e > .25))[:, k]) for k in range(4)]}
    z = R.score(D, P, None, M)
    row["bear"] = {k: z[k] for k in ("both_all", "both_far", "both_close") if k in z}
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nets", nargs="+", default=["v18c@1", "evC@0", "evC@1"])
    ap.add_argument("--procs", type=int, default=3)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    torch.set_num_threads(3)
    F = [f for f in sorted(glob.glob(str(S.LV.RAW / "*.npz")), key=lambda f: int(f[-14:-4])) if int(f[-14:-4]) >= VAL0]
    with Pool(a.procs) as p:
        Q = [q for q in p.map(N.one, F, chunksize=1) if q is not None]
    out = {}
    for name, T in (("val", [q for q in Q if q["run"][0] < TEST0]), ("test", [q for q in Q if q["run"][0] >= TEST0])):
        D = {k: np.concatenate([q[k] for q in T]) for k in T[0]}
        for u, t in LYING.items():
            keep = ~((D["run"] == u) & (D["step"] >= t))
            D = {k: x[keep] for k, x in D.items()}
        D["b"], D["r"], D["v"] = R.labels(D["pos"], D["head"])
        M = D["know"] & ~(D["hold"][:, None] & (D["r"] < 0.13))
        out[name] = {"runs": len(T), "frames": len(D["b"]), "nets": {n: score(n, D, M) for n in a.nets}}
        print(name, len(T), len(D["b"]))
        for n, w in out[name]["nets"].items():
            print(" ", n, {z: (w[z]["mean of colours"], w[z]["right%, steps, runs"], w[z]["green as yellow"]) for z in N.ZONE}, w["place"], w["bear"], flush=True)
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
