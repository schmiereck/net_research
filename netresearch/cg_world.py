"""G1 (PLAN_TRAINER, Phase F on Capture-Go): a world model in the latent of the frozen base net.

    python -m netresearch.cg_world run [--model layer_s] [--seed 0] [--games 6000] [--workers 4]

Base net: layer_s, start net 0, trained on `capturego_num_rand` (G0: the board is linearly readable from its
latent h, the input of its last output layer). The net sees the board only at its own turn, so one transition is a
full ROUND: h_t (own turn) -> own move a -> opponent move b -> h_{t+1} (own turn again). Moves are read from the
board difference (Capture-Go never removes stones: the first capture ends the game).

Predictor P(h, a, b) -> h' (MLP on the standardized latent, residual; a and b one-hot over the 25 points), learned
from the transitions of real games only (no outcome, no expert labels). Variants:
    one     loss on the next latent only
    unroll  loss over UNROLL rounds, P fed its own prediction (as in a dream rollout)
Games: own policy mixed (expert depth 3, with prob. cg_latent.EPS a random legal move) against the random opponent
(train / test split by game) and the depth-1 opponent (test only).

Check, as for the gaze: the board reader R of G0 (ridge on the TRUE latents of the training games, frozen) reads
the predicted latent after k = 1..4 rounds (true moves of the game, P fed back its own prediction). Reported:
board accuracy over all points and over the points that CHANGED since h_t, and the same for
    copy    R(h_t): the board left as it was (what the reader gives without a model)
    true    R(true h_{t+k}): the reader's own error (upper bound)
and the normalized error of the predicted latent (1 - R^2 over units).
"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

from . import cg_latent as cl
from .tasks.games.capturego import N, CaptureGoNum, CaptureGoNumRand

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "cg_world.jsonl"
UNROLL, KMAX, STEPS, BATCH, LR, HID = 3, 4, 4000, 256, 1e-3, 1024


def rounds(gs, H):
    """Per game: latents [n, d], boards [n, 25], own / opponent moves [n-1] between consecutive own turns."""
    out, i = [], 0
    for obs, lab in gs:
        n = len(obs)
        b = np.stack([l["board"] for l in lab])
        a = np.array([int(np.flatnonzero((b[t + 1] == 1) & (b[t] == 0))[0]) for t in range(n - 1)], dtype=np.int64)
        o = np.array([int(np.flatnonzero((b[t + 1] == 2) & (b[t] == 0))[0]) for t in range(n - 1)], dtype=np.int64)
        out.append((H[i:i + n], b, a, o))
        i += n
    return out


def windows(gr, L):
    """All windows of up to L rounds: h [M, L+1, d], a / b [M, L], mask [M, L] (1 = this round exists)."""
    hs, as_, bs, ms = [], [], [], []
    d = gr[0][0].shape[1]
    for h, _, a, b in gr:
        for t in range(len(a)):
            k = min(L, len(a) - t)
            hw = np.zeros((L + 1, d), np.float32); hw[:k + 1] = h[t:t + k + 1]
            aw = np.zeros(L, np.int64); aw[:k] = a[t:t + k]
            bw = np.zeros(L, np.int64); bw[:k] = b[t:t + k]
            mw = np.zeros(L, np.float32); mw[:k] = 1
            hs.append(hw); as_.append(aw); bs.append(bw); ms.append(mw)
    return tuple(torch.from_numpy(np.stack(x)) for x in (hs, as_, bs, ms))


class Pred(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.f = nn.Sequential(nn.Linear(d + 2 * N * N, HID), nn.GELU(), nn.Linear(HID, HID), nn.GELU(),
                               nn.Linear(HID, d))

    def forward(self, z, a, b):
        oh = torch.eye(N * N)
        return z + self.f(torch.cat([z, oh[a], oh[b]], -1))


def train(P, Z, A, B, M, L, steps, seed):
    g = torch.Generator().manual_seed(seed)
    opt = torch.optim.Adam(P.parameters(), lr=LR)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps)
    for _ in range(steps):
        idx = torch.randint(len(Z), (BATCH,), generator=g)
        z = Z[idx, 0]
        loss = 0.0
        for j in range(L):
            z = P(z, A[idx, j], B[idx, j])
            m = M[idx, j]
            loss = loss + (((z - Z[idx, j + 1]) ** 2).mean(-1) * m).sum() / m.sum().clamp(min=1)
            z = torch.where(m[:, None] > 0, z, Z[idx, j + 1])          # past the game's end: nothing to follow
        opt.zero_grad()
        loss.backward()
        opt.step()
        sched.step()


@torch.no_grad()
def evaluate(P, gr, mu, sd, W):
    """Board accuracy of the reader on predicted / copied / true latents after k rounds (true moves)."""
    def read(h):
        return cl.predict("board", np.c_[(h - mu) / sd, np.ones(len(h))], W)

    res = {}
    for k in range(1, KMAX + 1):
        pred_h, cur_h, true_h, b0, bk = [], [], [], [], []
        for h, b, a, o in gr:
            for t in range(len(a) - k + 1):
                z = torch.from_numpy(((h[t] - mu) / sd).astype(np.float32))[None]
                for j in range(k):
                    z = P(z, torch.tensor([a[t + j]]), torch.tensor([o[t + j]]))
                pred_h.append(z[0].numpy() * sd + mu)
                cur_h.append(h[t]); true_h.append(h[t + k]); b0.append(b[t]); bk.append(b[t + k])
        if not pred_h:
            break
        pred_h, cur_h, true_h, b0, bk = map(np.stack, (pred_h, cur_h, true_h, b0, bk))
        ch = bk != b0
        r = {"n": int(len(bk))}
        for name, hh in (("pred", pred_h), ("copy", cur_h), ("true", true_h)):
            rb = read(hh)
            r[name] = round(float((rb == bk).mean()), 4)
            r[name + "_changed"] = round(float((rb == bk)[ch].mean()), 4)
        zt, zp = (true_h - mu) / sd, (pred_h - mu) / sd
        r["lat_err"] = round(float(((zp - zt) ** 2).mean() / zt.var(0).mean()), 4)
        r["lat_err_copy"] = round(float((((cur_h - mu) / sd - zt) ** 2).mean() / zt.var(0).mean()), 4)
        res[k] = r
    return res


def job(a):
    variant, model_name, net_seed, seed, n_games, ckpt_dir, threads, steps = a
    torch.set_num_threads(threads)
    torch.manual_seed(seed)
    from .train import load_checkpoint
    m = load_checkpoint(model_name, cl.TASK, net_seed, path=Path(ckpt_dir) / cl.TASK / f"{model_name}_s{net_seed}.pt")
    D = {"train": cl.games(n_games, 8000, CaptureGoNumRand), "rand": cl.games(n_games // 6, 8001, CaptureGoNumRand),
         "mid": cl.games(n_games // 6, 8002, CaptureGoNum)}
    H = {k: cl.latents(m, v) for k, v in D.items()}
    G = {k: rounds(D[k], H[k]) for k in D}
    Htr = H["train"]
    mu, sd = Htr.mean(0), Htr.std(0) + 1e-6
    btr = np.concatenate([b for _, b, _, _ in G["train"]])
    lam = 10.0
    W = cl.ridge(np.c_[(Htr - mu) / sd, np.ones(len(Htr))], cl.target("board", btr), lam)   # frozen reader
    L = UNROLL if variant == "unroll" else 1
    Hs, A, B, M = windows(G["train"], L)
    Z = (Hs - torch.from_numpy(mu.astype(np.float32))) / torch.from_numpy(sd.astype(np.float32))
    P = Pred(Z.shape[-1])
    train(P, Z, A, B, M, L, steps, seed)
    P.eval()
    return {"variant": variant, "model": model_name, "net_seed": net_seed, "seed": seed, "games": n_games,
            "n_trans": int(M[:, 0].sum()), "steps": steps, "unroll": L,
            "rand": evaluate(P, G["rand"], mu, sd, W), "mid": evaluate(P, G["mid"], mu, sd, W)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--ckpt-dir", default=str(cl.SHARE_CK))
    ap.add_argument("--model", default="layer_s")
    ap.add_argument("--net-seed", type=int, default=0)
    ap.add_argument("--seeds", nargs="+", type=int, default=[0, 1])
    ap.add_argument("--variants", nargs="+", default=["one", "unroll"])
    ap.add_argument("--games", type=int, default=6000)
    ap.add_argument("--steps", type=int, default=STEPS)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    jobs = [(v, a.model, a.net_seed, s, a.games, a.ckpt_dir, 2, a.steps) for v in a.variants for s in a.seeds]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(a.workers) as ex:
        for r in ex.map(job, jobs):
            with out.open("a", encoding="utf-8") as f:
                f.write(json.dumps(r) + "\n")
            for t in ("rand", "mid"):
                print(f"{r['variant']:<7}s{r['seed']} {t:<5}" + "  ".join(
                    f"k{k}: {v['pred']:.3f}/{v['pred_changed']:.2f} (copy {v['copy']:.3f}/{v['copy_changed']:.2f}, "
                    f"true {v['true']:.3f}/{v['true_changed']:.2f}) lat {v['lat_err']:.2f}" for k, v in r[t].items()),
                    flush=True)


if __name__ == "__main__":
    main()
