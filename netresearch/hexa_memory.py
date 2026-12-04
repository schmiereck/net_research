"""HexaPush S2b-3 (PLAN_TRAINER section 10 "HexaPush"): a learned memory state instead of a single-frame latent.

S2b-2 showed: with the target can out of view the single-frame latent knows nothing about it, every action sequence
ties, and the planner stands still. Here the state is a recurrent memory, learned only from own babble experience by
predicting future perception in the latent (no image prediction, no map, no position labels in training):

    z_t           frozen perception latent (encoder from hexa_percept, standardized)
    m_t           = GRU(m_{t-1}, [z_t, a_{t-1}])                    memory, 256-d (a_{-1} = "none")
    F(m_t, a_t)   -> z^_{t+1}                                       what will I see after this action
    imagination   m^_{t+1} = GRU(m_t, [z^_{t+1}, a_t])               the memory runs on its own predictions
    loss          sum_j |z^_{t+j} - z_{t+j}|^2 over K imagined steps from every t (teacher-forced m_t), plus
                  |m^_{t+j} - sg(m_{t+j})|^2 (imagined memory stays where real memory would be)
    S(m)          can k in the pusher (4 logits; gt_can_in_pusher as the perceptual event, a label for S only)
    V(m)          in SLEEP: fitted value iteration on one-step dreams m' = imagine(m, a), as in S2b-2

Yardstick (never trained into the memory): a probe reads the positions of all 4 cans in the robot frame from the
frozen m_t and, as the memoryless control, from z_t alone. The decisive case: the can is out of view now but was in
view earlier in the episode. Live (local, shared simulation, shield as on the robot): the memory follows the real
frames and the executed actions; look<d> searches 13^d action sequences in imagination for the task's target can.

    python -m netresearch.jobs submit --module hexa_memory --workers 1 hexa_memory -- --data s1_babble_short10k_v3
    python -m netresearch.hexa_memory live --tag mem10k --episodes 80
"""
import argparse
import copy
import glob
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

from . import hexa_percept as hp
from .hexa_world import HEXAPUSH, auc, mlp

ROOT = Path(__file__).resolve().parents[1]
NA, GAMMA, MD = 13, 0.9, 256
HID, BATCH, LR, WD = 512, 64, 1e-3, 1e-2
STEPS, K_IMAG = 20000, 5
S_STEPS, PROBE_STEPS = 6000, 6000
DREAM_ROUNDS, DREAM_STEPS, DREAM_BATCH = 40, 300, 256


class Memory(nn.Module):
    def __init__(self, d=hp.LAT):
        super().__init__()
        self.cell = nn.GRUCell(d + NA + 1, MD)
        self.F = mlp(MD + NA, d)

    def update(self, m, z, a_prev):
        """a_prev: int tensor, NA means 'no previous action' (episode start)."""
        return self.cell(torch.cat([z, nn.functional.one_hot(a_prev, NA + 1).float()], -1), m)

    def predict(self, m, a):
        return self.F(torch.cat([m, nn.functional.one_hot(a, NA).float()], -1))

    def imagine(self, m, a):
        z = self.predict(m, a)
        return self.update(m, z, a), z

    def unroll(self, Z, A, L):
        """Z [B,T,d], A [B,T] (A[:, t] = action after frame t) -> M [B,T,MD] teacher-forced on the real frames."""
        B, T, _ = Z.shape
        m = torch.zeros(B, MD)
        out = []
        prev = torch.full((B,), NA, dtype=torch.long)
        for t in range(T):
            m = self.update(m, Z[:, t], prev)
            out.append(m)
            prev = A[:, t]
        return torch.stack(out, 1)


def load_seq(folder, E, limit=None):
    """Encode every episode file -> padded arrays: Z [N,T,d] f32, A [N,T], L [N], cip [N,T,4], pos [N,T,4,2],
    vis [N,T,4], task [N] (images are not kept)."""
    files = sorted(glob.glob(str(Path(folder) / "*.npz")))[:limit]
    eps = []
    with torch.no_grad():
        for i, f in enumerate(files):
            d = hp.load_one(f)
            z = E.latent(torch.from_numpy(d["fov"]), torch.from_numpy(d["per"]), torch.from_numpy(d["head"])).numpy()
            eps.append((z, d["act"], d["cip"], d["pos"][:, :4], d["vis"][:, :4], int(d["task"][0])))
            if (i + 1) % 1000 == 0:
                print("encoded", i + 1, flush=True)
    N, T = len(eps), max(len(e[0]) for e in eps)
    out = {"Z": np.zeros((N, T, hp.LAT), np.float32), "A": np.zeros((N, T), np.int64), "L": np.zeros(N, np.int64),
           "cip": np.zeros((N, T, 4), bool), "pos": np.zeros((N, T, 4, 2), np.float32), "vis": np.zeros((N, T, 4), bool),
           "task": np.zeros(N, np.int64)}
    for n, (z, a, c, p, v, task) in enumerate(eps):
        t = len(z)
        out["Z"][n, :t], out["A"][n, :t], out["L"][n] = z, a, t
        out["cip"][n, :t], out["pos"][n, :t], out["vis"][n, :t], out["task"][n] = c, p, v, task
    return out


