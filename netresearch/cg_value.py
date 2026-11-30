"""G2 (PLAN_TRAINER, Phase F on Capture-Go): a value net learned only from the outcomes of real games.

    python -m netresearch.cg_value run [--seeds 0 1] [--games 6000] [--play 300] [--workers 4]

Base net: layer_s start net 0 on `capturego_num_rand`, frozen (G0); latent h at the own turn. From real games
(own policy mixed as in G0: expert depth 3, with prob. cg_latent.EPS a random legal move; random opponent) the
system learns, all on the standardized latent and only from what it observes in these games:
    V(h)        -> the game's final outcome (+1 / 0 / -1, Monte Carlo: every own turn of a game gets its result)
    P(h, a, b)  -> h' one round ahead (G1, unrolled)
    C(h, a)     -> prob. that own move a captures (the game ends with a win)
    O(h, a)     -> the opponent's answer b (softmax over the 25 points)
    E(h, a, b)  -> prob. that the opponent's answer b captures (the game ends with a loss)
No expert labels and no search enter the models (the games themselves were played by the mixed policy above).

Checks on positions of held-out games (random opponent; depth-1 opponent as another distribution):
    value   V against the outcome (AUC win vs. no win) and against the alpha-beta value of the position
            (negamax depth 3, own side to move; +-1 for a forced capture, else tanh(eval / 2); Spearman)
    dream   V on the PREDICTED latent P(h_t, a, b) against V on the true h_t+1 (Pearson), and the outcome AUC of each
    play    mean return of players against the random and the depth-1 opponent (`--play` games each):
              wake    the frozen net, argmax over the legal points
              look    one round of look-ahead IN THE LATENT: for every legal a,
                      Q(a) = C + (1 - C) * sum_b O(b) * [E * (-1) + (1 - E) * V(P(h, a, b))]
              look_true  the same, but V on the TRUE next latent (the frozen net run on the real board after a, b
                         from its current state): what a perfect P would give
              look_rules  the same with C, E and O from the rules (O: the random opponent's rule: a capture if
                          there is one, else a uniform legal point) and V on the predicted latent: how far V carries
                          with ideal tactics models
              value0  V alone without look-ahead is not a player; random (legal) and the expert as references
G2b (after G2, 2026-11-30): --eps sets the own policy's random share (outcome targets less noisy at small eps);
--val > 0 holds out that share of the training games and keeps the models at their best validation loss (checked
every EVAL_EVERY steps), with AdamW weight decay WD (against the memorizing seen in G2).
G2c (2026-11-30): --tactics trains several variants of the tactics models C / E on the same data and P:
    pair      as G2 / G2b: C(h, a), E(h, a, b) one output for the given move(s)
    bal       pair, with the rare positive class weighted up in the loss (pos_weight = negatives / positives)
    map       a map head: C(h) -> 25 logits (one per point; only the played point's entry is trained),
              E(h, a) -> 25 logits over the answers b, O(h, a) as before
    map_bal   map with the class weighting
Tactics checks on the test positions: C picks a capturing point where a capture is available (argmax over the
empty points), E picks a capturing answer where the opponent can capture after the played a (argmax over the
empty points).
"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

from . import cg_latent as cl
from . import cg_world as cw
from .tasks.games.capturego import (EXPERT_DEPTH, WIN, N, CaptureGoNum, CaptureGoNumRand, best_move, legal,
                                    negamax, play)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "cg_value.jsonl"
STEPS, BATCH, LR, HID = 3000, 256, 1e-3, 512
WD, EVAL_EVERY = 1e-2, 250
P_GAMES = 8000
NP = N * N


# ------------------------------------------------------------------------------------------------- games
def games(n, seed, cls):
    """Per game: images and boards at the own turns, own moves a, opponent answers b (-1: the game ended after a),
    end flags, outcome."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        g = cls(np.random.default_rng(rng.integers(1 << 31)))
        g.reset()
        obs, lab, A, B, cap_a, cap_b = [], [], [], [], [], []
        ret = 0.0
        for _ in range(g.max_steps):
            obs.append(g.render())
            lab.append(cl.labels(g.me, g.op))
            p = int(rng.choice(legal(g.me, g.op))) if rng.random() < cl.EPS else best_move(g.me, g.op, EXPERT_DEPTH)
            me0, op0 = g.me, g.op
            r, done = g.step(g.actions[p])
            ret += r
            own_cap = done and r > 0 and play(me0, op0, p)[2]
            newop = g.op & ~op0
            b = int(newop.bit_length() - 1) if newop else -1
            A.append(p); B.append(b); cap_a.append(int(bool(own_cap))); cap_b.append(int(done and r < 0 and b >= 0))
            if done:
                break
        out.append({"obs": np.stack(obs), "lab": lab, "a": np.array(A), "b": np.array(B), "cap_a": np.array(cap_a),
                    "cap_b": np.array(cap_b), "ret": ret})
    return out


