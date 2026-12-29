"""How far off is today's look at the goal board, with and without a can in the pusher? (HighLevel 2026-12-29; measurement, nothing trained)
Same sightings as hexa_goal_err_corr.py, but nothing is subtracted or cut: median (fixed offset), half of the 16-84 % range, mean absolute error.
    python scripts/hexa_goal_err_split.py --out results/hexa_goal_err_split.json"""
import argparse, json, sys
from pathlib import Path

import numpy as np

import hexa_goal_err_corr as H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/hexa_goal_err_split.json")
    a = ap.parse_args()
    sys.path.insert(0, str(H.D))
    from pose_replay import GO, visible                       # HighLevel's geometry
    G, out = np.asarray(GO), {}
    f = lambda x: {"median": round(float(np.median(x)), 1), "spread": round(H.sd68(x), 1), "mean_abs": round(float(np.abs(x).mean()), 1)}
    for name, R in (("pixel_sim", H.sim_rows(G, visible)), ("live_vd14_16", H.live_rows(G, visible, H.VD14, 9e9)), ("live_before", H.live_rows(G, visible, 0, H.VD14))):
        A = np.array(R, float)
        turn, d = (A[:, 6] - A[:, 5] + 180) % 360 - 180, 100 * (A[:, 4] - A[:, 3])
        for lab, c in (("no_can", A[:, 7] == 0), ("can_in_pusher", A[:, 7] > 0)):
            for lo, hi in ((.3, .6), (.6, 1.2)):
                m = c & (A[:, 3] >= lo) & (A[:, 3] < hi)
                out[f"{name}/{lab}/{int(100 * lo)}-{int(100 * hi)}cm"] = {"n": int(m.sum()), "runs": len(set(A[m, 0])), "distance_cm": f(d[m]),
                    "distance_mean_abs_%": round(float(np.abs(d[m] / A[m, 3]).mean()), 1), "direction_deg": f(turn[m]), "direction_over_10deg_%": round(100 * float((np.abs(turn[m]) > 10).mean()))}
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    for k, v in out.items():
        print(k, json.dumps(v))


if __name__ == "__main__":
    main()
