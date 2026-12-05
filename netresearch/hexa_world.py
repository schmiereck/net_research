"""HexaPush S2b-2 (PLAN_TRAINER section 10 "HexaPush"): world model, success signal and dream value in the latent of
the frozen broad perception (S2b-1b encoder A), the analogue of R3c/R6 at the arm. No image prediction.

Learned only from own babble experience (episodes of the shared simulation sim_s1_v3, random actions, safety shield on):
    P(z, a) -> z'   world model on the standardized 128-d latent, residual MLP, 13 actions, unrolled 3 steps
    S(z)            4 logits: can k lies in the pusher (gt_can_in_pusher as the perceptual event, like "hand above the
                    cube" at the arm; a label for S only, never an input)
    V(z)            4 values, learned in SLEEP: fitted value iteration on one-step dreams through P,
                    V_k(z) <- max_a [s'_k + gamma (1 - s'_k) V_k_old(z')], z' = P(z, a), s' = sigmoid(S(z'))
Player look<d>: for the task's target can k (task_id // 2, known to the robot), search over all 13^d action sequences
in the latent, score sum_j gamma^(j-1) S_k(z_j) + gamma^d V_k(z_d); first action of the best sequence (MPC).
This stage is "bring the target can into the pusher"; pushing it into the goal follows (S2c).

    fit  (worker)  encode, train P / S / V on the training episodes, offline check on the held-out episodes:
                   P: the encoder's own position head on predicted / copied / true latent after k = 1..4 steps
                   (cans in view at t+k, median cm), S: AUC on the true latent and on the predicted one (k = 1, 3)
         -> <share>/data/hexapush/hexa_world_<tag>_s<seed>.pt, row into results/hexa_world.jsonl
    live (local)   closed loop in the simulation (HexaPush sim/, shield as on the robot): players look1, look2, babble on
                   the same scenes; success = target can enters the pusher within --steps steps

    python -m netresearch.jobs submit --module hexa_world --workers 1 hexa_world -- fit --data s1_babble_short_v3
    python -m netresearch.hexa_world live --tag short --episodes 40
"""
import argparse
import copy
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

from . import hexa_percept as hp

ROOT = Path(__file__).resolve().parents[1]
HEXAPUSH = Path(os.environ.get("HEXAPUSH_DIR", r"C:\Users\thomas\Projekte\HexaPush"))  # worker: hexa_remote
NA, GAMMA = 13, 0.9
HID, BATCH, LR, WD = 512, 256, 1e-3, 1e-2
P_STEPS, UNROLL, KMAX = 20000, 3, 4
S_STEPS = 6000
DREAM_ROUNDS, DREAM_STEPS = 40, 300


def mlp(n_in, n_out):
    return nn.Sequential(nn.Linear(n_in, HID), nn.GELU(), nn.Linear(HID, HID), nn.GELU(), nn.Linear(HID, n_out))


class Pred(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.f = mlp(d + NA, d)

    def forward(self, z, a):
        return z + self.f(torch.cat([z, nn.functional.one_hot(a, NA).float()], -1))


def load_encoder(tag, seed=0):
    E = hp.Encoder()
    E.load_state_dict(torch.load(hp.enc_path(tag, seed), map_location="cpu")["state_dict"])
    return E.eval()


@torch.no_grad()
def encode(E, D):
    out = []
    for j in range(0, len(D["ep"]), 2048):
        idx = np.arange(j, min(j + 2048, len(D["ep"])))
        out.append(E.latent(*hp.batch(D, idx)).numpy())
    return np.concatenate(out)


def windows(ep, idx_set, L):
    """Start frames t with t .. t+L in the same episode and the episode in idx_set (bool per frame)."""
    n = len(ep)
    t = np.arange(n - L)
    ok = (ep[t] == ep[t + L]) & idx_set[t]
    return t[ok]


def train_pred(Z, A, starts, seed, steps=P_STEPS):
    torch.manual_seed(seed)
    P = Pred(Z.shape[1])
    opt = torch.optim.Adam(P.parameters(), lr=LR)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps)
    Zt, At = torch.from_numpy(Z), torch.from_numpy(A)
    g = np.random.default_rng(seed)
    for k in range(steps):
        t = torch.from_numpy(starts[g.integers(0, len(starts), BATCH)])
        z, loss = Zt[t], 0.0
        for j in range(UNROLL):
            z = P(z, At[t + j])
            loss = loss + ((z - Zt[t + j + 1]) ** 2).mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
        sched.step()
        if (k + 1) % 2000 == 0:
            print("P update", k + 1, "loss", round(loss.item() / UNROLL, 4), flush=True)
    return P.eval()