def search_value(board):
    me = sum(1 << p for p in range(NP) if board[p] == 1)
    op = sum(1 << p for p in range(NP) if board[p] == 2)
    v = negamax(me, op, EXPERT_DEPTH, -WIN - 200, WIN + 200)
    return 1.0 if v >= WIN else -1.0 if v <= -WIN else float(np.tanh(v / 2))


# ------------------------------------------------------------------------------------------------- models
def mlp(n_in, n_out):
    return nn.Sequential(nn.Linear(n_in, HID), nn.GELU(), nn.Linear(HID, HID), nn.GELU(), nn.Linear(HID, n_out))


OH = torch.eye(NP)


class Models(nn.Module):
    def __init__(self, d, tactics="pair", pw_c=1.0, pw_e=1.0):
        super().__init__()
        self.map = tactics.startswith("map")
        self.V, self.O = mlp(d, 1), mlp(d + NP, NP)
        self.C = mlp(d, NP) if self.map else mlp(d + NP, 1)
        self.E = mlp(d + NP, NP) if self.map else mlp(d + 2 * NP, 1)
        self.register_buffer("pw_c", torch.tensor(float(pw_c)))
        self.register_buffer("pw_e", torch.tensor(float(pw_e)))

    def v(self, z):
        return torch.tanh(self.V(z))[:, 0]

    def c(self, z, a):
        if self.map:
            return self.C(z).gather(1, a[:, None])[:, 0]
        return self.C(torch.cat([z, OH[a]], -1))[:, 0]

    def o(self, z, a):
        return self.O(torch.cat([z, OH[a]], -1))

    def e(self, z, a, b):
        if self.map:
            return self.E(torch.cat([z, OH[a]], -1)).gather(1, b[:, None])[:, 0]
        return self.E(torch.cat([z, OH[a], OH[b]], -1))[:, 0]


def losses(Mo, Z, tr, i, j):
    bce = nn.functional.binary_cross_entropy_with_logits
    zi, zj = Z[i], Z[tr["zi_b"][j]]
    return (((Mo.v(zi) - tr["ret"][i]) ** 2).mean() + bce(Mo.c(zi, tr["a"][i]), tr["cap_a"][i], pos_weight=Mo.pw_c),
            nn.functional.cross_entropy(Mo.o(zj, tr["a_b"][j]), tr["b"][j])
            + bce(Mo.e(zj, tr["a_b"][j], tr["b"][j]), tr["cap_b"][j], pos_weight=Mo.pw_e))


def fit(Mo, Z, tr, steps, seed, val=None):
    """tr: dict of training arrays (all from real games). val = (Z, tr) of held-out games: keep the best state."""
    import copy
    g = torch.Generator().manual_seed(seed)
    opt = torch.optim.AdamW(Mo.parameters(), lr=LR, weight_decay=WD if val is not None else 0.0)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps)
    n, nb = len(Z), len(tr["zi_b"])
    best, best_state, best_step = float("inf"), None, 0
    for k in range(steps):
        i = torch.randint(n, (BATCH,), generator=g)
        j = torch.randint(nb, (BATCH,), generator=g)
        loss = sum(losses(Mo, Z, tr, i, j))
        opt.zero_grad()
        loss.backward()
        opt.step()
        sched.step()
        if val is not None and ((k + 1) % EVAL_EVERY == 0 or k + 1 == steps):
            Mo.eval()
            with torch.no_grad():
                Zv, tv = val
                lv = sum(losses(Mo, Zv, tv, torch.arange(len(Zv)), torch.arange(len(tv["zi_b"])))).item()
            Mo.train()
            if lv < best:
                best, best_state, best_step = lv, copy.deepcopy(Mo.state_dict()), k + 1
    if best_state is not None:
        Mo.load_state_dict(best_state)
    return best_step


