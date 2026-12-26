"""The nets of the resolution study (netresearch/hexa_res.py, trained on sim only) on the live runs with raw pictures
(HexaPush data/raw/live_fsm, 320x240, overhead truth), without any live training. Local only: the raw pictures show the
room; nothing but scores is written. For reference the live encoder v18c@1 (position and visibility head) on the
stored 48x48 fovea; it HAS learned from older live runs, so it is no fair rival.

    python scripts/hexa_res_live.py --check                       # labels, picture path, references only
    python scripts/hexa_res_live.py --nets r48@0 r128@0 ... --out results/hexa_res_live.jsonl
"""
import argparse, glob, io, json, os, sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
from netresearch import hexa_percept as hp, hexa_res as R  # noqa: E402

HX = Path(os.environ.get("HEXAPUSH_DIR", hp.ROOT.parent / "HexaPush"))
RAW = hp.ROOT.parent / "HexaPush" / "data" / "raw" / "live_fsm"
GOALS = np.array([[-0.75, 0.0], [0.75, 0.0]])


def one(job):
    f, arms = job
    R.add_path(HX)
    import hexa_e3a_turn_diag as D
    from hexa_e3a_bench import epfile
    from PIL import Image
    st = Path(f).stem.split("_")[-1]
    e, z = D.load(st), np.load(epfile(st))
    ok = D.ok_steps(e)
    with np.load(f) as q:
        J, o, step = q["jpeg"], q["offsets"], q["step"]
    use = [i for i, s in enumerate(step) if s < len(ok) and ok[s]]
    if not use:
        return None
    t = step[use]
    head = hp.live_head(np.stack([z["head_pan_deg"], z["head_tilt_deg"]], -1).astype(np.float32))[t]
    g = e["gt_robot_xy_yaw"].astype(float)
    pos = np.stack([np.concatenate([hp.to_robot(e["gt_cans_xy"][i], g[i]), hp.to_robot(GOALS, g[i])]) for i in t]).astype(np.float32)
    know = np.concatenate([e["gt_cans_valid"][t, :4].astype(bool), np.ones((len(t), 2), bool)], 1)
    out = {"head": head, "pos": pos, "know": know, "hold": D.in_pusher(e)[t], "run": np.full(len(t), int(st)),
           "fov_ep": z["fovea_rgb"][t], "per_ep": z["periph_rgb"][t]}
    im = [np.asarray(Image.open(io.BytesIO(J[o[i]:o[i + 1]].tobytes())).convert("RGB")) for i in use]
    for a in arms:
        x = [R.retina(q, a) for q in im]
        out["fov_" + a], out["per"] = np.stack([q[0] for q in x]), np.stack([q[1] for q in x])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nets", nargs="*", default=[])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    torch.set_num_threads(6)
    arms = sorted({n.split("@")[0] for n in a.nets} | {"r48"})
    files = sorted(glob.glob(str(RAW / "*.npz")))
    with Pool(a.procs) as p:
        Q = [q for q in p.imap(one, [(f, arms) for f in files]) if q is not None]
    D = {k: np.concatenate([q[k] for q in Q]) for k in Q[0]}
    D["b"], D["r"], D["v"] = R.labels(D["pos"], D["head"])
    M = D["know"] & ~(D["hold"][:, None] & (D["r"] < 0.13))
    print("runs", len(np.unique(D["run"])), "frames", len(D["b"]), "visible per object", (D["v"] & M).sum(0), flush=True)
    diff = np.abs(D["fov_r48"].astype(int) - D["fov_ep"])
    print("48x48 from the raw JPEG against the stored fovea: mean", round(float(diff.mean()), 2), "p99", np.quantile(diff[::20], 0.99), flush=True)
    rows = []

    def add(name, P, thr=None):
        row = {"net": name, "runs": len(np.unique(D["run"])), "frames": len(D["b"]),
               "live": R.score(D, P, thr, M), "live_own_thr": R.score(D, P, None, M)}
        rows.append(row)
        s = row["live_own_thr"]
        print(name, json.dumps({k: s[k] for k in ("cans_all", "goals_all", "both_far", "both_edge") if k in s}), flush=True)

    from hexa_range_eval import load_enc
    E, _ = load_enc("v18c", 1)
    f, p, h = D["fov_ep"], D["per_ep"], D["head"]
    pos, vis = [], []
    with torch.no_grad():
        for j in range(0, len(f), 1024):
            hd = torch.from_numpy(h[j:j + 1024])
            la = E.latent(torch.from_numpy(f[j:j + 1024]), torch.from_numpy(p[j:j + 1024]), hd)
            pos.append(E.pos_out(la, hd).numpy()); vis.append(E.vis(la).numpy())
    b, r, _ = R.labels(np.concatenate(pos), h)
    add("v18c@1", {"b": b, "r": r, "p": np.concatenate(vis)})
    if a.nets:
        for n in a.nets:
            arm, s = n.split("@")
            ck = torch.load(hp.share_dir() / f"hexa_res_{arm}_s{s}.pt", map_location="cpu")
            N = R.Net(arm)
            N.load_state_dict(ck["state_dict"])
            add(n, R.predict(N.eval(), {**D, "fov": D["fov_" + arm]}), ck["thr"])
    if a.out and not a.check:
        with open(a.out, "a", encoding="utf-8") as fh:
            for q in rows:
                fh.write(json.dumps(q) + "\n")


if __name__ == "__main__":
    main()
