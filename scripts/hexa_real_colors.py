"""Real colours of the HexaPush scene, measured through sim twins (user 2026-12-09: take the colours of cans, table,
border and background from the robot's own camera images).

For live frames with overhead truth (real_overhead_v5.npz) the simulation is put into the same state (as in
scripts/hexa_sim_twin.py, sim_s1_v6 geometry, no jitter, default look) and rendered once with MuJoCo's segmentation.
Every retina cell (fovea 48x48 warped grid, periphery 16x16, retina_v1 box means) whose rendered pixels belong to one
material for at least --purity of the area is a sample: the real cell colour and the rendered cell colour of the twin.
Materials: table, border (wall_*), background (room / floor / outside), can 0..3, goal A / B board area, robot.
Output: per material and light group (lamp series / bright series / daylight scans) the median real RGB and the median
twin RGB, and their ratio; written as JSON next to the data.

    python scripts/hexa_real_colors.py --stride 6
"""
import argparse
import json
import os
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from netresearch.hexa_percept import share_dir  # noqa: E402

HEXAPUSH = Path(os.environ.get("HEXAPUSH_DIR", r"C:\Users\thomas\Projekte\HexaPush"))
sys.path.insert(0, str(HEXAPUSH))
import mujoco  # noqa: E402
from sim.hexapush_sim import GEOMETRY_V6, HexaPushSim, Randomization, SimConfig  # noqa: E402
from sim.retina import _get_grid_spec  # noqa: E402

# light groups by series (ProveNet notes): lamp = s1-s6, s10, s12-s15 (lamp on); diffused = s7; bright = s8, s9
LIGHT = {"s7": "diffused", "s8": "bright", "s9": "bright", "scan_day": "daylight"}


def material_of(model):
    """geom id -> material name."""
    out = {}
    for g in range(model.ngeom):
        gname = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, g) or ""
        bname = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_BODY, model.geom_bodyid[g]) or ""
        if gname == "table":
            m = "table"
        elif gname.startswith("wall_") or bname == "walls":
            m = "border"
        elif bname.startswith("can_"):
            m = "can" + bname[4:]
        elif gname.startswith("goal_0") or (bname == "world" and "goal_0" in gname):
            m = "goalA"
        elif gname.startswith("goal_1"):
            m = "goalB"
        elif bname == "base":
            m = "robot"
        else:
            m = "background"
        out[g] = m
    return out


def cell_labels(seg, mat, spec, purity):
    """seg [H,W] geom ids (-1 = none) -> fovea [48,48], periphery [16,16] material labels ('' = mixed)."""
    H, W = seg.shape
    names = sorted(set(mat.values()) | {"background"})
    idx = {n: i for i, n in enumerate(names)}
    lut = np.array([idx[mat.get(g, "background")] for g in range(max(mat) + 1)] + [idx["background"]], np.int64)
    lab = lut[np.where(seg >= 0, seg, len(lut) - 1)]
    onehot = np.zeros((H + 1, W + 1, len(names)), np.int64)
    np.cumsum(np.cumsum(np.eye(len(names), dtype=np.int64)[lab], 0), 1, out=onehot[1:, 1:])

    def box(y0, y1, x0, x1):
        Y0, Y1, X0, X1 = y0[:, None], y1[:, None], x0[None, :], x1[None, :]
        s = onehot[Y1, X1] - onehot[Y0, X1] - onehot[Y1, X0] + onehot[Y0, X0]
        area = s.sum(-1, keepdims=True)
        frac = s / np.maximum(area, 1)
        best = frac.argmax(-1)
        return np.where(frac.max(-1) >= purity, np.array(names, dtype=object)[best], "")

    return box(spec.fov_y0, spec.fov_y1, spec.fov_x0, spec.fov_x1), box(spec.per_y0, spec.per_y1, spec.per_x0, spec.per_x1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="real_overhead_v5.npz")
    ap.add_argument("--stride", type=int, default=6)
    ap.add_argument("--purity", type=float, default=0.9)
    ap.add_argument("--pitch", type=float, default=-7.5)
    ap.add_argument("--out", default=str(share_dir() / "real_colors_v1.json"))
    a = ap.parse_args()
    d = dict(np.load(share_dir() / a.data))
    runs = list(dict.fromkeys(d["run"].tolist()))
    g = replace(GEOMETRY_V6, cam_pitch_deg=a.pitch)
    sim = HexaPushSim(SimConfig(spec="sim_s1_v6", geometry=g,
                                rand=Randomization(distractors=(0, 0), cam_height_jit=0.0, cam_fovy_jit=0.0, cam_pitch_jit=0.0)),
                      seed=0)
    samples = {}                                       # (light, material) -> list of (real rgb, twin rgb)
    from sim.retina import extract_retina_v1
    for r in runs:
        sim.reset(task_id=0)
        mat = material_of(sim.model)
        seg_r = mujoco.Renderer(sim.model, sim.cfg.height, sim.cfg.width)
        seg_r.enable_segmentation_rendering()
        spec = _get_grid_spec(sim.cfg.height, sim.cfg.width)
        for i in np.flatnonzero(d["run"] == r)[::a.stride]:
            x, y, yaw = d["robot_abs"][i]
            sim.set_robot_pose(float(x), float(y), float(yaw))
            for k, adr in enumerate(sim.can_adr):
                cx, cy = d["cans_abs"][i, k]
                sim.data.qpos[adr:adr + 2] = (cx, cy) if np.isfinite(cx) else (3.0 + k, 3.0)
            sim.data.qvel[:] = 0
            sim.pan, sim.tilt = float(d["head"][i, 0]), float(d["head"][i, 1])
            sim._last_a = 0
            rgb = sim.render_rgb()                      # also sets camera pose and forward kinematics
            tf, tp = extract_retina_v1(rgb)
            seg_r.update_scene(sim.data, camera=sim.cam)
            seg = seg_r.render()
            geom = np.where(seg[..., 1] == int(mujoco.mjtObj.mjOBJ_GEOM), seg[..., 0], -1)
            lf, lp = cell_labels(geom, mat, spec, a.purity)
            light = LIGHT.get(str(d["series"][i]), "lamp")
            for lab, real, twin in ((lf, d["fov"][i], tf), (lp, d["per"][i], tp)):
                for m in set(lab.ravel()) - {""}:
                    yy, xx = np.nonzero(lab == m)
                    samples.setdefault((light, m), []).append(np.stack([real[:, yy, xx].T, twin[:, yy, xx].T], 1))
        seg_r.close()
    sim.close()
    out = {}
    for (light, m), v in sorted(samples.items()):
        v = np.concatenate(v).astype(np.float64)              # [n, 2, 3]
        real, twin = np.median(v[:, 0], 0), np.median(v[:, 1], 0)
        q = np.percentile(v[:, 0], [25, 75], 0)
        out.setdefault(m, {})[light] = {"n": int(len(v)), "real": real.round(1).tolist(), "real_q25": q[0].round(1).tolist(),
                                        "real_q75": q[1].round(1).tolist(), "twin": twin.round(1).tolist(),
                                        "ratio": (real / np.maximum(twin, 1)).round(3).tolist()}
        print(f"{m:10} {light:9} n={len(v):6}  real {real.round(0)}  twin {twin.round(0)}  ratio {(real / np.maximum(twin, 1)).round(2)}")
    Path(a.out).write_text(json.dumps(out, indent=1))
    print("->", a.out)


if __name__ == "__main__":
    main()
