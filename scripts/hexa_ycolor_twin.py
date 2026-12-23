"""Diagnosis (2026-12-23, no forecast): is the ochre sim yellow (CAN_REAL_RGB) the reason why "yellow in the pusher"
is easy in the sim? Sim twins of the temporal holdout as scripts/hexa_geom_twin.py variant G0 (lens 0.14 m, pitch -7.5,
jitters off, light L0, no camera look), with the body / lid colour of can 3 (yellow) replaced after reset by
--rgb r,g,b (several variants). Reports the mean colour of the pusher region (fovea rows 34-47, cols 14-33) on
yellow-in-pusher frames, live vs twin, and the pusher heads' yellow values on the twins.

    python scripts/hexa_ycolor_twin.py --rgb 0.86,0.70,0.18 0.78,0.86,0.45 --out results/hexa_ycolor_twin.jsonl
"""
import argparse
import colorsys
import glob
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import hexa_overhead_export as ex  # noqa: E402
from hexa_cip_tune import FIRST, latents  # noqa: E402
from hexa_cip_twin import metrics, render_frames  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402


def recolor(sim, rgb):
    """Body and lid of can 3: every geom of the can body whose colour is the can's body colour (the body cylinder's);
    rubber rings, rim and other looks keep theirs."""
    import mujoco
    m = sim.model
    b = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, "can_3")
    gs = [gi for gi in range(m.ngeom) if m.geom_bodyid[gi] == b]
    body = max(gs, key=lambda gi: m.geom_size[gi][1])                  # the tall cylinder
    c0 = m.geom_rgba[body][:3].copy()
    for gi in gs:
        if np.abs(m.geom_rgba[gi][:3] - c0).max() < 0.02:
            m.geom_rgba[gi][:3] = rgb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rgb", nargs="+", required=True)
    ap.add_argument("--from", dest="frm", type=int, default=1797840622)
    ap.add_argument("--tags", nargs="*", default=["v17s", "v18c", "v17sfyc"])
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    torch.set_num_threads(12)
    from hexa_sim_twin import GEOMETRY_V6, HexaPushSim, Randomization, SimConfig, twin_run
    R = Randomization(can_bands_p=0.0, can_rubber_p=1.0, can_real_rgb_p=1.0, can_light_lid_p=0.0, can_rim_p=0.9,
                      goal_look_p=0.0, env_preset="real_lab", camera_look=False, distractors=(0, 0),
                      cam_height_jit=0.0, cam_pitch_jit=0.0, cam_fovy_jit=0.0)
    eps = []
    for f in sorted(glob.glob(str(ex.EP / "live_fsm_live_task*_*.npz"))):
        st = int(f[-14:-4])
        if st >= max(FIRST, a.frm) and "gt_can_in_pusher" in np.load(f).files:
            p = ex.export_run(f"cip:{st}", None, 150.0, f)
            if len(p["run"]):
                eps.append((st, p))
    D = {k: np.concatenate([p[k] for _, p in eps]) for k in ("fov", "per", "head", "pos", "cip", "cip_m")}
    y = D["cip"][:, 3] & D["cip_m"][:, 3]
    reg = lambda F: F[y][:, :, 34:48, 14:34].astype(np.float32).mean((0, 2, 3))
    nets = {}
    for tag in a.tags:
        ck = torch.load(hp.enc_path(tag, 0), map_location="cpu")
        E = hp.Encoder(); E.load_state_dict(ck["state_dict"]); E.eval()
        C = torch.nn.Linear(hp.LAT, 4); C.load_state_dict(ck["cip_head"])
        nets[tag] = (E, C)
    live = reg(D["fov"])
    print("live region", live.round(0), "hue %.0f" % (colorsys.rgb_to_hsv(*(live / 255))[0] * 360))
    for v in a.rgb:
        rgb = [float(x) for x in v.split(",")]
        sim = HexaPushSim(SimConfig(spec="sim_s1_v7", geometry=GEOMETRY_V6, rand=R), seed=0)
        F, P = [], []
        for st, p in eps:
            sim.reset(task_id=0)
            recolor(sim, rgb)
            d = {"robot_abs": p["robot_abs"], "cans_abs": p["cans_abs"], "moved": p["moved"],
                 "head": np.stack([hp.pan_actual(p["head"][:, 0]), p["head"][:, 1]], -1)}
            f_, p_ = render_frames(sim, d, twin_run)
            F.append(f_); P.append(p_)
        sim.close()
        F, P = np.concatenate(F), np.concatenate(P)
        rg = reg(F)
        row = {"rgb": rgb, "region_twin": rg.round(1).tolist(), "region_live": live.round(1).tolist(),
               "hue_twin": round(float(colorsys.rgb_to_hsv(*(rg / 255))[0]) * 360, 1), "hue_live": round(float(colorsys.rgb_to_hsv(*(live / 255))[0]) * 360, 1)}
        for tag, (E, C) in nets.items():
            head = hp.live_head(D["head"]) if E.cam_frame else D["head"]
            with torch.no_grad():
                z = C(latents(E, {"fov": F, "per": P, "head": head})).numpy()
            m = metrics(1 / (1 + np.exp(-z)), z, D, np.ones(len(z), bool))
            row[tag] = {k: m["Y"][k] for k in ("rec0.1", "rec0.5", "stop_fa0.1", "auc", "median_p_pos")}
        print(json.dumps(row), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
