"""Learn to drive around a marked can from HexaPush's AvoidTeacher (plan and rules: PLAN_OBSV2_LEHRER.md).

The teacher is a mixture: the planner where a marked can is close to the way or to the robot, o2m_p1_s3 everywhere else.

    chain    check of the teacher -> round 0 (the teacher drives) -> rounds 1..3 (the net drives, the teacher labels) -> students
             seeds 1 and 2; the rules of the plan are applied on the way and stop it. Finished parts are kept and read again
    student  second attempt, two nets with a switch: the student learns from the planner's steps only and drives only where the
             planner would be asked, o2m_p1_s3 everywhere else. First from the data at hand, then --more rounds driven that way.
             Set D after every round, set B only if the last round passes on D
    handover "deliver first" (user 2026-12-30): the student drives around, but once an order has made no way for P steps, or the
             student has driven B steps of it, o2m_p1_s3 drives that order to its end ("sh<P>-<B>_<net>"). No learning. P and B are
             chosen on set H, judged once on set E
    base     the same handover on top of the net of the robot ("<name>@today", ppo_e6_s0 with its own 36 values) and of o2m_p1_s3,
             tasks with a goal as target only: the old net knows no other target. Set F
    check    any policies on the fixed tasks of set A or B ("mix" = the teacher, "sw_<net>" = the net where the
             planner would be asked and o2m_p1_s3 everywhere else, else a checkpoint on the share)

    python -m netresearch.hexa_teach run --stage chain --tag t1 --workers 14 --out results/hexa_teach.jsonl
    python -m netresearch.hexa_teach run --stage check --set B --policy o2m_p1_s3 t1_s0 --workers 14 --out ...

PPO afterwards: hexa_rl2 --stage ppo --init t1_s0 --tasks ... --bc-floor 0.1. Everybody drives greedily here."""
import argparse, json, math, multiprocessing as mp, re, time
from dataclasses import replace
from pathlib import Path

import numpy as np

from .hexa_rl import hexapush, pin_hexapush, returns, rl_dir
from .hexa_rl2 import avoided_moved_cm, make_env, policy_net

BASE = "o2m_p1_s3"
NOISE = "obsv2_noise_v2b:0.8,obsv2_noise_v0:0.2"
TASKS = "avoid:0.4,goal:0.2,rail:0.15,point:0.15,grab:0.1"
OTHERS = ("goal", "rail", "point", "grab")
SETS = {"A": 960_000_000, "B": 970_000_000, "C": 980_000_000, "D": 990_000_000, "H": 1_040_000_000, "E": 1_050_000_000, "F": 1_060_000_000,
        "tryD": 1_009_000_000, "tryB": 1_019_000_000}      # try-outs of the program must not see the real sets
TRAIN_SEED = 1_000_000_000
TEMP, MATTERS, FACTOR = 0.5, 1.5, 4.0         # steps; steps; weight of the steps where the mark matters


# ---------------------------------------------------------------- labels
def soften(costs, temp=TEMP):
    """costs [7] with inf = not possible -> what the student is to answer"""
    c = np.asarray(costs, np.float64)
    ok = np.isfinite(c)
    p = np.zeros(len(c), np.float32)
    p[ok] = np.exp(-(c[ok] - c[ok].min()) / temp)
    return p / p.sum()


def switch_of(name):
    """"sw_<net>" -> (net, no limit), "sh<P>-<B>_<net>" -> (net, P, B), else None"""
    m = re.fullmatch(r"sw_(.+)|sh(\d+)-(\d+)_(.+)", name)
    return None if not m else (m[1], math.inf, math.inf) if m[1] else (m[4], int(m[2]), int(m[3]))


def nets_of(by):
    """-> (names of the base net, of the second net)"""
    by, _, base = by.partition("@")
    return base or BASE, (switch_of(by) or (by,))[0]


