"""Phase F at the arm, R2 (PLAN_TRAINER): valuation and look-ahead in the latent of the frozen wake net.

    python -m netresearch.arm_plan fit --ckpt PATH [--seed 0]          -> results/checkpoints/arm_plan_s<seed>.pt
    python -m netresearch.arm_plan check --seed 0                        offline check on the test sequences

Learned on the latents of the training sequences (robot export reachseq), only from what the arm experiences:
    P(h, a) -> h'   world model (R1, unrolled), no labels
    S(h)            prob. that the hand is above the cube (< 1.5 cm) in this frame: the success signal
    V(h)            discounted success to come within the sequence (Monte Carlo: gamma^(u - t) for the first frame
                    u >= t with success, 0 if none), the value of the data policy (half random, half expert)
S and V with validation early stopping (lesson G2b). Players (all choose one of 9 actions per frame):
    wake      the frozen robot_reachdir net (argmax of its 9 classes)
    look<d>   search over all action sequences of length d in the latent: score = sum_j gamma^(j-1) S(z_j)
              + gamma^d V(z_d), z_j = P(z_j-1, a_j); the first action of the best sequence (MPC)
    expert    direction from the true offset (reference), random
Offline check (no simulator): on the test frames, does the chosen action bring the hand closer, using the true offset
and the nominal step (1.5 cm in direction a; the kinematic step of the robot is close to it)?
    closer    far frames (>= 1.5 cm): new distance < old - 0.5 cm
    hold      near frames (< 1.5 cm): new distance < 1.5 cm
R3 (--side right): wake net from robot_reachdir_side, and P, S, V only from the training sequences with the hand never
clearly left of the cube (tasks/robot.py load_reachseq side); the check is split by the start side of the test
sequence (seen: hand starts right of the cube, held: left). Output arm_plan_side_s<seed>.pt.
The real test is live in MuJoCo (rdf_thalamus_sml/src/pc_cvnn/netresearch_live_arm.py via scripts/policy_server.py).
"""
import argparse
import copy
import json
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

from . import arm_latent as al
from .tasks.robot import REACH_DIRS, load_reachseq, reach_dir

ROOT = Path(__file__).resolve().parents[1]
CK = ROOT / "results" / "checkpoints"
OUT = ROOT / "results" / "arm_plan.jsonl"
GAMMA, STEP, NEAR = 0.8, 0.015, 0.015
DIRS = np.array([[0, 0]] + [[np.cos(a), np.sin(a)] for a in np.arange(8) * np.pi / 4])
HID, STEPS, BATCH, LR, WD = 512, 6000, 256, 1e-3, 1e-2


def mlp(n_in, n_out):
    return nn.Sequential(nn.Linear(n_in, HID), nn.GELU(), nn.Linear(HID, HID), nn.GELU(), nn.Linear(HID, n_out))


def mc_value(near):
    """near [N, T+1] bool -> V target [N, T+1]: gamma^(u - t) of the first success u >= t, else 0."""
    N, T1 = near.shape
    v = np.zeros((N, T1), np.float32)
    nxt = np.zeros(N, np.float32)
    for t in range(T1 - 1, -1, -1):
        nxt = np.where(near[:, t], 1.0, GAMMA * nxt)
        v[:, t] = nxt
    return v


def fit_heads(Z, S_y, V_y, val, seed):
    """S (logistic) and V (regression) on standardized latents, early stopping on the validation frames."""
    torch.manual_seed(seed)
    d = Z.shape[1]
    S, V = mlp(d, 1), mlp(d, 1)
    params = list(S.parameters()) + list(V.parameters())
    opt = torch.optim.AdamW(params, lr=LR, weight_decay=WD)
    Zt, St, Vt = (torch.from_numpy(x.astype(np.float32)) for x in (Z, S_y, V_y))
    tr, va = np.flatnonzero(~val), torch.from_numpy(np.flatnonzero(val))
    g = torch.Generator().manual_seed(seed)
    bce = nn.functional.binary_cross_entropy_with_logits
    best, best_state, best_step = float("inf"), None, 0
    for k in range(STEPS):
        i = torch.from_numpy(tr[torch.randint(len(tr), (BATCH,), generator=g).numpy()])
        loss = bce(S(Zt[i])[:, 0], St[i]) + ((V(Zt[i])[:, 0] - Vt[i]) ** 2).mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
        if (k + 1) % 250 == 0:
            with torch.no_grad():
                lv = (bce(S(Zt[va])[:, 0], St[va]) + ((V(Zt[va])[:, 0] - Vt[va]) ** 2).mean()).item()
            if lv < best:
                best, best_step = lv, k + 1
                best_state = (copy.deepcopy(S.state_dict()), copy.deepcopy(V.state_dict()))
    S.load_state_dict(best_state[0])
    V.load_state_dict(best_state[1])
    return S.eval(), V.eval(), best_step


