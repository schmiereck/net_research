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
R3b (--side right --encoder full): the latent comes from a net with BROAD PERCEPTION, frozen: layer_s trained on all
frames of both sides to say where the hand is (its fovea cell, 16 + out of view per axis; `arm_plan.py encoder`), with
no direction or action labels. The action experience is one-sided: a new wake head W(h) -> direction (MLP, early stopping) and P, S, V are learned
only from the filtered sequences. The player `wake` is then W. Output arm_plan_side_full_s<seed>.pt.
R3c (--side right --encoder full --babble): as R3b, but the world model P learns from the transitions of ALL training
sequences (both sides: movement experience without any task signal; the actions came from the export's data policy,
half random, half towards the cube, but P sees only action and next latent), S and W stay one-sided, and V is
learned in SLEEP: fitted value iteration on dreams, V(z) <- max_a [s' + gamma (1 - s') V_old(z')], z' = P(z, a),
s' = sigmoid(S(z')), from the latents of all frames (both sides), DREAM_ROUNDS rounds with a frozen target V.
Output arm_plan_side_full_babble_s<seed>.pt. R3d (--babble-success, with --babble): S too from the sequences of both
sides (success is a perceptual event the arm meets wherever it moves); only W stays one-sided.
Output arm_plan_side_full_babble_succ_s<seed>.pt. Control (--v-source mc): V stays the Monte Carlo value of the real
sequences (with --babble-success from both sides) instead of value iteration on dreams; suffix _mcv.
R4 (--babble-data rand, with --babble --babble-success): P, S and V learn from the export `reachrand` instead
(the same scenes, every action random: task-free movement on both sides, ~2 % of the sequences meet the cube instead of
~48 %); only W keeps the practised skill (expert directions, right side). Suffix _rand.
R5 (--distill real|dream, on top of the R4 checkpoint of the same seed): the planner look<d> is distilled IN SLEEP
into a fast wake head D (same MLP as W, from scratch, cross-entropy on the planner's first action, early stopping on
held-out labelled states); D replaces W, the player `wake` is then D (no search at run time). The states come from
    real   latents of DISTILL_N random frames of the babbling export reachrand (replay of task-free experience)
    dream  latents dreamed through P: start at a random frame of the practised side (reachseq, right), then k ~ U{1..8}
           random actions through P (the states the system imagines, never perceived)
