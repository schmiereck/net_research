"""HexaPush L1 (overnight plan with ProveNet, 2026-12-05): a LEARNED decision policy on the 16-bit port word.

ProveNet's capture / homing machines decide by hand-written rules; only perception is learned. Here a small GRU learns
the decision itself. Its input is exactly the port word the machines read (code v0 | safety_bits << 12, our encoder),
plus the previously executed action, so ProveNet can distil it into a provable state table over the same 65536 ports
(L2: cluster h into 64/128 states, bit trees for action and next state, shield, safety theorems).

Training (capture task, sim_s1_v5, training scenes never the benchmark seeds 7 / 11):
    1. DAgger from a teacher machine (default ProveNet fsm_v8_scan30): the teacher runs on the SAME word sequence the
       student visits (its state follows the words), its action is the label; round 0 executes the teacher, later
       rounds the student (beta = share of teacher actions decays). Data aggregate over rounds.
    2. (later) improvement on the sim reward.
Benchmark = hexa_code eval with player pol:<tag> (80 scenes, seeds 7 / 11, 60 steps).

Policy: x_t = [16 port bits, one-hot previous executed action (14 incl. 'start')] -> Linear 64, tanh -> GRU(H) ->
Linear 13 logits; strafe 7 / 8 are masked (no strafe on the real robot). Export (results/hexa_policy/<tag>.npz):
float32 weights + numpy step(h, word, prev) -> (action, h') in NumpyPolicy; traces with h before and after each step.

    python -m netresearch.hexa_policy dagger --tag pol_v8_d0 --rounds 4 --episodes 400 --procs 10
    python -m netresearch.hexa_code eval --players pol:pol_v8_d0 fsm:<v8.npz> --encoder v5scene_aug
"""
import argparse
import json
import math
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

from .hexa_world import HEXAPUSH

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "hexa_policy"
N_ACT, N_PREV, NBITS = 13, 14, 16
MASK = np.zeros(N_ACT, bool)
MASK[[7, 8]] = True                       # no strafe (real robot has none)
V8 = HEXAPUSH / "exports" / "hexapush_fsm_v8_scan30.npz"


def features(word, prev):
    x = np.zeros(NBITS + N_PREV, np.float32)
    x[:NBITS] = (word >> np.arange(NBITS)) & 1
    x[NBITS + prev] = 1.0
    return x


class Policy(nn.Module):
    def __init__(self, H=64):
        super().__init__()
        self.H = H
        self.inp = nn.Linear(NBITS + N_PREV, 64)
        self.gru = nn.GRUCell(64, H)
        self.out = nn.Linear(H, N_ACT)

    def forward(self, X, h=None):            # X [T, B, F] -> logits [T, B, A], hs [T, B, H] (h after each step)
        h = torch.zeros(X.shape[1], self.H) if h is None else h
        L, Hs = [], []
        for t in range(X.shape[0]):
            h = self.gru(torch.tanh(self.inp(X[t])), h)
            Hs.append(h)
            L.append(self.out(h))
        lg = torch.stack(L)
        lg[..., torch.from_numpy(MASK)] = -1e9
        return lg, torch.stack(Hs)


def to_numpy(P):
    return {k: v.detach().numpy().astype(np.float32) for k, v in P.state_dict().items()}


