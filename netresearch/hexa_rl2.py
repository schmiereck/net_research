"""Push skill on obs_v2 (46 values, 7 drive actions; contract: ProveNet wiki/20 section 12.7) in HexaPush RLPushEnvV2.

    export   today's robot as teacher: ppo_e6_s0 for GRAB and the goals, the script push_point for all other targets
    bc       clone it, starting from ppo_e6_s0 with zero weights on the ten new values
    ppo      PPO from there, KL anchor to the start that fades out; the LAST checkpoint counts, nothing is selected
    eval     greedy on fixed seeds, the same episodes for every policy ("today" = the teacher). Scenes are of the training
             kind (scene seeds from 100 on); a net is accepted in the pixel simulator only

    python -m netresearch.hexa_rl2 run --stage export --episodes 3000 --workers 14 --tag bc2 --out results/hexa_rl2.jsonl
    python -m netresearch.hexa_rl2 run --stage bc --data bc2 --tag bc2 --out ...
    python -m netresearch.hexa_rl2 run --stage ppo --init bc2 --steps 3000000 --workers 14 --tag p2a_s0 --out ...
    python -m netresearch.hexa_rl2 run --stage eval --policy today bc2 p2a_s0 --episodes 400 --workers 14 --out ...

--noise "obsv2_noise_v1b:0.8,obsv2_noise_v0:0.2": error files in results/ with their shares, one is drawn for every episode; each
brings the capture rule it was measured with (HexaPush RLPushEnvV2)."""
import argparse, json, math, multiprocessing as mp, re, time
from pathlib import Path

import numpy as np

from .hexa_rl import ROOT, hexapush, pin_hexapush, returns, rl_dir

TEACHER = "ppo_e6_s0"
EVAL_SEED = 900_000_000


def make_env(noise, reward="", net=None, tasks="", world="", cache={}):
    """world: more arguments of RLPushEnvV2, e.g. profile="robot_v5"+gait=[0.75,1.10]+gait_yaw=[-2,2] (values in json; empty = as before)"""
    hexapush()
    from dataclasses import replace
    from sim.percept_noise import PerceptNoise
    from sim.rl_push_env_v2 import RewardParamsV2, RLPushEnvV2
    if noise not in cache:
        cache[noise] = [(PerceptNoise(ROOT / "results" / f"{f}.json"), float(p)) for f, p in (x.split(":") for x in noise.split(","))]
    rp = replace(RewardParamsV2(), **{k: json.loads(v) for k, v in (o.split("=", 1) for o in filter(None, reward.split("+")))})
    mix = {k: float(v) for k, v in (o.split(":") for o in filter(None, tasks.split(",")))}
    more = {k: json.loads(v) for k, v in (o.split("=", 1) for o in filter(None, world.split("+")))}
    return RLPushEnvV2(cache[noise], net=net, reward=rp, tasks=mix or None, **{k: tuple(v) if isinstance(v, list) else v for k, v in more.items()})


def avoided_moved_cm(env, commands):
    """how far the can(s) named after "avoid" really moved; None = no can to avoid. The avoid slot is the last one of GRAB."""
    m = re.search(r"<can (\w+)[ _]*>>$", commands[0])
    if commands[0].endswith(" _>") or m is None:
        return None
    k = ("red", "green", "blue", "yellow").index(m.group(1))
    return round(100 * float(np.hypot(*(env.cans[k] - env.cans0[k]))), 1)


def beside_cm(env):
    """how far the can really is outside the tolerance of its target at the end (below 0 = inside); None without a TRANSPORT"""
    return None if env.only_grab or env._goal is None else round(-100 * float(env._margin(env._goal)), 1)


def policy_net(name):
    """'today' = the teacher as it drives now (obs_v1, script for other targets), 'widened' = the teacher net asked for every
    target, a name with .npz = that file as the robot loads it (also two nets with a handover), else an obs_v2 checkpoint on the share"""
    hexapush()
    from robot.planner.rl_push import NumpyRLPushNet, load_rl_checkpoint
    if name.endswith(".npz"):
        return load_rl_checkpoint(rl_dir() / name)[0]
    net = widened() if name == "widened" else load_rl_checkpoint(rl_dir() / f"{TEACHER if name == 'today' else name}.pt")[0]
    sd = {k: v.detach().numpy() for k, v in net.state_dict().items()}
    return NumpyRLPushNet(sd, obs_dim=net.obs_dim, act_dim=net.act_dim, hidden=net.hidden)