def train_memory(D, tr, seed, steps):
    torch.manual_seed(seed)
    M = Memory()
    opt = torch.optim.Adam(M.parameters(), lr=LR)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps)
    Z, A, L = (torch.from_numpy(D[k]) for k in ("Z", "A", "L"))
    T = Z.shape[1]
    g = np.random.default_rng(seed)
    for k in range(steps):
        b = torch.from_numpy(tr[g.integers(0, len(tr), BATCH)])
        Zb, Ab, Lb = Z[b], A[b], L[b]
        Mb = M.unroll(Zb, Ab, T)
        lz, lm, n = 0.0, 0.0, 0
        t0 = int(g.integers(0, max(1, T - 1)))                    # one imagination start per batch, all sequences
        starts = range(t0, T - 1, 3)
        for t in starts:
            m = Mb[:, t]
            for j in range(1, K_IMAG + 1):
                if t + j >= T:
                    break
                m, zh = M.imagine(m, Ab[:, t + j - 1])
                valid = (Lb > t + j).float()[:, None]
                lz = lz + (((zh - Zb[:, t + j]) ** 2) * valid).sum() / (valid.sum() * zh.shape[1] + 1e-6)
                lm = lm + (((m - Mb[:, t + j].detach()) ** 2) * valid).sum() / (valid.sum() * MD + 1e-6)
                n += 1
        loss = (lz + lm) / max(n, 1)
        opt.zero_grad()
        loss.backward()
        nn.utils.clip_grad_norm_(M.parameters(), 1.0)
        opt.step()
        sched.step()
        if (k + 1) % 1000 == 0:
            print("memory update", k + 1, "z", round(float(lz) / max(n, 1), 4), "m", round(float(lm) / max(n, 1), 4),
                  flush=True)
    return M.eval()


@torch.no_grad()
def memories(M, D, idx):
    out = []
    for j in range(0, len(idx), 512):
        b = idx[j:j + 512]
        out.append(M.unroll(torch.from_numpy(D["Z"][b]), torch.from_numpy(D["A"][b]), D["Z"].shape[1]).numpy())
    return np.concatenate(out)


def flat(D, idx, X):
    """Frames of the episodes idx that exist (t < L) -> X [n, ...] flattened, plus (episode, t) arrays."""
    mask = np.arange(D["Z"].shape[1])[None] < D["L"][idx][:, None]
    return X[mask], mask


def fit_probe(X, Y, tr, va, seed):
    """MLP from X to the 4 can positions (robot frame), all cans, early stopping. Yardstick only."""
    torch.manual_seed(seed)
    R = mlp(X.shape[1], 8)
    opt = torch.optim.AdamW(R.parameters(), lr=LR, weight_decay=WD)
    Xt, Yt = torch.from_numpy(X), torch.from_numpy(Y.reshape(len(Y), 8).clip(-1.6, 1.6))
    g = np.random.default_rng(seed)
    best, state = float("inf"), None
    for k in range(PROBE_STEPS):
        i = torch.from_numpy(tr[g.integers(0, len(tr), 256)])
        loss = nn.functional.smooth_l1_loss(R(Xt[i]), Yt[i], beta=0.05)
        opt.zero_grad()
        loss.backward()
        opt.step()
        if (k + 1) % 250 == 0:
            with torch.no_grad():
                lv = nn.functional.smooth_l1_loss(R(Xt[va]), Yt[va], beta=0.05).item()
            if lv < best:
                best, state = lv, copy.deepcopy(R.state_dict())
    R.load_state_dict(state)
    return R.eval()


