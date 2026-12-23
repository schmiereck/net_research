"""RL push skill (HexaPush obs_v1, 7 locomotion actions over E0): teacher export -> behaviour cloning -> PPO, and
evaluation on the fixed eval scenes, in antigravity's headless state env (HexaPush sim/rl_push_env.py).

    python -m netresearch.hexa_rl run --stage export --episodes 2000 --workers 10 --tag bc_v1 --out results/hexa_rl.jsonl
    python -m netresearch.hexa_rl run --stage bc --data bc_v1 --tag bc_v1 --out results/hexa_rl.jsonl
    python -m netresearch.hexa_rl run --stage ppo --init bc_v1 --steps 3000000 --workers 10 --tag ppo_v1 --out ...
    python -m netresearch.hexa_rl run --stage eval --policy teacher|<tag> --workers 10 --out ...

HexaPush is imported from $HEXAPUSH_ROOT or the folder next to this repository (../HexaPush). Data and weights live on
the share (data/hexapush/rl). Eval: scene seeds 7 and 11 (never drawn for training), episodes 0..n-1 each, once with
contact slip and once without (paired: the same scenes in both regimes), greedy policy with the E0 legal mask.
Worker job: `jobs submit --module hexa_rl -- --stage ppo ...` (--workers = env processes).
"""
import argparse
import json
import math
import multiprocessing as mp
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
HEXAPUSH = Path(os.environ.get("HEXAPUSH_ROOT", ROOT.parent / "HexaPush"))
EVAL_SEEDS = (7, 11)
NOISE_FILE = os.environ.get("HEXA_RL_NOISE", "e3a_noise_v2.json")     # on the share (data/hexapush)


def hexapush():
    if str(HEXAPUSH) not in sys.path:
        sys.path.insert(0, str(HEXAPUSH))


def pin_hexapush(commit):
    """Check the HexaPush checkout out at `commit` (worker PC); refuses when it has local changes. -> HEAD commit."""
    import subprocess
    git = lambda *x: subprocess.run(["git", "-C", str(HEXAPUSH), *x], capture_output=True, text=True)
    if commit:
        if git("status", "--porcelain", "--untracked-files=no").stdout.strip():
            raise SystemExit(f"{HEXAPUSH} has local changes; not switching to {commit}")
        if git("cat-file", "-e", commit + "^{commit}").returncode:
            git("fetch", "--quiet", "origin")
        r = git("checkout", "--quiet", "--detach", commit)
        if r.returncode:
            raise SystemExit(f"HexaPush checkout {commit} failed: {r.stderr.strip()}")
    return git("rev-parse", "--short", "HEAD").stdout.strip()


def rl_dir():
    from .hexa_percept import share_dir
    d = share_dir() / "rl"
    d.mkdir(parents=True, exist_ok=True)
    return d


def noise_params(profile):
    """'nominal' | 'stress' | 'clean', optionally with overrides: 'nominal+cip_drop_p_by_can={}+can_miss_p=0'."""
    hexapush()
    import dataclasses
    from sim.rl_push_env import E3aNoiseParams
    from .hexa_percept import share_dir
    base, *over = profile.split("+")
    p = E3aNoiseParams.clean() if base == "clean" else E3aNoiseParams.from_json(share_dir() / NOISE_FILE, profile=base)
    kw = {}
    for o in over:
        k, v = o.split("=", 1)
        kw[k] = json.loads(v)
    return dataclasses.replace(p, **kw) if kw else p


def reward_params(spec):
    """'' = HexaPush defaults; else overrides 'foreign_move_penalty=-8+wrong_capture_penalty=-1.0'."""
    hexapush()
    import dataclasses
    from sim.rl_push_env import RewardParams
    kw = {}
    for o in filter(None, (spec or "").split("+")):
        k, v = o.split("=", 1)
        kw[k] = json.loads(v)
    return dataclasses.replace(RewardParams(), **kw)


# ---------------------------------------------------------------- policies run inside the env processes

def make_net(hidden=128):
    hexapush()
    from robot.planner.rl_push import make_rl_push_net
    return make_rl_push_net(hidden=hidden)


