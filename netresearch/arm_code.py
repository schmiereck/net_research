"""K2 at the arm (ProveNet coupling, PLAN_TRAINER section 10 "K2 am Arm"): codes found jointly instead of fixed.

K-A v1-v3 and K1 at the arm: every route through the hand-set hand cell code ends at 0.89-0.91 on the never-practised
side (true cells 0.96, planner D 0.99). Here the code carries no prescribed meaning: an encoder E (layer_s 100k, the
first B of its 64 outputs are bit logits) writes a B-bit code (B = 16, or 8 with the upper bits 0); the target is the
action of the planner D of R6 (arm_plan_side_full_babble_succ_day4_distreplay_s0, kind "wake": own experience, no
expert labels) on every frame.

K2.0 (cmd run): E and a small own decoder (bits -> 2 x 32 hidden -> 9 actions, not a lookup table) are trained jointly,
the bits straight-through (forward: sampled 0/1 bits with probability sigmoid(logit); backward: the gradient of the
probabilities). Data: the frames of the reachseq training sequences and of the R6 days; D labels them. Check on the
reachseq test frames (per start side): agreement of decoder(E(x)) with D, of the best code -> action table fitted on
the training frames (majority D action per code: the LUT upper bound), and the number of codes in use. Export for
ProveNet (results/provenet/k2_<tag>_tuples.csv): one row per step of the R6 days and of the reachseq training sequences
(source, seed, day, episode, t, side, code, d_action, next_code, near_next), written by cmd export on this machine
from the saved E; E saved to
<share>/data/robot/robot_k2enc_<tag>_s<seed>.pt for the policy server (--code-net, op arm_code).
K2.2 (cmd retrain, later): E retrained with ProveNet's program T fixed, by the exact expected agreement
sum_c p(c | x) [T(c) = D(x)], an einsum over the B bit axes.
"""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

from .tasks.robot import REACH_DIRS, data_path, load_reachseq, start_side

NEAR = 0.015
PLAN = "arm_plan_side_full_babble_succ_day4_distreplay_s0.pt"
ROOT = Path(__file__).resolve().parents[1]


def plan_path():
    p = ROOT / "results" / "checkpoints" / PLAN
    return p if p.exists() else data_path(PLAN)


def r6_days():
    root = data_path("r6day_s0_d1.npz").parent
    out = []
    for s in (0, 1):
        for k in (1, 2, 3, 4):
            out.append(((s, k), np.load(root / f"r6day_s{s}_d{k}.npz")))
    return out


@torch.no_grad()
def teacher(planner, frames):
    return np.concatenate([planner.act(frames[i:i + 4096], "wake") for i in range(0, len(frames), 4096)])


@torch.no_grad()
def bit_logits(E, frames, B):
    out = []
    for i in range(0, len(frames), 4096):
        x = torch.from_numpy(frames[i:i + 4096].astype(np.float32) / 255.0)
        lg, _ = E(x, E.init_state(len(x)))
        out.append(lg[:, :B])
    return torch.cat(out)


def codes_of(E, frames, B):
    bits = (bit_logits(E, frames, B) > 0).long().numpy()
    return (bits << np.arange(B)).sum(-1)


class Decoder(nn.Module):
    def __init__(self, B):
        super().__init__()
        self.f = nn.Sequential(nn.Linear(B, 32), nn.Tanh(), nn.Linear(32, 32), nn.Tanh(), nn.Linear(32, REACH_DIRS))

    def forward(self, b):
        return self.f(b)


def train_k20(X, y, B, updates, seed):
    from .models import construct, matched_width
    from .train import make_opt
    torch.manual_seed(seed)
    E = construct("layer_s", matched_width("layer_s", 100_000))
    Dec = Decoder(B)
    opt, sched = make_opt(nn.ModuleList([E, Dec]), updates, 2e-3)
    g = np.random.default_rng(seed)
    for k in range(updates):
        i = g.integers(0, len(X), 128)
        x = torch.from_numpy(X[i].astype(np.float32) / 255.0)
        lg, _ = E(x, E.init_state(len(x)))
        p = torch.sigmoid(lg[:, :B])
        b = (torch.rand_like(p) < p).float()
        b = b + p - p.detach()                                   # straight-through
        loss = nn.functional.cross_entropy(Dec(b), torch.from_numpy(y[i]).long())
        opt.zero_grad()
        loss.backward()
        opt.step()
        sched.step()
        if (k + 1) % 5000 == 0:
            print("update", k + 1, "loss", round(loss.item(), 4), flush=True)
    E.eval(), Dec.eval()
    return E, Dec