def flat(gs, H, mu, sd):
    Z = torch.from_numpy(((H - mu) / sd).astype(np.float32))
    a = np.concatenate([g["a"] for g in gs]); b = np.concatenate([g["b"] for g in gs])
    ret = np.concatenate([np.full(len(g["a"]), g["ret"]) for g in gs])
    has_b = b >= 0
    t = {"a": torch.from_numpy(a), "cap_a": torch.from_numpy(np.concatenate([g["cap_a"] for g in gs])).float(),
         "ret": torch.from_numpy(ret).float(), "zi_b": torch.from_numpy(np.flatnonzero(has_b)),
         "a_b": torch.from_numpy(a[has_b]), "b": torch.from_numpy(b[has_b]),
         "cap_b": torch.from_numpy(np.concatenate([g["cap_b"] for g in gs])[has_b]).float()}
    return Z, t


def to_rounds(gs, H):
    """G1 format for P: consecutive own turns within a game (the last turn has no successor)."""
    out, i = [], 0
    for g in gs:
        n = len(g["obs"])
        out.append((H[i:i + n], None, g["a"][:n - 1], g["b"][:n - 1]))
        i += n
    return out


def auc(s, y):
    return cl.auc(np.asarray(s), np.asarray(y).astype(int))


def spearman(x, y):
    rx, ry = np.argsort(np.argsort(x)), np.argsort(np.argsort(y))
    return float(np.corrcoef(rx, ry)[0, 1])


# ------------------------------------------------------------------------------------------------- checks
@torch.no_grad()
def check_tactics(Mo, gs, H, mu, sd):
    """C / E choose a capturing point where one exists (test positions)."""
    from .tasks.games.capturego import BITS, atari_points
    Z = torch.from_numpy(((H - mu) / sd).astype(np.float32))
    hc = nc = he = ne = 0
    i = 0
    for g in gs:
        for t, l in enumerate(g["lab"]):
            b = l["board"]
            me = sum(1 << p for p in range(NP) if b[p] == 1)
            op = sum(1 << p for p in range(NP) if b[p] == 2)
            emp = [p for p in range(NP) if b[p] == 0]
            z = Z[i + t:i + t + 1]
            cap = atari_points(me, op)
            if cap:
                cc = Mo.c(z.expand(len(emp), -1), torch.tensor(emp))
                hc += bool(cap & BITS[emp[int(cc.argmax())]])
                nc += 1
            a = int(g["a"][t])
            res = play(me, op, a)
            if res is not None and not res[2]:
                me1, op1, _ = res
                capb = atari_points(op1, me1)
                if capb:
                    emp1 = [p for p in emp if p != a]
                    ee = Mo.e(z.expand(len(emp1), -1), torch.full((len(emp1),), a), torch.tensor(emp1))
                    he += bool(capb & BITS[emp1[int(ee.argmax())]])
                    ne += 1
        i += len(g["lab"])
    return {"c_pick": round(hc / max(nc, 1), 4), "n_c": nc, "e_pick": round(he / max(ne, 1), 4), "n_e": ne}


@torch.no_grad()
def check_value(Mo, P, gs, H, mu, sd, n_search=1500):
    Z = torch.from_numpy(((H - mu) / sd).astype(np.float32))
    v = Mo.v(Z).numpy()
    win = np.concatenate([np.full(len(g["a"]), g["ret"] > 0) for g in gs])
    boards = [l["board"] for g in gs for l in g["lab"]]
    idx = np.random.default_rng(0).choice(len(boards), min(n_search, len(boards)), replace=False)
    sv = np.array([search_value(boards[i]) for i in idx])
    r = {"n": int(len(v)), "auc_win": round(auc(v, win), 4), "spearman_search": round(spearman(v[idx], sv), 4),
         "auc_search_win": round(auc(sv, win[idx]), 4)}
    # dream: V on P(h_t, a, b) vs V on the true h_t+1 (all rounds with a successor)
    zp, zt, w = [], [], []
    i = 0
    for g in gs:
        n = len(g["obs"])
        for t in range(n - 1):
            zp.append(P(Z[i + t:i + t + 1], torch.tensor([g["a"][t]]), torch.tensor([g["b"][t]]))[0])
            zt.append(Z[i + t + 1]); w.append(g["ret"] > 0)
        i += n
    vp, vt = Mo.v(torch.stack(zp)).numpy(), Mo.v(torch.stack(zt)).numpy()
    r.update({"n_dream": len(vp), "pearson_pred_true": round(float(np.corrcoef(vp, vt)[0, 1]), 4),
              "auc_win_pred": round(auc(vp, w), 4), "auc_win_true": round(auc(vt, w), 4)})
    return r


