"""Near-field camera geometry of the sim (2026-12-23, user measurement: lens 13.0 cm above the table, can metal rim
11.0 cm, coloured lid 10.7 cm; sim_s1_v6/v7: lens 14 cm, can 11 cm). Sim twins of the temporal-holdout frames
(as scripts/hexa_light_twin.py, light L0, no camera look) with the camera jitters OFF (height / pitch / field of
view fixed per variant), variants name:lens_z:pitch_deg, e.g. G0:0.14:-7.5 (sim_s1_v7) G1:0.13:-7.5.
Metrics per variant: red / blue can straight ahead (|y| < 6 cm), per distance band: top / bottom image row of the
colour mask in the fovea and its coverage, live vs twin (mean absolute row error over the bands, weighted by frames);
the pusher heads (v17s, v18c, v17sfyc) on the twins: yellow recall in the pusher / stop false alarm / AUC.

    python scripts/hexa_geom_twin.py --render --eval --variants G0:0.14:-7.5 G1:0.13:-7.5 G2:0.13:-6.5 G3:0.13:-8.5 \
        --out results/hexa_geom_twin.jsonl
"""
import argparse
import glob
import json
import sys
import time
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

BANDS = ((0.09, 0.15), (0.15, 0.20), (0.20, 0.27), (0.27, 0.35), (0.35, 0.50))
MASKS = {0: lambda f: f[:, 0] - np.maximum(f[:, 1], f[:, 2]) > 50,          # red
         2: lambda f: f[:, 2] - f[:, 0] > 60}                                # blue / cyan


def parse(v):
    n, z, p = v.split(":")
    return n, float(z), float(p)


def render(a):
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
    out = {k: np.concatenate([p[k] for _, p in eps]) for k in ("fov", "per", "head", "pos", "cip", "cip_m", "task")}
    out["stamp"] = np.concatenate([np.full(len(p["run"]), st, np.int64) for st, p in eps])
    t0 = time.time()
    for v in a.variants:
        nm, z, pitch = parse(v)
        g = replace(GEOMETRY_V6, cam_pos=(GEOMETRY_V6.cam_pos[0], 0.0, z), cam_pitch_deg=pitch)
        sim = HexaPushSim(SimConfig(spec="sim_s1_v7", geometry=g, rand=R), seed=a.seed)
        F, P = [], []
        for st, p in eps:
            sim.reset(task_id=0)
            d = {"robot_abs": p["robot_abs"], "cans_abs": p["cans_abs"], "moved": p["moved"],
                 "head": np.stack([hp.pan_actual(p["head"][:, 0]), p["head"][:, 1]], -1)}
            f_, p_ = render_frames(sim, d, twin_run)
            F.append(f_)
            P.append(p_)
        sim.close()
        out[f"fov_{nm}"], out[f"per_{nm}"] = np.concatenate(F), np.concatenate(P)
        print(nm, z, pitch, len(out["stamp"]), "frames", round(time.time() - t0), "s", flush=True)
    np.savez(hp.share_dir() / a.data, **out)


def extent(img, k):
    m = MASKS[k](img.astype(np.int32))
    rows = m[:, :, 10:38].mean(2) > 0.3
    top = np.where(rows, np.arange(48)[None, :], 99).min(1)
    return top, m.mean((1, 2))


def evaluate(a):
    d = np.load(hp.share_dir() / a.data)
    D = {x: d[x] for x in d.files}
    nets = {}
    for tag in a.tags:
        ck = torch.load(hp.enc_path(tag, 0), map_location="cpu")
        E = hp.Encoder()
        E.load_state_dict(ck["state_dict"])
        E.eval()
        C = torch.nn.Linear(hp.LAT, 4)
        C.load_state_dict(ck["cip_head"])
        nets[tag] = (E, C)
    sel_all = np.ones(len(D["stamp"]), bool)
    for v in ["live"] + [parse(x)[0] for x in a.variants]:
        fv, pr = (D["fov"], D["per"]) if v == "live" else (D[f"fov_{v}"], D[f"per_{v}"])
        row = {"variant": v, "data": a.data}
        if v != "live":
            row["spec"] = next(x for x in a.variants if x.startswith(v + ":"))
            for k, c in ((0, "R"), (2, "B")):
                r = np.linalg.norm(D["pos"][:, k], axis=-1)
                ahead = (D["pos"][:, k, 0] > 0) & (np.abs(D["pos"][:, k, 1]) < 0.06) & D["cip_m"][:, k]
                bands, err, n = [], 0.0, 0
                for lo, hi in BANDS:
                    s = ahead & (r >= lo) & (r < hi)
                    tl, cl = extent(D["fov"][s], k)
                    tt, ct = extent(fv[s], k)
                    ok = (tl < 99) & (tt < 99)
                    e = float(np.median(tt[ok]) - np.median(tl[ok])) if ok.any() else None
                    bands.append({"band": [lo, hi], "n": int(s.sum()), "top_live": float(np.median(tl[ok])) if ok.any() else None,
                                  "top_twin": float(np.median(tt[ok])) if ok.any() else None, "row_err": e,
                                  "cover_live": round(float(np.median(cl)), 3), "cover_twin": round(float(np.median(ct)), 3)})
                    if e is not None:
                        err += abs(e) * int(s.sum())
                        n += int(s.sum())
                row[c] = {"bands": bands, "mean_abs_row_err": round(err / max(n, 1), 2)}
        for tag, (E, C) in nets.items():
            head = hp.live_head(D["head"]) if E.cam_frame else D["head"]
            with torch.no_grad():
                z = C(latents(E, {"fov": fv, "per": pr, "head": head})).numpy()
            m = metrics(1 / (1 + np.exp(-z)), z, D, sel_all)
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
    ap.add_argument("--data", default="geom_twin_v1.npz")
    ap.add_argument("--variants", nargs="+", default=["G0:0.14:-7.5", "G1:0.13:-7.5", "G2:0.13:-6.5", "G3:0.13:-8.5"])
    ap.add_argument("--tags", nargs="*", default=["v17s", "v18c", "v17sfyc"])
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    torch.set_num_threads(12)
    if a.render:
        render(a)
    if a.eval:
        evaluate(a)


if __name__ == "__main__":
    main()
