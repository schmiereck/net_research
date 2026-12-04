"""HexaPush S2b-4 (PLAN_TRAINER section 10 "HexaPush", user 2026-12-04 "Weg 1"): a learned search strategy for the
memory planner of S2b-3.

The A/B against ProveNet's hand-designed state machine (72.5 % vs 17.5 %) showed: our planner does not search. For a
never-seen target can its value is flat, every sequence ties, and STOP wins. Three generic additions on top of the
frozen S2b-3 memory (hexa_memory, same encoder, same memory M, same S), all learned from the same babble experience:
    see     a second perceptual event, "can k is in view" (the visibility the encoder already reads), as a small reward
            in the dream value: V_see_k(m) <- max_a [s'_k + beta * v'_k + gamma (1 - s'_k) V_old(m')], v' = sigmoid(Vis(m'))
    curious an ensemble of 5 next-latent heads F_i(m, a) on the frozen memory; their disagreement (variance of the
            predicted latent, in units of its mean on held-out steps) is a bonus for actions whose outcome the system
            cannot yet predict (classic ensemble curiosity), weight kappa = 0.1, only on the first step
    look3   depth 3 instead of 2 (13^3 sequences)
No task-specific rule (no "turn when nothing is seen"). Live (local, sim_s1_v4, the same 80 scenes): look2 (S2b-3),
look3, see2, curious2, see_curious2.

    python -m netresearch.jobs submit --module hexa_search --workers 1 hexa_search -- --mem mem_v4 --data s1_babble_v4
    python -m netresearch.hexa_search live --tag search_v4
"""
import argparse
import copy
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

from . import hexa_percept as hp
from . import hexa_memory as hm
from .hexa_world import HEXAPUSH, auc, mlp

ROOT = Path(__file__).resolve().parents[1]
NA, GAMMA, MD = hm.NA, hm.GAMMA, hm.MD
N_ENS, ENS_STEPS, VIS_STEPS = 5, 6000, 4000
BETA, KAPPA = 0.1, 0.1           # KAPPA in units of the mean ensemble disagreement on held-out steps


def ck_path(tag, seed):
    return hp.share_dir() / f"hexa_search_{tag}_s{seed}.pt"


def fit_heads(X, Y, tr, va, seed, steps, kind):
    """kind 'vis': 4 logits (BCE); kind 'ens': regression m (+a) -> z (MSE), X is (m, a, z_next)."""
    torch.manual_seed(seed)
    if kind == "vis":
        H = mlp(MD, 4)
        Xt, Yt = torch.from_numpy(X), torch.from_numpy(Y.astype(np.float32))
        loss_f = lambda i: nn.functional.binary_cross_entropy_with_logits(H(Xt[i]), Yt[i])  # noqa: E731
    else:
        m, a, z = X
        H = mlp(MD + NA, z.shape[1])
        Mt, At, Zt = torch.from_numpy(m), torch.from_numpy(a), torch.from_numpy(z)
        loss_f = lambda i: ((H(torch.cat([Mt[i], nn.functional.one_hot(At[i], NA).float()], -1)) - Zt[i]) ** 2).mean()  # noqa: E731,E501
    opt = torch.optim.AdamW(H.parameters(), lr=1e-3, weight_decay=1e-2)
    g = np.random.default_rng(seed)
    best, state = float("inf"), None
    vt = torch.from_numpy(va)
    for k in range(steps):
        i = torch.from_numpy(tr[g.integers(0, len(tr), 256)])
        loss = loss_f(i)
        opt.zero_grad()
        loss.backward()
        opt.step()
        if (k + 1) % 250 == 0:
            with torch.no_grad():
                lv = loss_f(vt).item()
            if lv < best:
                best, state = lv, copy.deepcopy(H.state_dict())
    H.load_state_dict(state)
    return H.eval()


def dream_value_see(M, S, Vis, X, seed, beta):
    torch.manual_seed(seed)
    V = mlp(MD, 4)
    Vt = copy.deepcopy(V).eval()
    opt = torch.optim.AdamW(V.parameters(), lr=1e-3, weight_decay=1e-2)
    Xt = torch.from_numpy(X)
    g = torch.Generator().manual_seed(seed)
    A = torch.arange(NA)
    for r in range(hm.DREAM_ROUNDS):
        for _ in range(hm.DREAM_STEPS):
            m = Xt[torch.randint(len(Xt), (hm.DREAM_BATCH,), generator=g)]
            with torch.no_grad():
                mm, _ = M.imagine(m.repeat_interleave(NA, 0), A.repeat(len(m)))
                sp, vp = torch.sigmoid(S(mm)), torch.sigmoid(Vis(mm))
                tgt = (sp + beta * vp + GAMMA * (1 - sp) * Vt(mm)).view(len(m), NA, 4).max(1).values
            loss = ((V(m) - tgt) ** 2).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
        Vt.load_state_dict(V.state_dict())
    return V.eval()


