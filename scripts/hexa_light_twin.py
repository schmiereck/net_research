"""Live lighting in the simulation (2026-12-23, user: the lab light hangs ~1.5 m above the table, not quite centred, and
is slightly yellow). Sim twins of the temporal-holdout frames (as scripts/hexa_cip_twin.py) under lighting variants,
WITHOUT the random camera look (exposure / gain / colour cast per episode would hide the light colour); live frames
are compared in chromaticity (r, g = R / sum, G / sum), so the camera's exposure does not count, and in brightness.

Variants (after sim.reset, the MJCF lights of the scene are overridden; the random scene stays the same):
  L0  the real_lab scene as sampled (top spot at a random place 1.8 m up, random warm / cold, oblique fill light,
      headlight from the camera);
  L1  one ceiling light 1.5 m above the table centre, slightly yellow (1, 0.95, 0.85) x 1.0, fill light x 0.3,
      headlight 0.15;
  L2  as L1, more yellow (1, 0.90, 0.70);
  L3  as L1, 0.3 / 0.2 m off the centre;
  --extra name:x:y:z:r:g:b:fill:head adds further variants.
Metrics per variant (all trusted frames, and the frames with yellow in the pusher): median per-frame distance of the
mean chromaticity live vs twin (fovea, lower half of the fovea = table / pusher / can, periphery), median brightness ratio twin / live, mean chromaticity offset
twin - live; then the pusher heads (v17s, v18c, v17sfyc) on the twins: yellow recall in the pusher / stop false alarm.

    python scripts/hexa_light_twin.py --render --eval --out results/hexa_light_twin.jsonl
"""
import argparse
import glob
import json
import sys
import time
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

VARIANTS = {"L0": None,
            "L1": dict(pos=(0.0, 0.0, 1.5), rgb=(1.0, 0.95, 0.85), dif=1.0, fill=0.3, head=0.15),
            "L2": dict(pos=(0.0, 0.0, 1.5), rgb=(1.0, 0.90, 0.70), dif=1.0, fill=0.3, head=0.15),
            "L3": dict(pos=(0.3, 0.2, 1.5), rgb=(1.0, 0.95, 0.85), dif=1.0, fill=0.3, head=0.15)}


def set_light(sim, v):
    import mujoco
    if v is None:
        return
    m = sim.model
    top = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_LIGHT, "top")
    fill = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_LIGHT, "fill")
    m.light_pos[top] = v["pos"]
    m.light_dir[top] = (0.0, 0.0, -1.0)
    m.light_diffuse[top] = np.array(v["rgb"]) * v["dif"]
    m.light_diffuse[fill] = m.light_diffuse[fill] * v["fill"]
    m.vis.headlight.diffuse[:] = v["head"]


def chroma(img):
    """img [n,3,h,w] uint8 -> mean chromaticity r, g [n,2] and mean brightness [n]."""
    f = img.astype(np.float32).mean((2, 3))
    s = f.sum(1, keepdims=True) + 1e-6
    return f[:, :2] / s, f.mean(1)


def render(a, names):
    from hexa_sim_twin import HexaPushSim, Randomization, SimConfig, twin_run
    R = Randomization(can_bands_p=0.0, can_rubber_p=1.0, can_real_rgb_p=1.0, can_light_lid_p=0.0, can_rim_p=0.9,
                      goal_look_p=0.0, env_preset="real_lab", camera_look=False, distractors=(0, 0))
    eps = []
    for f in sorted(glob.glob(str(ex.EP / "live_fsm_live_task*_*.npz"))):
        st = int(f[-14:-4])
        if st >= max(FIRST, a.frm) and "gt_can_in_pusher" in np.load(f).files:
            p = ex.export_run(f"cip:{st}", None, 150.0, f)
            if len(p["run"]):
                eps.append((st, p))
    live = {k: np.concatenate([p[k] for _, p in eps]) for k in ("fov", "per", "head", "pos", "cip", "cip_m", "task")}
    live["stamp"] = np.concatenate([np.full(len(p["run"]), st, np.int64) for st, p in eps])
    out = dict(live)
    t0 = time.time()
    for nm in names:
        sim = HexaPushSim(SimConfig(spec="sim_s1_v7", rand=R), seed=a.seed)     # same seed: same scenes per variant
        F, P = [], []
        for st, p in eps:
            sim.reset(task_id=0)
            set_light(sim, VARIANTS[nm])
            d = {"robot_abs": p["robot_abs"], "cans_abs": p["cans_abs"], "moved": p["moved"],
                 "head": np.stack([hp.pan_actual(p["head"][:, 0]), p["head"][:, 1]], -1)}
            f_, p_ = render_frames(sim, d, twin_run)
            F.append(f_)
            P.append(p_)
        sim.close()
        out[f"fov_{nm}"], out[f"per_{nm}"] = np.concatenate(F), np.concatenate(P)
        print(nm, len(out["stamp"]), "frames", round(time.time() - t0), "s", flush=True)
    np.savez(hp.share_dir() / a.data, **out)


