"""Retrain the pusher head ("can k in the pusher", op hexa_cip) on live frames with overhead truth, for yellow.

ProveNet (user request 2026-12-13): the pixel bit can_in_pusher fires for yellow 20-40 cm before the can (the yellow can
tints the wooden pocket yellow-green via AWB), and the learned head of v14 hardly ever says "yellow in the pusher", so the
pixel bit cannot be gated by it. Here the encoder stays FROZEN and only the linear head on its latent is retrained:
  - labels gt_can_in_pusher (overhead oracle, trusted where the can is tracked), all live_fsm episodes from s5 on;
  - yellow column weight --yw on positives and on hard negatives = frames with the pixel bit set while yellow is
    trusted, not in the pusher and > 0.22 m from the robot centre;
  - L2 pull towards the encoder's old head (--l2) so red / green / blue stay where they were.
Cross-check: 5 folds by yellow-task episode (task 6 / 7); per threshold: frames, capture events (an episode where yellow
is in the pusher with the pixel bit set: held if p >= thr on at least one of those frames) and the hard negatives.
The final head (all episodes) is written as a copy of the encoder checkpoint, tag <base>cy, with cip_thr.

    python scripts/hexa_cip_tune.py --bases v14 v16a --out results/hexa_cip_tune.jsonl [--save v16a]
"""
import argparse
import glob
import json
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import hexa_overhead_export as ex  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402

EP = Path(r"C:\Users\thomas\Projekte\HexaPush\data\episodes\live_fsm")
FIRST = 1796734703          # s5: overhead oracle stable for all four cans
BAD = "1797191009"          # ProveNet's false yellow capture (steps 17-21, can ~30 cm ahead)


def load_frames():
    parts = []
    for f in sorted(glob.glob(str(EP / "live_fsm_live_task*_*.npz"))):
        st = f[-14:-4]
        if int(st) < FIRST:
            continue
        d = np.load(f)
        if "gt_can_in_pusher" not in d.files:
            continue
        p = ex.export_run(f"cip:{st}", None, 150.0, f)
        if not len(p["run"]):
            continue
        p["task"] = np.full(len(p["run"]), int(Path(f).name.split("_task")[1].split("_")[0]))
        parts.append(p)
    keys = ("fov", "per", "head", "pos", "m", "run", "frame", "task", "cip", "cip_m", "safety")
    return {k: np.concatenate([p[k] for p in parts]) for k in keys}


@torch.no_grad()
def latents(E, D):
    out = []
    for i in range(0, len(D["run"]), 512):
        out.append(E.latent(torch.from_numpy(D["fov"][i:i + 512]), torch.from_numpy(D["per"][i:i + 512]),
                            torch.from_numpy(D["head"][i:i + 512].astype(np.float32))))
    return torch.cat(out)


def fit(H, Y, W, C0, l2, steps=3000, lr=3e-3, seed=0):
    torch.manual_seed(seed)
    C = torch.nn.Linear(hp.LAT, 4)
    C.load_state_dict(C0.state_dict())
    w0 = [q.detach().clone() for q in C.parameters()]
    opt = torch.optim.Adam(C.parameters(), lr=lr)
    g = np.random.default_rng(seed)
    for _ in range(steps):
        i = torch.from_numpy(g.integers(0, len(H), 1024))
        lo = (torch.nn.functional.binary_cross_entropy_with_logits(C(H[i]), Y[i], reduction="none") * W[i]).sum() / W[i].sum()
        lo = lo + l2 * sum(((q - q0) ** 2).sum() for q, q0 in zip(C.parameters(), w0))
        opt.zero_grad()
        lo.backward()
        opt.step()
    return C.eval()