def fit_S(X, C, tr, va, seed):
    torch.manual_seed(seed)
    S = mlp(X.shape[1], 4)
    opt = torch.optim.AdamW(S.parameters(), lr=LR, weight_decay=WD)
    Xt, Ct = torch.from_numpy(X), torch.from_numpy(C.astype(np.float32))
    g = np.random.default_rng(seed)
    w, bce = torch.tensor(5.0), nn.functional.binary_cross_entropy_with_logits
    best, state = float("inf"), None
    for k in range(S_STEPS):
        i = torch.from_numpy(tr[g.integers(0, len(tr), 256)])
        loss = bce(S(Xt[i]), Ct[i], pos_weight=w)
        opt.zero_grad()
        loss.backward()
        opt.step()
        if (k + 1) % 250 == 0:
            with torch.no_grad():
                lv = bce(S(Xt[va]), Ct[va], pos_weight=w).item()
            if lv < best:
                best, state = lv, copy.deepcopy(S.state_dict())
    S.load_state_dict(state)
    return S.eval()


def dream_value(M, S, X, seed):
    torch.manual_seed(seed)
    V = mlp(MD, 4)
    Vt = copy.deepcopy(V).eval()
    opt = torch.optim.AdamW(V.parameters(), lr=LR, weight_decay=WD)
    Xt = torch.from_numpy(X)
    g = torch.Generator().manual_seed(seed)
    A = torch.arange(NA)
    for r in range(DREAM_ROUNDS):
        for _ in range(DREAM_STEPS):
            m = Xt[torch.randint(len(Xt), (DREAM_BATCH,), generator=g)]
            with torch.no_grad():
                mm, _ = M.imagine(m.repeat_interleave(NA, 0), A.repeat(len(m)))
                sp = torch.sigmoid(S(mm))
                tgt = (sp + GAMMA * (1 - sp) * Vt(mm)).view(len(m), NA, 4).max(1).values
            loss = ((V(m) - tgt) ** 2).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
        Vt.load_state_dict(V.state_dict())
        if (r + 1) % 10 == 0:
            print("dream round", r + 1, "loss", round(loss.item(), 5), flush=True)
    return V.eval()


def seen_before(vis):
    """vis [N,T,4] -> [N,T,4] bool: can was in view at some earlier frame of the episode."""
    c = np.cumsum(vis, 1)
    out = np.zeros_like(vis)
    out[:, 1:] = c[:, :-1] > 0
    return out


def ck_path(tag, seed):
    return hp.share_dir() / f"hexa_memory_{tag}_s{seed}.pt"