def masked_softmax(logits, mask):
    x = np.where(mask, np.asarray(logits, np.float64), -np.inf)
    x = np.exp(x - x.max())
    return (x / x.sum()).astype(np.float32)


class Driver:
    """Stands where the push net stands. by: "mix" or a net drives; with label the teacher answers in every step where the net is asked."""

    def __init__(self, by, base, net, label):
        from sim.avoid_teacher import AvoidTeacher
        by = by.partition("@")[0]
        self.obs_dim = (base if by == "mix" or switch_of(by) else net).obs_dim        # an old net gets the 36 values it knows, as on the robot
        self.by, self.base, self.net, self.label = by, base, net, label
        self.teacher, self.blind, self.unmarked, self.of = AvoidTeacher(), AvoidTeacher(), None, None
        self.X, self.asked, self.calls, self.switches, self.last = [], 0, 0, 0, None
        self.running, self.used, self.over, self.handed = None, 0, False, 0

    def matters(self, stack, mask, costs):
        """would the same teacher do something clearly worse if the can were not marked?"""
        order = stack.order
        if self.of is not order:
            self.of, self.unmarked = order, replace(order, avoid=())
        try:
            stack.order = self.unmarked
            c = self.blind.costs(stack, mask)
        finally:
            stack.order = order
        return bool(np.isfinite(c).any() and costs[int(np.argmin(c))] - costs.min() > MATTERS)

    def act_greedy(self, obs, mask=None):
        stack, m = self.env.stack, np.ones(7, bool) if mask is None else np.asarray(mask, bool)
        self.calls += 1
        costs = None
        if self.by == "mix" or self.label:
            costs = self.teacher.costs(stack, mask) if self.teacher.asked(stack) else None
            if costs is not None and not np.isfinite(costs).any():
                costs = None
        sw = switch_of(self.by)
        near = self.teacher.asked(stack) if sw else costs is not None
        if sw:
            if self.running is not stack.order:
                self.running, self.used, self.over = stack.order, 0, False
            self.over |= near and (stack.no_progress_steps >= sw[1] or self.used >= sw[2])
            near = near and not self.over
            self.used += near
        self.asked += near
        self.switches += self.last is not None and near != self.last
        self.last = near
        a = (int(np.argmin(costs)) if costs is not None else self.base.act_greedy(obs, mask)) if self.by == "mix" else (self.base.act_greedy(obs, mask) if sw and not near else self.net.act_greedy(stack.rl.obs_v2 if sw else obs, mask))
        if self.label:
            if costs is None:
                goal, c, w = masked_softmax(self.base.logits(obs), m), np.full(7, np.nan, np.float32), 1.0
            else:
                goal, c, w = soften(costs), costs, FACTOR if self.matters(stack, mask, costs) else 1.0
            self.X.append([np.array(obs, np.float32), a, m.copy(), goal, c, w, 0.0])
        return a


def _drive(job):
    by, seed, tasks, noise, label = job
    import torch
    torch.set_num_threads(1)
    hexapush()
    names = nets_of(by)
    for n in names:
        if n != "mix" and n not in _drive.nets:
            _drive.nets[n] = policy_net(n)
    d = Driver(by, _drive.nets[names[0]], _drive.nets.get(names[1]), label)
    env = make_env(noise, net=d, tasks=tasks)
    d.env, move, t0, given = env, env._move, time.time(), [0.0]

    def noted(a):
        r = move(a)
        given[0] += r
        if d.X:                                               # what comes before the first question belongs to no action
            d.X[-1][6] += r
        return r
    env._move = noted
    try:
        i = env.rollout(seed=seed)
        cm = avoided_moved_cm(env, [c for c in env.stack.commands if c.startswith("<GRAB")])
        row = {k: i[k] for k in ("kind", "reason", "true", "alone", "steps", "gyro", "noise", "foreign_moved_cm")} | {
            "policy": by, "seed": seed, "reward": i["reward"], "marked_cm": cm, "solved": bool(i["alone"] and (i["kind"] != "avoid" or cm <= 5)),
            **at_goal(env, i), "net_steps": d.calls, "teacher_steps": d.asked, "switches": d.switches, "sec": round(time.time() - t0, 1)}
        if not d.X:
            return row, None
        d.X[-1][6] += i["reward"] - given[0]                  # reward of the end
        return row, [np.stack([x[k] for x in d.X]) if k in (0, 2, 3, 4) else np.array([x[k] for x in d.X], np.int64 if k == 1 else np.float32) for k in range(7)]
    finally:
        env.close()