def report(p, D, sel, thrs):
    """p [n] yellow probability on the rows sel of D."""
    cip, cm, pix = D["cip"][sel, 3], D["cip_m"][sel, 3], (D["safety"][sel] >> 2) & 1 == 1
    r = np.linalg.norm(D["pos"][sel, 3], axis=-1)
    pos = cip & cm
    hard = pix & cm & ~cip & (r > 0.22)
    runs = D["run"][sel]
    ev = [u for u in np.unique(runs[pos & pix])]
    out = {"n_pos": int(pos.sum()), "n_hard": int(hard.sum()), "n_events": len(ev)}
    bad = (runs == f"cip:{BAD}") & hard
    for t in thrs:
        q = p >= t
        out[f"{t}"] = {"rec": round(float(q[pos].mean()), 3) if pos.any() else None,
                       "events": int(sum(q[(runs == u) & pos & pix].any() for u in ev)),
                       "hard_fa": round(float(q[hard].mean()), 3) if hard.any() else None,
                       "neg_fa": round(float(q[cm & ~cip].mean()), 4),
                       "bad_max_p": round(float(p[bad].max()), 3) if bad.any() else None}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bases", nargs="+", default=["v14", "v16a"])
    ap.add_argument("--yw", type=float, default=4.0)
    ap.add_argument("--l2", type=float, default=1e-3)
    ap.add_argument("--save", default=None, help="base whose final head is saved as tag <base>cy")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    torch.set_num_threads(12)
    D = load_frames()
    print("frames", len(D["run"]), "episodes", len(np.unique(D["run"])), "yellow in pusher (trusted)",
          int((D["cip"][:, 3] & D["cip_m"][:, 3]).sum()), flush=True)
    Y = torch.from_numpy(D["cip"].astype(np.float32))
    r = np.linalg.norm(D["pos"][:, 3], axis=-1)
    hard = ((D["safety"] >> 2) & 1 == 1) & D["cip_m"][:, 3] & ~D["cip"][:, 3] & (r > 0.22)
    Wn = D["cip_m"].astype(np.float32)
    Wn[:, 3] *= np.where(D["cip"][:, 3] | hard, a.yw, 1.0)
    W = torch.from_numpy(Wn)
    yel = np.unique(D["run"][np.isin(D["task"], (6, 7))])
    folds = np.array_split(np.random.default_rng(0).permutation(yel), 5)
    thrs = (0.05, 0.1, 0.2, 0.3, 0.5)
    for base in a.bases:
        ck = torch.load(hp.enc_path(base, 0), map_location="cpu")
        E = hp.Encoder()
        E.load_state_dict(ck["state_dict"])
        E.eval()
        C0 = torch.nn.Linear(hp.LAT, 4)
        C0.load_state_dict(ck["cip_head"])
        H = latents(E, D)
        with torch.no_grad():
            p_old = torch.sigmoid(C0(H)).numpy()
        ysel = np.isin(D["run"], yel)
        row = {"base": base, "yw": a.yw, "l2": a.l2, "old": report(p_old[ysel, 3], D, ysel, thrs)}
        p_cv = np.zeros(len(H), np.float32)
        p_cv_all = np.zeros((len(H), 4), np.float32)
        for fo in folds:
            te = np.isin(D["run"], fo)
            C = fit(H[~te], Y[~te], W[~te], C0, a.l2)
            with torch.no_grad():
                p_cv_all[te] = torch.sigmoid(C(H[te])).numpy()
        p_cv = p_cv_all[:, 3]
        row["cv"] = report(p_cv[ysel], D, ysel, thrs)
        # other colours on the yellow-task episodes (held out): recall / false alarm at 0.5, old vs new
        oth = {}
        for c, nm in enumerate("RGB"):
            pos, neg = ysel & D["cip"][:, c] & D["cip_m"][:, c], ysel & ~D["cip"][:, c] & D["cip_m"][:, c]
            oth[nm] = {"old": [round(float((p_old[pos, c] > .5).mean()), 3) if pos.any() else None, round(float((p_old[neg, c] > .5).mean()), 4)],
                       "cv": [round(float((p_cv_all[pos, c] > .5).mean()), 3) if pos.any() else None, round(float((p_cv_all[neg, c] > .5).mean()), 4)]}
        row["other_on_yellow_eps"] = oth
        print(json.dumps(row), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
        if a.save == base:
            C = fit(H, Y, W, C0, a.l2)
            ck2 = dict(ck)
            ck2["cip_head"] = C.state_dict()
            ck2["cip_thr"] = float(ck.get("cip_thr", 0.5))
            ck2["cip_tune"] = {"base": base, "yw": a.yw, "l2": a.l2, "frames": int(len(H))}
            torch.save(ck2, hp.enc_path(f"{base}cy", 0))
            print("saved", hp.enc_path(f"{base}cy", 0), flush=True)


if __name__ == "__main__":
    main()