def fit(a):
    global S_STEPS, PROBE_STEPS, DREAM_ROUNDS, DREAM_STEPS
    torch.set_num_threads(a.threads)
    if a.steps < 1000:                                              # smoke run
        S_STEPS, PROBE_STEPS, DREAM_ROUNDS, DREAM_STEPS = 500, 500, 2, 20
    t0 = time.time()
    E = hp.Encoder()
    E.load_state_dict(torch.load(hp.enc_path(a.encoder, a.seed), map_location="cpu")["state_dict"])
    E.eval()
    D = load_seq(hp.share_dir() / a.data, E, a.limit)
    N = len(D["L"])
    cut = int(np.ceil(N * 0.9))
    tr_ep, te_ep = np.arange(cut), np.arange(cut, N)
    mask_tr = np.arange(D["Z"].shape[1])[None] < D["L"][tr_ep][:, None]
    mu = D["Z"][tr_ep][mask_tr].mean(0)
    sd = D["Z"][tr_ep][mask_tr].std(0) + 1e-3
    D["Z"] = ((D["Z"] - mu) / sd).astype(np.float32)
    print("episodes", N, "encoded", round(time.time() - t0), "s", flush=True)
    M = train_memory(D, tr_ep, a.seed, a.steps)
    va_ep, fit_ep = tr_ep[tr_ep % 10 == 3], tr_ep[tr_ep % 10 != 3]
    # flattened frames for heads and probes
    allm = memories(M, D, np.arange(N))
    T = D["Z"].shape[1]
    exist = np.arange(T)[None] < D["L"][:, None]
    epi = np.repeat(np.arange(N)[:, None], T, 1)
    Xm, Xz = allm[exist], D["Z"][exist]
    Ef = epi[exist]
    pos, vis, cip = D["pos"][exist], D["vis"][exist], D["cip"][exist]
    seen = seen_before(D["vis"])[exist]
    fi, vi, ti = (np.flatnonzero(np.isin(Ef, s)) for s in (fit_ep, va_ep, te_ep))
    S = fit_S(Xm, cip, fi, vi, a.seed)
    V = dream_value(M, S, Xm[np.isin(Ef, tr_ep)], a.seed)
    probe = {}
    for name, X in (("memory", Xm), ("frame", Xz)):
        R = fit_probe(X, pos, fi, vi, a.seed)
        with torch.no_grad():
            P = R(torch.from_numpy(X[ti])).numpy().reshape(-1, 4, 2)
        err = np.linalg.norm(P - pos[ti], axis=-1)
        r = {}
        for case, m in (("in_view", vis[ti]), ("out_seen_before", ~vis[ti] & seen[ti]),
                        ("out_never_seen", ~vis[ti] & ~seen[ti])):
            r[case] = {"median_cm": round(float(np.median(err[m])) * 100, 1), "n": int(m.sum())}
        probe[name] = r
    with torch.no_grad():
        st = torch.sigmoid(S(torch.from_numpy(Xm[ti]))).numpy()
        v = V(torch.from_numpy(Xm[ti])).numpy()
    # V: can k in the pusher within the next 10 frames of the same episode
    hit = np.zeros_like(D["cip"])
    for h in range(1, 11):
        hit[:, :-h] |= D["cip"][:, h:]
    hit = hit[exist][ti]
    free = ~cip[ti]
    # imagination check: predicted z vs copy over k steps, test episodes
    Zt, At = torch.from_numpy(D["Z"][te_ep]), torch.from_numpy(D["A"][te_ep])
    Mt = torch.from_numpy(allm[te_ep])
    Lt = D["L"][te_ep]
    imag = {}
    with torch.no_grad():
        for k in (1, 3, 5):
            ep_err, cp_err = [], []
            for t in range(0, T - k):
                ok = Lt > t + k
                if not ok.any():
                    continue
                m = Mt[ok, t]
                for j in range(k):
                    m, zh = M.imagine(m, At[ok, t + j])
                ep_err.append(((zh - Zt[ok, t + k]) ** 2).mean(-1).numpy())
                cp_err.append(((Zt[ok, t] - Zt[ok, t + k]) ** 2).mean(-1).numpy())
            e, c = np.concatenate(ep_err), np.concatenate(cp_err)
            imag[k] = {"pred_mse": round(float(e.mean()), 4), "copy_mse": round(float(c.mean()), 4),
                       "pred_beats_copy": round(float((e < c).mean()), 3)}
    row = {"tag": a.tag, "data": a.data, "encoder": a.encoder, "seed": a.seed, "steps": a.steps, "n_episodes": N,
           "probe": probe, "imagination": imag,
           "S": {"auc": auc(st.ravel(), cip[ti].ravel())},
           "V": {"auc_hit10": auc(v[free], hit[free]), "mean_hit": round(float(v[free][hit[free]].mean()), 3),
                 "mean_nohit": round(float(v[free][~hit[free]].mean()), 3)},
           "secs": round(time.time() - t0)}
    p = ck_path(a.tag, a.seed)
    torch.save({"M": M.state_dict(), "S": S.state_dict(), "V": V.state_dict(), "mu": mu, "sd": sd,
                "encoder": a.encoder, "data": a.data}, p)
    row["ckpt"] = str(p)
    print(json.dumps(row), flush=True)
    with Path(a.out).open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


class MemPlanner:
    """Keeps the memory over one episode; act(obs) -> proposed action (the caller applies the shield)."""

    def __init__(self, tag, seed=0):
        ck = torch.load(ck_path(tag, seed), map_location="cpu", weights_only=False)
        self.E = hp.Encoder()
        self.E.load_state_dict(torch.load(hp.enc_path(ck["encoder"], seed), map_location="cpu")["state_dict"])
        self.E.eval()
        self.mu, self.sd = torch.from_numpy(ck["mu"]), torch.from_numpy(ck["sd"])
        self.M, self.S, self.V = Memory(), mlp(MD, 4), mlp(MD, 4)
        for m, k in ((self.M, "M"), (self.S, "S"), (self.V, "V")):
            m.load_state_dict(ck[k])
            m.eval()
        self.seqs = {}
        self.reset()

    def reset(self):
        self.m, self.prev = torch.zeros(1, MD), NA

    @torch.no_grad()
    def observe(self, obs, executed_prev):
        head = torch.tensor([[obs["head_pan_deg"], obs["head_tilt_deg"]]], dtype=torch.float32)
        h = self.E.latent(torch.from_numpy(obs["fovea_rgb"][None]), torch.from_numpy(obs["periph_rgb"][None]), head)
        z = (h - self.mu) / self.sd
        self.m = self.M.update(self.m, z, torch.tensor([executed_prev]))

    @torch.no_grad()
    def plan(self, k, depth):
        if depth not in self.seqs:
            self.seqs[depth] = np.stack(np.meshgrid(*[np.arange(NA)] * depth, indexing="ij"), -1).reshape(-1, depth)
        seqs = self.seqs[depth]
        m = self.m.expand(len(seqs), -1)
        score = torch.zeros(len(seqs))
        for j in range(depth):
            m, _ = self.M.imagine(m, torch.from_numpy(seqs[:, j]))
            score += GAMMA ** j * torch.sigmoid(self.S(m)[:, k])
        score += GAMMA ** depth * self.V(m)[:, k]
        return int(seqs[int(score.argmax()), 0])