class Teacher:
    """The scripted planner stack (E3b SingleCanToGoal + E2 Compass + E1 Veto) as in HexaPush tools/export_rl_bc.py."""

    def __init__(self, env, info):
        hexapush()
        from robot.planner.e1_veto import Veto
        from robot.planner.e2_compass import Compass
        from robot.planner.e3b_experts import ExpertParams, SingleCanToGoal
        self.env = env
        self.ex = SingleCanToGoal(info["task"], params=ExpertParams(push_look=False), push_to_goal=True)
        self.e2, self.e1 = Compass(), Veto()

    def act(self, obs, info):
        from robot.planner.contracts import STOP
        st, cs = self.env.last_state, self.env.last_capture
        sg = self.ex.step(st, cs)
        a0 = self.e2.step(sg, st)
        a, _ = self.e1.filter(a0, sg, st, cs)
        return a if 0 <= a < 7 else STOP

    def executed(self, a):
        self.e1.executed(a, self.env._prev_a)


class Greedy:
    def __init__(self, net):
        self.net = net

    def act(self, obs, info):
        return self.net.act_greedy(obs, info["legal_mask"])

    def executed(self, a):
        pass


def _eval_episode(job):
    """One eval episode -> outcome dict. job = (policy spec, scene seed, episode, slip, noise profile, max_steps)."""
    spec, ss, ep, slip, prof, max_steps = job
    hexapush()
    import torch
    torch.set_num_threads(1)
    from sim.rl_push_env import RLPushEnv
    env = RLPushEnv(family="push_cross", max_steps=max_steps, slip_p=1.0 if slip else 0.0, noise=noise_params(prof),
                    split="eval", scene_seed=ss)
    try:
        obs, info = env.reset(seed=ss * 100_003 + ep, episode_idx=ep)
        if spec == "teacher":
            pol = Teacher(env, info)
        else:
            net = make_net(_eval_episode.nets[spec]["hidden"])
            net.load_state_dict(_eval_episode.nets[spec]["state_dict"]); net.eval()
            pol = Greedy(net)
        ret, done = 0.0, False
        while not done:
            a = pol.act(obs, info)
            obs, r, done, info = env.step(a)
            pol.executed(a)
            ret += r
        return {"scene_seed": ss, "episode": ep, "slip": slip, "delivered": info["delivered"],
                "in_goal": info["in_goal"], "goal_dist_cm": info["goal_dist_cm"],
                "foreign_moved_cm": info["foreign_moved_cm"], "blocked": info["blocked"],
                "captured": info["captured"], "wrong_capture": info["wrong_capture"], "steps": info["steps"],
                "reason": info["reason"], "return": round(ret, 3), "tc": int(env._tc), "tg": int(env._tg),
                "cans_end": [[round(float(x), 4) for x in c[:2]] for c in env._sim.cans_xyz()]}
    finally:
        env.close()


_eval_episode.nets = {}


def _init_eval(nets):
    _eval_episode.nets = nets


def evaluate(spec, n_eps, workers, prof="nominal", max_steps=200, nets=None):
    """Greedy policy (or 'teacher') on EVAL_SEEDS x n_eps x {slip, no slip}: list of episode dicts."""
    jobs = [(spec, ss, ep, slip, prof, max_steps) for slip in (True, False) for ss in EVAL_SEEDS for ep in range(n_eps)]
    with mp.get_context("spawn").Pool(workers, initializer=_init_eval, initargs=(nets or {},)) as pool:
        return pool.map(_eval_episode, jobs, chunksize=1)


def summarize(eps):
    out = {}
    for name, sel in (("slip", [e for e in eps if e["slip"]]), ("noslip", [e for e in eps if not e["slip"]]),
                      ("all", eps)):
        if not sel:
            continue
        out[name] = {"n": len(sel), "delivered": round(float(np.mean([e["delivered"] for e in sel])), 4),
                     "in_goal": round(float(np.mean([e["in_goal"] for e in sel])), 4),
                     "goal_dist_cm_median": round(float(np.median([e["goal_dist_cm"] for e in sel])), 1),
                     "foreign_moved_cm_median": round(float(np.median([e["foreign_moved_cm"] for e in sel])), 1),
                     "wrong_capture": round(float(np.mean([e["wrong_capture"] for e in sel])), 4),
                     "captured": round(float(np.mean([e["captured"] for e in sel])), 4),
                     "blocked_mean": round(float(np.mean([e["blocked"] for e in sel])), 2),
                     "return_mean": round(float(np.mean([e["return"] for e in sel])), 3)}
    return out