class NumpyPolicy:
    """Torch-free step for export and for rollouts: step(word, prev) -> action; h before / after kept in .h_prev / .h."""

    def __init__(self, w, greedy=True, rng=None, temp=1.0):
        self.w, self.greedy, self.rng, self.temp = w, greedy, rng, temp
        self.H = w["gru.weight_hh"].shape[1]
        self.reset()

    def reset(self):
        self.h = np.zeros(self.H, np.float32)
        self.h_prev = self.h

    def step(self, word, prev):
        w = self.w
        x = np.tanh(w["inp.weight"] @ features(word, prev) + w["inp.bias"])
        h = self.h
        gi = w["gru.weight_ih"] @ x + w["gru.bias_ih"]
        gh = w["gru.weight_hh"] @ h + w["gru.bias_hh"]
        H = self.H
        r = 1 / (1 + np.exp(-(gi[:H] + gh[:H])))
        z = 1 / (1 + np.exp(-(gi[H:2 * H] + gh[H:2 * H])))
        n = np.tanh(gi[2 * H:] + r * gh[2 * H:])
        self.h_prev, self.h = h, ((1 - z) * n + z * h).astype(np.float32)
        lg = w["out.weight"] @ self.h + w["out.bias"]
        lg[MASK] = -1e9
        if self.greedy:
            return int(np.argmax(lg))
        lg = lg / self.temp
        p = np.exp(lg - lg.max())
        p /= p.sum()
        return int(self.rng.choice(N_ACT, p=p))


def load_policy(tag):
    d = np.load(OUT / f"{tag}.npz")
    return NumpyPolicy({k[2:]: d[k] for k in d.files if k.startswith("w_")})


# ---------------------------------------------------------------- rollouts (worker processes)
_G = {}


def _init(encoder, spec, task="capture", capture=None, home_steps=80):
    torch.set_num_threads(1)
    sys.path.append(str(HEXAPUSH))
    from .hexa_code import Reader
    _G["reader"] = Reader(encoder, 0)
    _G["spec"] = spec
    _G["task"], _G["capture"], _G["home_steps"] = task, capture, home_steps


def _home_episode(job):
    """One homing episode (as hexa_home eval): odd e -> far start, even e -> capture with --capture, then 3 x BACKWARD;
    then home_steps decisions on the port word h0 | safety << 12 (teacher h3bc3 holds no amount: 1 cycle each).
    hit = ends within 10 cm and 15 deg of the target pose; shaped = relative position-error reduction."""
    from sim.hexapush_sim import HexaPushSim, SimConfig
    from sim.safety_detector import apply_safety_shield_v1
    from .hexa_code import FSM
    from .hexa_home import BACKWARD, STOP, TOL_CM, TOL_DEG, code_h0, target_yaw, wrap
    scene_seed, e, w, beta, teacher, steps, rs, *rest = job
    temp = rest[0] if rest else 0.0
    rng = np.random.default_rng(rs)
    sim = HexaPushSim(SimConfig(max_steps=10_000, spec=_G["spec"]), seed=scene_seed * 100_000 + e)
    task = e % 8
    obs = sim.reset(task)
    tg = task % 2
    rd = _G["reader"]
    if e % 2:
        r2 = np.random.default_rng(scene_seed * 1000 + e)
        cans = sim.cans_xyz()[:, :2]
        while True:
            px, py = r2.choice([-1, 1]) * r2.uniform(0.40, 0.62), r2.uniform(-0.28, 0.28)
            if np.min(np.hypot(cans[:, 0] - px, cans[:, 1] - py)) >= 0.18:
                break
        sim.set_robot_pose(px, py, r2.uniform(-math.pi, math.pi))
        obs, _, _ = sim.step(STOP)
    else:
        cap = FSM(_G["capture"])
        for t in range(steps):
            word = rd(obs) | (int(obs["safety_bits"]) << 12)
            obs, done, _ = sim.step(apply_safety_shield_v1(cap.step(word), obs["safety_bits"]))
            if done:
                break
        for _ in range(3):
            obs, _, _ = sim.step(apply_safety_shield_v1(BACKWARD, obs["safety_bits"]))
    T = FSM(teacher)
    S = None if w is None else NumpyPolicy(w, greedy=temp <= 0, rng=rng, temp=max(temp, 1e-3))
    x0, y0, _ = sim.robot_pose()
    d0 = max(math.hypot(x0, y0), 1e-3)
    prev, rows = 13, []
    for t in range(_G["home_steps"]):
        pos, vis = rd.percept(obs)
        word = code_h0(pos, vis, tg) | (int(obs["safety_bits"]) << 12)
        ta = T.step(word)
        sa = S.step(word, prev) if S is not None else ta
        p = ta if (S is None or rng.random() < beta) else sa
        x = apply_safety_shield_v1(p, obs["safety_bits"])
        rows.append((word, prev, ta, sa, x))
        prev = x
        obs, _, _ = sim.step(x)
    rx, ry, ryaw = sim.robot_pose()
    perr = 100 * math.hypot(rx, ry)
    yerr = abs(math.degrees(wrap(target_yaw(sim.gt()["gt_goals_xy"], tg) - ryaw)))
    sim.close()
    hit = perr <= TOL_CM and yerr <= TOL_DEG
    if rest:
        return np.array(rows, np.int64), hit, (d0 - math.hypot(rx, ry)) / d0
    return np.array(rows, np.int64), hit