def live(a):
    torch.set_num_threads(a.threads)
    sys.path.append(str(HEXAPUSH))
    from sim.generate import run_episode
    from sim.hexapush_sim import HexaPushSim, SimConfig
    from sim.policies import Babble
    from sim.safety_detector import apply_safety_shield_v1
    pl = MemPlanner(a.tag, a.seed)
    res = {}
    for player in a.players:
        rows, first = [], []
        for e in range(a.episodes):
            sim = HexaPushSim(SimConfig(max_steps=a.steps, spec=a.spec), seed=a.scene_seed * 100_000 + e)
            task = e % 8
            if player == "babble":
                pol = Babble(np.random.default_rng(e))
            else:
                depth = int(player[4:])
                pl.reset()
                state = {"prev": NA}

                def pol(s, o, depth=depth, state=state):
                    pl.observe(o, state["prev"])
                    p = pl.plan(int(o["task_id"]) // 2, depth)
                    state["prev"] = apply_safety_shield_v1(p, o["safety_bits"])
                    return p
            ep, reason = run_episode(sim, pol, task_id=task)
            sim.close()
            tc = task // 2
            cip = ep["gt_can_in_pusher"][:, tc]
            rel = hp.to_robot(ep["gt_cans_xy"][0, tc], ep["gt_robot_xy_yaw"][0])
            v0 = hp.in_view(rel, *ep["gt_head_pan_tilt_deg"][0], 0.0, 0.11)
            hit = bool(cip[1:].any()) and not cip[0]
            if hit:
                first.append(int(np.argmax(cip[1:])) + 1)
            acts = np.bincount(ep["action_id"][:-1], minlength=NA)
            rows.append({"hit": hit, "vis0": bool(v0), "acts": acts})
        hv = [r["hit"] for r in rows if r["vis0"]]
        hn = [r["hit"] for r in rows if not r["vis0"]]
        acts = sum(r["acts"] for r in rows)
        res[player] = {"hit_rate": round(float(np.mean([r["hit"] for r in rows])), 3), "n": len(rows),
                       "hit_rate_vis0": round(float(np.mean(hv)), 3) if hv else None, "n_vis0": len(hv),
                       "hit_rate_hidden0": round(float(np.mean(hn)), 3) if hn else None,
                       "median_steps": float(np.median(first)) if first else None,
                       "action_share": [round(float(x), 3) for x in acts / acts.sum()]}
        print(player, json.dumps(res[player]), flush=True)
    row = {"kind": "live", "sim": a.spec, "tag": a.tag, "seed": a.seed, "steps": a.steps, "scene_seed": a.scene_seed, "players": res}
    with Path(a.live_out).open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "fit", "live"])
    ap.add_argument("--data", default="s1_babble_short10k_v3")
    ap.add_argument("--encoder", default="short_aug")
    ap.add_argument("--tag", default="mem10k")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--steps", type=int, default=STEPS)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--episodes", type=int, default=80)
    ap.add_argument("--max-steps", dest="steps_live", type=int, default=60)
    ap.add_argument("--scene-seed", type=int, default=7)
    ap.add_argument("--players", nargs="+", default=["look2", "look1", "babble"])
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", default=str(ROOT / "results" / "hexa_memory.jsonl"))
    ap.add_argument("--live-out", default=str(ROOT / "results" / "hexa_memory_live.jsonl"))
    ap.add_argument("--spec", default="sim_s1_v5", choices=["sim_s1_v4", "sim_s1_v5"])  # HexaPush sim version
    a = ap.parse_args()
    if a.cmd == "live":
        a.steps = a.steps_live
        live(a)
    else:
        fit(a)


if __name__ == "__main__":
    main()
