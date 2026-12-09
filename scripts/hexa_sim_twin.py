"""Sim twins of live frames: put the HexaPush simulation into the state of each live frame with overhead-camera truth
(robot pose, cans, head angles; scripts/hexa_overhead_export.py --v2 --later -> real_overhead_v4t.npz) and render the
same view, so real and simulated frames can be compared one to one (where does the simulation differ from reality?).

Two twins per frame:
  look  - the randomization the encoders were trained with (generate --can-look --real-look: can bands / rims / real
          colours, clutter, goal look, room walls, furniture, foreign cans, camera look incl. motion blur when the
          robot moved into the frame); one random scene per run, so the look is fixed within a run as in an episode;
  plain - the default randomization (no looks, pixel noise only).
Cans the oracle did not see in a frame (runs 43-49 except red, empty table in s5) are put off the table, so twins of
those frames lack cans that the real frame may show: compare cans only on series s2-s9.

    python scripts/hexa_sim_twin.py --stride 3 --out <share>/hexapush/sim_twin_v1.npz

--scan (sim_s1_v6 study, 2026-12-09): plain twins only, without jitter of camera pitch / field of view / height, one
set of images per variant: spec:pitch:fovy, e.g. --scan sim_s1_v5:-4.5:41 sim_s1_v6:-6:41 (keys fov_<i>, per_<i>,
variant names in "variants").
"""
import argparse
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from netresearch.hexa_percept import share_dir  # noqa: E402

HEXAPUSH = Path(os.environ.get("HEXAPUSH_DIR", r"C:\Users\thomas\Projekte\HexaPush"))
sys.path.insert(0, str(HEXAPUSH))
from dataclasses import replace  # noqa: E402

from sim.hexapush_sim import GEOMETRY_V6, Geometry, HexaPushSim, Randomization, SimConfig  # noqa: E402
from sim.retina import extract_retina_v1  # noqa: E402

LOOK = dict(can_bands_p=0.7, can_light_lid_p=0.0, can_rim_p=0.9, can_real_rgb_p=0.7, clutter_p=0.8, goal_look_p=0.8,
            real_look_p=0.9, camera_look=True)


def twin_run(sim, idx, d):
    """Render the frames idx (one run) in the current scene of sim; returns fovea [n,3,48,48], periphery [n,3,16,16]."""
    fov, per = [], []
    for i in idx:
        x, y, yaw = d["robot_abs"][i]
        sim.set_robot_pose(float(x), float(y), float(yaw))
        for k, a in enumerate(sim.can_adr):
            cx, cy = d["cans_abs"][i, k]
            if np.isfinite(cx):
                sim.data.qpos[a:a + 2] = cx, cy
            else:
                sim.data.qpos[a:a + 2] = 3.0 + k, 3.0
        sim.data.qvel[:] = 0
        sim.pan, sim.tilt = float(d["head"][i, 0]), float(d["head"][i, 1])
        sim._last_a = 1 if d["moved"][i] else 0          # camera look: motion blur after locomotion
        f, p = extract_retina_v1(sim.render_rgb())
        fov.append(f)
        per.append(p)
    return np.stack(fov), np.stack(per)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="real_overhead_v4t.npz")
    ap.add_argument("--stride", type=int, default=3, help="every n-th frame of each run")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=str(share_dir() / "sim_twin_v1.npz"))
    ap.add_argument("--scan", nargs="*", default=None, help="spec:pitch:fovy variants, plain twins without jitter")
    a = ap.parse_args()
    d = dict(np.load(share_dir() / a.data))
    runs = list(dict.fromkeys(d["run"].tolist()))
    sel = np.concatenate([np.flatnonzero(d["run"] == r)[::a.stride] for r in runs])
    out = {k: d[k][sel] for k in ("fov", "per", "head", "pos", "vis", "m", "run", "series", "edge", "moved", "phase")}
    t0 = time.time()
    if a.scan:
        out["variants"] = np.array(a.scan)
        for i, v in enumerate(a.scan):
            spec, pitch, fovy = v.split(":")
            g = replace(GEOMETRY_V6 if spec == "sim_s1_v6" else Geometry(), cam_pitch_deg=float(pitch), cam_fovy=float(fovy))
            R = Randomization(distractors=(0, 0), cam_height_jit=0.0, cam_fovy_jit=0.0, cam_pitch_jit=0.0)
            sim = HexaPushSim(SimConfig(spec=spec, geometry=g, rand=R), seed=a.seed)
            F, P = np.zeros_like(out["fov"]), np.zeros_like(out["per"])
            for r in runs:
                sim.reset(task_id=0)
                j = np.flatnonzero(d["run"][sel] == r)
                F[j], P[j] = twin_run(sim, sel[j], d)
            sim.close()
            out[f"fov_{i}"], out[f"per_{i}"] = F, P
            print(v, len(sel), "frames", round(time.time() - t0), "s", flush=True)
        np.savez_compressed(a.out, **out)
        print("->", a.out)
        return
    for name, look in (("look", LOOK), ("plain", {})):
        sim = HexaPushSim(SimConfig(rand=Randomization(distractors=(0, 0), **look)), seed=a.seed)
        F, P = np.zeros_like(out["fov"]), np.zeros_like(out["per"])
        for r in runs:
            sim.reset(task_id=0)                          # new random scene (look) per run
            j = np.flatnonzero(d["run"][sel] == r)
            F[j], P[j] = twin_run(sim, sel[j], d)
        sim.close()
        out[f"fov_{name}"], out[f"per_{name}"] = F, P
        print(name, len(sel), "frames", round(time.time() - t0), "s", flush=True)
    np.savez_compressed(a.out, **out)
    print("->", a.out)


if __name__ == "__main__":
    main()
