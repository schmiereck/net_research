"""E3a can-map metrics split by phase: 'free' (target can not in the pusher) and 'push' (target can in the pusher),
live (offline H8all-s1 replay, as scripts/hexa_e3a_map_metrics.py) and State-Env (RLPushEnv, as HexaPush
tools/measure_e3a_foreign_noise.measure_state_env, but with the teacher or an RL checkpoint and several noise files).
Same metric code (HexaPush _record_step); one jump/flip chain across both phases, each step counted in its own phase.

    python scripts/hexa_e3a_map_phase.py --noise v2=<share>/e3a_noise_v2.json v4=results/e3a_noise_v4.json \
        --policies teacher ppo_b --out results/e3a_map_phase.json
"""
import argparse
import json
import sys
from multiprocessing import get_context
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
from netresearch.hexa_rl import hexapush, rl_dir  # noqa: E402

PHASES = ("free", "push")
KEYS = ("err_body_in_view_m", "err_body_m", "err_body_mem_m")


def _recs():
    from tools.measure_e3a_foreign_noise import _new_rec
    return {ph: (_new_rec(), _new_rec()) for ph in PHASES}          # (target, foreign)


def _summ(recs, n_steps):
    from tools.measure_e3a_foreign_noise import summarize_noise_rec
    out = {}
    for ph in PHASES:
        rt, rf = recs[ph]
        out[ph] = {"steps": n_steps[ph], "target": summarize_noise_rec(rt), "foreign": summarize_noise_rec(rf)}
    tot = sum(n_steps.values())
    out["push_share"] = round(n_steps["push"] / max(1, tot), 4)
    return out


def live(series, weights, enc):
    hexapush()
    import hexa_e3a_learn as L
    from netresearch.hexa_e3a import E3aH1
    from tools.measure_e3a_foreign_noise import _record_step
    ser = L.live_series()
    stamps = sorted(s for s, v in ser.items() if v in series)
    recs, n = _recs(), {ph: 0 for ph in PHASES}
    for st in stamps:
        f = str(next((L.SHARE / "e3a_stack_live").glob(f"live_fsm_*_{st}.npz")))
        d = np.load(f)
        _, _, _, rec = L.run_class(lambda y: E3aH1(str(L.SHARE / weights), yaw0=y, yaw_var_scale=1.5), f, enc, False)
        ok = d["gt_valid"] & (np.abs(d["gt_dt_ms"]) <= 60) & d["gt_cans_valid"].all(1)
        tc = int(d["safety_target_can"])
        prev = {}
        for t, (x, P, valid, m, S, age) in enumerate(rec):
            if not ok[t] or not valid:
                prev = {}
                continue
            ph = "push" if bool(d["gt_can_in_pusher"][t, tc]) else "free"
            n[ph] += 1
            m = np.asarray(m, float)
            _record_step(recs[ph][0], recs[ph][1], prev, tc, d["gt_robot_xy_yaw"][t].astype(float),
                         d["gt_cans_xy"][t].astype(float), np.asarray(x, float), m, np.isfinite(m).all(1),
                         np.asarray(age))
    out = _summ(recs, n)
    out["source"] = {"series": list(series), "episodes": len(stamps), "e3a": f"offline replay {weights} on {enc}"}
    return out


def state(job):
    name, noise_file, policy, eps, max_steps, slip_p, base_seed, *over = job
    hexapush()
    import torch
    torch.set_num_threads(1)
    from netresearch.hexa_rl import Greedy, Teacher
    from robot.planner.rl_push import load_rl_checkpoint
    from sim.rl_push_env import E3aNoiseParams, RLPushEnv
    from tools.measure_e3a_foreign_noise import _record_step
    noise = E3aNoiseParams.from_json(noise_file, profile="nominal")
    if over and over[0]:
        import dataclasses
        noise = dataclasses.replace(noise, **over[0])
    env = RLPushEnv(family="push_cross", max_steps=max_steps, slip_p=slip_p, noise=noise)
    net = None if policy == "teacher" else load_rl_checkpoint(rl_dir() / f"{policy}.pt")[0]
    recs, n = _recs(), {ph: 0 for ph in PHASES}
    deliv = []
    for ep in range(eps):
        obs, info = env.reset(seed=base_seed + ep)
        pol = Teacher(env, info) if net is None else Greedy(net)
        prev = {}
        for _ in range(max_steps):
            sim, ns, tc = env._sim, env._e3a, env._tc
            gt_pose = np.asarray(sim.robot_pose(), float)
            gt_cans = np.asarray(sim.cans_xyz(), float)[:, :2]
            est_pose = np.array([gt_pose[0] + ns.err_xy[0], gt_pose[1] + ns.err_xy[1], gt_pose[2] + ns.err_yaw])
            ph = "push" if bool(np.asarray(sim.can_in_pusher())[tc]) else "free"
            n[ph] += 1
            _record_step(recs[ph][0], recs[ph][1], prev, tc, gt_pose, gt_cans, est_pose, ns.cans_map,
                         np.isfinite(ns.cans_map[:, 0]), ns.can_age)
            a = pol.act(obs, info)
            obs, _, done, info = env.step(a)
            pol.executed(a)
            if done:
                break
        deliv.append(bool(info["delivered"]))
    env.close()
    out = _summ(recs, n)
    out["delivered"] = round(float(np.mean(deliv)), 4)
    return name, policy, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", nargs="+", default=["vh8", "vh9s", "vh10"])
    ap.add_argument("--weights", default="e3a_h8all_v18c@1_s1.pt")
    ap.add_argument("--enc", default="v18c@1")
    ap.add_argument("--noise", nargs="+", required=True, help="name=path to E3aNoiseParams JSON")
    ap.add_argument("--policies", nargs="+", default=["teacher", "ppo_b"])
    ap.add_argument("--episodes", type=int, default=32)
    ap.add_argument("--max-steps", type=int, default=240)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    jobs = [(nm, p, pol, a.episodes, a.max_steps, 0.5, 700)
            for nm, p in (x.split("=", 1) for x in a.noise) for pol in a.policies]
    with get_context("spawn").Pool(min(a.workers, len(jobs))) as pool:
        st = pool.map_async(state, jobs, chunksize=1)
        res = {"live": live(a.series, a.weights, a.enc), "state": {}}
        for nm, pol, out in st.get():
            res["state"][f"{nm}/{pol}"] = out
    Path(a.out).write_text(json.dumps(res, indent=1))

    def row(lbl, o):
        cells = []
        for ph in PHASES:
            for who in ("target", "foreign"):
                b = o[ph][who]
                iv, eb = b["err_body_in_view_m"], b["err_body_m"]
                cells.append(f"{ph[:4]}-{who[:3]} iv {100 * iv.get('med', float('nan')):.1f} eb {100 * eb.get('med', float('nan')):.1f}"
                             f" gh {100 * b['ghost_body_gt25cm_rate']:.0f}%")
        print(f"{lbl:16s} push {100 * o['push_share']:.0f}% " + " | ".join(cells)
              + (f" | del {100 * o['delivered']:.1f}%" if "delivered" in o else ""))
    row("live", res["live"])
    for k, o in res["state"].items():
        row(k, o)


if __name__ == "__main__":
    main()