def _episode(job):
    """One capture episode. job: (scene_seed, e, weights | None, beta, teacher path, steps, rng seed)."""
    from sim.hexapush_sim import HexaPushSim, SimConfig
    from sim.safety_detector import apply_safety_shield_v1
    from .hexa_code import FSM
    if _G.get("task") == "home":
        return _home_episode(job)
    scene_seed, e, w, beta, teacher, steps, rs, *rest = job
    temp = rest[0] if rest else 0.0                  # > 0: the student samples (REINFORCE rollouts)
    rng = np.random.default_rng(rs)
    sim = HexaPushSim(SimConfig(max_steps=steps, spec=_G["spec"]), seed=scene_seed * 100_000 + e)
    task = e % 8
    obs = sim.reset(task)
    T = FSM(teacher)
    S = None if w is None else NumpyPolicy(w, greedy=temp <= 0, rng=rng, temp=max(temp, 1e-3))
    tc = task // 2
    cip0 = bool(sim.can_in_pusher()[tc])
    d0 = dmin = float(np.hypot(*sim.to_robot(sim.cans_xyz()[tc, :2])))
    prev, rows, hit = 13, [], False
    for t in range(steps):
        word = _G["reader"](obs) | (int(obs["safety_bits"]) << 12)
        ta = T.step(word)
        sa = S.step(word, prev) if S is not None else ta
        p = ta if (S is None or rng.random() < beta) else sa
        x = apply_safety_shield_v1(p, obs["safety_bits"])
        rows.append((word, prev, ta, sa, x))
        prev = x
        obs, done, _ = sim.step(x)
        hit |= bool(sim.can_in_pusher()[tc])
        dmin = min(dmin, float(np.hypot(*sim.to_robot(sim.cans_xyz()[tc, :2]))))
        if done:
            break
    sim.close()
    if rest:
        return np.array(rows, np.int64), hit and not cip0, (d0 - dmin) / max(d0, 1e-3)
    return np.array(rows, np.int64), hit and not cip0


def collect(pool, w, beta, teacher, scene_seed, episodes, steps, seed):
    jobs = [(scene_seed, e, w, beta, str(teacher), steps, seed * 1_000_003 + e) for e in range(episodes)]
    out = pool.map(_episode, jobs, chunksize=4)
    return [r for r, _ in out], float(np.mean([h for _, h in out]))


def batch_xy(eps):
    Tm = max(len(r) for r in eps)
    X = np.zeros((Tm, len(eps), NBITS + N_PREV), np.float32)
    Yt = np.zeros((Tm, len(eps)), np.int64)
    Ys = np.zeros((Tm, len(eps)), np.int64)
    M = np.zeros((Tm, len(eps)), np.float32)
    for b, r in enumerate(eps):
        for t, (word, prev, ta, sa, _) in enumerate(r):
            X[t, b] = features(int(word), int(prev))
            Yt[t, b], Ys[t, b], M[t, b] = ta, sa, 1
    return [torch.from_numpy(z) for z in (X, Yt, Ys, M)]


