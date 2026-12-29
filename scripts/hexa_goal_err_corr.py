"""Do the errors of successive looks at the goal board hang together? (HighLevel 2026-12-29; measurement, nothing trained)
Data: HexaPush data/pose_diag_2026-12-29 (HighLevel): o2m.pkl + e6.pkl = pixel simulator with the robot's nets, live.pkl = live runs
with the overhead camera as truth. Only sightings the pose filter uses: goal reported, head within 7.5 deg, board really in view,
error below 30 deg. Error = seen - true, minus the median of its distance class (so a fixed correction is already taken out).
  split      share of the variance that stays the same over one run and goal (one-way random effects)
  lag        correlation of the error k steps apart, same run and goal, both seen
  mean       spread (half of the 16-84 % range) of the mean over the last k successive looks, against sd / sqrt(k)
    python scripts/hexa_goal_err_corr.py --out results/hexa_goal_err_corr.json"""
import argparse, json, pickle, sys
from pathlib import Path

import numpy as np

HP = Path(__file__).resolve().parents[2] / "HexaPush"
sys.path.insert(0, str(HP))
D = HP / "data" / "pose_diag_2026-12-29"
GOALS = np.array([[0.75, 0.0], [-0.75, 0.0]])
EDGES = (0.1, 0.3, 0.5, 0.7, 0.9, 1.2, 1.7)
VD14 = 1798368952


def body(d, yaw):
    c, s = np.cos(yaw), np.sin(yaw)
    return np.stack([c * d[..., 0] + s * d[..., 1], -s * d[..., 0] + c * d[..., 1]], -1)


def sim_rows(goals, visible):
    R, run = [], 0
    for f in ("o2m.pkl", "e6.pkl"):
        for x in pickle.load(open(D / f, "rb")):
            run += 1
            for t, q in enumerate(x["frames"]):
                if abs(q["pan"]) >= 7.5 or q["bearing"] is None:
                    continue
                T = q["true"]
                rel = body(goals - T[:2], T[2])
                geo = visible(body(np.concatenate([q["cans"], goals]) - T[:2], T[2]), q["pan_true"])[4:6]
                for g in (0, 1):
                    if q["vis"][4 + g] > .5 and geo[g]:
                        R.append((run, g, t, np.hypot(*rel[g]), np.hypot(*q["pos"][4 + g]), np.degrees(np.arctan2(rel[g][1], rel[g][0])), q["bearing"][g] * q["factor"], bool(q["inside"].any())))
    return R


def live_rows(goals, visible, lo, hi):
    R = []
    for run, r in enumerate(pickle.load(open(D / "live.pkl", "rb"))):
        if not lo <= r["t"] < hi or r["bearing"] is None:
            continue
        for t in range(len(r["act"])):
            if not r["ok"][t] or abs(r["pan"][t]) >= 7.5:
                continue
            T = r["true"][t].astype(float)
            rel = body(goals - T[:2], T[2])
            geo = visible(body(np.concatenate([np.nan_to_num(r["cans"][t], nan=9.0), goals]) - T[:2], T[2]), float(r["pan_true"][t]))[4:6]
            for g in (0, 1):
                if r["vis"][t, 4 + g] > .5 and geo[g]:
                    R.append((run, g, t, np.hypot(*rel[g]), r["dist"][t, 4 + g], np.degrees(np.arctan2(rel[g][1], rel[g][0])), r["bearing"][t, 0, 4 + g], bool(r["inside"][t].any())))
    return R


sd68 = lambda x: float((np.quantile(x, .84) - np.quantile(x, .16)) / 2)


def study(rows, lo=0.3, hi=1.2):
    A = np.array(rows, float)
    A = A[(A[:, 3] >= lo) & (A[:, 3] < hi)]
    turn = (A[:, 6] - A[:, 5] + 180) % 360 - 180
    A, turn = A[np.abs(turn) < 30], turn[np.abs(turn) < 30]
    out = {"n": len(A), "runs": len(set(A[:, 0]))}
    for name, e in (("distance_cm", 100 * (A[:, 4] - A[:, 3])), ("direction_deg", turn)):
        e = e.copy()
        for a, b in zip(EDGES, EDGES[1:]):
            m = (A[:, 3] >= a) & (A[:, 3] < b)
            if m.any():
                e[m] -= np.median(e[m])
        e = np.clip(e, -4 * sd68(e), 4 * sd68(e))
        key = A[:, 0] * 10 + A[:, 1]
        at = {(k, int(t)): v for k, t, v in zip(key, A[:, 2], e)}
        G = [e[key == k] for k in np.unique(key)]
        G = [g for g in G if len(g) > 1]
        n = np.array([len(g) for g in G], float)
        within = sum(((g - g.mean()) ** 2).sum() for g in G) / (n.sum() - len(G))
        between = sum(k * (g.mean() - np.concatenate(G).mean()) ** 2 for g, k in zip(G, n)) / (len(G) - 1)
        n0 = (n.sum() - (n ** 2).sum() / n.sum()) / (len(G) - 1)
        run = max(0.0, (between - within) / n0)
        res = {"spread_one_look": round(sd68(e), 2), "same_over_the_run%": round(100 * run / (run + within), 0), "lag": {}, "mean_of_last": {}}
        for k in (1, 2, 5, 10, 20):
            p = np.array([(v, at[(g, t + k)]) for (g, t), v in at.items() if (g, t + k) in at])
            if len(p) >= 60:
                res["lag"][k] = [round(float(np.corrcoef(p.T)[0, 1]), 2), len(p)]
        for k in (2, 5, 10):
            w = [np.mean([at[(g, t - i)] for i in range(k)]) for (g, t) in at if all((g, t - i) in at for i in range(k))]
            o = [v for (g, t), v in at.items() if all((g, t - i) in at for i in range(k))]
            if len(w) >= 60:
                res["mean_of_last"][k] = {"spread": round(sd68(w), 2), "one_look": round(sd68(o), 2), "if_independent": round(sd68(o) / k ** .5, 2), "worth_looks": round((sd68(o) / sd68(w)) ** 2, 1), "n": len(w)}
        out[name] = res
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/hexa_goal_err_corr.json")
    a = ap.parse_args()
    sys.path.insert(0, str(D))
    from pose_replay import GO, visible                       # HighLevel's geometry
    S, L1, L0 = sim_rows(np.asarray(GO), visible), live_rows(np.asarray(GO), visible, VD14, 9e9), live_rows(np.asarray(GO), visible, 0, VD14)
    out = {}
    for name, r in (("pixel_sim", S), ("live_vd14_16", L1), ("live_before", L0)):
        out[name] = {"30-120cm": study(r), "60-120cm": study(r, .6, 1.2)}
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    for k, v in out.items():
        for z, s in v.items():
            print(k, z, "n", s["n"], "runs", s["runs"])
            for q in ("distance_cm", "direction_deg"):
                print("   ", q, json.dumps(s[q]))


if __name__ == "__main__":
    main()