_drive.nets = {}


def at_goal(env, i):
    """to_goal: the target is a goal board; at_14: delivered if a can up to 14 cm beside its middle counts, too (user 2026-12-30)"""
    from robot.language.geometry import CAN_R
    from robot.language.resolver import goal_margin
    from robot.language.world import WorldState
    g, to = env._goal, any(c.startswith("<TRANSPORT _ <in_front_of near _ <goal") for c in env.stack.commands)
    if not to or g is None or i["reason"] != "DONE":
        return {"to_goal": to, "at_14": False}
    x, y = env.cans[env.tc]
    w = WorldState(tuple(env.pose), {k: tuple(env.cans[k]) for k in range(4)})
    return {"to_goal": to, "at_14": bool(abs(y - g.anchor.xy[1]) <= 0.14 and goal_margin(g, (x, g.anchor.xy[1]), CAN_R, w) >= 0)}


def drives(jobs, workers):
    if workers <= 1:
        return [_drive(j) for j in jobs]
    with mp.get_context("spawn").Pool(workers) as pool:
        return pool.map(_drive, jobs, chunksize=2)


# ---------------------------------------------------------------- rounds and learning
def collect(tag, by, n, seed0, a):
    """n tasks driven by `by`, labelled by the teacher -> <tag>.npz and <tag>_rows.jsonl on the share"""
    f = rl_dir() / f"{tag}.npz"
    if not f.exists():
        t0, R = time.time(), drives([(by, seed0 + i, a.tasks, a.noise, True) for i in range(n)], a.workers)
        with open(rl_dir() / f"{tag}_rows.jsonl", "w", encoding="utf-8") as g:
            g.writelines(json.dumps(r, default=lambda v: v.item()) + "\n" for r, _ in R)
        P = [(i, x) for i, (_, x) in enumerate(R) if x is not None]
        d = {k: np.concatenate([x[j] for _, x in P]) for j, k in enumerate(("obs", "action", "mask", "goal", "costs", "weight", "reward"))}
        tmp = f.with_name(f.stem + "_part.npz")
        np.savez_compressed(tmp, episode_id=np.concatenate([np.full(len(x[1]), i) for i, x in P]), minutes=(time.time() - t0) / 60, **d)
        tmp.replace(f)
    d, rows = np.load(f), [json.loads(x) for x in open(rl_dir() / f"{tag}_rows.jsonl", encoding="utf-8")]
    q = np.isfinite(d["costs"]).any(1)
    av = [r for r in rows if r["kind"] == "avoid"]
    return {"stage": "collect", "tag": tag, "by": by, "tasks": len(rows), "steps": len(q), "teacher%": round(100 * float(q.mean()), 1), "matters%_of_asked": round(100 * float((d["weight"][q] > 1).mean()), 1),
            "avoid_n": len(av), "avoid_solved": sum(r["solved"] for r in av), "sec_per_avoid_task": round(float(np.mean([r["sec"] for r in av])), 1), "minutes": round(float(d["minutes"]), 1)}