@torch.no_grad()
def play_games(kind, m, Mo, P, mu, sd, cls, n, seed):
    """Mean return, win / loss rate of a player against the opponent of cls."""
    rng = np.random.default_rng(seed)
    mu_t, sd_t = torch.from_numpy(mu.astype(np.float32)), torch.from_numpy(sd.astype(np.float32))
    rets = []
    for _ in range(n):
        g = cls(np.random.default_rng(rng.integers(1 << 31)))
        g.reset()
        st = m.init_state(1)
        ret = 0.0
        for _ in range(g.max_steps):
            lg = legal(g.me, g.op)
            cap = []
            hook = cl.latent_layer(m).register_forward_hook(lambda mod, i, o: cap.append(i[0]))
            logits, st_new = m(torch.from_numpy(g.render()[None]), st)
            hook.remove()
            z = (cap[0] - mu_t) / sd_t
            if kind == "random":
                p = int(rng.choice(lg))
            elif kind == "expert":
                p = best_move(g.me, g.op, EXPERT_DEPTH)
            elif kind == "wake":
                p = lg[int(logits[0, [cl.CaptureGoNum.actions[q] for q in lg]].argmax())]
            else:
                A = torch.tensor(lg)
                za = z.expand(len(lg), -1)
                c = torch.sigmoid(Mo.c(za, A))
                ob = torch.softmax(Mo.o(za, A), -1)                         # [nA, 25]
                zab = z.expand(len(lg) * NP, -1)
                Aab, Bab = A.repeat_interleave(NP), torch.arange(NP).repeat(len(lg))
                e = torch.sigmoid(Mo.e(zab, Aab, Bab)).view(len(lg), NP)
                if kind == "look_rules":
                    c, ob, e = torch.zeros(len(lg)), torch.zeros(len(lg), NP), torch.zeros(len(lg), NP)
                    for ia, a in enumerate(lg):
                        me1, op1, ca = play(g.me, g.op, a)
                        c[ia] = float(ca)
                        bs = [b for b in range(NP) if play(op1, me1, b) is not None]
                        capb = [b for b in bs if play(op1, me1, b)[2]]
                        for b in (capb[:1] or bs):
                            ob[ia, b] = 1.0 / len(capb[:1] or bs)
                        for b in capb:
                            e[ia, b] = 1.0
                if kind in ("look", "look_rules"):
                    vn = Mo.v(P(zab, Aab, Bab)).view(len(lg), NP)
                else:                                                       # look_true
                    vn = torch.zeros(len(lg), NP)
                    for ia, a in enumerate(lg):
                        me1, op1, _ = play(g.me, g.op, a)
                        bs = [b for b in range(NP) if play(op1, me1, b) is not None]
                        if not bs:
                            continue
                        imgs = []
                        for b in bs:
                            op2, me2, _ = play(op1, me1, b)
                            g2 = cls.__new__(cls); g2.me, g2.op = me2, op2
                            imgs.append(cls.render(g2))
                        sb = tuple(s.expand(len(bs), *s.shape[1:]).contiguous() for s in st_new)
                        cap.clear()
                        hook = cl.latent_layer(m).register_forward_hook(lambda mod, i, o: cap.append(i[0]))
                        m(torch.from_numpy(np.stack(imgs)), sb)
                        hook.remove()
                        vn[ia, bs] = Mo.v((cap[0] - mu_t) / sd_t)
                q = c + (1 - c) * (ob * (-e + (1 - e) * vn)).sum(-1)
                p = lg[int(q.argmax())]
            st = st_new
            r, done = g.step(g.actions[p])
            ret += r
            if done:
                break
        rets.append(ret)
    rets = np.array(rets)
    return {"ret": round(float(rets.mean()), 4), "win": round(float((rets > 0).mean()), 4),
            "loss": round(float((rets < 0).mean()), 4), "n": n}


