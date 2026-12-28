"""How much of the failures of today's robot at free targets is the own position, how much the driving? (HighLevel 2026-12-28)

The same episodes of RLPushEnvV2 several times: pose as it is; pose exact in every frame ("+pose"); DONE only 2 cm inside the tolerance ("+edge2"); and the share of DONE that is
true, which is what a net could reach at most that always gets the can to where the map says. Nothing is trained here.

    python scripts/hexa_obsv2_ceiling.py --kind point --episodes 300 --workers 3"""
import argparse, json, re, sys
import multiprocessing as mp
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from netresearch import hexa_rl2 as Q  # noqa: E402

NOISE, SEED = "obsv2_noise_v1b:0.8,obsv2_noise_v0:0.2", 906_000_000


def target(commands):
    c = next((c for c in commands if c.startswith("<TRANSPORT")), "")
    m = re.match(r"<TRANSPORT _ <(\w+) \S+ _ <(\w+)", c)
    if not m:
        return "none"
    return {"corner": "corner", "rail": "in front of rail" if m[1] == "in_front_of" else "rail", "field": "field", "goal": "goal"}.get(m[2], "between" if m[1] == "between" else "can")


def one(job):
    name, kind, seed = job
    import torch
    torch.set_num_threads(1)
    net, exact = name.split("+")[0], "+pose" in name
    if net not in one.nets:
        one.nets[net] = Q.policy_net(net)
    env = Q.make_env(NOISE, net=one.nets[net])
    env.tasks = {kind: 1.0}
    try:
        import robot.planner.command_stack as C
        from dataclasses import replace
        one.check = one.check or C.check
        reserve = int(name.split("+edge")[1][0]) / 100 if "+edge" in name else 0.0

        def inside(o, w):
            """TRANSPORT to a free target ("+edge2": DONE only 2 cm inside the tolerance, on the robot's own map)"""
            c = one.check(o, w)
            return replace(c, done=False) if o.action == "TRANSPORT" and c.margin < reserve and not C.CommandStack._to_goal(o) else c
        C.check = inside
        env.reset(seed)
        pf, seen = env.stack.pf, [-1]
        goal, predict = pf._goal, pf._predict

        def _goal(g, s):
            ok = goal(g, s)
            if ok:
                seen[0] = env.t
            return ok

        def _predict():
            predict()
            pf.pose, pf.cov, pf._doubt = env.pose.copy(), np.eye(3) * 1e-10, 0
        pf._goal = _goal
        if exact:
            pf._predict = _predict
        env._until_asked()
        i = env.info()
        late = None                                           # DONE, but the environment never saw a TRANSPORT: what was really true?
        if env._goal is None and i["reason"] == "DONE":
            from robot.language.geometry import CAN_R
            from robot.language.resolver import goal_margin, resolve
            from robot.language.world import WorldState
            w = WorldState(tuple(env.pose), {k: tuple(env.cans[k]) for k in range(4)})
            w.carried = env.tc
            try:
                late = round(-100 * float(goal_margin(resolve(env.stack.commands[-1], w, "planner").goal, tuple(env.cans[env.tc]), CAN_R, w)), 1)
            except Exception as e:
                late = repr(e)[:80]
        return dict(log=i["log"][-4:], late=late, policy=name, seed=seed, kind=kind, target=target(env.stack.commands), reason=i["reason"], true=i["true"], alone=i["alone"], steps=i["steps"], gyro=i["gyro"],
                    pose_err_cm=i["pose_err_cm"], beside_cm=Q.beside_cm(env), held=bool(env.held[env.tc]), goal_seen_ago=None if seen[0] < 0 else env.t - seen[0])
    finally:
        env.close()


one.nets, one.check = {}, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", nargs="+", default=["point"])
    ap.add_argument("--policy", nargs="+", default=["today", "today+pose", "widened", "widened+pose"])
    ap.add_argument("--episodes", type=int, default=300)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--out", default="results/hexa_obsv2_ceiling.json")
    a = ap.parse_args()
    with mp.get_context("spawn").Pool(a.workers) as pool:
        R = pool.map(one, [(p, k, SEED + i) for k in a.kind for p in a.policy for i in range(a.episodes)], chunksize=4)
    pc, med = lambda x: round(100 * float(np.mean(x)), 1) if len(x) else None, lambda x: round(float(np.median([v for v in x if v is not None])), 1) if any(v is not None for v in x) else None
    Path(a.out).write_text(json.dumps(dict(noise=NOISE, seed=SEED, rows=R)), encoding="utf-8")
    out = []
    for k in a.kind:
        for p in a.policy:
            q0 = [r for r in R if r["policy"] == p and r["kind"] == k]
            for t in ["all"] + sorted({r["target"] for r in q0} if k == "point" else []):
                q = [r for r in q0 if t in ("all", r["target"])]
                d = [r for r in q if r["reason"] == "DONE"]
                h = [r for r in d if r["held"]]
                out.append(dict(kind=k, policy=p, target=t, n=len(q), alone=pc([r["alone"] for r in q]), done=pc([r["reason"] == "DONE" for r in q]), time=pc([r["reason"] == "time" for r in q]),
                                n_done_held=len(h), true_of_done_held=pc([r["true"] for r in h]), beside_med=med([r["beside_cm"] for r in h]), pose_err_med=med([r["pose_err_cm"] for r in h]),
                                empty_of_done=pc([not r["held"] for r in d])))
                print(json.dumps(out[-1]), flush=True)
            h = [r for r in q0 if r["reason"] == "DONE" and r["held"]]
            for n, f in (("goal seen <=10 steps before", lambda r: r["goal_seen_ago"] is not None and r["goal_seen_ago"] <= 10), ("longer ago or never", lambda r: r["goal_seen_ago"] is None or r["goal_seen_ago"] > 10)):
                z = [r for r in h if f(r)]
                out.append(dict(kind=k, policy=p, at_done_held=n, n=len(z), true=pc([r["true"] for r in z]), pose_err_med=med([r["pose_err_cm"] for r in z])))
                print(json.dumps(out[-1]), flush=True)
    Path(a.out).write_text(json.dumps(dict(noise=NOISE, seed=SEED, summary=out, rows=R)), encoding="utf-8")


if __name__ == "__main__":
    main()