def measure(net, d, idx):
    """how well the net copies: on the planner's steps, on those where the mark matters, on the others"""
    import torch
    with torch.no_grad():
        lg = net(torch.from_numpy(d["obs"][idx]))[0].numpy()
    lg = np.where(d["mask"][idx], lg, -1e9)
    act, c, w = lg.argmax(1), d["costs"][idx], d["weight"][idx]
    q = np.isfinite(c).any(1)
    out = {"agree_base%": round(100 * float((act[~q] == d["goal"][idx][~q].argmax(1)).mean()), 1)} if (~q).any() else {}
    for k, s in (("asked", q), ("matters", q & (w > 1))):
        if s.any():
            e = np.minimum(np.where(np.isfinite(c[s]), c[s], np.inf)[np.arange(s.sum()), act[s]] - np.nanmin(np.where(np.isfinite(c[s]), c[s], np.nan), 1), 20.0)
            out[k] = {"n": int(s.sum()), "agree%": round(100 * float((act[s] == d["goal"][idx][s].argmax(1)).mean()), 1), "excess_steps": round(float(e.mean()), 2), "excess>1.5%": round(100 * float((e > 1.5).mean()), 1)}
    return out


def fit(tag, data, seed, a, planner_only=False):
    """clone the labels of all rounds (planner_only: of the planner's steps), starting from o2m_p1_s3; the value head learns the returns of whoever drove"""
    import torch
    import torch.nn.functional as F
    hexapush()
    from robot.planner.rl_push import load_rl_checkpoint, save_rl_checkpoint
    t0 = time.time()
    torch.manual_seed(seed)
    torch.set_num_threads(a.threads)
    parts, off = [], 0
    for t in data:
        z = dict(np.load(rl_dir() / f"{t}.npz"))
        z["ret"] = returns(z["reward"], z["episode_id"], a.gamma).astype(np.float32)
        z["episode_id"] = z["episode_id"] + off
        off = int(z["episode_id"].max()) + 1
        parts.append(z)
    d = {k: np.concatenate([p[k] for p in parts]) for k in ("obs", "mask", "goal", "costs", "weight", "ret", "episode_id")}
    if planner_only:
        q = np.isfinite(d["costs"]).any(1)
        d = {k: v[q] for k, v in d.items()}
    ids = np.unique(d["episode_id"])
    np.random.default_rng(seed).shuffle(ids)
    va = np.isin(d["episode_id"], ids[:max(1, len(ids) // 10)])
    T = lambda k, s: torch.from_numpy(np.ascontiguousarray(d[k][s]))
    tr, te = ([T(k, s) for k in ("obs", "mask", "goal", "weight", "ret")] for s in (~va, va))
    net = load_rl_checkpoint(rl_dir() / f"{BASE}.pt")[0]
    opt = torch.optim.Adam(net.parameters(), lr=a.lr)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, a.epochs, eta_min=a.lr / 20)

    def losses(o, m, g, w, r):
        h = net.body(o)
        lg, v = net.policy(h), net.value(h.detach()).squeeze(-1)      # the value must not bend the body: its error is far larger than the answer's (run t1)
        ce = -(g * torch.log_softmax(lg.masked_fill(~m, -1e9), -1)).sum(1)
        return (ce * w).sum() / w.sum(), F.mse_loss(v, r)

    def val():
        with torch.no_grad():
            return float(losses(*te)[0])
    start, best = val(), (math.inf, None, 0)
    for e in range(1, a.epochs + 1):
        for i in torch.randperm(len(tr[0])).split(1024):
            ce, v = losses(*(x[i] for x in tr))
            opt.zero_grad(); (ce + 0.05 * v).backward(); opt.step()
        sched.step()
        now = val()
        if now < best[0]:
            best = (now, {k: x.clone() for k, x in net.state_dict().items()}, e)
        if e % 10 == 0:
            print("fit", tag, e, round(now, 4), flush=True)
    net.load_state_dict(best[1])
    save_rl_checkpoint(net, rl_dir() / f"{tag}.pt", extra={"stage": "teach", "data": list(data), "init": BASE})
    return {"stage": "fit", "tag": tag, "data": list(data), "seed": seed, "planner_only": planner_only, "n_train": int((~va).sum()), "n_val": int(va.sum()), "ce_start": round(start, 4), "ce_best": round(best[0], 4), "best_epoch": best[2],
            "train": measure(net, d, ~va), "val": measure(net, d, va), "minutes": round((time.time() - t0) / 60, 1)}


# ---------------------------------------------------------------- fixed tasks and rules
def sign_p(won, lost):
    """two-sided sign test"""
    n = won + lost
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, k) for k in range(min(won, lost) + 1)) / 2 ** n)


