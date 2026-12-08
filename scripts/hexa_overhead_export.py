"""Export live HexaPush frames with overhead-camera truth (ProveNet / antigravity overhead_v1, gt_* fields in the
episode npz, same keys as the simulation) as position + visibility labels for hexa_percept --overhead.

Per frame: robot pose from gt_robot_xy_yaw (only where gt_valid and |gt_dt_ms| <= --dt-max; the robot moves about
2 cm per 0.2 s step, so 150 ms costs ~1-2 cm), objects 0..5 (cans red, green, blue/cyan, yellow, goals A, B) in the
robot frame, visibility from the camera geometry as in the simulation (hexa_percept.in_view), and a mask m[6] which
objects carry a trusted label:
  - goals: always (fixed table positions);
  - cans: gt_cans_valid, but before the oracle fix (HexaPush 581ec8a, runs 43-49) only red was stable; green / blue
    of runs 48 / 49 come from the user's tape measurements, trusted until the robot centre first comes within 0.25 m
    of the can (afterwards the can may have been pushed).

    python scripts/hexa_overhead_export.py --out <share>/hexapush/real_overhead_v1.npz
"""
import argparse
import glob
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from netresearch.hexa_percept import N_OBJ, in_view, share_dir, to_robot  # noqa: E402

EP = Path(r"C:\Users\thomas\Projekte\HexaPush\data\episodes\live_fsm")
# run number -> episode stamp (ProveNet ACC notes 2026-12-07)
RUNS = {"43": "1796634215", "44": "1796634343", "45": "1796634487", "46": "1796634623", "47": "1796634838",
        "48": "1796637113", "49": "1796637265", "50": "1796638327"}
STABLE_FROM = 50                       # oracle fix 581ec8a: all four cans trusted from this run on
TAPE = {"48": {1: (0.43, 0.26)}, "49": {2: (0.37, -0.35)}}


def export_run(run, stamp, dt_max):
    f = glob.glob(str(EP / f"live_fsm_*_{stamp}.npz"))[0]
    d = np.load(f)
    T = len(d["action_id"])
    pose, ok = d["gt_robot_xy_yaw"], d["gt_valid"] & (np.abs(d["gt_dt_ms"]) <= dt_max)
    cans = d["gt_cans_xy"].copy()
    cm = d["gt_cans_valid"].copy()
    if int(run) < STABLE_FROM:
        cm[:, 1:] = False
    for k, xy in TAPE.get(run, {}).items():
        near = np.linalg.norm(pose[:, :2] - np.array(xy), axis=-1) < 0.25
        first = np.flatnonzero(near & d["gt_valid"])
        until = first[0] if len(first) else T
        cans[:, k] = xy
        cm[:, k] = np.arange(T) < until
    pos = np.zeros((T, N_OBJ, 2), np.float32)
    vis = np.zeros((T, N_OBJ), bool)
    m = np.zeros((T, N_OBJ), bool)
    for t in range(T):
        if not ok[t]:
            continue
        pos[t, :4] = to_robot(cans[t], pose[t])
        pos[t, 4:] = to_robot(d["gt_goals_xy"], pose[t])
        for k in range(N_OBJ):
            z0, z1 = (0.0, 0.11) if k < 4 else (0.0, 0.15)
            vis[t, k] = in_view(pos[t, k], float(d["head_pan_deg"][t]), float(d["head_tilt_deg"][t]), z0, z1)
        m[t, :4], m[t, 4:] = cm[t] & np.isfinite(pos[t, :4]).all(-1), True
    pos = np.nan_to_num(pos)                # invalid cans are NaN in the oracle data; masked, but NaN x 0 = NaN
    keep = ok
    task = int(re.search(r"_task(\d+)_", f).group(1))
    return {"fov": d["fovea_rgb"][keep], "per": d["periph_rgb"][keep],
            "head": np.stack([d["head_pan_deg"], d["head_tilt_deg"]], -1).astype(np.float32)[keep],
            "pos": pos[keep], "vis": vis[keep], "m": m[keep], "run": np.full(keep.sum(), run),
            "frame": np.flatnonzero(keep), "task": np.full(keep.sum(), task)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(share_dir() / "real_overhead_v1.npz"))
    ap.add_argument("--dt-max", type=float, default=150.0)
    ap.add_argument("--runs", nargs="*", default=None, help="run=stamp pairs instead of the built-in runs 43-50")
    a = ap.parse_args()
    runs = dict(x.split("=") for x in a.runs) if a.runs else RUNS
    parts = [export_run(r, s, a.dt_max) for r, s in runs.items()]
    D = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    np.savez_compressed(a.out, **D)
    for p in parts:
        print(f"run {p['run'][0]} task {p['task'][0]} frames {len(p['run'])}  label share per object {p['m'].mean(0).round(2)}"
              f"  in view (labelled) {[int((p['vis'][:, k] & p['m'][:, k]).sum()) for k in range(N_OBJ)]}")
    print("total", len(D["run"]), "->", a.out)


if __name__ == "__main__":
    main()
