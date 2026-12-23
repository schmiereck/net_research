"""Does the simulation give the pusher head the same yellow values as reality? (2026-12-23, user: "es waere schoen, wenn
die Simulation aehnliche Gelb-Werte liefert")

--render: sim twins (scripts/hexa_sim_twin.twin_run) of every frame of the temporal holdout (live episodes with stamp
>= --from, overhead truth): robot pose, cans, head as logged; spec sim_s1_v7 with the randomization of antigravity's
pixel acceptance (sim_obstacle --real-eval: real_lab preset, real can colours, rubber rings, rims, camera look), no
distractor cans; the head is rendered at the ACTUAL pan of the live head (hexa_percept.pan_actual of the command), so
twin and live frame show the same view. One random scene per episode. -> <share>/cip_twin_v1.npz
--eval: every encoder with its own pusher head on the live frames and on their twins (same head input): per colour
recall in the pusher at p >= 0.1 / 0.5, yellow stop-range (0.20-0.27 m ahead) and near (0.15-0.40 m) false alarms,
AUC in-pusher vs stop range, median yellow p in the pusher, and the per-frame agreement live vs twin (Spearman of the
yellow logit on trusted yellow frames, share of frames where both are on the same side of 0.5).

    python scripts/hexa_cip_twin.py --render
    python scripts/hexa_cip_twin.py --eval --tags v17s v17sfy v17sfyc v18c --out results/hexa_cip_twin.jsonl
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
from netresearch import hexa_percept as hp  # noqa: E402

OUT = "cip_twin_v1.npz"


def render(a):
    from hexa_sim_twin import HexaPushSim, Randomization, SimConfig, twin_run
    R = Randomization(can_bands_p=0.0, can_rubber_p=1.0, can_real_rgb_p=1.0, can_light_lid_p=0.0, can_rim_p=0.9,
                      goal_look_p=0.0, env_preset="real_lab", camera_look=True, distractors=(0, 0))
    sim = HexaPushSim(SimConfig(spec="sim_s1_v7", rand=R), seed=a.seed)
    parts, t0 = [], time.time()
    for f in sorted(glob.glob(str(ex.EP / "live_fsm_live_task*_*.npz"))):
        st = int(f[-14:-4])
        if st < max(FIRST, a.frm) or "gt_can_in_pusher" not in np.load(f).files:
            continue
        p = ex.export_run(f"cip:{st}", None, 150.0, f)
        if not len(p["run"]):
            continue
        sim.reset(task_id=0)                          # new random scene per episode
        d = {"robot_abs": p["robot_abs"], "cans_abs": p["cans_abs"], "moved": p["moved"],
             "head": np.stack([hp.pan_actual(p["head"][:, 0]), p["head"][:, 1]], -1)}
        F, P = render_frames(sim, d, twin_run)
        parts.append({"fov": p["fov"], "per": p["per"], "fov_twin": F, "per_twin": P, "head": p["head"],
                      "pos": p["pos"], "cip": p["cip"], "cip_m": p["cip_m"], "task": p["task"],
                      "stamp": np.full(len(F), st, np.int64), "frame": p["frame"]})
        print(st, len(F), "frames", round(time.time() - t0), "s", flush=True)
    sim.close()
    out = {k: np.concatenate([q[k] for q in parts]) for k in parts[0]}
    np.savez(hp.share_dir() / OUT, **out)
    print("->", hp.share_dir() / OUT, len(out["stamp"]), "frames")


def render_frames(sim, d, twin_run):
    """twin_run frame by frame with the sim's actual pan set to d['head'][:, 0] (sim_s1_v7 renders at pan_actual,
    which only step() would update)."""
    fov, per = [], []
    for i in range(len(d["head"])):
        sim.pan_actual = float(d["head"][i, 0])
        f, p = twin_run(sim, [i], d)
        fov.append(f[0])
        per.append(p[0])
    return np.stack(fov), np.stack(per)


def metrics(p, z, D, sel):
    out = {}
    for k, c in enumerate("RGBY"):
        pos = sel & D["cip"][:, k] & D["cip_m"][:, k]
        out[c] = {"n_pos": int(pos.sum()), "rec0.1": round(float((p[pos, k] >= .1).mean()), 3),
                  "rec0.5": round(float((p[pos, k] >= .5).mean()), 3)}
    k = 3
    r = np.linalg.norm(D["pos"][:, k], axis=-1)
    pos = sel & D["cip"][:, k] & D["cip_m"][:, k]
    neg = sel & ~D["cip"][:, k] & D["cip_m"][:, k]
    stop = neg & (D["pos"][:, k, 0] > 0) & (r >= 0.20) & (r < 0.27)
    near = neg & (D["pos"][:, k, 0] > 0) & (r > 0.15) & (r < 0.40)
    a, b = p[pos, k][:, None], p[stop, k][None, :]
    out["Y"].update({"stop_fa0.1": round(float((p[stop, k] >= .1).mean()), 3), "stop_fa0.5": round(float((p[stop, k] >= .5).mean()), 3),
                     "near_fa0.1": round(float((p[near, k] >= .1).mean()), 3), "n_stop": int(stop.sum()),
                     "auc": round(float((a > b).mean() + 0.5 * (a == b).mean()), 3),
                     "median_p_pos": round(float(np.median(p[pos, k])), 3)})
    return out


def rank(x):
    o = np.argsort(x)
    r = np.empty(len(x))
    r[o] = np.arange(len(x))
    return r


def evaluate(a):
    d = np.load(hp.share_dir() / OUT)
    D = {x: d[x] for x in d.files}
    sel = np.ones(len(D["stamp"]), bool)
    for tag in a.tags:
        nm, _, sd = tag.partition("@")
        ck = torch.load(hp.enc_path(nm, int(sd or 0)), map_location="cpu")
        E = hp.Encoder()
        E.load_state_dict(ck["state_dict"])
        E.eval()
        C = torch.nn.Linear(hp.LAT, 4)
        C.load_state_dict(ck["cip_head"])
        head = hp.live_head(D["head"]) if E.cam_frame else D["head"]
        row = {"tag": tag, "data": OUT, "n": int(len(head))}
        Z = {}
        for src in ("live", "twin"):
            fv, pr = (D["fov"], D["per"]) if src == "live" else (D["fov_twin"], D["per_twin"])
            with torch.no_grad():
                z = C(latents(E, {"fov": fv, "per": pr, "head": head})).numpy()
            Z[src] = z
            row[src] = metrics(1 / (1 + np.exp(-z)), z, D, sel)
        tr = D["cip_m"][:, 3]
        zl, zt = Z["live"][tr, 3], Z["twin"][tr, 3]
        row["agree_Y"] = {"spearman": round(float(np.corrcoef(rank(zl), rank(zt))[0, 1]), 3),
                          "same_side_0.5": round(float(((zl >= 0) == (zt >= 0)).mean()), 3), "n": int(tr.sum())}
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
    ap.add_argument("--tags", nargs="*", default=[])
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    torch.set_num_threads(12)
    if a.render:
        render(a)
    if a.eval:
        evaluate(a)


if __name__ == "__main__":
    main()