def check(policies, which, a):
    """240 avoid tasks and 100 of every other kind, the same for all; what was driven before is read again. -> {policy: {(kind, seed): row}}"""
    todo, G = [], {}
    kinds = [("avoid", a.n_avoid)] + [(k, a.n_other) for k in a.others]
    for p in policies:
        f = rl_dir() / f"{a.tag}_check{which}_{p}.jsonl"
        G[p] = {(r["kind"], r["seed"]): r for r in map(json.loads, open(f, encoding="utf-8"))} if f.exists() else {}
        if not G[p]:
            todo += [(p, SETS[which] + 1_000_000 * j + i, f"{k}:1", a.noise, False) for j, (k, n) in enumerate(kinds) for i in range(n)]
    for r, _ in drives(todo, a.workers) if todo else []:
        G[r["policy"]][(r["kind"], r["seed"])] = json.loads(json.dumps(r, default=lambda v: v.item()))
    for p in {j[0] for j in todo}:
        with open(rl_dir() / f"{a.tag}_check{which}_{p}.jsonl", "w", encoding="utf-8") as f:
            f.writelines(json.dumps(r) + "\n" for r in G[p].values())
    return G


def compare(G, p, which, ref=BASE):
    q, o = G[p], G[ref]
    av = [k for k in q if k[0] == "avoid"]
    ot = [k for k in q if k[0] != "avoid"]
    won, lost = sum(q[k]["solved"] and not o[k]["solved"] for k in av), sum(o[k]["solved"] and not q[k]["solved"] for k in av)
    m = lambda g, ks, f: round(100 * float(np.mean([g[k][f] for k in ks])), 2)
    return {"stage": "check", "set": which, "policy": p, "avoid_n": len(av), "avoid_solved": sum(q[k]["solved"] for k in av), "avoid_at_target": sum(q[k]["alone"] for k in av),
            "marked_over_5cm": sum(q[k]["marked_cm"] > 5 for k in av), "avoid_reward": round(float(np.mean([q[k]["reward"] for k in av])), 2), "avoid_steps_med": float(np.median([q[k]["steps"] for k in av])),
            "won": won, "lost": lost, "p": sign_p(won, lost), "others_alone%": m(q, ot, "alone"), "others_points": round(m(q, ot, "alone") - m(o, ot, "alone"), 2),
            "by_kind": {kind: m(q, [k for k in ot if k[0] == kind], "alone") for kind in OTHERS if any(k[0] == kind for k in ot)}, "sec_per_avoid_task": round(float(np.mean([q[k]["sec"] for k in av])), 1)}


