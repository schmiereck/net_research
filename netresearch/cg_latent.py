"""G0 (PLAN_TRAINER, Phase F on Capture-Go): can the board be read LINEARLY from the latent of a frozen net?

    python -m netresearch.cg_latent run [--ckpt-dir DIR] [--models layer_s cnn ...] [--seeds 0 1] [--games 1500]

The nets were trained per DAgger on `capturego_num_rand` (job 20261129-223357-cg_num) and are frozen here. The
latent h is the input of the net's last output layer (the head input of Phase F: the last nn.Linear with 64
outputs). Positions: own games with a mixed own policy (expert depth 3 with prob. 1 - EPS, else a random legal
move) against the random opponent (`rand`, train and test split by game) and against the depth-1 opponent (`mid`,
test only: positions from another opponent). Every game is fed to the net from its start (stateful nets carry
their state through the game, as in play).

Linear readers (ridge on standardized h; one-hot targets, argmax for classes; lambda chosen on a validation
part of the training games), each against the majority answer:
    board     25 points x {empty, own, opponent}       (mean accuracy over the points)
    lib_own   liberties of the weakest own group       {1, 2, 3, >=4, no stones}
    lib_opp   the same for the opponent
    cap       a capture is available now (an opponent group in atari)     (balanced accuracy)
    threat    the opponent captures next unless prevented (own group in atari)
Controls: the same readers on the pixels (768 values) and on the latent of an untrained net (same architecture).
"""
import argparse
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

from .tasks.games.capturego import (BITS, EXPERT_DEPTH, FULL, N, CaptureGoNum, CaptureGoNumRand, atari_points,
                                    best_move, groups, legal, nb, popcount)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "cg_latent.jsonl"
SHARE_CK = Path("C:/Users/thomas/OneDrive/Dokumente/#Projekte/NetResearch/results/20261129-223357-cg_num/checkpoints")
TASK = "capturego_num_rand"
EPS = 0.4
LAMBDAS = [1e-2, 1e-1, 1, 10, 100, 1e3, 1e4]
TARGETS = ["board", "lib_own", "lib_opp", "cap", "threat"]


# ------------------------------------------------------------------------------------------------- positions
def min_lib(own, opp):
    """Liberties of the weakest group of `own`: class 0..3 = 1, 2, 3, >=4 liberties; 4 = no stones."""
    empty = FULL & ~(own | opp)
    libs = [popcount(nb(g) & empty) for g in groups(own)]
    return 4 if not libs else min(min(libs), 4) - 1


def labels(me, op):
    board = np.array([1 if me & BITS[p] else 2 if op & BITS[p] else 0 for p in range(N * N)])
    return {"board": board, "lib_own": min_lib(me, op), "lib_opp": min_lib(op, me),
            "cap": int(bool(atari_points(me, op))), "threat": int(bool(atari_points(op, me)))}


