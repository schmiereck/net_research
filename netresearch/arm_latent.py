"""Phase F at the arm (PLAN_TRAINER R0 / R1): latent of a frozen wake net and a latent world model for arm steps.

    python -m netresearch.arm_latent r0 --ckpt PATH [--model layer_s]
    python -m netresearch.arm_latent r1 --ckpt PATH [--seeds 0 1] [--variants one unroll]

Data: robot export `reachseq` (tasks/robot.py load_reachseq): the gaze rests on the red cube, the grasp point starts
4-10 cm next to it and makes 8 steps in the table plane (action 0 = stay, 1..8 = 1.5 cm towards k * 45 degrees);
per frame the hand's fovea cell (-128 = out of view) and the offset to the cube.
Wake net: trained on `robot_reachdir` (frame -> expert direction), frozen; latent h = input of its last output layer.

R0 (as G0): linear readers (ridge, lambda on a fifth of the training sequences) from h on the test sequences:
    col / row   the hand's fovea cell (16 classes + out of view)        near   hand within 1.5 cm of the cube
    dir         expert direction (9 classes)                             dist   distance (R^2)
Controls: pixels and the untrained net.
R1 (as G1): P(h, a) -> h' (MLP 2 x 1024, residual, standardized latent), only from the transitions (no labels);
`one` (next latent only) or `unroll` (3 steps, P fed its own prediction). Check: the frozen R0 readers on the
predicted latent after k = 1..4 steps (true actions): hand cell exact and within one cell, near; references `copy`
(reader on h_t) and `true` (reader on the true h_t+k).
"""
import argparse
import json
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

from . import cg_latent as cl
from .tasks.robot import REACH_DIRS, load_reachseq, reach_dir

ROOT = Path(__file__).resolve().parents[1]
OUT0, OUT1 = ROOT / "results" / "arm_latent.jsonl", ROOT / "results" / "arm_world.jsonl"
NEAR = 0.015
UNROLL, KMAX, STEPS, BATCH, LR, HID = 3, 4, 4000, 256, 1e-3, 1024
OUT_CELL = 16                                       # class "hand out of view"


def labels(d):
    c = d["cells"].astype(np.int64)
    out = c[..., 0] == -128
    return {"col": np.where(out, OUT_CELL, c[..., 0]), "row": np.where(out, OUT_CELL, c[..., 1]),
            "near": (d["dist"] < NEAR).astype(np.int64), "dir": reach_dir(d["dxy"]), "dist": d["dist"]}


@torch.no_grad()
def latents(model, frames):
    """Head inputs for single frames [N, 3, 16, 16] uint8 (every frame from a zero state, as in training)."""
    cap = []
    hook = cl.latent_layer(model).register_forward_hook(lambda m, i, o: cap.append(i[0].detach()))
    try:
        for i in range(0, len(frames), 1024):
            x = torch.from_numpy(frames[i:i + 1024].astype(np.float32) / 255.0)
            model(x, model.init_state(len(x)) if model.stateful else ())
        return torch.cat(cap).numpy()
    finally:
        hook.remove()


CLASSES = {"col": OUT_CELL + 1, "row": OUT_CELL + 1, "near": 2, "dir": REACH_DIRS}


def fit_readers(Z, y, val):
    """Ridge readers on standardized latents Z (with bias column); lambda by the validation mask."""
    W = {}
    for k, n in CLASSES.items():
        T = np.eye(n)[y[k]]
        lam = max(cl.LAMBDAS, key=lambda l: float(((Z[val] @ cl.ridge(Z[~val], T[~val], l)).argmax(-1)
                                                    == y[k][val]).mean()))
        W[k] = cl.ridge(Z, T, lam)
    lam = max(cl.LAMBDAS, key=lambda l: -float((((Z[val] @ cl.ridge(Z[~val], y["dist"][~val, None], l))[:, 0]
                                                  - y["dist"][val]) ** 2).mean()))
    W["dist"] = cl.ridge(Z, y["dist"][:, None], lam)
    return W


def read(W, Z):
    out = {k: (Z @ W[k]).argmax(-1) for k in CLASSES}
    out["dist"] = (Z @ W["dist"])[:, 0]
    return out


