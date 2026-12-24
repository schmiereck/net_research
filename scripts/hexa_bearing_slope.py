"""Diagnosis (no forecast), question from HighLevel 2026-12-24: does v18c@1 compress bearings (reported vs true)?
Same selection as HighLevel's canb2.py: head straight (|pan| < 7.5), vis > 0.8, true range 0.3-1.1 m, true bearing
within +-25 deg, |error| < 25 deg; bearing = atan2(pos y, pos x) from the robot centre, goal = board centre (+-0.75, 0).

Per set (live after the v18c training, sim stacks, the encoder's own sim test episodes) and split by a can in the
pusher (geometric truth), for goals also by board fully in the picture / cut at the side:
  fwd   slope of reported on true (what HighLevel fits), sd of the residual
  rev   slope of true on reported: about 1 = a calibrated but noisy estimate shrunk to the mean (E[true | seen] = seen),
        clearly above 1 = a real compression that a gain would undo
  sd_true, sd_seen, r2, mean absolute error as reported and after the best linear correction true = a * seen + b

    python scripts/hexa_bearing_slope.py --sets live sim_push --out results/hexa_bearing_slope.jsonl
"""
import argparse, glob, json, math, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_e3a_turn_diag as D  # noqa: E402
from hexa_e3a_bench import cache  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402

ENC = "v18c@1"
AFTER = 1797724800                    # 2026-12-20 00:00 UTC: v18c was trained on 2026-12-19
GOALS = np.array([[-0.75, 0.0], [0.75, 0.0]])
HALF_W, CAM_X = 0.105, 0.045
wrap = lambda a: (a + 180.0) % 360.0 - 180.0


def files_of(name, limit):
    if name == "live":
        return [s for s in sorted(Path(f).stem.split("_")[-1] for f in glob.glob(D.EP)) if int(s) >= AFTER]
    if name.startswith("s1_"):        # the encoder's own test part: last 10 % of the episodes (expert,babble in order)
        fs = [f for d in ("s1_v7_expert", "s1_v7_babble") for f in sorted(glob.glob(str(hp.share_dir() / d / "*.npz")))]
        n = int(np.ceil((len(fs) - 1) * 0.9))
        fs = fs[:n] if name == "s1_train" else fs[n:]
    else:
        fs = sorted(glob.glob(str(hp.share_dir() / {"sim_v7": "e3a_stack_sim_v7", "sim_push": "e3a_stack_sim_v7_push",
                                                    "sim_headlook": "e3a_stack_sim_v7_headlook"}[name] / "*.npz")))
    return [fs[i] for i in np.unique(np.linspace(0, len(fs) - 1, min(limit, len(fs))).astype(int))]


def s1_episode(f, E, Rg):
    z = np.load(f)
    head = np.stack([z["head_pan_deg"], z["head_tilt_deg"]], -1).astype(np.float32)
    P, V, _ = hp.rng_predict(E, Rg, z["fovea_rgb"], z["periph_rgb"], head)
    T = len(P)
    e = {"gt_robot_xy_yaw": z["gt_robot_xy_yaw"], "gt_cans_xy": z["gt_cans_xy"], "gt_cans_valid": np.ones((T, 4), bool),
         "head_pan_deg": z["head_pan_deg"]}
    return e, np.ones(T, bool), P, V