def games(n, seed, cls):
    """n games; per game the images at the agent's turns and the labels of those positions."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        g = cls(np.random.default_rng(rng.integers(1 << 31)))
        g.reset()
        obs, lab = [], []
        for _ in range(g.max_steps):
            obs.append(g.render())
            lab.append(labels(g.me, g.op))
            lg = legal(g.me, g.op)
            if rng.random() < EPS:
                p = int(rng.choice(lg))
            else:
                p = best_move(g.me, g.op, EXPERT_DEPTH)
            _, done = g.step(g.actions[p])
            if done:
                break
        out.append((np.stack(obs), lab))
    return out


def stack(gs):
    obs = np.concatenate([o for o, _ in gs])
    lab = [l for _, ls in gs for l in ls]
    y = {k: np.stack([l[k] for l in lab]) for k in TARGETS}
    gid = np.concatenate([np.full(len(o), i) for i, (o, _) in enumerate(gs)])
    return obs, y, gid


# ------------------------------------------------------------------------------------------------- latents
def latent_layer(model):
    lin = [m for m in model.modules() if isinstance(m, nn.Linear) and m.out_features == 64]
    return lin[-1]


@torch.no_grad()
def latents(model, gs):
    """Head inputs of the frozen net for every position of the games (in game order, as stack())."""
    cap = []
    hook = latent_layer(model).register_forward_hook(lambda m, i, o: cap.append(i[0].detach()))
    try:
        if not model.stateful:
            obs = torch.from_numpy(np.concatenate([o for o, _ in gs]))
            for i in range(0, len(obs), 1024):
                model(obs[i:i + 1024], ())
            return torch.cat(cap).numpy()
        T = max(len(o) for o, _ in gs)
        out = [None] * len(gs)
        for b0 in range(0, len(gs), 256):
            chunk = gs[b0:b0 + 256]
            x = np.zeros((T, len(chunk)) + chunk[0][0].shape[1:], np.float32)
            for j, (o, _) in enumerate(chunk):
                x[:len(o), j] = o
                x[len(o):, j] = o[-1]
            st = model.init_state(len(chunk))
            cap.clear()
            for t in range(T):
                _, st = model(torch.from_numpy(x[t]), st)
            h = torch.stack(cap).numpy()                                   # [T, B, d]
            for j, (o, _) in enumerate(chunk):
                out[b0 + j] = h[:len(o), j]
        return np.concatenate(out)
    finally:
        hook.remove()


# ------------------------------------------------------------------------------------------------- readers
def ridge(X, Y, lam):
    d = X.shape[1]
    return np.linalg.solve(X.T @ X + lam * np.eye(d), X.T @ Y)


def onehot(y, k):
    return np.eye(k)[y]


def score(kind, pred, y):
    if kind == "board":
        return float((pred == y).mean())
    if kind in ("cap", "threat"):
        return float(np.mean([(pred[y == c] == c).mean() for c in (0, 1) if (y == c).any()]))   # balanced
    return float((pred == y).mean())


def predict(kind, X, W):
    if kind == "board":
        return (X @ W).reshape(len(X), N * N, 3).argmax(-1)
    return (X @ W).argmax(-1)


def target(kind, y):
    if kind == "board":
        return onehot(y, 3).reshape(len(y), -1)
    return onehot(y, 2 if kind in ("cap", "threat") else 5)


def majority(kind, ytr, y):
    if kind == "board":
        m = np.array([np.bincount(ytr[:, p], minlength=3).argmax() for p in range(N * N)])
        return float((y == m[None]).mean())
    if kind in ("cap", "threat"):
        return 0.5
    return float((y == np.bincount(ytr).argmax()).mean())


def auc(s, y):
    """Area under the ROC curve of score s for the rare class 1 (threshold-free; added after the first run)."""
    r = np.argsort(np.argsort(s)) + 1
    n1, n0 = (y == 1).sum(), (y == 0).sum()
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / max(n1 * n0, 1))


def readers(H, y, gid, tests):
    """Fit on the training games (lambda on their last fifth), report on the test sets {name: (H, y)}."""
    tr = gid < np.quantile(gid, 0.8)
    mu, sd = H[tr].mean(0), H[tr].std(0) + 1e-6
    Z = np.c_[(H - mu) / sd, np.ones(len(H))]
    out = {}
    for k in TARGETS:
        T = target(k, y[k])
        best = max(LAMBDAS, key=lambda lam: score(k, predict(k, Z[~tr], ridge(Z[tr], T[tr], lam)), y[k][~tr]))
        W = ridge(Z, T, best)
        out[k] = {"lam": best, "train": round(score(k, predict(k, Z, W), y[k]), 4)}
        for name, (Ht, yt) in tests.items():
            Zt = np.c_[(Ht - mu) / sd, np.ones(len(Ht))]
            out[k][name] = round(score(k, predict(k, Zt, W), yt[k]), 4)
            out[k][name + "_maj"] = round(majority(k, y[k], yt[k]), 4)
            if k in ("cap", "threat"):
                o = Zt @ W
                out[k][name + "_auc"] = round(auc(o[:, 1] - o[:, 0], yt[k]), 4)
    return out


# ------------------------------------------------------------------------------------------------- run
_data = {}


def data(n_games, seed):
    if (n_games, seed) not in _data:
        _data[n_games, seed] = {"train": games(n_games, seed, CaptureGoNumRand),
                                "rand": games(n_games // 3, seed + 1, CaptureGoNumRand),
                                "mid": games(n_games // 3, seed + 2, CaptureGoNum)}
    return _data[n_games, seed]


def job(a):
    torch.set_num_threads(1)
    source, model_name, seed, n_games, ckpt_dir = a
    from .models import construct
    from .train import load_checkpoint
    D = data(n_games, 7000)
    sets = {k: stack(v) for k, v in D.items()}
    if source == "pixels":
        H = {k: v[0].reshape(len(v[0]), -1) for k, v in sets.items()}
        width = None
    else:
        m = load_checkpoint(model_name, TASK, seed, path=Path(ckpt_dir) / TASK / f"{model_name}_s{seed}.pt")
        width = m.width_used
        if source == "untrained":
            torch.manual_seed(seed)
            m = construct(model_name, width).eval()
        H = {k: latents(m, D[k]) for k in D}
    y, gid = sets["train"][1], sets["train"][2]
    res = readers(H["train"], y, gid, {"rand": (H["rand"], sets["rand"][1]), "mid": (H["mid"], sets["mid"][1])})
    return {"source": source, "model": model_name, "seed": seed, "dim": int(H["train"].shape[1]),
            "n_train": int(len(y["cap"])), "n_rand": int(len(sets["rand"][1]["cap"])),
            "n_mid": int(len(sets["mid"][1]["cap"])), "games": n_games, "eps": EPS, **res}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--ckpt-dir", default=str(SHARE_CK))
    ap.add_argument("--models", nargs="+", default=["mlp", "cnn", "gru", "vit", "layer_s", "hier_s"])
    ap.add_argument("--seeds", nargs="+", type=int, default=[0, 1])
    ap.add_argument("--games", type=int, default=1500)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    jobs = [("pixels", "-", 0, a.games, a.ckpt_dir)]
    jobs += [(src, m, s, a.games, a.ckpt_dir) for m in a.models for s in a.seeds for src in ("trained", "untrained")
             if not (src == "untrained" and s != a.seeds[0])]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(a.workers) as ex:
        for r in ex.map(job, jobs):
            with out.open("a", encoding="utf-8") as f:
                f.write(json.dumps(r) + "\n")
            print(f"{r['source']:<10}{r['model']:<8}s{r['seed']} dim {r['dim']:>5} " + "  ".join(
                f"{k} {r[k]['rand']:.2f}/{r[k]['mid']:.2f} (maj {r[k]['rand_maj']:.2f})" for k in TARGETS), flush=True)


if __name__ == "__main__":
    main()