def reinforce(a):
    """L1b: improve the imitated policy on the sim reward. Rollouts: the student samples (temperature --temp);
    reward = hit (target can in the pusher) + 0.3 x relative approach to the target can; baseline = batch mean;
    loss = -A * log p(action) + --kl x cross-entropy to the teacher's action on the same words (stay near the teacher).
    Each iteration ends with a greedy check on held-out training scenes (seed 190); the best iterate is kept."""
    global OUT
    OUT = Path(a.outdir) if a.outdir else OUT
    OUT.mkdir(parents=True, exist_ok=True)
    if not Path(a.teacher).exists():
        from .hexa_percept import share_dir
        a.teacher = str(share_dir() / Path(a.teacher).name)
    src = Path(a.init) if Path(a.init).exists() else OUT / f"{a.init}.npz"
    if not src.exists():
        from .hexa_percept import share_dir
        src = share_dir() / f"{a.init}.npz"
    d = np.load(src)
    P = Policy(a.hidden)
    P.load_state_dict({k[2:]: torch.from_numpy(d[k]) for k in d.files if k.startswith("w_")})
    opt = torch.optim.Adam(P.parameters(), lr=a.lr)
    lossf = nn.CrossEntropyLoss(reduction="none")
    log, best = [], (-1.0, None)
    with Pool(a.procs, initializer=_init, initargs=(a.encoder, a.spec, a.task, a.capture, a.home_steps)) as pool:
        def check(k):
            jobs = [(190, e, to_numpy(P), 0.0, str(a.teacher), a.steps, 5 + e) for e in range(a.check_episodes)]
            return float(np.mean([h for _, h in pool.map(_episode, jobs, chunksize=4)]))
        h0 = check(-1)
        best = (h0, to_numpy(P))
        print(json.dumps({"iter": -1, "check_hit": round(h0, 3)}), flush=True)
        for k in range(a.iters):
            t0 = time.time()
            w = to_numpy(P)
            jobs = [(300 + k, e, w, 0.0, str(a.teacher), a.steps, a.seed * 7919 + k * 1000 + e, a.temp)
                    for e in range(a.episodes)]
            out = pool.map(_episode, jobs, chunksize=4)
            eps = [r for r, _, _ in out]
            R = np.array([float(h) + 0.3 * sh for _, h, sh in out], np.float32)
            A = (R - R.mean()) / (R.std() + 1e-6)
            for _ in range(a.epochs):
                for i in range(0, len(eps), 64):
                    X, Yt, Ys, M = batch_xy(eps[i:i + 64])
                    lg, _ = P(X)
                    lg = lg / a.temp
                    lp = -lossf(lg.reshape(-1, N_ACT), Ys.reshape(-1)).reshape(M.shape)
                    pg = -(lp * M).sum(0) * torch.from_numpy(A[i:i + 64])
                    ce = (lossf(lg.reshape(-1, N_ACT), Yt.reshape(-1)).reshape(M.shape) * M).sum(0)
                    loss = (pg + a.kl * ce).sum() / M.sum()
                    opt.zero_grad()
                    loss.backward()
                    nn.utils.clip_grad_norm_(P.parameters(), 1.0)
                    opt.step()
            hc = check(k)
            if hc > best[0]:
                best = (hc, to_numpy(P))
            row = {"iter": k, "rollout_hit": round(float(np.mean([h for _, h, _ in out])), 3),
                   "reward": round(float(R.mean()), 3), "check_hit": round(hc, 3), "sec": round(time.time() - t0)}
            log.append(row)
            print(json.dumps(row), flush=True)
    np.savez_compressed(OUT / f"{a.tag}.npz", **{f"w_{k}": v for k, v in best[1].items()},
                        meta=np.array(json.dumps({"tag": a.tag, "init": a.init, "teacher": Path(a.teacher).name,
                                                  "encoder": a.encoder, "hidden": a.hidden, "iters": log,
                                                  "best_check_hit": best[0], "start_check_hit": h0})))
    with (OUT / "hexa_policy.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"kind": "reinforce", "tag": a.tag, "init": a.init, "start_check_hit": round(h0, 3),
                            "best_check_hit": round(best[0], 3), "iters": log}) + "\n")