# ------------------------------------------------------------------------------------------------- run
def job(a):
    seed, n_games, n_play, ckpt_dir, threads, steps, eps, val, players, tactics = a
    cl.EPS = eps
    torch.set_num_threads(threads)
    torch.manual_seed(seed)
    from .train import load_checkpoint
    m = load_checkpoint("layer_s", cl.TASK, 0, path=Path(ckpt_dir) / cl.TASK / "layer_s_s0.pt")
    D = {"train": games(n_games, 9000, CaptureGoNumRand), "rand": games(n_games // 6, 9001, CaptureGoNumRand),
         "mid": games(n_games // 6, 9002, CaptureGoNum)}
    H = {k: cl.latents(m, [(g["obs"], g["lab"]) for g in v]) for k, v in D.items()}
    mu, sd = H["train"].mean(0), H["train"].std(0) + 1e-6
    # P (G1, unrolled) from the training rounds
    n_p = sum(len(g["obs"]) for g in D["train"][:P_GAMES])                  # P from the first P_GAMES games (memory)
    Hs, A, B, M = cw.windows(to_rounds(D["train"][:P_GAMES], H["train"][:n_p]), cw.UNROLL)
    Zw = (Hs - torch.from_numpy(mu.astype(np.float32))) / torch.from_numpy(sd.astype(np.float32))
    P = cw.Pred(Zw.shape[-1])
    cw.train(P, Zw, A, B, M, cw.UNROLL, cw.STEPS, seed)
    P.eval()
    n_val = int(round(val * n_games))
    n_tr = n_games - n_val
    n_pos = sum(len(g["obs"]) for g in D["train"][:n_tr])
    Z, tr = flat(D["train"][:n_tr], H["train"][:n_pos], mu, sd)
    vset = flat(D["train"][n_tr:], H["train"][n_pos:], mu, sd) if n_val else None
    pc, pe = float(tr["cap_a"].mean()), float(tr["cap_b"].mean())
    rows = []
    for tv in tactics:
        bal = tv.endswith("bal")
        Mo = Models(Z.shape[1], tv, (1 - pc) / pc if bal else 1.0, (1 - pe) / pe if bal else 1.0)
        best_step = fit(Mo, Z, tr, steps, seed, vset)
        Mo.eval()
        res = {"seed": seed, "tactics": tv, "games": n_games, "steps": steps, "eps": cl.EPS, "val": val,
               "best_step": best_step, "wd": WD if n_val else 0.0,
               "train_win": round(float(np.mean([g["ret"] > 0 for g in D["train"]])), 4),
               "train_loss": round(float(np.mean([g["ret"] < 0 for g in D["train"]])), 4)}
        for t in ("rand", "mid"):
            res["value_" + t] = check_value(Mo, P, D[t], H[t], mu, sd)
            res["tactics_" + t] = check_tactics(Mo, D[t], H[t], mu, sd)
        pl = players if tv == tactics[0] else [k for k in players if k not in ("random", "wake", "expert")]
        for t, cls in (("rand", CaptureGoNumRand), ("mid", CaptureGoNum)):
            res["play_" + t] = {k: play_games(k, m, Mo, P, mu, sd, cls, n_play, 500 + seed) for k in pl}
        rows.append(res)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--ckpt-dir", default=str(cl.SHARE_CK))
    ap.add_argument("--seeds", nargs="+", type=int, default=[0, 1])
    ap.add_argument("--games", type=int, default=6000)
    ap.add_argument("--play", type=int, default=300)
    ap.add_argument("--steps", type=int, default=STEPS)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--eps", nargs="+", type=float, default=[0.4])
    ap.add_argument("--val", type=float, default=0.0)
    ap.add_argument("--players", nargs="+", default=["random", "wake", "look", "look_true", "expert"])
    ap.add_argument("--tactics", nargs="+", default=["pair"])
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    jobs = [(s, a.games, a.play, a.ckpt_dir, a.threads, a.steps, e, a.val, a.players, a.tactics)
            for e in a.eps for s in a.seeds]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(a.workers) as ex:
        for rows in ex.map(job, jobs):
            for r in rows:
                with out.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(r) + "\n")
                print(json.dumps(r), flush=True)


if __name__ == "__main__":
    main()
