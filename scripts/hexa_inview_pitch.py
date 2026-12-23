"""Diagnosis (HighLevel 2026-12-23, no forecast): HexaPush robot/target_memory.in_view with its camera model
(CAM_X 0.035, CAM_Z 0.13, PITCH -4.5) against the sim v6/v7 GEOMETRY_V6 (0.045, 0.14, -7.5; ProveNet's rail edge fit
-7.0 +- 0.5) on all live runs with overhead truth.

Per frame and object (cans 0-3, goals 4-5) with valid truth: body-frame position from the overhead robot pose and can /
goal positions, actual head pan from the commanded one (hexa_percept.live_head), tilt as commanded. in_view is called
from HexaPush itself (module constants swapped for 'new'). 'Detected' = v18c@1 vis > 0.5 (e3a cache). Per distance bin:
share in view old / new, detection rate where both say in view, where only old says in view, where only new says
in view, and where both say out of view. Cans in the pusher are their own row.

    python scripts/hexa_inview_pitch.py --out results/hexa_inview_pitch.json
"""
import argparse, glob, json, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_e3a_turn_diag as D  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402

sys.path.insert(0, "C:/Users/thomas/Projekte/HexaPush")
import robot.target_memory as tm  # noqa: E402

OLD = (tm.CAM_X, tm.CAM_Z, tm.PITCH)
NEW = (0.045, 0.14, -7.5)
CDIR = hp.share_dir() / "e3a_cache_v18c@1"
BINS = ((0.0, 0.2), (0.2, 0.3), (0.3, 0.5), (0.5, 0.9), (0.9, 3.0))
GOALS = np.array([[-0.75, 0.0], [0.75, 0.0]])


def view(rel, pan, tilt, k, cam):
    tm.CAM_X, tm.CAM_Z, tm.PITCH = cam
    try:
        return tm.in_view(rel, pan, tilt, *tm.OBJ_Z[k])
    finally:
        tm.CAM_X, tm.CAM_Z, tm.PITCH = OLD


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    rows = []                                    # (k, r, old, new, det, cip)
    n_eps = 0
    for fp in sorted(glob.glob(D.EP)):
        st = Path(fp).stem.split("_")[-1]
        if not (CDIR / f"{st}.npz").exists():
            continue
        e = D.load(st)
        if "gt_valid" not in e:
            continue
        ok = D.ok_steps(e)
        if not ok.any():
            continue
        n_eps += 1
        with np.load(CDIR / f"{st}.npz") as c:
            vis = c["vis"]
        head = hp.live_head(np.stack([e["head_pan_deg"], e["head_tilt_deg"]], -1))
        g, cans, cv = e["gt_robot_xy_yaw"], e["gt_cans_xy"], e["gt_cans_valid"]
        cip_all = D.in_pusher(e)
        for t in np.where(ok)[0]:
            co, si = np.cos(g[t, 2]), np.sin(g[t, 2])
            objs = [(k, cans[t, k]) for k in range(4) if cv[t, k]] + [(4 + j, GOALS[j]) for j in range(2)]
            for k, w in objs:
                d = w - g[t, :2]
                rel = np.array([co * d[0] + si * d[1], -si * d[0] + co * d[1]])
                r = float(np.hypot(*rel))
                pan, tilt = float(head[t, 0]), float(head[t, 1])
                bx = rel[0] - 0.085
                cip = k < 4 and 0 < bx < 0.13 and abs(rel[1]) < 0.09
                rows.append((k, r, view(rel, pan, tilt, k, OLD), view(rel, pan, tilt, k, NEW), bool(vis[t, k] > 0.5), cip))
    R = np.array(rows, dtype=float)
    res = {"episodes": n_eps, "old": OLD, "new": NEW, "cans": {}, "cans_in_pusher": {}, "goals": {}}

    def table(m):
        out = {}
        for lo, hi in BINS:
            s = R[m & (R[:, 1] >= lo) & (R[:, 1] < hi)]
            if len(s) == 0:
                continue
            o, n, det = s[:, 2] > 0, s[:, 3] > 0, s[:, 4] > 0
            rate = lambda q: None if q.sum() == 0 else round(float(det[q].mean()), 3)
            out[f"{lo}-{hi}"] = {"n": len(s), "inview_old": round(float(o.mean()), 3), "inview_new": round(float(n.mean()), 3),
                                 "det_both": rate(o & n), "det_only_old": rate(o & ~n), "n_only_old": int((o & ~n).sum()),
                                 "det_only_new": rate(~o & n), "n_only_new": int((~o & n).sum()), "det_neither": rate(~o & ~n),
                                 "false_inview_old": round(float((o & ~det).sum() / max(o.sum(), 1)), 3),
                                 "false_inview_new": round(float((n & ~det).sum() / max(n.sum(), 1)), 3),
                                 "det_outside_old": round(float((~o & det).sum() / max(det.sum(), 1)), 3),
                                 "det_outside_new": round(float((~n & det).sum() / max(det.sum(), 1)), 3)}
        return out
    can, cip = R[:, 0] < 4, R[:, 5] > 0
    res["cans"] = table(can & ~cip)
    res["cans_in_pusher"] = table(can & cip)
    res["goals"] = table(~can)
    for k in ("cans", "cans_in_pusher", "goals"):
        for b, v in res[k].items():
            print(k, b, json.dumps(v), flush=True)
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