def scores(pred, y):
    r = {k: round(float((pred[k] == y[k]).mean()), 4) for k in CLASSES}
    inv = (y["col"] != OUT_CELL) & (pred["col"] != OUT_CELL) & (pred["row"] != OUT_CELL)
    r["cell_exact"] = round(float(((pred["col"] == y["col"]) & (pred["row"] == y["row"])).mean()), 4)
    r["cell_near1"] = round(float(((np.abs(pred["col"] - y["col"]) <= 1) & (np.abs(pred["row"] - y["row"]) <= 1)
                                   & inv).sum() / max((y["col"] != OUT_CELL).sum(), 1)), 4)
    r["dist_r2"] = round(float(1 - ((pred["dist"] - y["dist"]) ** 2).mean() / y["dist"].var()), 4)
    return r


def prepare(model, d):
    """Latents and labels of all frames of all sequences, shapes [N, T+1, ...]."""
    N, T1 = d["obs"].shape[:2]
    H = latents(model, d["obs"].reshape(-1, *d["obs"].shape[2:])).reshape(N, T1, -1)
    return H, {k: v for k, v in labels(d).items()}


def standardize(H, mu, sd):
    Z = (H - mu) / sd
    return np.concatenate([Z, np.ones(Z.shape[:-1] + (1,))], -1)