def fit(a):
    torch.set_num_threads(a.threads)
    t0 = time.time()
    ck = torch.load(hm.ck_path(a.mem, a.seed), map_location="cpu", weights_only=False)
    E = hp.Encoder()
    E.load_state_dict(torch.load(hp.enc_path(ck["encoder"], a.seed), map_location="cpu")["state_dict"])
    E.eval()
    M, S = hm.Memory(), mlp(MD, 4)
    M.load_state_dict(ck["M"])
    S.load_state_dict(ck["S"])
    M.eval(), S.eval()
    D = hm.load_seq(hp.share_dir() / a.data, E, a.limit)
    D["Z"] = ((D["Z"] - ck["mu"]) / ck["sd"]).astype(np.float32)
    N, T = D["Z"].shape[:2]
    cut = int(np.ceil(N * 0.9))
    tr_ep, te_ep = np.arange(cut), np.arange(cut, N)
    allm = hm.memories(M, D, np.arange(N))
    exist = np.arange(T)[None] < D["L"][:, None]
    nxt = np.zeros_like(exist)
    nxt[:, :-1] = exist[:, 1:]                                   # frame t has a successor t+1
    epi = np.repeat(np.arange(N)[:, None], T, 1)
    va_ep = tr_ep[tr_ep % 10 == 3]
    fit_ep = tr_ep[tr_ep % 10 != 3]
    print("episodes", N, "memories", round(time.time() - t0), "s", flush=True)
    # visibility head on the memory
    Xm, Ef, vis = allm[exist], epi[exist], D["vis"][exist]
    fi, vi, ti = (np.flatnonzero(np.isin(Ef, s)) for s in (fit_ep, va_ep, te_ep))
    Vis = fit_heads(Xm, vis, fi, vi, a.seed, VIS_STEPS, "vis")
    with torch.no_grad():
        vis_auc = auc(torch.sigmoid(Vis(torch.from_numpy(Xm[ti]))).numpy().ravel(), vis[ti].ravel())
    # ensemble of next-latent heads (teacher-forced memory m_t, executed action a_t -> z_t+1)
    m_t, a_t = allm[nxt], D["A"][nxt]
    z_n = D["Z"][:, 1:][nxt[:, :-1]]
    En = epi[nxt]
    fi2, vi2, ti2 = (np.flatnonzero(np.isin(En, s)) for s in (fit_ep, va_ep, te_ep))
    ens = []
    for i in range(N_ENS):
        sub = np.random.default_rng(100 + i).choice(fi2, len(fi2))             # bootstrap
        ens.append(fit_heads((m_t, a_t, z_n), None, sub, vi2, a.seed + 1 + i, ENS_STEPS, "ens"))
        print("ensemble head", i + 1, flush=True)
    with torch.no_grad():
        Mt, At = torch.from_numpy(m_t[ti2]), torch.from_numpy(a_t[ti2])
        P = torch.stack([h(torch.cat([Mt, nn.functional.one_hot(At, NA).float()], -1)) for h in ens])
        disagree = P.var(0).mean(-1).numpy()
        err = ((P.mean(0) - torch.from_numpy(z_n[ti2])) ** 2).mean(-1).numpy()
    corr = float(np.corrcoef(disagree, err)[0, 1])
    Vsee = dream_value_see(M, S, Vis, Xm[np.isin(Ef, tr_ep)], a.seed, BETA)
    row = {"tag": a.tag, "mem": a.mem, "data": a.data, "seed": a.seed, "vis_auc": vis_auc,
           "ens_disagree_err_corr": round(corr, 3), "d_ref": round(float(disagree.mean()), 5), "secs": round(time.time() - t0)}
    p = ck_path(a.tag, a.seed)
    torch.save({"mem": a.mem, "Vis": Vis.state_dict(), "Vsee": Vsee.state_dict(),
                "ens": [h.state_dict() for h in ens], "zdim": int(z_n.shape[1]),
                "d_ref": float(disagree.mean())}, p)
    row["ckpt"] = str(p)
    print(json.dumps(row), flush=True)
    with Path(a.out).open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