@torch.no_grad()
def check(E, Dec, B, Xtr, ytr, Xte, yte, side):
    ctr, cte = codes_of(E, Xtr, B), codes_of(E, Xte, B)
    bits = ((torch.from_numpy(cte)[:, None] >> torch.arange(B)) & 1).float()
    dec = Dec(bits).argmax(-1).numpy()
    lut = {}
    for c in np.unique(ctr):
        lut[c] = np.bincount(ytr[ctr == c], minlength=REACH_DIRS).argmax()
    fallback = np.bincount(ytr, minlength=REACH_DIRS).argmax()
    tab = np.array([lut.get(c, fallback) for c in cte])
    out = {"codes_train": int(len(np.unique(ctr))), "codes_test": int(len(np.unique(cte))),
           "unseen_test": round(float(np.mean([c not in lut for c in cte])), 4)}
    for name, pred in (("decoder", dec), ("lut", tab)):
        out[name] = round(float((pred == yte).mean()), 4)
        for gname in ("seen", "held"):
            out[f"{name}_{gname}"] = round(float((pred[side == gname] == yte[side == gname]).mean()), 4)
    return out


def export(E, B, planner, tag, seed):
    path = ROOT / "results" / "provenet" / f"k2_{tag}_tuples.csv"
    n = 0
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["source", "seed", "day", "episode", "t", "side", "code", "d_action", "next_code", "near_next"])
        sets = [(("r6", s, k), d) for (s, k), d in r6_days()] + [(("reachseq", -1, -1), load_reachseq("train"))]
        for (src, s, k), d in sets:
            Eps, T1 = d["obs"].shape[:2]
            fr = d["obs"].reshape(-1, *d["obs"].shape[2:])
            c = codes_of(E, fr, B).reshape(Eps, T1)
            a = teacher(planner, fr).reshape(Eps, T1)
            near = d["dist"] < NEAR
            side = (d["dxy"][:, 0, 0] > 0).astype(int)
            for e in range(Eps):
                for t in range(T1 - 1):
                    w.writerow([src, s, k, e, t, side[e], int(c[e, t]), int(a[e, t]), int(c[e, t + 1]),
                                int(near[e, t + 1])])
                    n += 1
    return path, n


def run(a):
    from .arm_plan import Planner
    torch.set_num_threads(a.threads)
    planner = Planner(str(plan_path()))
    tr, te = load_reachseq("train"), load_reachseq("test")
    X = [tr["obs"].reshape(-1, *tr["obs"].shape[2:])] + [d["obs"].reshape(-1, *d["obs"].shape[2:]) for _, d in r6_days()]
    X = np.concatenate(X)
    y = teacher(planner, X)
    Xte = te["obs"].reshape(-1, *te["obs"].shape[2:])
    yte = teacher(planner, Xte)
    side = np.repeat(start_side(te), te["obs"].shape[1])
    rows = []
    for B in a.bits:
        tag = f"{a.tag}_b{B}"
        E, Dec = train_k20(X, y, B, a.updates, a.seed)
        row = {"tag": tag, "bits": B, "updates": a.updates, "seed": a.seed, "n_train": int(len(X)),
               "check": check(E, Dec, B, X, y, Xte, yte, side)}
        enc = data_path("r6day_s0_d1.npz").parent / f"robot_k2enc_{tag}_s{a.seed}.pt"
        from .models import matched_width
        torch.save({"model": "layer_s", "task": "robot_handcell", "seed": a.seed,
                    "width": matched_width("layer_s", 100_000), "bits": B, "state_dict": E.state_dict(), "score": row["check"],
                    "decoder": Dec.state_dict()}, enc)
        row["encoder"] = str(enc)
        if a.export:
            p, n = export(E, B, planner, tag, a.seed)
            row["export"], row["export_rows"] = str(p), n
        rows.append(row)
        print(json.dumps(row), flush=True)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def export_cmd(a):
    """Export locally (the worker cannot hand back result files): load E from the share, write the tuples."""
    from .arm_plan import Planner
    from .train import load_checkpoint
    torch.set_num_threads(a.threads)
    planner = Planner(str(plan_path()))
    for B in a.bits:
        tag = f"{a.tag}_b{B}"
        enc = data_path(f"robot_k2enc_{tag}_s{a.seed}.pt")
        E = load_checkpoint("layer_s", "robot_handcell", 0, path=enc).eval()
        p, n = export(E, B, planner, tag, a.seed)
        print(tag, n, "rows ->", p, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "export"])
    ap.add_argument("--bits", nargs="+", type=int, default=[16, 8])
    ap.add_argument("--updates", type=int, default=30000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--tag", default="k20")
    ap.add_argument("--export", action="store_true")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", default=str(ROOT / "results" / "arm_code.jsonl"))
    a = ap.parse_args()
    {"run": run, "export": export_cmd}[a.cmd](a)


if __name__ == "__main__":
    main()