def train(P, data, updates, lr=3e-3, batch=32, seed=0):
    g = torch.Generator().manual_seed(seed)
    opt = torch.optim.Adam(P.parameters(), lr=lr)
    lossf = nn.CrossEntropyLoss(reduction="none")
    for u in range(updates):
        idx = torch.randint(len(data), (batch,), generator=g).tolist()
        Tm = max(len(data[i]) for i in idx)
        X = np.zeros((Tm, batch, NBITS + N_PREV), np.float32)
        Y = np.zeros((Tm, batch), np.int64)
        M = np.zeros((Tm, batch), np.float32)
        for b, i in enumerate(idx):
            for t, (word, prev, ta, _, _) in enumerate(data[i]):
                X[t, b] = features(int(word), int(prev))
                Y[t, b] = ta
                M[t, b] = 1
        lg, _ = P(torch.from_numpy(X))
        loss = (lossf(lg.reshape(-1, N_ACT), torch.from_numpy(Y).reshape(-1)) * torch.from_numpy(M).reshape(-1)).sum() / M.sum()
        opt.zero_grad()
        loss.backward()
        opt.step()
    return float(loss.detach())


def agreement(P, data):
    with torch.no_grad():
        ok = n = 0
        for r in data[:400]:
            X = torch.from_numpy(np.stack([features(int(w), int(p)) for w, p, *_ in r])[:, None])
            lg, _ = P(X)
            ok += int((lg[:, 0].argmax(-1).numpy() == r[:, 2]).sum())
            n += len(r)
    return ok / max(n, 1)


def dagger(a):
    global OUT
    OUT = Path(a.outdir) if a.outdir else OUT
    torch.manual_seed(a.seed)
    OUT.mkdir(parents=True, exist_ok=True)
    if not Path(a.teacher).exists():           # worker: teacher machines lie on the share (data/hexapush/<name>)
        from .hexa_percept import share_dir
        a.teacher = str(share_dir() / Path(a.teacher).name)
    if not Path(a.capture).exists():
        from .hexa_percept import share_dir
        a.capture = str(share_dir() / Path(a.capture).name)
    P = Policy(a.hidden)
    data, log = [], []
    with Pool(a.procs, initializer=_init, initargs=(a.encoder, a.spec, a.task, a.capture, a.home_steps)) as pool:
        for k in range(a.rounds):
            t0 = time.time()
            beta = 1.0 if k == 0 else max(0.0, 0.5 ** k)
            w = None if k == 0 else to_numpy(P)
            new, hit = collect(pool, w, beta, a.teacher, 100 + k, a.episodes, a.steps, a.seed * 100 + k)
            data += new
            loss = train(P, data, a.updates, seed=a.seed * 10 + k)
            agr = agreement(P, new)
            row = {"round": k, "beta": beta, "rollout_hit": round(hit, 3), "n_episodes": len(data),
                   "loss": round(loss, 4), "agree_new": round(agr, 3), "sec": round(time.time() - t0)}
            log.append(row)
            print(json.dumps(row), flush=True)
        # student alone on fresh training scenes (beta 0, no teacher influence)
        _, hit = collect(pool, to_numpy(P), 0.0, a.teacher, 190, a.episodes // 2, a.steps, a.seed + 77)
        print(json.dumps({"student_only_hit_train_scenes": round(hit, 3)}), flush=True)
    w = to_numpy(P)
    np.savez_compressed(OUT / f"{a.tag}.npz", **{f"w_{k}": v for k, v in w.items()},
                        meta=np.array(json.dumps({"tag": a.tag, "teacher": Path(a.teacher).name, "encoder": a.encoder,
                                                  "hidden": a.hidden, "rounds": log, "spec": a.spec,
                                                  "input": "16 port bits + one-hot prev executed action (13 = start)",
                                                  "masked_actions": [7, 8]})))
    with (OUT / "hexa_policy.jsonl" if a.outdir else ROOT / "results" / "hexa_policy.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"kind": "dagger", "task": a.task, "tag": a.tag, "teacher": Path(a.teacher).name, "encoder": a.encoder,
                            "hidden": a.hidden, "rounds": log, "student_only_hit_train": round(hit, 3)}) + "\n")