No task labels anywhere: the planner labels. Suffix _dist<states>.
R6 (sleep over several nights with new experience; `night`, --babble-data day --days n --distill replay): start as
R3b (broad perception, everything else learned on the practised side only: reachseq, right). By day the system acts
live in MuJoCo with its fast head D (plus --eps random actions) in scenes of both sides and records that experience
(rdf_thalamus_sml netresearch_live_arm.py --record -> <share>/data/robot/r6day_s<seed>_d<k>.npz, format reachseq).
Night n: P, S and V learn on the practised data plus the own experience of days 1..n (V in sleep from dreams), then
the planner is distilled into D on replayed frames of that same experience (--distill replay). Suffix _day<n>.
`run` (worker, netresearch.jobs --module arm_plan): fit + check for every seed x v-source, in parallel processes
(--workers = cores; the encoder checkpoint comes from <share>/data/robot/<task>_layer_s_s0.pt when it is not local),
check rows into --out.
The real test is live in MuJoCo (rdf_thalamus_sml/src/pc_cvnn/netresearch_live_arm.py via scripts/policy_server.py).
"""
import argparse
import copy
import json
import os
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

from . import arm_latent as al
from .tasks.robot import REACH_DIRS, load_reachseq, reach_dir

ROOT = Path(__file__).resolve().parents[1]
CK = Path(os.environ.get("NETRESEARCH_CKPT_DIR", ROOT / "results" / "checkpoints"))   # worker: own dir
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


def train_encoder(a):
    """Broad perception for R3b: layer_s (100k) learns the hand's fovea cell (column and row, 17 classes each, logits
    0-16 and 17-33 of its 64 outputs) on all frames of all training sequences, Adam, a.updates updates."""
    from .models import construct
    from .train import make_opt
    torch.set_num_threads(a.threads)
    torch.manual_seed(a.seed)
    tr = load_reachseq("train")
    y = al.labels(tr)
    X = tr["obs"].reshape(-1, *tr["obs"].shape[2:])
    col, row = y["col"].reshape(-1), y["row"].reshape(-1)
    from .models import matched_width
    width = matched_width("layer_s", 100_000)
    m = construct("layer_s", width)
    opt, sched = make_opt(m, a.updates, 2e-3)
    g = np.random.default_rng(a.seed)
    for k in range(a.updates):
        i = g.integers(0, len(X), 64)
        x = torch.from_numpy(X[i].astype(np.float32) / 255.0)
        lg, _ = m(x, m.init_state(len(x)))
        loss = (nn.functional.cross_entropy(lg[:, :17], torch.from_numpy(col[i]))
                + nn.functional.cross_entropy(lg[:, 17:34], torch.from_numpy(row[i])))
        opt.zero_grad()
        loss.backward()
        opt.step()
        sched.step()
        if (k + 1) % 1000 == 0:
            print("update", k + 1, "loss", round(loss.item(), 3), flush=True)
    m.eval()
    te = load_reachseq("test")
    Xt = te["obs"].reshape(-1, *te["obs"].shape[2:])[:8000]
    yt = al.labels(te)
    with torch.no_grad():
        lg = torch.cat([m(torch.from_numpy(Xt[i:i + 1024].astype(np.float32) / 255.0), m.init_state(len(Xt[i:i + 1024])))[0]
                        for i in range(0, len(Xt), 1024)])
    pc, pr = lg[:, :17].argmax(-1).numpy(), lg[:, 17:34].argmax(-1).numpy()
    tc, trw = yt["col"].reshape(-1)[:8000], yt["row"].reshape(-1)[:8000]
    acc = {"col": float((pc == tc).mean()), "row": float((pr == trw).mean()),
           "near1": float(((np.abs(pc - tc) <= 1) & (np.abs(pr - trw) <= 1)).mean())}
    out = CK / "robot_handcell" / f"layer_s_s{a.seed}.pt"
    out.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"model": "layer_s", "task": "robot_handcell", "seed": a.seed, "width": width, "score": acc,
                "state_dict": m.state_dict()}, out)
    print("saved", out, acc, flush=True)


def fit_wake(Z, y, val, seed):
    """One-sided wake head W(h) -> 9 directions (cross-entropy, early stopping on the validation frames)."""
    torch.manual_seed(seed)
    W = mlp(Z.shape[1], REACH_DIRS)
    opt = torch.optim.AdamW(W.parameters(), lr=LR, weight_decay=WD)
    Zt, yt = torch.from_numpy(Z.astype(np.float32)), torch.from_numpy(y.astype(np.int64))
    tr, va = np.flatnonzero(~val), torch.from_numpy(np.flatnonzero(val))
    g = torch.Generator().manual_seed(seed)
    best, best_state, best_step = float("inf"), None, 0
    for k in range(STEPS):
        i = torch.from_numpy(tr[torch.randint(len(tr), (BATCH,), generator=g).numpy()])
        loss = nn.functional.cross_entropy(W(Zt[i]), yt[i])
        opt.zero_grad()
        loss.backward()
        opt.step()
        if (k + 1) % 250 == 0:
            with torch.no_grad():
                lv = nn.functional.cross_entropy(W(Zt[va]), yt[va]).item()
            if lv < best:
                best, best_step, best_state = lv, k + 1, copy.deepcopy(W.state_dict())
    W.load_state_dict(best_state)
    return W.eval(), best_step


DREAM_ROUNDS, DREAM_STEPS = 30, 300


def dream_value(P, S, Z, seed):
    """V by fitted value iteration on one-step dreams through P (the sleep of R3c); Z standardized latents [M, d]."""
    torch.manual_seed(seed)
    V = mlp(Z.shape[1], 1)
    Vt = copy.deepcopy(V).eval()
    opt = torch.optim.AdamW(V.parameters(), lr=LR, weight_decay=WD)
    Zt = torch.from_numpy(Z.astype(np.float32))
    g = torch.Generator().manual_seed(seed)
    A = torch.arange(REACH_DIRS)
    for _ in range(DREAM_ROUNDS):
        for _ in range(DREAM_STEPS):
            z = Zt[torch.randint(len(Zt), (BATCH,), generator=g)]
            with torch.no_grad():
                zz = P(z.repeat_interleave(REACH_DIRS, 0), A.repeat(len(z)))
                sp = torch.sigmoid(S(zz)[:, 0])
                tgt = (sp + GAMMA * (1 - sp) * Vt(zz)[:, 0]).view(len(z), REACH_DIRS).max(-1).values
            loss = ((V(z)[:, 0] - tgt) ** 2).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
        Vt.load_state_dict(V.state_dict())
    return V.eval()


def tag_of(a):
    return (("_side" if a.side else "") + ("_full" if a.side and a.encoder == "full" else "")
            + ("_babble" if a.babble else "") + ("_succ" if a.babble_success else "")
            + ("_rand" if a.babble_data == "rand" else "")
            + (f"_day{a.days}" if a.babble_data == "day" else "") + ("_mcv" if a.v_source == "mc" else "")
            + (f"_dist{a.distill}" if getattr(a, "distill", None) else ""))


def encoder_path(task, path=None):
    """The frozen net: an explicit path, else the local checkpoint, else <share>/data/robot/<task>_layer_s_s0.pt."""
    from .tasks.robot import data_path
    from .train import checkpoint_path
    for p in (path, checkpoint_path("layer_s", task, 0), CK / task / "layer_s_s0.pt"):
        if p is not None and Path(p).exists():
            return Path(p)
    return data_path(f"{task}_layer_s_s0.pt")


def load_days(seed, n):
    """R6: the own experience of days 1..n (format reachseq), recorded live in MuJoCo."""
    from .tasks.robot import data_path
    ds = [np.load(data_path(f"r6day_s{seed}_d{k}.npz")) for k in range(1, n + 1)]
    return {k: np.concatenate([x[k] for x in ds]) for k in ("obs", "target", "cells", "dist", "dxy")} if ds else None


def movement_data(a):
    """The data P (and with --babble-success S, V) learn from: reachseq, reachrand, or (R6) the practised side plus
    the own experience of days 1..a.days."""
    if a.babble_data != "day":
        return load_reachseq("train", kind="reachrand" if a.babble_data == "rand" else "reachseq")
    tr = load_reachseq("train", "right")
    days = load_days(a.seed, a.days)
    if days is None:
        return tr
    print("own experience:", len(days["obs"]), "episodes, reached", round(float((days["dist"] < NEAR).any(1).mean()), 3),
          "held start", round(float((days["dxy"][:, 0, 0] > 0).mean()), 3), flush=True)
    return {k: np.concatenate([tr[k], days[k].astype(tr[k].dtype)]) for k in tr}


def fit(a):
    from .train import load_checkpoint
    torch.set_num_threads(a.threads)
    tr = load_reachseq("train", a.side)
    task = {"side": "robot_reachdir_side", "full": "robot_handcell"}[a.encoder] if a.side else "robot_reachdir"
    m = load_checkpoint("layer_s", task, 0, path=encoder_path(task, a.ckpt))
    H, _ = al.prepare(m, tr)
    mu, sd = H.reshape(-1, H.shape[-1]).mean(0), H.reshape(-1, H.shape[-1]).std(0) + 1e-6
    Z = (H - mu) / sd
    if a.babble:                                            # R3c: P from both sides (no task signal)
        full = movement_data(a)
        Hf, _ = al.prepare(m, full)
        Zf = (Hf - mu) / sd
        P = al.train_pred(Zf, full["target"], al.UNROLL, al.STEPS, a.seed)
    else:
        P = al.train_pred(Z, tr["target"], al.UNROLL, al.STEPS, a.seed)
    near = tr["dist"] < NEAR
    val = np.repeat(np.arange(len(Z)) >= 0.9 * len(Z), Z.shape[1])
    if a.babble_success:                                    # R3d: success seen on both sides
        near_f = full["dist"] < NEAR
        val_f = np.repeat(np.arange(len(Zf)) >= 0.9 * len(Zf), Zf.shape[1])
        S, V, best = fit_heads(Zf.reshape(-1, Zf.shape[-1]), near_f.reshape(-1).astype(np.float32),
                               mc_value(near_f).reshape(-1), val_f, a.seed)
    else:
        S, V, best = fit_heads(Z.reshape(-1, Z.shape[-1]), near.reshape(-1).astype(np.float32),
                               mc_value(near).reshape(-1), val, a.seed)
    extra = {}
    if a.babble and a.v_source == "dream":                  # R3c: V learned in sleep on dreams from all latents
        V = dream_value(P, S, Zf.reshape(-1, Zf.shape[-1]), a.seed)
        extra["v_source"] = "dream"
    if a.side and a.encoder == "full":                      # R3b: one-sided wake head on the broad latent
        Wh, best_w = fit_wake(Z.reshape(-1, Z.shape[-1]), reach_dir(tr["dxy"]).reshape(-1), val, a.seed)
        extra = {"W": Wh.state_dict(), "best_step_w": best_w}
    tag = tag_of(a)
    out = CK / f"arm_plan{tag}_s{a.seed}.pt"
    out.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"ckpt": str(a.ckpt), "task": task, "side": a.side, "encoder": a.encoder, "n_seq": int(len(Z)),
                "mu": mu, "sd": sd, "P": P.state_dict(), "S": S.state_dict(),
                "V": V.state_dict(), "d": Z.shape[-1], "best_step": best, "seed": a.seed, **extra}, out)
    print("saved", out, "best step", best, flush=True)


class Planner:
    def __init__(self, path):
        from .train import load_checkpoint
        ck = torch.load(path, map_location="cpu", weights_only=False)
        task = ck.get("task", "robot_reachdir")
        stored = ck.get("ckpt")
        self.net = load_checkpoint("layer_s", task, 0, path=encoder_path(
            task, stored if stored not in (None, "None") and Path(stored).exists() else None)).eval()
        self.mu, self.sd = ck["mu"], ck["sd"]
        self.P = al.Pred(ck["d"])
        self.P.load_state_dict(ck["P"])
        self.S, self.V = mlp(ck["d"], 1), mlp(ck["d"], 1)
        self.S.load_state_dict(ck["S"])
        self.W = None
        if "W" in ck:
            self.W = mlp(ck["d"], REACH_DIRS)
            self.W.load_state_dict(ck["W"])
            self.W.eval()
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
        if kind == "wake" and self.W is not None:
            h = al.latents(self.net, frames)
            return self.W(torch.from_numpy(((h - self.mu) / self.sd).astype(np.float32))).argmax(-1).numpy()
        if kind in ("wake", "wakenet"):                   # wakenet: the encoder net's own head (R3b reference)
            lg, _ = self.net(x, self.net.init_state(len(x)) if self.net.stateful else ())
            return lg[:, self.spec.out_slice].argmax(-1).numpy()
        h = al.latents(self.net, frames)
        return self.look_z(torch.from_numpy(((h - self.mu) / self.sd).astype(np.float32)), int(kind[4:]))

    @torch.no_grad()
    def cells(self, frames):
        """ProveNet K-A (b): the hand's fovea cell as the frozen broad-perception net reads it (robot_handcell encoder,
        logits 0-16 column, 17-33 row; 16 = out of view) -> int [n, 2] (col, row). K1 at the arm: if cells_net is
        set (a writer from scripts/arm_writer.py, same logit layout), it writes the cell instead."""
        net = getattr(self, "cells_net", None) or self.net
        x = torch.from_numpy(frames.astype(np.float32) / 255.0)
        lg, _ = net(x, net.init_state(len(x)) if net.stateful else ())
        return np.stack([lg[:, :17].argmax(-1).numpy(), lg[:, 17:34].argmax(-1).numpy()], -1)

    @torch.no_grad()
    def look_z(self, z, d):
        """Look-ahead of depth d from standardized latents z [n, dim] -> first actions [n]."""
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
    tag = tag_of(a)
    pl = Planner(CK / f"arm_plan{tag}_s{a.seed}.pt")
    rng = np.random.default_rng(0)
    frames = te["obs"].reshape(-1, *te["obs"].shape[2:])
    dxy = te["dxy"].reshape(-1, 2)
    side = np.repeat(start_side(te), te["obs"].shape[1])
    idx = rng.choice(len(frames), min(a.n, len(frames)), replace=False)
    frames, dxy, side = frames[idx], dxy[idx], side[idx]
    dist = np.linalg.norm(dxy, axis=-1)
    row = {"seed": a.seed, "side": a.side, "encoder": a.encoder, "babble": a.babble, "babble_success": a.babble_success,
           "babble_data": a.babble_data, "days": getattr(a, "days", 0), "v_source": a.v_source, "distill": getattr(a, "distill", None), "n": int(len(idx)), "far": int((dist >= NEAR).sum())}
    groups = {"all": np.ones(len(idx), bool)}
    if a.side:
        groups.update(seen=side == "seen", held=side == "held")
    kinds = ["random", "expert", "wake", "look1", "look2", "look3"]
    for kind in kinds:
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
    with Path(getattr(a, "out", None) or OUT).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")


DISTILL_N, DISTILL_DEPTH = 30000, 3


def distill(a):
    """R5: the planner of the R4 checkpoint labels states in sleep; a fast head D learns them and replaces W."""
    from .tasks.robot import data_path
    torch.set_num_threads(a.threads)
    base = argparse.Namespace(**{**vars(a), "distill": None})
    name = f"arm_plan{tag_of(base)}_s{a.seed}.pt"
    path = CK / name if (CK / name).exists() else data_path(name)
    pl = Planner(path)
    ck = torch.load(path, map_location="cpu", weights_only=False)
    g = np.random.default_rng(a.seed)
    if a.distill in ("real", "replay"):
        d = load_reachseq("train", kind="reachrand") if a.distill == "real" else movement_data(a)
        frames = d["obs"].reshape(-1, *d["obs"].shape[2:])
        frames = frames[g.choice(len(frames), min(DISTILL_N, len(frames)), replace=False)]
        Z = torch.from_numpy(((al.latents(pl.net, frames) - pl.mu) / pl.sd).astype(np.float32))
    else:
        d = load_reachseq("train", "right")
        frames = d["obs"].reshape(-1, *d["obs"].shape[2:])
        frames = frames[g.choice(len(frames), DISTILL_N, replace=False)]
        Z = torch.from_numpy(((al.latents(pl.net, frames) - pl.mu) / pl.sd).astype(np.float32))
        k = torch.from_numpy(g.integers(1, 9, DISTILL_N))
        with torch.no_grad():
            for j in range(8):
                act = torch.from_numpy(g.integers(0, REACH_DIRS, DISTILL_N))
                nz = pl.P(Z, act)
                Z = torch.where((k > j)[:, None], nz, Z)
    y = np.concatenate([pl.look_z(Z[i:i + 64], DISTILL_DEPTH) for i in range(0, len(Z), 64)])
    print("labelled", len(y), "states, action histogram", np.bincount(y, minlength=REACH_DIRS).tolist(), flush=True)
    val = np.arange(len(y)) >= 0.9 * len(y)
    D, best = fit_wake(Z.numpy(), y, val, a.seed)
    out = CK / f"arm_plan{tag_of(a)}_s{a.seed}.pt"
    out.parent.mkdir(parents=True, exist_ok=True)
    torch.save({**ck, "W": D.state_dict(), "best_step_w": best, "distill": a.distill, "distill_n": DISTILL_N,
                "distill_depth": DISTILL_DEPTH, "W_onesided": ck.get("W")}, out)
    print("saved", out, "best step", best, flush=True)


def _one(job):
    a = argparse.Namespace(**job)
    if a.distill:
        distill(a)
    else:
        fit(a)
    check(a)
    return job["seed"], job["v_source"], a.distill


def _night(job):
    """R6 night: fit P, S, V (and the one-sided W) on practised data + own experience, check, distil, check."""
    a = argparse.Namespace(**job)
    base = argparse.Namespace(**{**job, "distill": None})
    fit(base)
    check(base)
    distill(a)
    check(a)
    return job["seed"], job["v_source"], a.distill


def run(a):
    """Worker: fit + check for every seed x v-source (skips those already in --out)."""
    import multiprocessing as mp
    out = Path(a.out)
    done = set()
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done.add((r["seed"], r["v_source"], r.get("distill")))
    jobs = [dict(vars(a), seed=s, v_source=v, distill=dd) for s in a.seeds for v in a.v_sources
            for dd in (a.distills or [None]) if (s, v, dd) not in done]
    if not jobs:
        print("nothing to do", flush=True)
        return
    procs = max(1, min(len(jobs), a.workers))
    for j in jobs:
        j["threads"] = max(1, a.workers // procs)
    print(len(jobs), "jobs (", procs, "processes )", flush=True)
    with mp.get_context("spawn").Pool(procs) as pool:
        for k, r in enumerate(pool.imap_unordered(_night if a.cmd == "night" else _one, jobs)):
            print(f"[{k + 1}/{len(jobs)}] done seed {r[0]} v {r[1]} distill {r[2]}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fit", "check", "encoder", "run", "distill", "night"])
    ap.add_argument("--days", type=int, default=0, help="R6 (--babble-data day): own experience of days 1..n")
    ap.add_argument("--babble-data", default="seq", choices=["seq", "rand", "day"],
                    help="with --babble: movement data of the export reachseq (half to the cube) or reachrand (R4)")
    ap.add_argument("--seeds", type=int, nargs="+", default=[0], help="run")
    ap.add_argument("--v-sources", nargs="+", default=["dream"], help="run")
    ap.add_argument("--workers", type=int, default=6, help="run: cores")
    ap.add_argument("--out", default=None, help="run / check: result file")
    ap.add_argument("--distill", default=None, choices=[None, "real", "dream", "replay"],
                    help="R5: distil the planner into W (R6: replay = frames of the own experience)")
    ap.add_argument("--distills", nargs="+", default=None, help="run: R5 distillation variants")
    ap.add_argument("--updates", type=int, default=6000)
    ap.add_argument("--babble", action="store_true", help="R3c: P from both sides, V by value iteration on dreams")
    ap.add_argument("--babble-success", action="store_true", help="R3d (with --babble): S from both sides too")
    ap.add_argument("--v-source", default="dream", choices=["dream", "mc"], help="with --babble: V from dreams or MC")
    ap.add_argument("--ckpt")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--n", type=int, default=6000)
    ap.add_argument("--side", default=None, choices=[None, "right"])
    ap.add_argument("--encoder", default="side", choices=["side", "full"],
                    help="with --side: latent of the one-sided net (R3) or of the fully trained net (R3b)")
    a = ap.parse_args()
    {"fit": fit, "check": check, "encoder": train_encoder, "run": run, "distill": distill, "night": run}[a.cmd](a)


if __name__ == "__main__":
    main()
