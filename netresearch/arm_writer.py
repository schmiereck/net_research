"""K1 at the arm (ProveNet coupling K-A): a net that WRITES the hand's fovea cell for the proved ProveNet table.

The K-A v0/v1 live runs read the cell with the R3b broad-perception net (robot_handcell, layer_s 100k, 6000 updates on
the reachseq training frames; exact column 0.79, row 0.81). Here new writers (same layer_s, logits 0-16 column, 17-33
row, 16 = out of view) are trained end to end on the cell labels from the simulator:
    long   reachseq training frames only, more updates
    r6     reachseq training frames + the R6 day frames (own acting, both sides, rdf_thalamus_sml --record)
Each writer is scored on the reachseq test frames (exact cell = column and row right; per start side) next to the old
encoder, and saved to <share>/data/robot/robot_handwriter_<variant>_s<seed>.pt for the policy server (scripts/policy_server.py --cells-net).
usage: python -m netresearch.arm_writer run --variants long r6 --updates 30000 [--out results/arm_writer.jsonl]
"""
import argparse
import json
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

from . import arm_latent as al
from .tasks.robot import data_path, load_reachseq, start_side


def frames_labels(d):
    y = al.labels(d)
    return d["obs"].reshape(-1, *d["obs"].shape[2:]), y["col"].reshape(-1), y["row"].reshape(-1)


def r6_days():
    root = data_path("r6day_s0_d1.npz").parent
    ds = [np.load(root / f"r6day_s{s}_d{k}.npz") for s in (0, 1) for k in (1, 2, 3, 4)]
    return {k: np.concatenate([x[k] for x in ds]) for k in ("obs", "target", "cells", "dist", "dxy")}


@torch.no_grad()
def score(m, te):
    X, c, r = frames_labels(te)
    side = np.repeat(start_side(te), te["obs"].shape[1])
    pc, pr = [], []
    for i in range(0, len(X), 2048):
        x = torch.from_numpy(X[i:i + 2048].astype(np.float32) / 255.0)
        lg, _ = m(x, m.init_state(len(x)))
        pc.append(lg[:, :17].argmax(-1).numpy())
        pr.append(lg[:, 17:34].argmax(-1).numpy())
    pc, pr = np.concatenate(pc), np.concatenate(pr)
    ex = (pc == c) & (pr == r)
    near = (np.abs(pc - c) <= 1) & (np.abs(pr - r) <= 1)
    out = {"exact": round(float(ex.mean()), 4), "col": round(float((pc == c).mean()), 4),
           "row": round(float((pr == r).mean()), 4), "near1": round(float(near.mean()), 4), "n": int(len(ex))}
    for g in ("seen", "held"):
        out["exact_" + g] = round(float(ex[side == g].mean()), 4)
    return out


def train(variant, updates, seed, threads):
    from .models import construct, matched_width
    from .train import make_opt
    torch.set_num_threads(threads)
    torch.manual_seed(seed)
    X, c, r = frames_labels(load_reachseq("train"))
    if variant == "r6":
        X2, c2, r2 = frames_labels(r6_days())
        X, c, r = np.concatenate([X, X2]), np.concatenate([c, c2]), np.concatenate([r, r2])
    width = matched_width("layer_s", 100_000)
    m = construct("layer_s", width)
    opt, sched = make_opt(m, updates, 2e-3)
    g = np.random.default_rng(seed)
    for k in range(updates):
        i = g.integers(0, len(X), 64)
        x = torch.from_numpy(X[i].astype(np.float32) / 255.0)
        lg, _ = m(x, m.init_state(len(x)))
        loss = (nn.functional.cross_entropy(lg[:, :17], torch.from_numpy(c[i]))
                + nn.functional.cross_entropy(lg[:, 17:34], torch.from_numpy(r[i])))
        opt.zero_grad()
        loss.backward()
        opt.step()
        sched.step()
        if (k + 1) % 5000 == 0:
            print(variant, "update", k + 1, "loss", round(loss.item(), 4), flush=True)
    m.eval()
    return m, width, int(len(X))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--variants", nargs="+", default=["long", "r6"])
    ap.add_argument("--updates", type=int, default=30000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", default="results/arm_writer.jsonl")
    a = ap.parse_args()
    from .train import load_checkpoint
    from .arm_plan import encoder_path
    te = load_reachseq("test")
    old = load_checkpoint("layer_s", "robot_handcell", 0, path=encoder_path("robot_handcell"))
    rows = [{"variant": "old_encoder", "updates": 6000, "score": score(old, te)}]
    print(json.dumps(rows[0]), flush=True)
    share = data_path("r6day_s0_d1.npz").parent
    for v in a.variants:
        m, width, n = train(v, a.updates, a.seed, a.threads)
        path = share / f"robot_handwriter_{v}_s{a.seed}.pt"
        sc = score(m, te)
        torch.save({"model": "layer_s", "task": "robot_handcell", "seed": a.seed, "width": width, "score": sc,
                    "state_dict": m.state_dict()}, path)
        rows.append({"variant": v, "updates": a.updates, "seed": a.seed, "n_frames": n, "score": sc, "path": str(path)})
        print(json.dumps(rows[-1]), flush=True)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