def fit_S(Z, C, tr, va, seed):
    """S: 4 logistic outputs (can k in pusher), early stopping on the validation frames; positives weighted 5x."""
    torch.manual_seed(seed)
    S = mlp(Z.shape[1], 4)
    opt = torch.optim.AdamW(S.parameters(), lr=LR, weight_decay=WD)
    Zt, Ct = torch.from_numpy(Z), torch.from_numpy(C.astype(np.float32))
    g = np.random.default_rng(seed)
    w = torch.tensor(5.0)
    bce = nn.functional.binary_cross_entropy_with_logits
    best, state, best_step = float("inf"), None, 0
    for k in range(S_STEPS):
        i = torch.from_numpy(tr[g.integers(0, len(tr), BATCH)])
        loss = bce(S(Zt[i]), Ct[i], pos_weight=w)
        opt.zero_grad()
        loss.backward()
        opt.step()
        if (k + 1) % 250 == 0:
            with torch.no_grad():
                lv = bce(S(Zt[va]), Ct[va], pos_weight=w).item()
            if lv < best:
                best, best_step, state = lv, k + 1, copy.deepcopy(S.state_dict())
    S.load_state_dict(state)
    return S.eval(), best_step


def dream_value(P, S, Z, seed):
    torch.manual_seed(seed)
    V = mlp(Z.shape[1], 4)
    Vt = copy.deepcopy(V).eval()
    opt = torch.optim.AdamW(V.parameters(), lr=LR, weight_decay=WD)
    Zt = torch.from_numpy(Z)
    g = torch.Generator().manual_seed(seed)
    A = torch.arange(NA)
    for r in range(DREAM_ROUNDS):
        for _ in range(DREAM_STEPS):
            z = Zt[torch.randint(len(Zt), (BATCH,), generator=g)]
            with torch.no_grad():
                zz = P(z.repeat_interleave(NA, 0), A.repeat(len(z)))
                sp = torch.sigmoid(S(zz))
                tgt = (sp + GAMMA * (1 - sp) * Vt(zz)).view(len(z), NA, 4).max(1).values
            loss = ((V(z) - tgt) ** 2).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
        Vt.load_state_dict(V.state_dict())
        if (r + 1) % 10 == 0:
            print("dream round", r + 1, "loss", round(loss.item(), 5), flush=True)
    return V.eval()


def auc(score, y):
    y = y.astype(bool)
    if y.all() or not y.any():
        return None
    order = np.argsort(score)
    rank = np.empty(len(score))
    rank[order] = np.arange(1, len(score) + 1)
    return round(float((rank[y].sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (~y).sum())), 4)


def mc_hit(C, ep, horizon):
    """[N,4] bool: can k is in the pusher at some frame t+1 .. t+horizon of the same episode."""
    n = len(ep)
    out = np.zeros_like(C)
    for h in range(1, horizon + 1):
        t = np.arange(n - h)
        same = ep[t] == ep[t + h]
        out[t] |= C[t + h] & same[:, None]
    return out