def traces(a):
    """Rollout traces of the student alone for ProveNet's distillation: episode, t, word, prev, action, h before/after."""
    pol = load_policy(a.tag)
    sys.path.append(str(HEXAPUSH))
    from sim.hexapush_sim import HexaPushSim, SimConfig
    from sim.safety_detector import apply_safety_shield_v1
    from .hexa_code import Reader
    torch.set_num_threads(a.procs)
    rd = Reader(a.encoder, 0)
    R, H0, H1 = [], [], []
    for e in range(a.episodes):
        sim = HexaPushSim(SimConfig(max_steps=a.steps, spec=a.spec), seed=a.scene_seed * 100_000 + e)
        obs = sim.reset(e % 8)
        pol.reset()
        prev = 13
        for t in range(a.steps):
            word = rd(obs) | (int(obs["safety_bits"]) << 12)
            p = pol.step(word, prev)
            x = apply_safety_shield_v1(p, obs["safety_bits"])
            R.append((e, t, word, prev, p, x))
            H0.append(pol.h_prev)
            H1.append(pol.h)
            prev = x
            obs, done, _ = sim.step(x)
            if done:
                break
        sim.close()
    Rn = np.array(R, np.int64)
    np.savez_compressed(OUT / f"{a.tag}_traces_s{a.scene_seed}.npz", rows=Rn,
                        episode=Rn[:, 0], t=Rn[:, 1], word=Rn[:, 2], prev=Rn[:, 3], action=Rn[:, 4], executed=Rn[:, 5],
                        h=np.array(H0, np.float16), h_next=np.array(H1, np.float16),
                        columns=np.array(["episode", "t", "word", "prev_exec", "proposed", "executed"]),
                        h_before=np.array(H0, np.float16), h_after=np.array(H1, np.float16))
    print("traces", len(R), "->", OUT / f"{a.tag}_traces_s{a.scene_seed}.npz")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["dagger", "traces", "reinforce"])
    ap.add_argument("--tag", default="pol_v8_d0")
    ap.add_argument("--teacher", default=str(V8))
    ap.add_argument("--encoder", default="v5scene_aug")
    ap.add_argument("--spec", default="sim_s1_v5")
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--episodes", type=int, default=400)
    ap.add_argument("--steps", type=int, default=60)
    ap.add_argument("--updates", type=int, default=1500)
    ap.add_argument("--hidden", type=int, default=64)
    ap.add_argument("--procs", type=int, default=10)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--scene-seed", type=int, default=200, help="traces: training-side scenes (not 7 / 11)")
    ap.add_argument("--init", default="pol_v8_d0", help="reinforce: start policy (tag in the out folder or share)")
    ap.add_argument("--iters", type=int, default=12)
    ap.add_argument("--temp", type=float, default=1.0)
    ap.add_argument("--kl", type=float, default=0.05)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--check-episodes", type=int, default=200)
    ap.add_argument("--task", default="capture", choices=["capture", "home"],
                    help="home: homing policy on h0 words (teacher e.g. hexapush_home_h3bc3.npz)")
    ap.add_argument("--capture", default=str(V8), help="home: capture machine before the home phase")
    ap.add_argument("--home-steps", type=int, default=80)
    ap.add_argument("--outdir", default=None, help="where the policy npz goes (worker: the job's result folder)")
    a = ap.parse_args()
    {"dagger": dagger, "traces": traces, "reinforce": reinforce}[a.cmd](a)


if __name__ == "__main__":
    main()