def widened():
    """obs_v2 torch net that answers like the teacher net"""
    hexapush()
    import torch
    from robot.planner.rl_push import OBS_V2_DIM, load_rl_checkpoint, make_rl_push_net, widen_v1_to_v2
    net, _ = load_rl_checkpoint(rl_dir() / f"{TEACHER}.pt")
    w = widen_v1_to_v2({k: v.detach().numpy() for k, v in net.state_dict().items()})
    out = make_rl_push_net(OBS_V2_DIM, net.act_dim, net.hidden)
    out.load_state_dict({k: torch.from_numpy(np.array(v)) for k, v in w.items()})
    return out


# ---------------------------------------------------------------- whole episodes: evaluation and teacher export
KEEP = ("kind", "task", "reason", "true", "alone", "steps", "blocked", "captured", "wrong_capture", "foreign_moved_cm", "regrabs", "slip", "gyro", "noise", "pose_err_cm")
MORE = ("gait", "beside")                                     # HexaPush from 3df64a1 on


def _episode(job):
    name, noise, seed, record, tasks, world = job
    import torch
    torch.set_num_threads(1)
    if name not in _episode.nets:
        _episode.nets[name] = policy_net(name)
    env = make_env(noise, net=_episode.nets[name], tasks=tasks, world=world)
    X, move, track = [], env._move, []

    def noted(a):
        """a drive action chosen where an obs_v2 net would be asked, and the reward until the next one"""
        from robot.planner.rl_push import legal_action_mask
        o, m = env.stack.rl.obs_v2, legal_action_mask(env.bits)
        ask = o is not None and 0 <= a < 7 and abs(float(env._raw["head_pan_deg"])) <= 1.0
        r = move(a)
        e, yaw = env.stack.pf.pose[:2] - env.pose[:2], math.degrees(math.remainder(env.stack.pf.pose[2] - env.pose[2], math.tau))
        track.append([round(100 * float(e[0]), 1), round(100 * float(e[1]), 1), round(float(yaw), 1), int(env.held[env.tc])])
        if ask:
            X.append([o.copy(), a, m, r])
        elif X:
            X[-1][3] += r
        return r
    if record:
        env._move = noted
    try:
        info = env.rollout(seed=seed)
        end = info["reward"] - sum(x[3] for x in X) if X else 0.0
        row = {k: info[k] for k in KEEP} | {k: info[k] for k in MORE if k in info} | {"policy": name, "seed": seed, "reward": info["reward"], "ref_search_steps": info.get("ref_search_steps"), "net_steps": len(X), "yaw_err_deg": info.get("yaw_err_deg"), "pose_track": track, "beside_cm": beside_cm(env), "held_end": bool(env.held[env.tc]), "avoided_moved_cm": avoided_moved_cm(env, [c for c in env.stack.commands if c.startswith("<GRAB")])}
        if not X:
            return row, None
        X[-1][3] += end                                       # reward of the end (and rounding)
        return row, (np.stack([x[0] for x in X]), np.array([x[1] for x in X]), np.stack([x[2] for x in X]), np.array([x[3] for x in X], np.float32))
    finally:
        env.close()


_episode.nets = {}


