"""Recheck (2026-12-23, HighLevel's note): goal distance of the v18c@1 range head on the live RL push runs (live_fsm with
rl_weights and overhead truth). Truth = robot centre -> goal point (+-0.75, 0) from gt_robot_xy_yaw; frames with the
head straight (|commanded pan| <= 1 deg, as robot/planner/arrival.py) and the goal within 22 deg of the robot axis.
Read-outs: dist_cls and |pos| (the encoder's position head). All frames, and only frames with vis > 0.5.

    python scripts/hexa_goal_rng_rl.py
"""
import glob, json, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
from hexa_e3a_bench import cache  # noqa: E402

EP = r"C:/Users/thomas/Projekte/HexaPush/data/episodes/live_fsm/live_fsm_live_*.npz"
GOALS = np.array([[-0.75, 0.0], [0.75, 0.0]])
BINS = ((0.10, 0.15), (0.15, 0.30), (0.30, 0.50))


def main():
    rows = []
    for fp in sorted(glob.glob(EP)):
        e = np.load(fp)
        if "rl_weights" not in e.files or "gt_robot_xy_yaw" not in e.files or not str(e["rl_weights"]):
            continue
        st = Path(fp).stem.split("_")[-1]
        pol = Path(str(e["rl_weights"])).stem
        o = cache("v18c@1", st)
        g = e["gt_robot_xy_yaw"]
        ok = e["gt_valid"] & (np.abs(e["gt_dt_ms"]) <= 60.0) & (np.abs(e["head_pan_deg"]) <= 1.0)
        for t in np.where(ok)[0]:
            c, s = np.cos(g[t, 2]), np.sin(g[t, 2])
            for k in (0, 1):
                d = GOALS[k] - g[t, :2]
                rel = np.array([c * d[0] + s * d[1], -s * d[0] + c * d[1]])
                if rel[0] <= 0 or abs(np.degrees(np.arctan2(rel[1], rel[0]))) > 22:
                    continue
                rows.append((st, pol, k, float(np.hypot(*rel)), float(o["dist"][t, 4 + k]),
                             float(np.hypot(*o["pos"][t, 4 + k])), float(o["vis"][t, 4 + k])))
    print(len({r[0] for r in rows}), "runs,", len(rows), "goal-ahead frames")
    out = []
    for lo, hi in BINS:
        for goal in (0, 1, None):
            for vis in (False, True):
                sel = [r for r in rows if lo <= r[3] < hi and (goal is None or r[2] == goal) and (not vis or r[6] > 0.5)]
                if len(sel) < 5:
                    continue
                tr = np.array([r[3] for r in sel])
                res = {"bin": [lo, hi], "goal": "AB"[goal] if goal is not None else "both", "vis_gt_0.5": vis,
                       "n": len(sel), "runs": len({r[0] for r in sel})}
                for name, i in (("cls", 4), ("pos", 5)):
                    err = (np.array([r[i] for r in sel]) - tr) * 100
                    res[name] = {"bias_cm": round(float(np.median(err)), 1),
                                 "abs_med_cm": round(float(np.median(np.abs(err))), 1),
                                 "abs_p90_cm": round(float(np.percentile(np.abs(err), 90)), 1)}
                print(json.dumps(res))
                out.append(res)
    per_run = {}
    for r in rows:
        if 0.15 <= r[3] < 0.30 and r[6] > 0.5:
            per_run.setdefault((r[0], r[1], "AB"[r[2]]), []).append((r[4] - r[3]) * 100)
    for k, v in sorted(per_run.items()):
        print(k, len(v), "bias cls", round(float(np.median(v)), 1))


if __name__ == "__main__":
    main()
