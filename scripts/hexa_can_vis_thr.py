"""Phantom cans of v18c@1 by colour and visibility (HighLevel 2026-12-23; diagnosis, no training).

Live runs with overhead truth (stamp >= 1797840622, encoder outputs from the e3a cache, nothing recomputed). Every
step where the map would take a can sighting (vis > 0.5, range 0.08-1.6 m, |commanded pan| < 65 deg; 'straight' =
|pan| <= 1). Range-corrected position (bearing from pos, distance from dist_cls, as with_range) against the overhead
can of the same colour: phantom = bearing > 25 deg off (HighLevel's count); also position > 30 cm off.
(1) per colour and threshold: phantoms, real sightings kept, precision. (2) do the phantoms sit on the goal board:
bearing within 15 deg of a goal the encoder sees in the same frame, and world position (overhead robot pose) near a goal.

    python scripts/hexa_can_vis_thr.py
"""
import glob, json, math, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
from netresearch import hexa_percept as hp  # noqa: E402

EP = r"C:/Users/thomas/Projekte/HexaPush/data/episodes/live_fsm/live_fsm_live_*.npz"
GOALS = np.array([[-0.75, 0.0], [0.75, 0.0]])
COL = ["red", "green", "blue", "yellow"]
THR = (0.5, 0.6, 0.7, 0.8, 0.9, 0.95)
GT_KEYS = ("gt_robot_xy_yaw", "gt_valid", "gt_dt_ms", "gt_cans_xy", "gt_cans_valid", "head_pan_deg")


def wrapd(a):
    return (a + 180.0) % 360.0 - 180.0


def main():
    cdir = hp.share_dir() / "e3a_cache_v18c@1"
    rows = []
    for fp in sorted(glob.glob(EP)):
        st = Path(fp).stem.split("_")[-1]
        if int(st) < 1797840622 or not (cdir / f"{st}.npz").exists():
            continue
        z = np.load(fp)
        if "gt_robot_xy_yaw" not in z.files:
            continue
        e = {k: z[k] for k in GT_KEYS}                       # no images loaded
        with np.load(cdir / f"{st}.npz") as c:
            pos, vis, dist = c["pos"].astype(float), c["vis"].astype(float), c["dist"].astype(float)
        g = e["gt_robot_xy_yaw"]
        ok = e["gt_valid"] & (np.abs(e["gt_dt_ms"]) <= 60.0)
        for t in np.where(ok)[0]:
            pan = abs(float(e["head_pan_deg"][t]))
            if pan >= 65:
                continue
            cs, sn = math.cos(g[t, 2]), math.sin(g[t, 2])
            gb = [math.degrees(math.atan2(pos[t, 4 + j, 1], pos[t, 4 + j, 0])) if vis[t, 4 + j] > 0.5 else None
                  for j in (0, 1)]
            for k in range(4):
                if vis[t, k] <= 0.5 or not e["gt_cans_valid"][t, k]:
                    continue
                b = math.degrees(math.atan2(pos[t, k, 1], pos[t, k, 0]))
                r = dist[t, k] if np.isfinite(dist[t, k]) and dist[t, k] > 0 else float(np.hypot(*pos[t, k]))
                if not 0.08 < r < 1.6:
                    continue
                d = e["gt_cans_xy"][t, k] - g[t, :2]
                tr = np.array([cs * d[0] + sn * d[1], -sn * d[0] + cs * d[1]])
                tb = math.degrees(math.atan2(tr[1], tr[0]))
                rel = np.array([r * math.cos(math.radians(b)), r * math.sin(math.radians(b))])
                w = g[t, :2] + np.array([cs * rel[0] - sn * rel[1], sn * rel[0] + cs * rel[1]])
                on_goal = any(x is not None and abs(wrapd(b - x)) < 15 for x in gb)
                rows.append({"st": st, "k": k, "vis": float(vis[t, k]), "straight": pan <= 1.0,
                             "bad_b": abs(wrapd(b - tb)) > 25, "bad_p": float(np.hypot(*(rel - tr))) > 0.30,
                             "on_goal": on_goal, "goal_seen": any(x is not None for x in gb),
                             "near_goal_w": float(np.min(np.hypot(*(GOALS - w).T))) < 0.25,
                             "true_near_goal": float(np.min(np.hypot(*(GOALS - e["gt_cans_xy"][t, k]).T))) < 0.25})
    print(len({r["st"] for r in rows}), "runs,", len(rows), "can sightings vis>0.5")
    out = {"runs": len({r["st"] for r in rows}), "n": len(rows), "by_colour": {}}
    for part in ("all", "straight"):
        for k in range(4):
            R = [r for r in rows if r["k"] == k and (part == "all" or r["straight"])]
            if not R:
                continue
            v = np.array([r["vis"] for r in R]); bb = np.array([r["bad_b"] for r in R]); bp = np.array([r["bad_p"] for r in R])
            res = {"n": len(R), "bins": {}, "thr": []}
            for lo, hi in ((0.5, 0.7), (0.7, 0.9), (0.9, 1.01)):
                m = (v > lo) & (v <= hi)
                res["bins"][f"{lo}-{min(hi, 1.0)}"] = f"{int(bb[m].sum())}/{int(m.sum())} (pos>30cm {int(bp[m].sum())})"
            for thr in THR:
                m = v > thr
                res["thr"].append({"thr": thr, "phantom_b": int(bb[m].sum()), "real_b": int((~bb[m]).sum()),
                                   "precision_b": round(float((~bb[m]).mean()), 3) if m.any() else None,
                                   "real_kept_share": round(float((~bb[m]).sum() / max((~bb).sum(), 1)), 3),
                                   "phantom_kept_share": round(float(bb[m].sum() / max(bb.sum(), 1)), 3)})
            out["by_colour"][f"{COL[k]}/{part}"] = res
            print(COL[k], part, json.dumps(res["bins"]))
            for x in res["thr"]:
                print("   ", json.dumps(x))
    # (2) where do the phantoms sit
    q2 = {}
    for name, sel in (("phantom", lambda r: r["bad_b"]), ("real", lambda r: not r["bad_b"])):
        for lo, hi in ((0.5, 0.7), (0.7, 1.01)):
            R = [r for r in rows if sel(r) and lo < r["vis"] <= hi]
            if not R:
                continue
            q2[f"{name}/vis{lo}-{min(hi, 1.0)}"] = {
                "n": len(R),
                "bearing_on_seen_goal": round(float(np.mean([r["on_goal"] for r in R])), 3),
                "goal_seen_in_frame": round(float(np.mean([r["goal_seen"] for r in R])), 3),
                "world_within_25cm_of_goal": round(float(np.mean([r["near_goal_w"] for r in R])), 3),
                "true_can_within_25cm_of_goal": round(float(np.mean([r["true_near_goal"] for r in R])), 3)}
    for k, v in q2.items():
        print(k, json.dumps(v))
    yel = [r for r in rows if r["k"] == 3 and r["bad_b"]]
    q2["yellow_phantom_on_seen_goal"] = round(float(np.mean([r["on_goal"] for r in yel])), 3) if yel else None
    print("yellow phantoms on a seen goal:", q2["yellow_phantom_on_seen_goal"], "of", len(yel))
    out["where"] = q2
    with open(Path(__file__).parents[1] / "results" / "hexa_can_vis_thr.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(out) + "\n")


if __name__ == "__main__":
    main()