def episodes(names, n, noise, workers, seed0, record=False, tasks="", world=""):
    jobs = [(p, noise, seed0 + i, record, tasks, world) for p in names for i in range(n)]
    if workers <= 1:
        return [_episode(j) for j in jobs]
    with mp.get_context("spawn").Pool(workers) as pool:
        return pool.map(_episode, jobs, chunksize=max(1, min(8, len(jobs) // (workers * 4) or 1)))


def summary(rows):
    o = {}
    for k in ("all", "goal", "rail", "point", "grab", "avoid", "second", "hidden", "red", "green", "blue", "yellow"):
        q = [r for r in rows if k in ("all", r["kind"], ("red", "green", "blue", "yellow")[r["task"] // 2])]
        if q:
            m = lambda key: round(100 * float(np.mean([r[key] for r in q])), 1)
            o[k] = {"n": len(q), "alone%": m("alone"), "true%": m("true"), "false_done%": round(100 * float(np.mean([r["reason"] == "DONE" and not r["true"] for r in q])), 1),
                    "failed%": round(100 * float(np.mean([r["reason"].startswith("FAILED") for r in q])), 1), "wrong_capture%": m("wrong_capture"),
                    "foreign_cm_mean": round(float(np.mean([r["foreign_moved_cm"] for r in q])), 1), "steps_med": float(np.median([r["steps"] for r in q])),
                    "reward": round(float(np.mean([r["reward"] for r in q])), 2)}
            v = [r["avoided_moved_cm"] for r in q if r["avoided_moved_cm"] is not None]
            z = [r for r in q if r["reason"] == "DONE" and r["beside_cm"] is not None]      # the robot itself says: brought there
            if z:
                o[k]["at_done"] = {"n": len(z), "true%": round(100 * float(np.mean([r["true"] for r in z])), 1), "beside_cm_med": round(float(np.median([r["beside_cm"] for r in z])), 1),
                                   "pose_err_cm_med": round(float(np.median([r["pose_err_cm"] for r in z])), 1), "gripper_empty%": round(100 * float(np.mean([not r["held_end"] for r in z])), 1)}
            y = [r["ref_search_steps"] for r in q if r["ref_search_steps"] is not None]      # looking for the can named in the target, before the GRAB
            if y:
                o[k]["ref_search%"], o[k]["ref_search_steps_med"] = round(100 * float(np.mean(np.array(y) > 0)), 1), float(np.median([x for x in y if x] or [0]))
            if v:
                o[k]["avoided_moved_5cm%"], o[k]["n_avoid"] = round(100 * float(np.mean(np.array(v) > 5)), 1), len(v)
    return o


def export(a):
    t0 = time.time()
    R = episodes(["today"], a.episodes, a.noise, a.workers, a.seed * 10_000_019 + 1, True)
    P = [(i, r, x) for i, (r, x) in enumerate(R) if x is not None]
    data = {"obs": np.concatenate([x[0] for _, _, x in P]), "action": np.concatenate([x[1] for _, _, x in P]), "legal_mask": np.concatenate([x[2] for _, _, x in P]),
            "reward": np.concatenate([x[3] for _, _, x in P]), "episode_id": np.concatenate([np.full(len(x[1]), i) for i, _, x in P]),
            "true": np.array([r["true"] for r, _ in R]), "alone": np.array([r["alone"] for r, _ in R])}
    np.savez_compressed(rl_dir() / f"{a.tag}_teacher.npz", **data)
    return [{"stage": "export", "tag": a.tag, "teacher": TEACHER, "episodes": len(R), "net_steps": len(data["action"]), "noise": a.noise,
             "action_hist": np.bincount(data["action"], minlength=7).tolist(), "eval": summary([r for r, _ in R]), "minutes": round((time.time() - t0) / 60, 1)}]


def evaluate(a):
    t0 = time.time()
    rows = [r for r, _ in episodes(a.policy, a.episodes, a.noise, a.workers, EVAL_SEED + a.seed * 1_000_003, bool(a.rows), a.tasks, a.world)]
    if a.rows:                                                # one line per task, before anything is summarized
        with open(rl_dir() / f"{a.rows}_rows.jsonl", "w", encoding="utf-8") as f:
            f.writelines(json.dumps(r, default=lambda v: v.item()) + "\n" for r in rows)
    out = []
    for p in a.policy:
        q = [r for r in rows if r["policy"] == p]
        out.append({"stage": "eval", "policy": p, "noise": a.noise, "eval": summary(q), "by_noise_file": {w: summary([r for r in q if r["noise"] == w])["all"] for w in sorted({r["noise"] for r in q})}})
    A = {r["seed"]: r["alone"] for r in rows if r["policy"] == a.policy[0]}
    for o in out[1:]:
        d = [(r["alone"], A[r["seed"]]) for r in rows if r["policy"] == o["policy"]]
        o["paired_alone_against_" + a.policy[0]] = {"only_this": sum(x and not y for x, y in d), "only_that": sum(y and not x for x, y in d)}
    out[-1]["minutes"] = round((time.time() - t0) / 60, 1)
    return out


# ---------------------------------------------------------------- cloning
def bc(a):
    import torch
    import torch.nn.functional as F
    hexapush()
    from robot.planner.rl_push import save_rl_checkpoint
    torch.manual_seed(a.seed)
    torch.set_num_threads(a.workers)
    d = np.load(rl_dir() / f"{a.data}_teacher.npz")
    ep, act = d["episode_id"], d["action"].astype(np.int64)
    R = returns(d["reward"], ep, a.gamma)
    mask = d["legal_mask"].copy()
    mask[np.arange(len(act)), act] = True
    ids = np.unique(ep)
    np.random.default_rng(a.seed).shuffle(ids)
    va = np.isin(ep, ids[:max(1, len(ids) // 10)])
    good = d["alone"][ep] | va if a.only_good else np.ones(len(ep), bool)     # actions are cloned from episodes that worked, values from all
    T = lambda x, k: torch.from_numpy(np.ascontiguousarray(x[k]))
    tr = [T(x, ~va) for x in (d["obs"], act, mask, R, good)]
    te = [T(x, va) for x in (d["obs"], act, mask, R)]
    net, log = widened(), []
    opt = torch.optim.Adam(net.parameters(), lr=a.lr or 1e-3)

    def val():
        with torch.no_grad():
            lg, v = net(te[0])
            lg = lg.masked_fill(~te[2], -1e9)
            return float(F.cross_entropy(lg, te[1])), float((lg.argmax(1) == te[1]).float().mean()), float(1 - F.mse_loss(v, te[3]) / te[3].var())
    log.append(val())
    best = (log[0][0], {k: v.clone() for k, v in net.state_dict().items()}, 0)
    for e in range(1, a.epochs + 1):
        for i in torch.randperm(len(tr[0])).split(1024):
            lg, v = net(tr[0][i])
            ce = F.cross_entropy(lg.masked_fill(~tr[2][i], -1e9), tr[1][i], reduction="none")
            loss = (ce * tr[4][i]).sum() / tr[4][i].sum().clamp(min=1) + 0.05 * F.mse_loss(v, tr[3][i])
            opt.zero_grad(); loss.backward(); opt.step()
        log.append(val())
        if log[-1][0] < best[0]:
            best = (log[-1][0], {k: v.clone() for k, v in net.state_dict().items()}, e)
        print("bc", e, [round(x, 3) for x in log[-1]], flush=True)
    net.load_state_dict(best[1])
    save_rl_checkpoint(net, rl_dir() / f"{a.tag}.pt", extra={"stage": "bc", "data": a.data})
    f = lambda x: dict(zip(("ce", "acc", "value_r2"), [round(q, 3) for q in x]))
    return [{"stage": "bc", "tag": a.tag, "data": a.data, "n_train": int((~va).sum()), "n_val": int(va.sum()), "start": f(log[0]), "best": f(log[best[2]]), "best_epoch": best[2]}]


# ---------------------------------------------------------------- PPO
def _worker(conn, noise, seeds, reward, tasks="", world=""):
    import torch
    torch.set_num_threads(1)
    envs = [make_env(noise, reward, tasks=tasks, world=world) for _ in seeds]

    def fresh(e, seed=None):
        o, i = e.reset(seed)
        while e.done:                                         # over before the net was asked
            o, i = e.reset()
        return o, i["legal_mask"]
    while True:
        cmd, data = conn.recv()
        if cmd == "reset":
            out = [fresh(e, s) for e, s in zip(envs, seeds)]
            conn.send((np.stack([o for o, _ in out]), np.stack([m for _, m in out])))
        elif cmd == "step":
            O, Rw, D, Tr, M, L, St = [], [], [], [], [], [], []
            for e, act in zip(envs, data):
                o, r, d, i = e.step(int(act))
                m, l = i["legal_mask"], o
                if d:
                    St.append({k: i[k] for k in KEEP})
                    o, m = fresh(e)
                O.append(o), Rw.append(r), D.append(d), Tr.append(bool(d and i["truncated"])), M.append(m), L.append(l)
            conn.send((np.stack(O), np.array(Rw, np.float32), np.array(D), np.array(Tr), np.stack(M), np.stack(L), St))
        else:
            for e in envs:
                e.close()
            return


def ppo(a):
    import torch
    import torch.nn.functional as F
    hexapush()
    from robot.planner.rl_push import load_rl_checkpoint, save_rl_checkpoint
    torch.manual_seed(a.seed)
    torch.set_num_threads(a.threads)
    load = lambda: load_rl_checkpoint(rl_dir() / f"{a.init}.pt")[0] if a.init else widened()
    net, ref = load().train(), load().eval()
    assert net.obs_dim == 46
    opt = torch.optim.Adam(net.parameters(), lr=a.lr or 3e-4, eps=1e-5)
    N, H = a.workers * a.envs_per_worker, a.rollout
    ctx, pipes, procs = mp.get_context("spawn"), [], []
    for w in range(a.workers):
        k = range(w * a.envs_per_worker, (w + 1) * a.envs_per_worker)
        p, c = ctx.Pipe()
        q = ctx.Process(target=_worker, args=(c, a.noise, [(a.seed + 1) * 10_000_019 + 101 * i for i in k], a.reward, a.tasks, a.world), daemon=True)
        q.start()
        c.close()                                             # so that a dead worker ends the run instead of hanging it
        pipes.append(p), procs.append(q)

    def ask(cmd, data=None):
        for i, p in enumerate(pipes):
            p.send((cmd, None if data is None else data[i]))
        return [np.concatenate(x) if isinstance(x[0], np.ndarray) else sum(x, []) for x in zip(*[p.recv() for p in pipes])]
    T = lambda x: torch.from_numpy(np.ascontiguousarray(x))
    obs, msk = ask("reset")
    n_upd, warm = max(1, a.steps // (N * H)), a.value_warmup
    rows, stats, t0, var = [], [], time.time(), 1.0
    try:
        for upd in range(1, n_upd + 1):
            B = {k: [] for k in ("o", "m", "a", "lp", "v", "r", "d")}
            for _ in range(H):
                with torch.no_grad():
                    lg, v = net(T(obs))
                    dist = torch.distributions.Categorical(logits=lg.masked_fill(~T(msk), -1e9))
                    act = dist.sample()
                    lp = dist.log_prob(act).numpy()
                o2, r, d, tr, m2, last, st = ask("step", np.array_split(act.numpy(), a.workers))
                if tr.any():                                  # time over: nothing really ended
                    with torch.no_grad():
                        r[tr] += a.gamma * net(T(last[tr]))[1].numpy()
                for k, x in zip(B, (obs, msk, act.numpy(), lp, v.numpy(), r, d.astype(np.float32))):
                    B[k].append(x)
                obs, msk = o2, m2
                stats += st
            B = {k: np.stack(x) for k, x in B.items()}
            with torch.no_grad():
                nv = net(T(obs))[1].numpy()
            adv, g = np.zeros((H, N), np.float32), np.zeros(N, np.float32)
            for t in range(H - 1, -1, -1):
                g = B["r"][t] + a.gamma * nv * (1 - B["d"][t]) - B["v"][t] + a.gamma * a.lam * (1 - B["d"][t]) * g
                adv[t], nv = g, B["v"][t]
            ret = adv + B["v"]
            var = 1 - float(np.var(ret - B["v"]) / max(np.var(ret), 1e-6))
            fl = lambda x: T(x.reshape(H * N, *x.shape[2:]))
            O, M, A, L, Ad, Rt = (fl(x) for x in (B["o"], B["m"], B["a"], B["lp"], adv, ret))
            anchor = max(a.bc_floor, a.bc_coef * max(0.0, 1 - (upd - 1) / max(1, a.bc_decay * n_upd)))
            kls = []
            for _ in range(a.epochs if upd > warm else 2 * a.epochs):
                for i in torch.randperm(H * N).split(a.minibatch):
                    lg, v = net(O[i])
                    lg = lg.masked_fill(~M[i], -1e9)
                    dist = torch.distributions.Categorical(logits=lg)
                    logr = dist.log_prob(A[i]) - L[i]
                    ad = (Ad[i] - Ad[i].mean()) / (Ad[i].std() + 1e-8)
                    pl = -torch.min(logr.exp() * ad, logr.exp().clamp(1 - a.clip, 1 + a.clip) * ad).mean() - a.ent_coef * dist.entropy().mean()
                    kl0 = 0.0
                    if anchor > 0 or upd <= warm:
                        with torch.no_grad():
                            rp = torch.log_softmax(ref(O[i])[0].masked_fill(~M[i], -1e9), -1)
                        kl0 = F.kl_div(torch.log_softmax(lg, -1), rp, log_target=True, reduction="batchmean")
                    # first updates: only the value learns (rewards are new to it), the policy is held at its start
                    loss = a.vf_coef * F.mse_loss(v, Rt[i]) + (5.0 * kl0 if upd <= warm else pl + anchor * kl0)
                    opt.zero_grad(); loss.backward()
                    torch.nn.utils.clip_grad_norm_(net.parameters(), 0.5)
                    opt.step()
                    kls.append(float((logr.exp() - 1 - logr).mean().detach()))
            if upd % a.log_every == 0 or upd == n_upd:
                q = stats[-300:]
                rows.append({"stage": "ppo_log", "tag": a.tag, "update": upd, "steps": upd * N * H, "episodes": len(stats), "alone%": round(100 * float(np.mean([s["alone"] for s in q])), 1),
                             "by_kind": {k: round(100 * float(np.mean([s["alone"] for s in q if s["kind"] == k])), 1) for k in sorted({s["kind"] for s in q})} if q else {},
                             "foreign_cm": round(float(np.mean([s["foreign_moved_cm"] for s in q])), 1), "value_explained": round(var, 2), "kl": round(float(np.mean(kls)), 4), "minutes": round((time.time() - t0) / 60, 1)})
                print(json.dumps(rows[-1]), flush=True)
            if upd % max(1, n_upd // 4) == 0 or upd == n_upd:
                save_rl_checkpoint(net, rl_dir() / f"{a.tag}_u{upd}.pt", extra={"stage": "ppo", "update": upd})
        save_rl_checkpoint(net, rl_dir() / f"{a.tag}.pt", extra={"stage": "ppo", "update": n_upd, "init": a.init or TEACHER})
    finally:
        for p in pipes:
            try:
                p.send(("close", None))
            except OSError:
                pass
        for q in procs:
            q.join(timeout=10)
    return rows + [{"stage": "ppo", "tag": a.tag, "minutes": round((time.time() - t0) / 60, 1), "steps_per_s": round(n_upd * N * H / (time.time() - t0)), "args": {k: v for k, v in vars(a).items() if k not in ("cmd", "policy")}}]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--stage", required=True, choices=["export", "bc", "ppo", "eval"])
    ap.add_argument("--tag", default="rl2")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--out", default="")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--noise", default="obsv2_noise_v1b:0.8,obsv2_noise_v0:0.2")
    ap.add_argument("--reward", default="", help="overrides of RewardParamsV2, e.g. avoid_move_scale=-15+avoid_wrong_capture=-1.5")
    ap.add_argument("--episodes", type=int, default=400)
    ap.add_argument("--policy", nargs="+", default=["today"])
    ap.add_argument("--rows", default="", help="eval: also store one line per task as <name>_rows.jsonl next to the RL weights (net_steps = drive steps where the net is asked)")
    ap.add_argument("--data", default="bc2")
    ap.add_argument("--only-good", action="store_true")
    ap.add_argument("--init", default="", help="obs_v2 checkpoint; empty = the teacher net widened")
    ap.add_argument("--steps", type=int, default=3_000_000)
    ap.add_argument("--envs-per-worker", type=int, default=4)
    ap.add_argument("--rollout", type=int, default=128)
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--minibatch", type=int, default=1024)
    ap.add_argument("--lr", type=float, default=None)
    ap.add_argument("--gamma", type=float, default=0.99)
    ap.add_argument("--lam", type=float, default=0.95)
    ap.add_argument("--clip", type=float, default=0.2)
    ap.add_argument("--vf-coef", type=float, default=0.05, help="returns reach about 15, hence small")
    ap.add_argument("--ent-coef", type=float, default=0.01)
    ap.add_argument("--bc-coef", type=float, default=0.5)
    ap.add_argument("--bc-decay", type=float, default=0.5)
    ap.add_argument("--bc-floor", type=float, default=0.0, help="ppo: the anchor never falls below this")
    ap.add_argument("--tasks", default="", help="ppo, eval: shares of the task kinds, e.g. avoid:0.4,goal:0.6; empty = those of the environment")
    ap.add_argument("--world", default="", help='ppo, eval: more arguments of the environment, e.g. profile="robot_v5"+gait=[0.75,1.10]+gait_yaw=[-2,2]')
    ap.add_argument("--value-warmup", type=int, default=5)
    ap.add_argument("--log-every", type=int, default=10)
    ap.add_argument("--hexapush-commit", default="", help="worker PC: check HexaPush out at this commit first")
    a = ap.parse_args()
    head = pin_hexapush(a.hexapush_commit)
    rows = {"export": export, "bc": bc, "ppo": ppo, "eval": evaluate}[a.stage](a)
    for r in rows:
        r["hexapush"] = head
        print(json.dumps(r), flush=True)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        with open(a.out, "a", encoding="utf-8") as f:
            f.writelines(json.dumps(r) + "\n" for r in rows)


if __name__ == "__main__":
    main()