# ---------------------------------------------------------------- teacher export (BC data)

def _export_chunk(job):
    seed, episodes, prof, max_steps, slip_p = job
    hexapush()
    from tools.export_rl_bc import collect_bc
    return collect_bc(episodes=episodes, seed=seed, family="push_cross", max_steps=max_steps, slip_p=slip_p,
                      noise=noise_params(prof))


def export(a):
    chunk = max(1, a.episodes // (a.workers * 4))
    jobs = [(a.seed + 7919 * i, min(chunk, a.episodes - i * chunk), a.noise, a.max_steps, a.slip_p)
            for i in range(math.ceil(a.episodes / chunk))]
    t0 = time.time()
    with mp.get_context("spawn").Pool(a.workers) as pool:
        parts = pool.map(_export_chunk, jobs, chunksize=1)
    data, off = {k: [] for k in parts[0]}, 0
    for p in parts:
        for k, v in p.items():
            data[k].append(v + off if k == "episode_id" else v)
        off += len(p["delivered"])
    data = {k: np.concatenate(v) for k, v in data.items()}
    f = rl_dir() / f"{a.tag}.npz"
    np.savez_compressed(f, **data)
    row = {"stage": "export", "tag": a.tag, "episodes": int(len(data["delivered"])), "steps": int(len(data["action"])),
           "teacher_delivered": round(float(data["delivered"].mean()), 4), "noise": a.noise, "slip_p": a.slip_p,
           "action_hist": np.bincount(data["action"], minlength=7).tolist(), "minutes": round((time.time() - t0) / 60, 1),
           "file": f.name}
    return [row]


# ---------------------------------------------------------------- behaviour cloning

def returns(rew, ep, gamma):
    R = np.zeros_like(rew)
    g = 0.0
    for i in range(len(rew) - 1, -1, -1):
        if i == len(rew) - 1 or ep[i + 1] != ep[i]:
            g = 0.0
        g = rew[i] + gamma * g
        R[i] = g
    return R


def bc(a):
    import torch
    import torch.nn.functional as F
    torch.manual_seed(a.seed); np.random.seed(a.seed)
    torch.set_num_threads(a.workers)
    d = np.load(rl_dir() / f"{a.data}.npz")
    obs, act, mask, ep = d["obs"], d["action"].astype(np.int64), d["legal_mask"], d["episode_id"]
    if a.only_delivered:
        keep = d["delivered"][ep]
        obs, act, mask, ep, rew = obs[keep], act[keep], mask[keep], ep[keep], d["reward"][keep]
    else:
        rew = d["reward"]
    R = returns(rew.astype(np.float32), ep, a.gamma)
    mask = mask.copy(); mask[np.arange(len(act)), act] = True        # the teacher's action stays selectable
    eps = np.unique(ep); rng = np.random.default_rng(a.seed); rng.shuffle(eps)
    va_eps = set(eps[: max(1, len(eps) // 10)].tolist())
    va = np.isin(ep, list(va_eps))
    T = lambda x: torch.from_numpy(np.ascontiguousarray(x))
    Xtr, Atr, Mtr, Rtr = T(obs[~va]), T(act[~va]), T(mask[~va]), T(R[~va])
    Xva, Ava, Mva, Rva = T(obs[va]), T(act[va]), T(mask[va]), T(R[va])
    net = make_net(a.hidden)
    opt = torch.optim.Adam(net.parameters(), lr=a.lr)
    best, best_sd = 1e9, None
    for e in range(a.epochs):
        net.train()
        perm = torch.randperm(len(Xtr))
        for j in range(0, len(perm), 512):
            i = perm[j:j + 512]
            lg, v = net(Xtr[i])
            loss = F.cross_entropy(lg.masked_fill(~Mtr[i], -1e9), Atr[i]) + a.vf_coef * F.mse_loss(v, Rtr[i])
            opt.zero_grad(); loss.backward(); opt.step()
        net.eval()
        with torch.no_grad():
            lg, v = net(Xva)
            ce = float(F.cross_entropy(lg.masked_fill(~Mva, -1e9), Ava))
            accv = float((lg.masked_fill(~Mva, -1e9).argmax(1) == Ava).float().mean())
            vl = float(F.mse_loss(v, Rva))
        if ce < best:
            best, best_sd, best_acc, best_vl, best_e = ce, {k: t.clone() for k, t in net.state_dict().items()}, accv, vl, e
        if e % 5 == 0 or e == a.epochs - 1:
            print(f"bc ep {e} val ce {ce:.4f} acc {accv:.3f} value mse {vl:.3f}", flush=True)
    net.load_state_dict(best_sd)
    hexapush()
    from robot.planner.rl_push import save_rl_checkpoint
    f = rl_dir() / f"{a.tag}.pt"
    save_rl_checkpoint(net, f, extra={"stage": "bc", "data": a.data, "seed": a.seed})
    row = {"stage": "bc", "tag": a.tag, "data": a.data, "seed": a.seed, "val_ce": round(best, 4),
           "val_acc": round(best_acc, 4), "val_value_mse": round(best_vl, 3), "best_epoch": best_e,
           "n_train": int((~va).sum()), "n_val": int(va.sum()), "only_delivered": a.only_delivered, "file": f.name}
    if a.eval_eps:
        row["eval"] = summarize(evaluate(a.tag, a.eval_eps, a.workers, a.noise, a.max_steps,
                                         nets={a.tag: {"hidden": a.hidden, "state_dict": net.state_dict()}}))
    return [row]


# ---------------------------------------------------------------- PPO

def _env_worker(conn, k, base_seed, prof, max_steps, slip_p, stress_p, reward=""):
    hexapush()
    from sim.rl_push_env import RLPushEnv
    rp = reward_params(reward)
    envs = [RLPushEnv(family="push_cross", max_steps=max_steps, slip_p=slip_p, noise=noise_params(prof),
                      noise_stress_p=stress_p, split="train", reward_params=rp) for _ in range(k)]
    ep_ret = [0.0] * k
    try:
        while True:
            cmd, data = conn.recv()
            if cmd == "reset":
                out = [env.reset(seed=base_seed + i * 1009) for i, env in enumerate(envs)]
                conn.send((np.stack([o for o, _ in out]), np.stack([inf["legal_mask"] for _, inf in out])))
            elif cmd == "step":
                O, Rw, D, TO, M, TV, ST = [], [], [], [], [], [], []
                for i, (env, act) in enumerate(zip(envs, data)):
                    o, r, d, inf = env.step(int(act))
                    ep_ret[i] += r
                    timeout = d and inf["reason"] in ("timeout",)
                    tv = o.copy() if timeout else None
                    if d:
                        ST.append({"delivered": inf["delivered"], "in_goal": inf["in_goal"],
                                   "goal_dist_cm": inf["goal_dist_cm"], "foreign_moved_cm": inf["foreign_moved_cm"],
                                   "return": ep_ret[i], "steps": inf["steps"], "slip": inf["slip"]})
                        ep_ret[i] = 0.0
                        o, inf = env.reset()
                    O.append(o); Rw.append(r); D.append(d); TO.append(timeout); M.append(inf["legal_mask"])
                    TV.append(tv if tv is not None else np.zeros_like(o))
                conn.send((np.stack(O), np.array(Rw, np.float32), np.array(D), np.array(TO), np.stack(M),
                           np.stack(TV), ST))
            elif cmd == "close":
                break
    finally:
        for env in envs:
            env.close()


def ppo(a):
    import torch
    import torch.nn.functional as F
    hexapush()
    from robot.planner.rl_push import load_rl_checkpoint, save_rl_checkpoint
    torch.manual_seed(a.seed); np.random.seed(a.seed)
    torch.set_num_threads(max(1, a.threads))
    if a.init:
        net, _ = load_rl_checkpoint(rl_dir() / f"{a.init}.pt")
        ref, _ = load_rl_checkpoint(rl_dir() / f"{a.init}.pt")       # frozen BC policy for the KL anchor
    else:
        net, ref = make_net(a.hidden), None
    net.train()
    opt = torch.optim.Adam(net.parameters(), lr=a.lr, eps=1e-5)
    ctx = mp.get_context("spawn")
    pipes, procs = [], []
    for w in range(a.workers):
        p_, c_ = ctx.Pipe()
        pr = ctx.Process(target=_env_worker, args=(c_, a.envs_per_worker, a.seed * 1_000_003 + w * 7919, a.noise,
                                                   a.max_steps, a.slip_p, a.stress_p, a.reward), daemon=True)
        pr.start(); pipes.append(p_); procs.append(pr)
    for p_ in pipes:
        p_.send(("reset", None))
    res = [p_.recv() for p_ in pipes]
    obs = np.concatenate([r[0] for r in res]); msk = np.concatenate([r[1] for r in res])
    N, H = len(obs), a.rollout
    rows, stats, t0, step, upd = [], [], time.time(), 0, 0
    n_upd = max(1, a.steps // (N * H))
    best = (-1.0, None)
    T = lambda x: torch.from_numpy(np.ascontiguousarray(x))
    try:
        while upd < n_upd:
            Ob = np.zeros((H, N, obs.shape[1]), np.float32); Ms = np.zeros((H, N, 7), bool)
            Ac = np.zeros((H, N), np.int64); Lp = np.zeros((H, N), np.float32); Vl = np.zeros((H, N), np.float32)
            Rw = np.zeros((H, N), np.float32); Dn = np.zeros((H, N), np.float32)
            for t in range(H):
                with torch.no_grad():
                    lg, v = net(T(obs))
                    lg = lg.masked_fill(~T(msk), -1e9)
                    dist = torch.distributions.Categorical(logits=lg)
                    act = dist.sample()
                Ob[t], Ms[t], Ac[t], Lp[t], Vl[t] = obs, msk, act.numpy(), dist.log_prob(act).numpy(), v.numpy()
                ch = np.array_split(act.numpy(), a.workers)
                for p_, c in zip(pipes, ch):
                    p_.send(("step", c))
                res = [p_.recv() for p_ in pipes]
                obs = np.concatenate([r[0] for r in res]); r_ = np.concatenate([r[1] for r in res])
                d_ = np.concatenate([r[2] for r in res]); to = np.concatenate([r[3] for r in res])
                msk = np.concatenate([r[4] for r in res]); tv = np.concatenate([r[5] for r in res])
                for r in res:
                    stats.extend(r[6])
                if to.any():                                  # time limit: bootstrap from the last observation
                    with torch.no_grad():
                        _, vt = net(T(tv[to]))
                    r_ = r_.copy(); r_[to] += a.gamma * vt.numpy()
                Rw[t], Dn[t] = r_, d_.astype(np.float32)
                step += N
            with torch.no_grad():
                _, vlast = net(T(obs))
            adv = np.zeros((H, N), np.float32); last = np.zeros(N, np.float32)
            for t in range(H - 1, -1, -1):
                nv = vlast.numpy() if t == H - 1 else Vl[t + 1]
                delta = Rw[t] + a.gamma * nv * (1 - Dn[t]) - Vl[t]
                last = delta + a.gamma * a.lam * (1 - Dn[t]) * last
                adv[t] = last
            ret = adv + Vl
            B = H * N
            bO, bM, bA, bL = T(Ob.reshape(B, -1)), T(Ms.reshape(B, 7)), T(Ac.reshape(B)), T(Lp.reshape(B))
            bAdv, bR = T(adv.reshape(B)), T(ret.reshape(B))
            bc_coef = a.bc_coef * max(0.0, 1 - upd / max(1, a.bc_decay * n_upd)) if ref is not None else 0.0
            for _ in range(a.epochs):
                perm = torch.randperm(B)
                for j in range(0, B, a.minibatch):
                    i = perm[j:j + a.minibatch]
                    lg, v = net(bO[i])
                    lg = lg.masked_fill(~bM[i], -1e9)
                    dist = torch.distributions.Categorical(logits=lg)
                    lp = dist.log_prob(bA[i])
                    ad = bAdv[i]; ad = (ad - ad.mean()) / (ad.std() + 1e-8)
                    ratio = (lp - bL[i]).exp()
                    pl = -torch.min(ratio * ad, ratio.clamp(1 - a.clip, 1 + a.clip) * ad).mean()
                    loss = pl + a.vf_coef * F.mse_loss(v, bR[i]) - a.ent_coef * dist.entropy().mean()
                    if bc_coef > 0:
                        with torch.no_grad():
                            rl, _ = ref(bO[i])
                            rp = torch.log_softmax(rl.masked_fill(~bM[i], -1e9), -1)
                        loss = loss + bc_coef * F.kl_div(torch.log_softmax(lg, -1), rp, log_target=True,
                                                         reduction="batchmean")
                    opt.zero_grad(); loss.backward(); torch.nn.utils.clip_grad_norm_(net.parameters(), 0.5); opt.step()
            upd += 1
            recent = stats[-200:]
            if recent and (upd % 5 == 0 or upd == n_upd):
                print(f"ppo upd {upd}/{n_upd} steps {step} eps {len(stats)} del {np.mean([s['delivered'] for s in recent]):.3f} "
                      f"in_goal {np.mean([s['in_goal'] for s in recent]):.3f} gd {np.median([s['goal_dist_cm'] for s in recent]):.1f} "
                      f"ret {np.mean([s['return'] for s in recent]):.2f} bc {bc_coef:.3f} {(time.time() - t0) / 60:.1f} min",
                      flush=True)
            if a.eval_every and (upd % a.eval_every == 0 or upd == n_upd):
                net.eval()
                sd = {k: t.clone() for k, t in net.state_dict().items()}
                summ = summarize(evaluate("cur", a.eval_eps, a.workers, a.noise, a.max_steps,
                                          nets={"cur": {"hidden": net.hidden, "state_dict": sd}}))
                net.train()
                row = {"stage": "ppo_eval", "tag": a.tag, "update": upd, "steps": step, "eval": summ}
                print(json.dumps(row), flush=True); rows.append(row)
                save_rl_checkpoint(net, rl_dir() / f"{a.tag}_u{upd}.pt", extra={"stage": "ppo", "update": upd})
                score = summ["all"]["delivered"] + 0.5 * summ["all"]["in_goal"]
                if score > best[0]:
                    best = (score, upd)
                    save_rl_checkpoint(net, rl_dir() / f"{a.tag}.pt", extra={"stage": "ppo", "update": upd})
    finally:
        for p_ in pipes:
            try:
                p_.send(("close", None))
            except OSError:
                pass
        for pr in procs:
            pr.join(timeout=10)
    rows.append({"stage": "ppo", "tag": a.tag, "init": a.init, "seed": a.seed, "steps": step, "updates": upd,
                 "best_update": best[1], "minutes": round((time.time() - t0) / 60, 1), "file": f"{a.tag}.pt",
                 "args": {k: getattr(a, k) for k in ("lr", "ent_coef", "clip", "gamma", "lam", "rollout", "epochs",
                                                     "minibatch", "bc_coef", "bc_decay", "slip_p", "stress_p", "noise", "reward",
                                                     "workers", "envs_per_worker")}})
    return rows


def eval_stage(a):
    nets = None
    if a.policy != "teacher":
        hexapush()
        from robot.planner.rl_push import load_rl_checkpoint
        net, ck = load_rl_checkpoint(rl_dir() / f"{a.policy}.pt")
        nets = {a.policy: {"hidden": net.hidden, "state_dict": net.state_dict()}}
    t0 = time.time()
    eps = evaluate(a.policy, a.eval_eps, a.workers, a.noise, a.max_steps, nets)
    if a.episodes_out:
        with open(a.episodes_out, "a", encoding="utf-8") as f:
            for e in eps:
                f.write(json.dumps({"policy": a.policy, "noise": a.noise, **e}) + "\n")
    return [{"stage": "eval", "tag": a.policy, "noise": a.noise, "n_per_seed": a.eval_eps,
             "minutes": round((time.time() - t0) / 60, 1), "eval": summarize(eps)}]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--stage", required=True, choices=["export", "bc", "ppo", "eval"])
    ap.add_argument("--tag", default="rl")
    ap.add_argument("--workers", type=int, default=8, help="env processes (export / eval / ppo)")
    ap.add_argument("--threads", type=int, default=2, help="torch threads of the PPO learner")
    ap.add_argument("--out", default=str(ROOT / "results" / "hexa_rl.jsonl"))
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--noise", default="nominal", help="nominal | stress | clean, + field=json overrides")
    ap.add_argument("--max-steps", type=int, default=200)
    ap.add_argument("--slip-p", type=float, default=0.7)
    ap.add_argument("--stress-p", type=float, default=0.0)
    ap.add_argument("--reward", default="", help="ppo: RewardParams overrides, e.g. 'foreign_move_penalty=-8+wrong_capture_penalty=-1.0'")
    ap.add_argument("--episodes", type=int, default=2000, help="export: teacher episodes")
    ap.add_argument("--data", default="bc_v1", help="bc: export tag")
    ap.add_argument("--only-delivered", action="store_true")
    ap.add_argument("--hidden", type=int, default=128)
    ap.add_argument("--lr", type=float, default=None)
    ap.add_argument("--epochs", type=int, default=None)
    ap.add_argument("--gamma", type=float, default=0.99)
    ap.add_argument("--vf-coef", type=float, default=0.5)
    ap.add_argument("--init", default="", help="ppo: start from this BC/PPO checkpoint tag")
    ap.add_argument("--steps", type=int, default=2_000_000)
    ap.add_argument("--envs-per-worker", type=int, default=4)
    ap.add_argument("--rollout", type=int, default=128)
    ap.add_argument("--minibatch", type=int, default=1024)
    ap.add_argument("--lam", type=float, default=0.95)
    ap.add_argument("--clip", type=float, default=0.2)
    ap.add_argument("--ent-coef", type=float, default=0.01)
    ap.add_argument("--bc-coef", type=float, default=0.5, help="ppo: KL anchor to the init policy, decays linearly")
    ap.add_argument("--bc-decay", type=float, default=0.5, help="ppo: share of the updates over which bc-coef -> 0")
    ap.add_argument("--eval-every", type=int, default=50)
    ap.add_argument("--eval-eps", type=int, default=30, help="episodes per eval seed and regime")
    ap.add_argument("--policy", default="teacher", help="eval: 'teacher' or a checkpoint tag")
    ap.add_argument("--episodes-out", default="", help="eval: append per-episode rows here")
    ap.add_argument("--noise-file", default="", help="E3aNoiseParams JSON on the share (or absolute path); default env HEXA_RL_NOISE or e3a_noise_v2.json")
    ap.add_argument("--hexapush-commit", default="", help="check HexaPush out at this commit first (worker PC)")
    a = ap.parse_args()
    if a.noise_file:                      # env too: spawned env/eval workers re-read NOISE_FILE at import
        global NOISE_FILE
        os.environ["HEXA_RL_NOISE"] = NOISE_FILE = a.noise_file
    if a.lr is None:
        a.lr = 1e-3 if a.stage == "bc" else 3e-4
    if a.epochs is None:
        a.epochs = 40 if a.stage == "bc" else 4
    hp_commit = pin_hexapush(a.hexapush_commit)
    print(f"HexaPush {HEXAPUSH} at {hp_commit}", flush=True)
    rows = {"export": export, "bc": bc, "ppo": ppo, "eval": eval_stage}[a.stage](a)
    for r in rows:
        r["hexapush"] = hp_commit
        r["noise_file"] = NOISE_FILE
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "a", encoding="utf-8") as f:
        for r in rows:
            print(json.dumps(r), flush=True)
            f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