def r0(a):
    from .models import construct
    from .train import load_checkpoint
    tr, te = load_reachseq("train"), load_reachseq("test")
    m = load_checkpoint(a.model, "robot_reachdir", 0, path=a.ckpt)
    rows = []
    for source in ("trained", "untrained", "pixels"):
        if source == "pixels":
            Htr = tr["obs"].reshape(*tr["obs"].shape[:2], -1).astype(np.float32) / 255.0
            Hte = te["obs"].reshape(*te["obs"].shape[:2], -1).astype(np.float32) / 255.0
        else:
            net = m
            if source == "untrained":
                torch.manual_seed(0)
                net = construct(a.model, m.width_used).eval()
            Htr, Hte = prepare(net, tr)[0], prepare(net, te)[0]
        ytr, yte = labels(tr), labels(te)
        mu, sd = Htr.reshape(-1, Htr.shape[-1]).mean(0), Htr.reshape(-1, Htr.shape[-1]).std(0) + 1e-6
        Ztr = standardize(Htr, mu, sd).reshape(-1, Htr.shape[-1] + 1)
        Zte = standardize(Hte, mu, sd).reshape(-1, Hte.shape[-1] + 1)
        f = lambda y: {k: v.reshape(-1) for k, v in y.items()}                    # noqa: E731
        ytr_f, yte_f = f(ytr), f(yte)
        val = np.repeat(np.arange(len(tr["obs"])) >= 0.8 * len(tr["obs"]), tr["obs"].shape[1])
        W = fit_readers(Ztr, ytr_f, val)
        maj = {k: round(float((yte_f[k] == np.bincount(ytr_f[k]).argmax()).mean()), 4) for k in CLASSES}
        r = {"source": source, "model": a.model, "ckpt": str(a.ckpt), "dim": int(Htr.shape[-1]),
             "n_train": int(len(ytr_f["dir"])), "n_test": int(len(yte_f["dir"])),
             "test": scores(read(W, Zte), yte_f), "majority": maj}
        rows.append(r)
        print(json.dumps(r), flush=True)
    with OUT0.open("a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


class Pred(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.f = nn.Sequential(nn.Linear(d + REACH_DIRS, HID), nn.GELU(), nn.Linear(HID, HID), nn.GELU(),
                               nn.Linear(HID, d))

    def forward(self, z, a):
        return z + self.f(torch.cat([z, torch.eye(REACH_DIRS)[a]], -1))


def train_pred(Z, A, L, steps, seed):
    """Z [N, T+1, d] standardized latents, A [N, T] actions; windows of L steps from every start."""
    N, T1, d = Z.shape
    starts = [(n, t) for n in range(N) for t in range(T1 - L)]
    S = torch.tensor(starts)
    Zt, At = torch.from_numpy(Z.astype(np.float32)), torch.from_numpy(A.astype(np.int64))
    P = Pred(d)
    g = torch.Generator().manual_seed(seed)
    torch.manual_seed(seed)
    opt = torch.optim.Adam(P.parameters(), lr=LR)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps)
    for _ in range(steps):
        idx = S[torch.randint(len(S), (BATCH,), generator=g)]
        n, t = idx[:, 0], idx[:, 1]
        z = Zt[n, t]
        loss = 0.0
        for j in range(L):
            z = P(z, At[n, t + j])
            loss = loss + ((z - Zt[n, t + j + 1]) ** 2).mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
        sched.step()
    return P.eval()


@torch.no_grad()
def eval_pred(P, Z, A, y, W):
    """Readers on predicted / copied / true latents after k steps (true actions), all starts."""
    N, T1, d = Z.shape
    res = {}
    for k in range(1, KMAX + 1):
        zs, zc, zt, ys = [], [], [], []
        for t in range(T1 - k):
            z = torch.from_numpy(Z[:, t].astype(np.float32))
            for j in range(k):
                z = P(z, torch.from_numpy(A[:, t + j].astype(np.int64)))
            zs.append(z.numpy()); zc.append(Z[:, t]); zt.append(Z[:, t + k])
            ys.append({kk: v[:, t + k] for kk, v in y.items()})
        cat = lambda xs: np.concatenate(xs)                                       # noqa: E731
        yk = {kk: cat([x[kk] for x in ys]) for kk in y}
        one = lambda Zx: np.c_[Zx, np.ones(len(Zx))]                              # noqa: E731
        r = {"n": int(len(yk["dir"]))}
        for name, zz in (("pred", cat(zs)), ("copy", cat(zc)), ("true", cat(zt))):
            r[name] = scores(read(W, one(zz)), yk)
        res[k] = r
    return res


def r1(a):
    from .train import load_checkpoint
    torch.set_num_threads(a.threads)
    tr, te = load_reachseq("train"), load_reachseq("test")
    m = load_checkpoint(a.model, "robot_reachdir", 0, path=a.ckpt)
    Htr, ytr = prepare(m, tr)
    Hte, yte = prepare(m, te)
    mu, sd = Htr.reshape(-1, Htr.shape[-1]).mean(0), Htr.reshape(-1, Htr.shape[-1]).std(0) + 1e-6
    Ztr, Zte = (Htr - mu) / sd, (Hte - mu) / sd
    f = lambda y: {k: v.reshape(-1) for k, v in y.items()}                        # noqa: E731
    val = np.repeat(np.arange(len(Htr)) >= 0.8 * len(Htr), Htr.shape[1])
    W = fit_readers(np.c_[Ztr.reshape(-1, Ztr.shape[-1]), np.ones(Ztr.shape[0] * Ztr.shape[1])], f(ytr), val)
    for v in a.variants:
        for s in a.seeds:
            P = train_pred(Ztr, tr["target"], UNROLL if v == "unroll" else 1, a.steps, s)
            r = {"variant": v, "seed": s, "model": a.model, "ckpt": str(a.ckpt), "steps": a.steps,
                 "n_train_seq": int(len(Ztr)), "test": eval_pred(P, Zte, te["target"], yte, W)}
            with OUT1.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(r) + "\n")
            print(v, s, " ".join(f"k{k}: cell {x['pred']['cell_exact']:.2f}/{x['pred']['cell_near1']:.2f} near "
                                 f"{x['pred']['near']:.2f} (copy {x['copy']['cell_exact']:.2f}, true "
                                 f"{x['true']['cell_exact']:.2f})" for k, x in r["test"].items()), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["r0", "r1"])
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--model", default="layer_s")
    ap.add_argument("--seeds", nargs="+", type=int, default=[0, 1])
    ap.add_argument("--variants", nargs="+", default=["one", "unroll"])
    ap.add_argument("--steps", type=int, default=STEPS)
    ap.add_argument("--threads", type=int, default=4)
    a = ap.parse_args()
    {"r0": r0, "r1": r1}[a.cmd](a)


if __name__ == "__main__":
    main()