@torch.no_grad()
def check_offline(E, P, S, V, Z, mu, sd, D, te_mask):
    ep, A = D["ep"], D["act"]
    Zt, At = torch.from_numpy(Z), torch.from_numpy(A)
    dec = lambda z: E.pos(z * torch.from_numpy(sd) + torch.from_numpy(mu)).view(-1, hp.N_OBJ, 2).numpy()  # noqa: E731
    out = {"P": {}}
    for k in range(1, KMAX + 1):
        t = windows(ep, te_mask, k)
        z = Zt[t]
        for j in range(k):
            z = P(z, At[t + j])
        truth, vis = D["pos"][t + k][:, :4], D["vis"][t + k][:, :4]
        r = {"n": int(vis.sum())}
        for name, zz in (("pred", z), ("copy", Zt[t]), ("true", Zt[t + k])):
            e = np.linalg.norm(dec(zz)[:, :4] - truth, axis=-1)[vis]
            r[name + "_cm"] = round(float(np.median(e)) * 100, 1)
        moved = A[t] != 0
        e_p = np.linalg.norm(dec(z)[:, :4] - truth, axis=-1)
        e_c = np.linalg.norm(dec(Zt[t])[:, :4] - truth, axis=-1)
        m = vis & moved[:, None]
        r["pred_beats_copy"] = round(float((e_p[m] < e_c[m]).mean()), 3)
        sp = torch.sigmoid(S(z)).numpy()
        r["S_auc_pred"] = auc(sp.ravel(), D["cip"][t + k].ravel())
        out["P"][k] = r
    te = np.flatnonzero(te_mask)
    s_true = torch.sigmoid(S(Zt[te])).numpy()
    C = D["cip"][te]
    out["S"] = {"auc": auc(s_true.ravel(), C.ravel()), "pos_rate": round(float(C.mean()), 4),
                "recall@0.5": round(float((s_true[C] > 0.5).mean()), 3),
                "precision@0.5": round(float(C[s_true > 0.5].mean()), 3) if (s_true > 0.5).any() else None}
    v = V(Zt[te]).numpy()
    hit = mc_hit(D["cip"], ep, 10)[te]
    free = ~C
    out["V"] = {"auc_hit10": auc(v[free], hit[free]), "mean_hit": round(float(v[free][hit[free]].mean()), 3),
                "mean_nohit": round(float(v[free][~hit[free]].mean()), 3)}
    return out


def ck_path(tag, seed):
    return hp.share_dir() / f"hexa_world_{tag}_s{seed}.pt"


def fit(a):
    torch.set_num_threads(a.threads)
    t0 = time.time()
    D = hp.load(hp.share_dir() / a.data, a.limit)
    ep = D["ep"]
    n_ep = int(ep.max()) + 1
    cut = int(np.ceil(n_ep * 0.9))
    tr_mask, te_mask = ep < cut, ep >= cut
    va_mask = tr_mask & (ep % 10 == 3)
    E = load_encoder(a.encoder, a.seed)
    H = encode(E, D)
    mu, sd = H[tr_mask].mean(0), H[tr_mask].std(0) + 1e-3
    Z = ((H - mu) / sd).astype(np.float32)
    print("frames", len(ep), "episodes", n_ep, "encoded", round(time.time() - t0), "s", flush=True)
    P = train_pred(Z, D["act"], windows(ep, tr_mask, UNROLL), a.seed, a.p_steps)
    S, s_step = fit_S(Z, D["cip"], np.flatnonzero(tr_mask & ~va_mask), np.flatnonzero(va_mask), a.seed)
    V = dream_value(P, S, Z[tr_mask], a.seed)
    row = {"tag": a.tag, "data": a.data, "encoder": a.encoder, "seed": a.seed, "p_steps": a.p_steps,
           "n_episodes": n_ep, "S_best_step": s_step, "check": check_offline(E, P, S, V, Z, mu, sd, D, te_mask),
           "secs": round(time.time() - t0)}
    p = ck_path(a.tag, a.seed)
    torch.save({"P": P.state_dict(), "S": S.state_dict(), "V": V.state_dict(), "mu": mu, "sd": sd,
                "encoder": a.encoder, "d": hp.LAT, "data": a.data}, p)
    row["ckpt"] = str(p)
    print(json.dumps(row), flush=True)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