def fit(a):
    from .train import load_checkpoint
    torch.set_num_threads(a.threads)
    tr = load_reachseq("train", a.side)
    task = "robot_reachdir_side" if a.side else "robot_reachdir"
    m = load_checkpoint("layer_s", task, 0, path=a.ckpt)
    H, _ = al.prepare(m, tr)
    mu, sd = H.reshape(-1, H.shape[-1]).mean(0), H.reshape(-1, H.shape[-1]).std(0) + 1e-6
    Z = (H - mu) / sd
    P = al.train_pred(Z, tr["target"], al.UNROLL, al.STEPS, a.seed)
    near = tr["dist"] < NEAR
    val = np.repeat(np.arange(len(Z)) >= 0.9 * len(Z), Z.shape[1])
    S, V, best = fit_heads(Z.reshape(-1, Z.shape[-1]), near.reshape(-1).astype(np.float32),
                           mc_value(near).reshape(-1), val, a.seed)
    out = CK / f"arm_plan{'_side' if a.side else ''}_s{a.seed}.pt"
    out.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"ckpt": str(a.ckpt), "task": task, "side": a.side, "n_seq": int(len(Z)), "mu": mu, "sd": sd, "P": P.state_dict(), "S": S.state_dict(),
                "V": V.state_dict(), "d": Z.shape[-1], "best_step": best, "seed": a.seed}, out)
    print("saved", out, "best step", best, flush=True)


class Planner:
    def __init__(self, path):
        from .train import load_checkpoint
        ck = torch.load(path, map_location="cpu", weights_only=False)
        self.net = load_checkpoint("layer_s", ck.get("task", "robot_reachdir"), 0, path=ck["ckpt"]).eval()
        self.mu, self.sd = ck["mu"], ck["sd"]
        self.P = al.Pred(ck["d"])
        self.P.load_state_dict(ck["P"])
        self.S, self.V = mlp(ck["d"], 1), mlp(ck["d"], 1)
        self.S.load_state_dict(ck["S"])
        self.V.load_state_dict(ck["V"])
        for x in (self.P, self.S, self.V):
            x.eval()
        from .tasks.registry import TASKS
        self.spec = TASKS["robot_reachdir"]().spec

    @torch.no_grad()
    def act(self, frames, kind, rng=None):
        """frames uint8 [n, 3, 16, 16] -> actions [n] (0..8)."""
        if kind == "random":
            return (rng or np.random.default_rng()).integers(0, REACH_DIRS, size=len(frames))
        x = torch.from_numpy(frames.astype(np.float32) / 255.0)
        if kind == "wake":
            lg, _ = self.net(x, self.net.init_state(len(x)) if self.net.stateful else ())
            return lg[:, self.spec.out_slice].argmax(-1).numpy()
        d = int(kind[4:])
        h = al.latents(self.net, frames)
        z = torch.from_numpy(((h - self.mu) / self.sd).astype(np.float32))
        n, A = len(z), REACH_DIRS
        seqs = np.stack(np.meshgrid(*[np.arange(A)] * d, indexing="ij"), -1).reshape(-1, d)     # [A^d, d]
        zz = z[:, None].expand(n, len(seqs), z.shape[1]).reshape(-1, z.shape[1])
        score = torch.zeros(n * len(seqs))
        for j in range(d):
            a = torch.from_numpy(np.tile(seqs[:, j], n))
            zz = self.P(zz, a)
            score += GAMMA ** j * torch.sigmoid(self.S(zz)[:, 0])
        score += GAMMA ** d * self.V(zz)[:, 0]
        best = score.view(n, len(seqs)).argmax(-1).numpy()
        return seqs[best, 0]


def check(a):
    torch.set_num_threads(a.threads)
    from .tasks.robot import start_side
    te = load_reachseq("test")
    pl = Planner(CK / f"arm_plan{'_side' if a.side else ''}_s{a.seed}.pt")
    rng = np.random.default_rng(0)
    frames = te["obs"].reshape(-1, *te["obs"].shape[2:])
    dxy = te["dxy"].reshape(-1, 2)
    side = np.repeat(start_side(te), te["obs"].shape[1])
    idx = rng.choice(len(frames), min(a.n, len(frames)), replace=False)
    frames, dxy, side = frames[idx], dxy[idx], side[idx]
    dist = np.linalg.norm(dxy, axis=-1)
    row = {"seed": a.seed, "side": a.side, "n": int(len(idx)), "far": int((dist >= NEAR).sum())}
    groups = {"all": np.ones(len(idx), bool)}
    if a.side:
        groups.update(seen=side == "seen", held=side == "held")
    for kind in ["random", "expert", "wake", "look1", "look2", "look3"]:
        if kind == "expert":
            act = reach_dir(dxy)
        else:
            act = np.concatenate([pl.act(frames[i:i + 256], kind, rng) for i in range(0, len(frames), 256)])
        new = np.linalg.norm(dxy - STEP * DIRS[act], axis=-1)
        far = dist >= NEAR
        row[kind] = {}
        for gname, gm in groups.items():
            f, n_ = far & gm, ~far & gm
            row[kind][gname] = {"closer": round(float((new[f] < dist[f] - 0.005).mean()), 4),
                                "hold": round(float((new[n_] < NEAR).mean()), 4),
                                "agree_expert": round(float((act[gm] == reach_dir(dxy[gm])).mean()), 4)}
        print(kind, row[kind], flush=True)
    with OUT.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fit", "check"])
    ap.add_argument("--ckpt")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--n", type=int, default=6000)
    ap.add_argument("--side", default=None, choices=[None, "right"])
    a = ap.parse_args()
    {"fit": fit, "check": check}[a.cmd](a)


if __name__ == "__main__":
    main()
