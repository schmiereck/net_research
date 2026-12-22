"""Pusher head (op hexa_cip) retrained on ALL live episodes, honest test on held-out set-up series (2026-12-15 night).

ProveNet (user request): with v17s + creep, yellow fully in the pusher is hardly voted by the live pusher head (cip of
v17h): vs3 task6_1797367876 steps 68-80, vs4 task6_1797368656 steps 17-26, capture 9-12 steps late by pixel-strong,
the creep pushes the can on. As hexa_cip_tune.py (frozen encoder, linear head, colours 1 and 3 with weight --yw on
positives and on hard negatives = pixel bit set, not in the pusher, can > 0.22 m), but:
  - training = every live episode with overhead truth except the --holdout series; test = the --holdout series;
  - per base encoder: the old head (checkpoint cip_head) vs the retrained one, on the held-out frames:
      recall per colour on "can in the pusher" (GT, trusted) at p >= 0.1 (live gate) and p >= 0.5,
      false alarms on trusted not-in-pusher frames: all, can 0.15-0.40 m ahead, can 0.20-0.27 m (vq2-like stop range);
  - open-loop replay of the live rule (gate 0.1, pixel-strong 8 of 8, 3 of 8 votes; also with the
    pixel-strong maxdist-1 limit of 2026-12-14) on the held-out episodes of
    green / yellow: capture step vs first GT-in-pusher step (the logged episode ends at the live capture);
  - --save: head trained on ALL episodes (holdout included), written as <base><suffix>.

    python scripts/hexa_cip_holdout.py --bases v17h v17s --holdout vs03,vs04 --out results/hexa_cip_holdout.jsonl [--save]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import hexa_overhead_export as ex  # noqa: E402
from hexa_cip_tune import fit, latents, load_frames, replay_eps, replay_live  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402

TASKS = {0: (0, 1), 1: (2, 3), 2: (4, 5), 3: (6, 7)}


def replay_md(p, e, gate=0.1, strong=8, win=8, need=3, maxdist=1):
    """replay_live plus the live pixel-strong limit from 2026-12-14 (--capture-pixel-strong-maxdist 1, HexaPush 4b9588a):
    pixel-strong only if the live code_v0 dist of the target was <= maxdist (and seen) in all `strong` last steps."""
    hist, pix, first_gt = [], [], None
    for t in np.flatnonzero(e["cap"]):
        if e["gt"][t] and first_gt is None:
            first_gt = t
        hist = (hist + [bool(e["pix"][t] and p[t] >= gate)])[-win:]
        c = int(e["code"][t])
        pix = (pix + [bool(e["pix"][t] and (c & 1) and ((c >> 4) & 3) <= maxdist)])[-strong:]
        if sum(hist) >= need or (len(pix) == strong and all(pix)):
            ok = bool(e["gt"][max(t - 1, 0):t + 2].any())
            return {"t": int(t), "first_gt": None if first_gt is None else int(first_gt),
                    "kind": "ok" if ok else "false" if e["r"][t] > 0.15 else "early"}
    return {"t": None, "first_gt": None if first_gt is None else int(first_gt), "kind": "none"}


def replay_hv(p, e, thr=0.5, need_hv=2, win=8):
    """replay_md plus --capture-head-votes (HexaPush 091388c, live from vh1 2026-12-16): also captured when the head
    alone (p >= thr, no pixel bit) is >= thr in >= need_hv of the last win capture steps."""
    q = replay_md(p, e)
    hh, first_gt = [], None
    for t in np.flatnonzero(e["cap"]):
        if e["gt"][t] and first_gt is None:
            first_gt = t
        if q["t"] is not None and t >= q["t"]:
            return q
        hh = (hh + [bool(p[t] >= thr)])[-win:]
        if sum(hh) >= need_hv:
            ok = bool(e["gt"][max(t - 1, 0):t + 2].any())
            return {"t": int(t), "first_gt": None if first_gt is None else int(first_gt),
                    "kind": "ok" if ok else "false" if e["r"][t] > 0.15 else "early"}
    return q


def r3(x):
    return round(float(x), 3)


def table(p, D, te):
    out = {}
    for k, c in enumerate("RGBY"):
        pos = te & D["cip"][:, k] & D["cip_m"][:, k]
        neg = te & ~D["cip"][:, k] & D["cip_m"][:, k]
        r = np.linalg.norm(D["pos"][:, k], axis=-1)
        ahead = D["pos"][:, k, 0] > 0
        near = neg & ahead & (r > 0.15) & (r < 0.40)
        stop = neg & ahead & (r >= 0.20) & (r < 0.27)
        side = neg & (r < 0.25) & (np.abs(np.degrees(np.arctan2(D["pos"][:, k, 1], D["pos"][:, k, 0]))) > 30)
        out[c] = {"n_pos": int(pos.sum()),
                  "rec0.1": r3((p[pos, k] >= .1).mean()) if pos.any() else None,
                  "rec0.5": r3((p[pos, k] >= .5).mean()) if pos.any() else None,
                  "fa0.1": r3((p[neg, k] >= .1).mean()), "fa0.5": r3((p[neg, k] >= .5).mean()),
                  "near_fa0.1": [r3((p[near, k] >= .1).mean()) if near.any() else None, int(near.sum())],
                  "stop_fa0.1": [r3((p[stop, k] >= .1).mean()) if stop.any() else None, int(stop.sum())],
                  # head-votes rule (p >= 0.5 alone): stop range and can near but beside the pusher (|bearing| > 30 deg)
                  "stop_fa0.5": [r3((p[stop, k] >= .5).mean()) if stop.any() else None, int(stop.sum())],
                  "side_fa0.5": [r3((p[side, k] >= .5).mean()) if side.any() else None, int(side.sum())]}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bases", nargs="+", required=True)
    ap.add_argument("--holdout", default="", help="held-out series names (export SERIES_OF)")
    ap.add_argument("--holdout-from", type=int, default=0,
                    help="also hold out every episode with stamp >= this (episodes after the export's series table are all 's4')")
    ap.add_argument("--yw", type=float, default=4.0)
    ap.add_argument("--l2", type=float, default=1e-3)
    ap.add_argument("--steps", type=int, default=3000)
    ap.add_argument("--cols", nargs="+", type=int, default=[1, 3])
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--suffix", default="cs")
    ap.add_argument("--out", default=None)
    ap.add_argument("--seed", type=int, default=0, help="seed of the head fit")
    ap.add_argument("--replay", nargs="+", type=int, default=[1, 3], help="colours to replay")
    a = ap.parse_args()
    torch.set_num_threads(12)
    D = load_frames()
    hold = set(a.holdout.split(",")) - {""}
    ser = np.array([ex.series_of(u.split(":")[1]) for u in D["run"]])
    te = np.isin(ser, list(hold))
    if a.holdout_from:
        te |= np.array([int(u.split(":")[1]) >= a.holdout_from for u in D["run"]])
    print("frames", len(D["run"]), "held out", int(te.sum()), "episodes", len(np.unique(D["run"][te])), flush=True)
    Y = torch.from_numpy(D["cip"].astype(np.float32))
    Wn = D["cip_m"].astype(np.float32)
    for k in a.cols:
        r = np.linalg.norm(D["pos"][:, k], axis=-1)
        hard = ((D["safety"] >> 2) & 1 == 1) & D["cip_m"][:, k] & ~D["cip"][:, k] & (r > 0.22)
        Wn[:, k] *= np.where(D["cip"][:, k] | hard, a.yw, 1.0)
    W = torch.from_numpy(Wn)
    eps = {k: replay_eps([u.split(":")[1] for u in np.unique(D["run"][te & np.isin(D["task"], TASKS[k])])], k)
           for k in a.replay}
    for Ek in eps.values():
        for st, e in Ek.items():
            d = np.load(next(ex.EP.glob(f"live_fsm_live_task*_{st}.npz")))
            e["code"] = d["code_v0_raw"]
    for base in a.bases:
        ck = torch.load(hp.enc_path(base, 0), map_location="cpu")
        E = hp.Encoder()
        E.load_state_dict(ck["state_dict"])
        E.eval()
        C0 = torch.nn.Linear(hp.LAT, 4)
        C0.load_state_dict(ck["cip_head"])
        H = latents(E, D)
        tr = torch.from_numpy(~te)
        C = fit(H[tr], Y[tr], W[tr], C0, a.l2, steps=a.steps, seed=a.seed)
        row = {"base": base, "holdout": a.holdout, "holdout_from": a.holdout_from, "yw": a.yw, "l2": a.l2, "steps": a.steps, "cols": a.cols,
               "seed": a.seed}
        with torch.no_grad():
            for nm, head in (("old", C0), ("new", C)):
                row[nm] = table(torch.sigmoid(head(H)).numpy(), D, te)
                for k, Ek in eps.items():
                    res = {}
                    for st, e in Ek.items():
                        pk = torch.sigmoid(head(latents(E, e))).numpy()[:, k]
                        q, q2, q3 = replay_live(pk, e), replay_md(pk, e), replay_hv(pk, e)
                        res[st] = [q["kind"], q["t"], q["first_gt"], "maxdist1:", q2["kind"], q2["t"],
                                   "hv2:", q3["kind"], q3["t"]]
                    row[nm][f"replay_{'RGBY'[k]}"] = res
        print(json.dumps(row), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
        if a.save:
            Cf = fit(H, Y, W, C0, a.l2, steps=a.steps, seed=a.seed)
            ck2 = dict(ck)
            ck2["cip_head"] = Cf.state_dict()
            ck2["cip_thr"] = float(ck.get("cip_thr", 0.5))
            ck2["cip_tune"] = {"base": base, "yw": a.yw, "l2": a.l2, "frames": int(len(H)), "script": "hexa_cip_holdout"}
            torch.save(ck2, hp.enc_path(f"{base}{a.suffix}", 0))
            print("saved", hp.enc_path(f"{base}{a.suffix}", 0), flush=True)


if __name__ == "__main__":
    main()
