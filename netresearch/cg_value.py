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
K-B (ProveNet coupling, PLAN_TRAINER section 10, 2026-12-01): players with a proved ProveNet tactics oracle on the
discrete port (me, op) -> (legal, cap, reply_cap[25]) (SPEC results/provenet/SPEC.md), in place of C, E and O:
    look_kb     the oracle on the TRUE board: Q(a) = 1 if a captures; -1 if the opponent can capture after a (the
                random opponent takes a capture); else the mean of V(P(h, a, b)) over the empty points b after a
    look_kbnet  the same, but the board is the one READ from the latent (linear reader per point, fitted on the
                training positions, lambda on the validation games): our perception writes the code. A move the
                read board calls legal but the true board does not is rejected: the game counts as lost (`illegal`)
    look_kbsafe K-B with an uncertain reader (2026-12-02): the board read as in look_kbnet, plus a 25-bit mask
                `uncertain` of the points whose reader margin (best minus second class score) is below tau; only
                moves in legal & ~uncertain that are also legal with the uncertain points read as the opponent's
                (pessimistic) and as empty (optimistic) are considered (ProveNet's proposal: legal & ~uncertain
                alone lets suicides through when only a neighbour is misread; if none is left, legal). tau is
                fixed on the validation positions: the smallest margin that flags UNC_COVER of the misread points
    look_kbpess K-B v2 (2026-12-02): as look_kbsafe, and the tactics pessimistic over the PESS_K least certain points
                U' of the uncertain mask (the others count as read), exact over all 3^|U'| completions sigma:
                cap_certain = moves that capture in every completion (= cap(me & ~U', op & ~U') & ~U', checked
                against the enumeration); reply_cap_any[a] = union over the completions in which a is legal and does
                not capture of the opponent's capturing answers (groups of or through uncertain points included).
                Q(a) = 1 if a in cap_certain, -1 if reply_cap_any[a], else the mean of V(P(h, a, b)) as before
    look_kbprob K-B v3 (2026-12-02): as look_kbpess, but the completions sigma of U' are WEIGHTED by the reader:
                p(sigma) = prod_q softmax(S_q / T)[sigma_q] (T fitted on the validation positions by likelihood),
                renormalized over U'. Per move a: P_cap = p(a captures), P_rep = p(a legal, no capture, the
                opponent can capture), P_ill = p(a illegal); Q(a) = P_cap - P_rep - P_ill + (1 - P_cap - P_rep -
                P_ill) * mean V(P(h, a, b)). Ties thus resolve by V too
K-B v4 (2026-12-02), --reader mix: the board reader (and tau, T) is fitted on the training positions PLUS the first
    READER_MID_TRAIN of the games against the depth-1 opponent (data set "mid": the data policy against CaptureGoNum,
    board labels from the simulator, not the evaluation games); lambda, tau and T on the held-out positions of both
    (the last rand-training games and the remaining mid games). The row field reader_mid reports the board reading
    of the plain and the mix reader on the held-out mid positions
K1 (2026-12-02), player look_kbwrite: the board code is WRITTEN by our net instead of read off it: a copy of the
    frozen net plus a write head (latent -> 25 x 3 logits) is trained end to end on the board labels of the same
    positions as the mix reader of K-B v4 (training positions + 80 % of mid), WRITER_EPOCHS epochs, the epoch with the
    best board accuracy on the held-out positions kept. The copy runs alongside the original net in play (own
    recurrent state); the original net keeps feeding P and V. Otherwise as look_kbnet (row field writer)