def chain(a, say):
    G = {}

    def look(p):
        G.update(check([x for x in (BASE, p) if x not in G], "A", a))
        return say(compare(G, p, "A"))

    def rule(name, ok, **kw):
        say({"stage": "rule", "rule": name, "passed": bool(ok), **kw})
        return bool(ok)
    look(BASE)
    r = look("mix")
    if not rule("1 teacher", r["avoid_solved"] >= 64 and r["won"] > r["lost"] and r["p"] < 0.01 and r["others_points"] >= -3) and not a.ignore_rules:
        return
    data, solved, k = [], {}, 0
    while True:
        t = f"{a.tag}_r{k}"
        say(collect(t + "_data", "mix" if k == 0 else f"{a.tag}_r{k - 1}", a.episodes, TRAIN_SEED + 1_000_000 * k, a))
        data.append(t + "_data")
        say(fit(t, data, 0, a))
        r = look(t)
        solved[k] = r["avoid_solved"]
        if k == 1 and not rule("2 after round 1", solved[1] >= 35 and r["won"] > r["lost"] and r["p"] < 0.05) and not a.ignore_rules:
            return
        if k == 4 or (k == 3 and solved[3] - solved[2] < 8):
            break
        k += 1
    ok = rule("3 before PPO", r["avoid_solved"] >= 50 and r["others_points"] >= -3, rounds=k)
    if ok or a.ignore_rules:
        for s in (0, 1, 2):                                   # seed 0 again under its final name: the same data, the same start
            say(fit(f"{a.tag}_s{s}", data, s, a))
            look(f"{a.tag}_s{s}")


def good_enough(r):
    """the bar of the second attempt, the same on set D and on set B"""
    return bool(r["avoid_solved"] >= 60 and r["won"] > r["lost"] and r["p"] < 0.01 and r["others_points"] >= -3)


def student(a, say):
    G, D, B = {}, *(("tryD", "tryB") if a.ignore_rules else ("D", "B"))

    def look(p, which=D):
        g = G.setdefault(which, {})
        g.update(check([x for x in dict.fromkeys((BASE, p)) if x not in g], which, a))
        r = compare(g, p, which)
        q = [k for k in g[p] if k[0] != "avoid" and g[p][k]["teacher_steps"] > 0]
        if p != BASE and q:                                   # the other tasks in which student or planner were asked at all
            r["asked_others"] = {"n": len(q), "alone": sum(g[p][k]["alone"] for k in q), "base": sum(g[BASE][k]["alone"] for k in q)}
        r["switches_med"] = float(np.median([x["switches"] for k, x in g[p].items() if k[0] == "avoid"]))
        r["off_table"] = [k[1] for k, x in g[p].items() if x["reason"] == "off_table"]
        return say(r)
    look(BASE)
    data = [f"{a.data_tag}_r{k}_data" for k in range(4)]
    for k in range(a.more + 1):
        if k:
            t = f"{a.tag}_r{k}_data"
            say(collect(t, f"sw_{a.tag}_r{k - 1}", a.episodes, TRAIN_SEED + 1_000_000 * (3 + k), a))
            data.append(t)
        say(fit(f"{a.tag}_r{k}", data, 0, a, planner_only=True))
        r = look(f"sw_{a.tag}_r{k}")
    ok = good_enough(r)                                       # the last round counts, not the best one
    say({"stage": "rule", "rule": "last round on set D", "passed": ok})
    if ok or a.ignore_rules:
        look(BASE, B)
        say({"stage": "rule", "rule": "confirmed on set B", "passed": good_enough(look(f"sw_{a.tag}_r{a.more}", B))})
    look("mix")
    for s in (1, 2):                                          # how much a start value matters; nothing is chosen from these
        say(fit(f"{a.tag}_s{s}", data, s, a, planner_only=True))
        look(f"sw_{a.tag}_s{s}")


GRID = ("sh10-40", "sh20-60", "sh20-90", "sh40-60", "sh40-90")


def handover(a, say):
    net = a.policy[0]
    names = [BASE, f"sw_{net}"] + [f"{g}_{net}" for g in GRID]
    H = check(names, "H", a)
    R = {p: say(compare(H, p, "H")) for p in names}
    best = max(names[2:], key=lambda p: (R[p]["avoid_at_target"], R[p]["avoid_solved"]))
    say({"stage": "rule", "rule": "chosen on set H", "policy": best})
    E = check([BASE, f"sw_{net}", best], "E", a)
    R = {p: say(compare(E, p, "E")) for p in E}
    r, o = R[best], R[BASE]
    k = [x for x in E[best] if x[0] == "avoid"]
    won, lost = sum(E[best][x]["alone"] and not E[BASE][x]["alone"] for x in k), sum(E[BASE][x]["alone"] and not E[best][x]["alone"] for x in k)
    say({"stage": "rule", "rule": "deliver first, set E", "policy": best, "at_target_won_lost": [won, lost], "at_target_p": sign_p(won, lost),
         "passed": bool(r["avoid_at_target"] >= o["avoid_at_target"] - 0.05 * len(k) and r["won"] > r["lost"] and r["p"] < 0.01 and r["others_points"] >= -3)})