def evaluate(a, names):
    d = np.load(hp.share_dir() / a.data)
    D = {x: d[x] for x in d.files}
    y = D["cip"][:, 3] & D["cip_m"][:, 3]
    nets = {}
    for tag in a.tags:
        ck = torch.load(hp.enc_path(tag, 0), map_location="cpu")
        E = hp.Encoder()
        E.load_state_dict(ck["state_dict"])
        E.eval()
        C = torch.nn.Linear(hp.LAT, 4)
        C.load_state_dict(ck["cip_head"])
        nets[tag] = (E, C)
    sel = np.ones(len(D["stamp"]), bool)
    for nm in ["live"] + names:
        fv, pr = (D["fov"], D["per"]) if nm == "live" else (D[f"fov_{nm}"], D[f"per_{nm}"])
        row = {"variant": nm, "light": VARIANTS.get(nm), "data": a.data, "n": int(len(fv))}
        if nm != "live":
            for part, img, ref in (("fov", fv, D["fov"]), ("fov_low", fv[:, :, 24:], D["fov"][:, :, 24:]),
                                   ("per", pr, D["per"])):
                ct, bt = chroma(img)
                cl, bl = chroma(ref)
                dist = np.linalg.norm(ct - cl, axis=1)
                row[part] = {"chroma_dist_med": round(float(np.median(dist)), 4),
                             "chroma_dist_med_Y": round(float(np.median(dist[y])), 4),
                             "chroma_offset_rg": [round(float(x), 4) for x in (ct - cl).mean(0)],
                             "chroma_offset_rg_Y": [round(float(x), 4) for x in (ct - cl)[y].mean(0)],
                             "bright_ratio_med": round(float(np.median(bt / np.maximum(bl, 1))), 3)}
        for tag, (E, C) in nets.items():
            head = hp.live_head(D["head"]) if E.cam_frame else D["head"]
            with torch.no_grad():
                z = C(latents(E, {"fov": fv, "per": pr, "head": head})).numpy()
            m = metrics(1 / (1 + np.exp(-z)), z, D, sel)
            row[tag] = {"Y": m["Y"], "R_rec0.5": m["R"]["rec0.5"], "G_rec0.5": m["G"]["rec0.5"], "B_rec0.5": m["B"]["rec0.5"]}
        print(json.dumps(row), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--eval", action="store_true")
    ap.add_argument("--from", dest="frm", type=int, default=1797840622)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--data", default="light_twin_v1.npz")
    ap.add_argument("--variants", nargs="*", default=["L0", "L1", "L2", "L3"])
    ap.add_argument("--extra", nargs="*", default=[], help="name:x:y:z:r:g:b:fill:head")
    ap.add_argument("--tags", nargs="*", default=["v17s", "v18c", "v17sfyc"])
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    torch.set_num_threads(12)
    names = list(a.variants)
    for e in a.extra:
        n, *v = e.split(":")
        v = [float(x) for x in v]
        VARIANTS[n] = dict(pos=tuple(v[0:3]), rgb=tuple(v[3:6]), dif=1.0, fill=v[6], head=v[7])
        names.append(n)
    if a.render:
        render(a, names)
    if a.eval:
        evaluate(a, names)


if __name__ == "__main__":
    main()