class SearchPlanner(hm.MemPlanner):
    def __init__(self, tag, seed=0):
        ck = torch.load(ck_path(tag, seed), map_location="cpu", weights_only=False)
        super().__init__(ck["mem"], seed)
        self.Vsee = mlp(MD, 4)
        self.Vsee.load_state_dict(ck["Vsee"])
        self.Vsee.eval()
        self.d_ref = ck["d_ref"]
        self.ens = []
        for sd in ck["ens"]:
            h = mlp(MD + NA, ck["zdim"])
            h.load_state_dict(sd)
            self.ens.append(h.eval())

    @torch.no_grad()
    def plan_v(self, k, depth, see=False, curious=0.0):
        if depth not in self.seqs:
            self.seqs[depth] = np.stack(np.meshgrid(*[np.arange(NA)] * depth, indexing="ij"), -1).reshape(-1, depth)
        seqs = self.seqs[depth]
        m = self.m.expand(len(seqs), -1)
        score = torch.zeros(len(seqs))
        if curious > 0:
            a0 = torch.from_numpy(seqs[:, 0])
            x = torch.cat([m, nn.functional.one_hot(a0, NA).float()], -1)
            score += curious * torch.stack([h(x) for h in self.ens]).var(0).mean(-1) / self.d_ref
        V = self.Vsee if see else self.V
        for j in range(depth):
            m, _ = self.M.imagine(m, torch.from_numpy(seqs[:, j]))
            score += GAMMA ** j * torch.sigmoid(self.S(m)[:, k])
        score += GAMMA ** depth * V(m)[:, k]
        return int(seqs[int(score.argmax()), 0])


PLAYERS = {"look2": (2, False, 0.0), "look3": (3, False, 0.0), "see2": (2, True, 0.0),
           "curious2": (2, False, KAPPA), "see_curious2": (2, True, KAPPA)}


def live(a):
    torch.set_num_threads(a.threads)
    sys.path.append(str(HEXAPUSH))
    from sim.generate import run_episode
    from sim.hexapush_sim import SIM_SPEC_VERSION, HexaPushSim, SimConfig
    from sim.safety_detector import apply_safety_shield_v1
    pl = SearchPlanner(a.tag, a.seed)
    res = {}
    for player in a.players:
        depth, see, cur = PLAYERS[player]
        rows = []
        for e in range(a.episodes):
            sim = HexaPushSim(SimConfig(max_steps=a.steps, spec=a.spec), seed=a.scene_seed * 100_000 + e)
            task = e % 8
            pl.reset()
            state = {"prev": NA}

            def pol(s, o, state=state):
                pl.observe(o, state["prev"])
                p = pl.plan_v(int(o["task_id"]) // 2, depth, see, cur)
                state["prev"] = apply_safety_shield_v1(p, o["safety_bits"])
                return p
            ep, reason = run_episode(sim, pol, task_id=task)
            sim.close()
            tc = task // 2
            cip = ep["gt_can_in_pusher"][:, tc]
            rel = hp.to_robot(ep["gt_cans_xy"][0, tc], ep["gt_robot_xy_yaw"][0])
            v0 = hp.in_view(rel, *ep["gt_head_pan_tilt_deg"][0], 0.0, 0.11)
            rows.append({"hit": bool(cip[1:].any()) and not cip[0], "vis0": bool(v0), "reason": reason,
                         "acts": np.bincount(ep["action_id"][:-1], minlength=NA)})
        acts = sum(r["acts"] for r in rows)
        res[player] = {"hit_rate": round(float(np.mean([r["hit"] for r in rows])), 3), "n": len(rows),
                       "hit_rate_vis0": round(float(np.mean([r["hit"] for r in rows if r["vis0"]])), 3),
                       "hit_rate_hidden0": round(float(np.mean([r["hit"] for r in rows if not r["vis0"]])), 3),
                       "wrong_can_in_goal": sum(r["reason"] == "wrong_can_in_goal" for r in rows),
                       "stop_share": round(float(acts[0] / acts.sum()), 3)}
        print(player, json.dumps(res[player]), flush=True)
    row = {"kind": "live", "sim": a.spec, "tag": a.tag, "steps": a.steps, "scene_seed": a.scene_seed,
           "players": res}
    with Path(a.live_out).open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "fit", "live"])
    ap.add_argument("--mem", default="mem_v4")
    ap.add_argument("--data", default="s1_babble_v4")
    ap.add_argument("--tag", default="search_v4")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--episodes", type=int, default=80)
    ap.add_argument("--max-steps", dest="steps", type=int, default=60)
    ap.add_argument("--scene-seed", type=int, default=7)
    ap.add_argument("--players", nargs="+", default=list(PLAYERS))
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", default=str(ROOT / "results" / "hexa_search.jsonl"))
    ap.add_argument("--live-out", default=str(ROOT / "results" / "hexa_search_live.jsonl"))
    ap.add_argument("--spec", default="sim_s1_v5", choices=["sim_s1_v4", "sim_s1_v5"])  # HexaPush sim version
    a = ap.parse_args()
    if a.cmd == "live":
        live(a)
    else:
        if a.limit is not None and a.limit < 200:                          # smoke
            global ENS_STEPS, VIS_STEPS, N_ENS
            ENS_STEPS, VIS_STEPS, N_ENS = 300, 300, 2
            hm.DREAM_ROUNDS, hm.DREAM_STEPS = 2, 20
        fit(a)


if __name__ == "__main__":
    main()