def rows_of(name, files):
    """rows: kind (0 can, 1 goal), can in pusher, board cut at the side, true bearing, reported, true range, run"""
    out, skipped = [], 0
    if name.startswith("s1_"):
        from hexa_range_eval import load_enc
        E, Rg = load_enc("v18c", 1)
    for i, f in enumerate(files):
        if name.startswith("s1_"):
            e, ok, P, V = s1_episode(f, E, Rg)
        else:
            e = D.load(f)
            if "gt_valid" not in e or "gt_cans_xy" not in e or not D.ok_steps(e).any():
                skipped += 1
                continue
            o, ok = cache(ENC, f), D.ok_steps(e)
            P, V = o["pos"], o["vis"]
        g = e["gt_robot_xy_yaw"].astype(float)
        hold = D.in_pusher(e)
        ok = ok & (np.abs(e["head_pan_deg"].astype(float)) < 7.5)
        yaw = np.degrees(g[:, 2])
        for k in range(6):
            w = e["gt_cans_xy"][:, k] if k < 4 else np.broadcast_to(GOALS[k - 4], (len(g), 2))
            d = w - g[:, :2]
            r, tb = np.hypot(*d.T), wrap(np.degrees(np.arctan2(d[:, 1], d[:, 0])) - yaw)
            sb = np.degrees(np.arctan2(P[:, k, 1], P[:, k, 0]))
            m = ok & (V[:, k] > 0.8) & (r > 0.3) & (r < 1.1) & (np.abs(tb) < 25) & (np.abs(wrap(sb - tb)) < 25)
            cut = np.zeros(len(g), bool)
            if k < 4:
                m &= e["gt_cans_valid"][:, k].astype(bool)
            else:                     # board ends seen from the camera
                cam = g[:, :2] + CAM_X * np.stack([np.cos(g[:, 2]), np.sin(g[:, 2])], -1)
                for s in (-1, 1):
                    q = w + np.array([0, s * HALF_W]) - cam
                    cut |= np.abs(wrap(np.degrees(np.arctan2(q[:, 1], q[:, 0])) - yaw)) > hp.HFOV / 2
            for t in np.flatnonzero(m):
                out.append((k >= 4, hold[t], cut[t], tb[t], sb[t], r[t], i))
    return np.array(out, float), skipped


def fit(R):
    if len(R) < 40:
        return {"n": len(R)}
    x, y = R[:, 3], R[:, 4]
    a, b = np.polyfit(x, y, 1)
    c, d = np.polyfit(y, x, 1)
    med = {str(q): round(float(np.median(y[np.abs(x - q) < 4])), 1) for q in (-20, -10, 0, 10, 20) if (np.abs(x - q) < 4).sum() > 9}
    return {"n": len(R), "runs": len(np.unique(R[:, 6])), "fwd": round(a, 2), "fwd0": round(b, 1),
            "sd": round(float((y - a * x - b).std()), 1), "rev": round(c, 2), "rev0": round(d, 1),
            "sd_true": round(float(x.std()), 1), "sd_seen": round(float(y.std()), 1),
            "r2": round(float(np.corrcoef(x, y)[0, 1] ** 2), 2), "mae": round(float(np.abs(y - x).mean()), 1),
            "mae_lin": round(float(np.abs(c * y + d - x).mean()), 1), "med": med}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sets", nargs="+", required=True)
    ap.add_argument("--limit", type=int, default=120)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    import torch
    torch.set_num_threads(4)
    for name in a.sets:
        fs = files_of(name, a.limit)
        R, skipped = rows_of(name, fs)
        can, hold, cut, far = R[:, 0] == 0, R[:, 1] == 1, R[:, 2] == 1, R[:, 5] >= 0.7
        g = ~can
        groups = {"cans": can, "goal_empty": g & ~hold, "goal_hold": g & hold,
                  "goal_empty_whole": g & ~hold & ~cut, "goal_empty_cut": g & ~hold & cut,
                  "goal_hold_whole": g & hold & ~cut, "goal_hold_cut": g & hold & cut,
                  "goal_empty_near": g & ~hold & ~far, "goal_empty_far": g & ~hold & far,
                  "goal_hold_near": g & hold & ~far, "goal_hold_far": g & hold & far}
        row = {"set": name, "enc": ENC, "episodes": len(fs) - skipped, **{k: fit(R[m]) for k, m in groups.items()}}
        print(f"== {name}: {row['episodes']} episodes")
        for k in groups:
            print(f"  {k:17s}", json.dumps(row[k]))
        sys.stdout.flush()
        if a.out:
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