class Planner:
    def __init__(self, tag, seed=0):
        ck = torch.load(ck_path(tag, seed), map_location="cpu", weights_only=False)
        self.E = load_encoder(ck["encoder"], seed)
        self.mu, self.sd = torch.from_numpy(ck["mu"]), torch.from_numpy(ck["sd"])
        self.P, self.S, self.V = Pred(ck["d"]), mlp(ck["d"], 4), mlp(ck["d"], 4)
        for m, k in ((self.P, "P"), (self.S, "S"), (self.V, "V")):
            m.load_state_dict(ck[k])
            m.eval()
        self.seqs = {}

    @torch.no_grad()
    def latent(self, obs):
        head = torch.tensor([[obs["head_pan_deg"], obs["head_tilt_deg"]]], dtype=torch.float32)
        h = self.E.latent(torch.from_numpy(obs["fovea_rgb"][None]), torch.from_numpy(obs["periph_rgb"][None]), head)
        return (h - self.mu) / self.sd

    @torch.no_grad()
    def act(self, obs, depth):
        k = int(obs["task_id"]) // 2
        if depth not in self.seqs:
            self.seqs[depth] = np.stack(np.meshgrid(*[np.arange(NA)] * depth, indexing="ij"), -1).reshape(-1, depth)
        seqs = self.seqs[depth]
        z = self.latent(obs).expand(len(seqs), -1)
        score = torch.zeros(len(seqs))
        for j in range(depth):
            z = self.P(z, torch.from_numpy(seqs[:, j]))
            score += GAMMA ** j * torch.sigmoid(self.S(z)[:, k])
        score += GAMMA ** depth * self.V(z)[:, k]
        return int(seqs[int(score.argmax()), 0])


def live(a):
    torch.set_num_threads(a.threads)
    sys.path.insert(0, str(HEXAPUSH))
    from sim.generate import run_episode
    from sim.hexapush_sim import HexaPushSim, SimConfig
    from sim.policies import Babble
    pl = Planner(a.tag, a.seed)
    res = {}
    for player in a.players:
        hits, first, vis0, rows = 0, [], 0, []
        for e in range(a.episodes):
            sim = HexaPushSim(SimConfig(max_steps=a.steps, spec=a.spec), seed=a.scene_seed * 100_000 + e)
            task = e % 8
            if player == "babble":
                pol = Babble(np.random.default_rng(e))
            else:
                d = int(player[4:])
                pol = lambda s, o, d=d: pl.act(o, d)   # noqa: E731
            ep, reason = run_episode(sim, pol, task_id=task)
            sim.close()
            tc = task // 2
            cip = ep["gt_can_in_pusher"][:, tc]
            pose = ep["gt_robot_xy_yaw"][0]
            rel = hp.to_robot(ep["gt_cans_xy"][0, tc], pose)
            v0 = hp.in_view(rel, *ep["gt_head_pan_tilt_deg"][0], 0.0, 0.11)
            hit = bool(cip[1:].any()) and not cip[0]
            hits += hit
            vis0 += v0
            if hit:
                first.append(int(np.argmax(cip[1:])) + 1)
            rows.append({"e": e, "hit": hit, "vis0": bool(v0), "dist0": round(float(np.hypot(*rel)), 3),
                         "reason": reason})
        n = a.episodes
        hv = [r["hit"] for r in rows if r["vis0"]]
        res[player] = {"hit_rate": round(hits / n, 3), "n": n, "hit_rate_vis0": round(float(np.mean(hv)), 3) if hv else None,
                       "n_vis0": len(hv), "median_steps": float(np.median(first)) if first else None}
        print(player, json.dumps(res[player]), flush=True)
    row = {"kind": "live", "sim": a.spec, "tag": a.tag, "seed": a.seed, "steps": a.steps, "scene_seed": a.scene_seed, "players": res}
    with Path(a.live_out).open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
    print(json.dumps(row), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fit", "run", "live"])
    ap.add_argument("--data", default="s1_babble_short_v3")
    ap.add_argument("--encoder", default="short_aug")
    ap.add_argument("--tag", default="short")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--p-steps", type=int, default=P_STEPS)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--episodes", type=int, default=40)
    ap.add_argument("--steps", type=int, default=40)
    ap.add_argument("--scene-seed", type=int, default=7)
    ap.add_argument("--players", nargs="+", default=["look2", "look1", "babble"])
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", default=str(ROOT / "results" / "hexa_world.jsonl"))
    ap.add_argument("--live-out", default=str(ROOT / "results" / "hexa_world_live.jsonl"))
    ap.add_argument("--spec", default="sim_s1_v5", choices=["sim_s1_v4", "sim_s1_v5"])  # HexaPush sim version
    a = ap.parse_args()
    {"fit": fit, "run": fit, "live": live}[a.cmd](a)


if __name__ == "__main__":
    main()