The oracle here is computed with our rules exactly as in scripts/provenet_batch.py; every board it is asked about is
kept (row field kb_queries, unique (me, op)) so that ProveNet can check its kernel bit-exact on exactly these boards:
if it agrees everywhere, the games with the kernel would have been the same.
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
from .tasks.games.capturego import (EXPERT_DEPTH, WIN, N, CaptureGoNum, CaptureGoNumRand, atari_points, best_move, legal,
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


def kb_oracle(me, op, log=None):
    """K-B port: (legal mask, capturing-move mask, reply_cap[25]) of `me` to move; as scripts/provenet_batch.py."""
    if log is not None:
        log.add((int(me), int(op)))
    lg = legal(me, op)
    lmask = sum(1 << p for p in lg)
    rep = []
    for a in range(NP):
        r = play(me, op, a) if (lmask >> a) & 1 else None
        rep.append(0 if r is None or r[2] else atari_points(r[1], r[0]))
    return lmask, atari_points(me, op), rep


UNC_COVER = 0.99
WRITER_EPOCHS, WRITER_LR, WRITER_BATCH = 6, 1e-3, 64


def writer_logits(w, head, x, st):
    """One step of the writer net: -> (board logits [B, 25, 3], new state)."""
    cap = []
    hook = cl.latent_layer(w).register_forward_hook(lambda mod, i, o: cap.append(i[0]))
    _, st = w(x, st)
    hook.remove()
    return head(cap[0]).view(-1, NP, 3), st


def writer_eval(w, head, gs):
    with torch.no_grad():
        ok_p = ok_b = n = 0
        for b0 in range(0, len(gs), 256):
            ch = gs[b0:b0 + 256]
            T = max(len(g["obs"]) for g in ch)
            st = w.init_state(len(ch))
            hit = np.ones((len(ch), T), bool)
            for t in range(T):
                x = torch.from_numpy(np.stack([g["obs"][min(t, len(g["obs"]) - 1)] for g in ch]))
                lg, st = writer_logits(w, head, x, st)
                pv = lg.argmax(-1).numpy()
                for j, g in enumerate(ch):
                    if t < len(g["obs"]):
                        eq = pv[j] == g["lab"][t]["board"]
                        ok_p += int(eq.sum()); ok_b += int(eq.all()); n += 1
        return ok_p / (n * NP), ok_b / n


def train_writer(m, gtr, gval, seed):
    """K1: copy of m + write head, trained end to end on the board labels; best epoch by held-out board accuracy."""
    import copy
    torch.manual_seed(seed)
    w = copy.deepcopy(m)
    w.train()
    head = nn.Linear(cl.latent_layer(m).in_features, NP * 3)
    opt = torch.optim.Adam(list(w.parameters()) + list(head.parameters()), lr=WRITER_LR)
    rng = np.random.default_rng(seed)
    best, best_state, hist = -1.0, None, []
    for ep in range(WRITER_EPOCHS):
        order = rng.permutation(len(gtr))
        for b0 in range(0, len(order), WRITER_BATCH):
            ch = [gtr[i] for i in order[b0:b0 + WRITER_BATCH]]
            T = max(len(g["obs"]) for g in ch)
            st = w.init_state(len(ch))
            loss, cnt = 0.0, 0
            for t in range(T):
                x = torch.from_numpy(np.stack([g["obs"][min(t, len(g["obs"]) - 1)] for g in ch]))
                lg, st = writer_logits(w, head, x, st)
                live = [j for j, g in enumerate(ch) if t < len(g["obs"])]
                y = torch.from_numpy(np.stack([ch[j]["lab"][t]["board"] for j in live])).long()
                loss = loss + nn.functional.cross_entropy(lg[live].reshape(-1, 3), y.reshape(-1), reduction="sum")
                cnt += len(live) * NP
            opt.zero_grad()
            (loss / cnt).backward()
            opt.step()
        w.eval()
        pa, ba = writer_eval(w, head, gval)
        w.train()
        hist.append({"epoch": ep + 1, "point_acc": round(pa, 4), "board_acc": round(ba, 4)})
        if ba > best:
            best, best_state = ba, (copy.deepcopy(w.state_dict()), copy.deepcopy(head.state_dict()))
    w.load_state_dict(best_state[0]); head.load_state_dict(best_state[1])
    w.eval()
    return w, head, hist
READER_MID_TRAIN = 0.8
PESS_K = 6


def kb_pess(me, op, unc, moves):
    """K-B v2 port: (cap_certain mask, reply_cap_any[25]) over all 3^|unc| completions, for the moves in `moves`."""
    from itertools import product
    us = [q for q in range(NP) if (unc >> q) & 1]
    m0, o0 = me & ~unc, op & ~unc
    capc = atari_points(m0, o0) & ~unc & moves
    cand = [a for a in range(NP) if (moves >> a) & 1 and not (capc >> a) & 1]
    rep = [0] * NP
    for vals in product((0, 1, 2), repeat=len(us)):
        m, o = m0, o0
        for q, v in zip(us, vals):
            if v == 1:
                m |= 1 << q
            elif v == 2:
                o |= 1 << q
        for a in cand:
            r = play(m, o, a)
            if r is not None and not r[2]:
                rep[a] |= atari_points(r[1], r[0])
    return capc, rep


def board_scores(X, W, scores=False):
    """Reader scores [n, 25, 3] -> (read board [n, 25], margin best - second [n, 25][, scores])."""
    S = (X @ W).reshape(len(X), NP, 3)
    top = np.sort(S, -1)
    return (S.argmax(-1), top[..., 2] - top[..., 1]) + ((S,) if scores else ())


def softmax_t(S, T):
    e = np.exp((S - S.max(-1, keepdims=True)) / T)
    return e / e.sum(-1, keepdims=True)


def calibrate_temp(Zv, bv, W):
    """Temperature T of softmax(S / T) over the reader scores, by log-likelihood on the validation positions."""
    _, _, S = board_scores(np.c_[Zv, np.ones(len(Zv))], W, scores=True)
    def nll(T):
        p = softmax_t(S, T)
        return float(-np.log(np.take_along_axis(p, bv[..., None], -1) + 1e-12).mean())
    grid = [0.01, 0.015, 0.02, 0.03, 0.04, 0.05, 0.06, 0.08, 0.1, 0.12, 0.15, 0.2, 0.3, 0.5, 1.0]
    T = min(grid, key=nll)
    return T, {"T": T, "nll": round(nll(T), 5)}


def kb_prob(me, op, unc, moves, probs):
    """K-B v3 port: per move in `moves` the weighted probabilities (P_cap, P_rep, P_ill)[25] over all 3^|unc|
    completions; probs[q] = (p_empty, p_me, p_op) of the uncertain point q (renormalized product weights)."""
    from itertools import product
    us = [q for q in range(NP) if (unc >> q) & 1]
    m0, o0 = me & ~unc, op & ~unc
    cand = [a for a in range(NP) if (moves >> a) & 1]
    pc, pr, pi = [0.0] * NP, [0.0] * NP, [0.0] * NP
    tot = 0.0
    for vals in product((0, 1, 2), repeat=len(us)):
        m, o, w = m0, o0, 1.0
        for q, v in zip(us, vals):
            w *= probs[q][v]
            if v == 1:
                m |= 1 << q
            elif v == 2:
                o |= 1 << q
        if w == 0.0:
            continue
        tot += w
        for a in cand:
            r = play(m, o, a)
            if r is None:
                pi[a] += w
            elif r[2]:
                pc[a] += w
            elif atari_points(r[1], r[0]):
                pr[a] += w
    tot = tot or 1.0
    return [x / tot for x in pc], [x / tot for x in pr], [x / tot for x in pi]


def calibrate_uncertain(Zv, bv, W):
    """tau: the smallest margin that flags UNC_COVER of the misread points of the validation positions."""
    pv, mg = board_scores(np.c_[Zv, np.ones(len(Zv))], W)
    wrong = pv != bv
    tau = float(np.quantile(mg[wrong], UNC_COVER)) if wrong.any() else 0.0
    flag = mg < tau
    return tau, {"tau": round(tau, 4), "flag_rate": round(float(flag.mean()), 4),
                 "cover": round(float(flag[wrong].mean()), 4) if wrong.any() else 1.0,
                 "boards_unflagged_wrong": round(float((wrong & ~flag).any(1).mean()), 4)}


def fit_board_reader(Z, boards, Zv, bv):
    """Linear reader latent -> board (3 classes per point), lambda by board accuracy on the validation positions."""
    X, Xv = np.c_[Z, np.ones(len(Z))], np.c_[Zv, np.ones(len(Zv))]
    T = cl.target("board", boards)
    best = max(cl.LAMBDAS, key=lambda lam: cl.score("board", cl.predict("board", Xv, cl.ridge(X, T, lam)), bv))
    W = cl.ridge(X, T, best)
    pv = cl.predict("board", Xv, W)
    return W, {"lam": best, "point_acc": round(float((pv == bv).mean()), 4),
               "board_acc": round(float((pv == bv).all(1).mean()), 4)}


@torch.no_grad()
def play_games(kind, m, Mo, P, mu, sd, cls, n, seed, reader=None, log=None, tau=None, ulog=None, plog=None,
               temp=None, writer=None):
    """Mean return, win / loss rate of a player against the opponent of cls."""
    rng = np.random.default_rng(seed)
    illegal = misread = turns = 0
    unc_pts = wrong_pts = wrong_flag = no_safe = 0
    mu_t, sd_t = torch.from_numpy(mu.astype(np.float32)), torch.from_numpy(sd.astype(np.float32))
    rets = []
    for _ in range(n):
        g = cls(np.random.default_rng(rng.integers(1 << 31)))
        g.reset()
        st = m.init_state(1)
        wst = writer[0].init_state(1) if writer is not None else None
        ret = 0.0
        for _ in range(g.max_steps):
            lg = legal(g.me, g.op)
            cap = []
            hook = cl.latent_layer(m).register_forward_hook(lambda mod, i, o: cap.append(i[0]))
            logits, st_new = m(torch.from_numpy(g.render()[None]), st)
            hook.remove()
            z = (cap[0] - mu_t) / sd_t
            if writer is not None:
                wl, wst = writer_logits(writer[0], writer[1], torch.from_numpy(g.render()[None]), wst)
            if kind == "random":
                p = int(rng.choice(lg))
            elif kind == "expert":
                p = best_move(g.me, g.op, EXPERT_DEPTH)
            elif kind == "wake":
                p = lg[int(logits[0, [cl.CaptureGoNum.actions[q] for q in lg]].argmax())]
            elif kind in ("look_kb", "look_kbnet", "look_kbsafe", "look_kbpess", "look_kbprob", "look_kbwrite"):
                turns += 1
                if kind == "look_kb":
                    me, op = g.me, g.op
                elif kind == "look_kbwrite":
                    bd = wl[0].argmax(-1).numpy()
                    me = sum(1 << q for q in range(NP) if bd[q] == 1)
                    op = sum(1 << q for q in range(NP) if bd[q] == 2)
                    misread += (me, op) != (g.me, g.op)
                else:
                    bd, mg, sc = board_scores(np.c_[z.numpy(), np.ones(1)], reader, scores=True)
                    bd, mg, sc = bd[0], mg[0], sc[0]
                    me = sum(1 << q for q in range(NP) if bd[q] == 1)
                    op = sum(1 << q for q in range(NP) if bd[q] == 2)
                    misread += (me, op) != (g.me, g.op)
                lmask, cmask, rep = kb_oracle(me, op, log)
                cand = [q for q in range(NP) if (lmask >> q) & 1] or lg
                if kind in ("look_kbsafe", "look_kbpess", "look_kbprob"):
                    unc = sum(1 << q for q in range(NP) if mg[q] < tau)
                    tb = np.array([1 if (g.me >> q) & 1 else 2 if (g.op >> q) & 1 else 0 for q in range(NP)])
                    wr = bd != tb
                    unc_pts += bin(unc).count("1")
                    wrong_pts += int(wr.sum())
                    wrong_flag += int((wr & (mg < tau)).sum())
                    if ulog is not None:
                        ulog.add((int(me), int(op), int(unc)))
                    lp = kb_oracle(me & ~unc, op | unc, log)[0]          # uncertain read as the opponent's
                    lo = kb_oracle(me & ~unc, op & ~unc, log)[0]         # uncertain read as empty
                    safe = [q for q in cand if not (unc >> q) & 1 and (lp >> q) & 1 and (lo >> q) & 1]
                    no_safe += not safe
                    cand = safe or cand
                    if kind in ("look_kbpess", "look_kbprob"):
                        u6 = sorted((q for q in range(NP) if (unc >> q) & 1), key=lambda q: mg[q])[:PESS_K]
                        u6 = sum(1 << q for q in u6)
                        mv = sum(1 << q for q in cand)
                        if kind == "look_kbpess":
                            cmask, rep = kb_pess(me, op, u6, mv)
                            if plog is not None:
                                plog.add((int(me), int(op), int(u6), int(mv)))
                        else:
                            pr_ = softmax_t(sc, temp)
                            probs = {q: tuple(float(x) for x in pr_[q]) for q in range(NP) if (u6 >> q) & 1}
                            pcap, prep, pill = kb_prob(me, op, u6, mv, probs)
                            if plog is not None:
                                plog.add((int(me), int(op), int(u6), int(mv),
                                          tuple(tuple(round(x, 6) for x in probs[q]) for q in sorted(probs))))
                q_ = []
                for a in cand:
                    if kind == "look_kbprob":
                        rest = max(0.0, 1.0 - pcap[a] - prep[a] - pill[a])
                        vb = 0.0
                        bs = [b for b in range(NP) if not ((me | op | (1 << a)) >> b) & 1]
                        if bs and rest > 0:
                            zb = z.expand(len(bs), -1)
                            vb = float(Mo.v(P(zb, torch.full((len(bs),), a), torch.tensor(bs))).mean())
                        q_.append(pcap[a] - prep[a] - pill[a] + rest * vb)
                        continue
                    if (cmask >> a) & 1:
                        q_.append(1.0)
                    elif rep[a]:
                        q_.append(-1.0)
                    else:
                        bs = [b for b in range(NP) if not ((me | op | (1 << a)) >> b) & 1]
                        if not bs:
                            q_.append(0.0)
                            continue
                        zb = z.expand(len(bs), -1)
                        q_.append(float(Mo.v(P(zb, torch.full((len(bs),), a), torch.tensor(bs))).mean()))
                p = cand[int(np.argmax(q_))]
                if p not in lg:                                  # read board wrong: the move is rejected
                    illegal += 1
                    ret += -1.0
                    break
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
    out = {"ret": round(float(rets.mean()), 4), "win": round(float((rets > 0).mean()), 4),
           "loss": round(float((rets < 0).mean()), 4), "n": n}
    if kind in ("look_kbnet", "look_kbsafe", "look_kbpess", "look_kbprob", "look_kbwrite"):
        out.update({"illegal": illegal, "misread_turns": round(misread / max(turns, 1), 4), "turns": turns})
    if kind in ("look_kbsafe", "look_kbpess", "look_kbprob"):
        out.update({"unc_per_turn": round(unc_pts / max(turns, 1), 3), "wrong_per_turn": round(wrong_pts / max(turns, 1), 3),
                    "cover": round(wrong_flag / max(wrong_pts, 1), 4), "no_safe": no_safe})
    return out


# ------------------------------------------------------------------------------------------------- run
def job(a):
    seed, n_games, n_play, ckpt_dir, threads, steps, eps, val, players, tactics, reader_kind = a
    cl.EPS = eps
    torch.set_num_threads(threads)
    torch.manual_seed(seed)
    from .train import load_checkpoint
    ck = Path(ckpt_dir) / cl.TASK / "layer_s_s0.pt"
    if not ck.exists():                                  # on a worker: <share>/data/robot/<task>_layer_s_s0.pt
        from .tasks.robot import data_path
        ck = data_path(f"{cl.TASK}_layer_s_s0.pt")
    m = load_checkpoint("layer_s", cl.TASK, 0, path=ck)
    assert m is not None, f"no checkpoint {ck}"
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
        reader, log, tau, ulog, plog, prlog, temp, writer = None, set(), None, set(), set(), set(), None, None
        if {"look_kbnet", "look_kbsafe", "look_kbpess", "look_kbprob", "look_kbwrite"} & set(pl):
            bt = np.stack([l["board"] for g in D["train"][:n_tr] for l in g["lab"]])
            bv = np.stack([l["board"] for g in D["train"][n_tr:] for l in g["lab"]])
            Zr, Zrv = Z.numpy(), vset[0].numpy()
            n_mt = int(round(READER_MID_TRAIN * len(D["mid"])))
            n_mp = sum(len(g["obs"]) for g in D["mid"][:n_mt])
            Zm = ((H["mid"] - mu) / sd).astype(np.float32)
            bm = np.stack([l["board"] for g in D["mid"] for l in g["lab"]])
            Zmt, bmt, Zmv, bmv = Zm[:n_mp], bm[:n_mp], Zm[n_mp:], bm[n_mp:]
            plain = fit_board_reader(Zr, bt, Zrv, bv)[0]
            if reader_kind == "mix":
                Zr, bt = np.concatenate([Zr, Zmt]), np.concatenate([bt, bmt])
                Zrv, bv = np.concatenate([Zrv, Zmv]), np.concatenate([bv, bmv])
            reader, res["board_reader"] = fit_board_reader(Zr, bt, Zrv, bv)
            tau, res["uncertain"] = calibrate_uncertain(Zrv, bv, reader)
            temp, res["reader_temp"] = calibrate_temp(Zrv, bv, reader)
            res["reader_kind"] = reader_kind
            Xmv = np.c_[Zmv, np.ones(len(Zmv))]
            writer = None
            if "look_kbwrite" in pl:
                gtr = list(D["train"][:n_tr]) + list(D["mid"][:n_mt])
                gva = list(D["train"][n_tr:]) + list(D["mid"][n_mt:])
                wn, wh, hist = train_writer(m, gtr, gva, seed)
                writer = (wn, wh)
                pa, ba = writer_eval(wn, wh, list(D["mid"][n_mt:]))
                res["writer"] = {"epochs": hist, "mid_point_acc": round(pa, 4), "mid_board_acc": round(ba, 4)}
            res["reader_mid"] = {}
            for nm, W in (("plain", plain), ("mix", reader if reader_kind == "mix" else fit_board_reader(
                    np.concatenate([Z.numpy(), Zmt]), np.concatenate([bt, bmt]),
                    np.concatenate([vset[0].numpy(), Zmv]), np.concatenate([bv, bmv]))[0])):
                pv = board_scores(Xmv, W)[0]
                res["reader_mid"][nm] = {"point_acc": round(float((pv == bmv).mean()), 4),
                                         "board_acc": round(float((pv == bmv).all(1).mean()), 4), "n": int(len(bmv))}
        for t, cls in (("rand", CaptureGoNumRand), ("mid", CaptureGoNum)):
            res["play_" + t] = {k: play_games(k, m, Mo, P, mu, sd, cls, n_play, 500 + seed, reader, log, tau,
                                          ulog if k == "look_kbsafe" else None,
                                          prlog if k == "look_kbprob" else plog, temp,
                                          writer if k == "look_kbwrite" else None) for k in pl}
        if log:
            res["kb_queries"] = sorted(log)
        if ulog:
            res["kb_uncertain"] = sorted(ulog)
        if plog:
            res["kb_pess"] = sorted(plog)
        if prlog:
            res["kb_prob"] = sorted(prlog)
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
    ap.add_argument("--reader", choices=["plain", "mix"], default="plain", help="K-B v4: board reader also on mid")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    jobs = [(s, a.games, a.play, a.ckpt_dir, a.threads, a.steps, e, a.val, a.players, a.tactics, a.reader)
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