def base(a, say):
    """does the handover also work on top of the net the robot has today?"""
    net = a.policy[0]
    names = [BASE, net, "today", f"{net}@today"]
    G = {p: {k: r for k, r in g.items() if k[0] != "avoid" or r["to_goal"]} for p, g in check(names, "F", a).items()}
    ks = [k for k in G[BASE] if k[0] == "avoid"]
    for p, ref in ((BASE, "today"), (net, BASE), (f"{net}@today", "today"), (f"{net}@today", net)):
        r, o = compare(G, p, "F", ref), compare(G, ref, "F", ref)
        d = {f: [sum(G[p][k][f] and not G[ref][k][f] for k in ks), sum(G[ref][k][f] and not G[p][k][f] for k in ks)] for f in ("alone", "at_14")}
        say({**r, "ref": ref, "at_target_won_lost": d["alone"], "at_target_p": sign_p(*d["alone"]), "at_14": sum(G[p][k]["at_14"] for k in ks), "at_14_won_lost": d["at_14"],
             "passed": bool(r["avoid_at_target"] >= o["avoid_at_target"] - 0.05 * len(ks) and r["won"] > r["lost"] and r["p"] < 0.01 and r["others_points"] >= -3)})
    say({"stage": "base", "today": {f: sum(G["today"][k][f] for k in ks) for f in ("alone", "solved", "at_14")}, "n": len(ks)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--stage", required=True, choices=["chain", "student", "handover", "base", "check"])
    ap.add_argument("--tag", default="t1")
    ap.add_argument("--data-tag", default="t1", help="student: the rounds 0..3 of this chain are learned from first")
    ap.add_argument("--more", type=int, default=2, help="student: rounds driven with the switch")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--out", default="")
    ap.add_argument("--policy", nargs="+", default=[BASE])
    ap.add_argument("--set", default="A", choices=list(SETS))
    ap.add_argument("--noise", default=NOISE)
    ap.add_argument("--tasks", default=TASKS)
    ap.add_argument("--episodes", type=int, default=1000)
    ap.add_argument("--n-avoid", type=int, default=240)
    ap.add_argument("--n-other", type=int, default=100)
    ap.add_argument("--others", nargs="+", default=list(OTHERS))
    ap.add_argument("--epochs", type=int, default=60)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--gamma", type=float, default=0.99)
    ap.add_argument("--ignore-rules", action="store_true", help="only for a try-out with few tasks")
    ap.add_argument("--hexapush-commit", default="", help="worker PC: check HexaPush out at this commit first")
    a = ap.parse_args()
    head, t0 = pin_hexapush(a.hexapush_commit), time.time()

    def say(r):
        r = {**r, "chain": a.tag, "hexapush": head, "at_min": round((time.time() - t0) / 60, 1)}
        print(json.dumps(r), flush=True)
        if a.out:
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(r) + "\n")
        return r
    if a.stage == "chain":
        chain(a, say)
    elif a.stage == "student":
        student(a, say)
    elif a.stage == "handover":
        handover(a, say)
    elif a.stage == "base":
        base(a, say)
    else:
        ps = list(dict.fromkeys([BASE] + a.policy))
        G = check(ps, a.set, a)
        for p in ps:
            say(compare(G, p, a.set))


if __name__ == "__main__":
    main()
