"""Does HexaPush 62b186a (sim/percept_noise.py with obsv2_noise_v2) give what was measured live? (request HighLevel 2026-12-29; nothing trained)
  --part live   the model on the true ways of the live runs (live.pkl): only sightings and errors of the turn are drawn, then the robot's
                GyroPose. Same ways, so the numbers stand next to the recorded sightings directly.
  --part mix    which part of the model makes the position error larger than live (with the gyro)
  --part asm    HighLevel's assumptions: does a sighting at the edge keep its error, is the head turning when the pictures say nothing?
  --part env    whole episodes of RLPushEnvV2 (3 processes): levels of the goals and error of the own pose while driving
    HEXAPUSH_ROOT=... python scripts/hexa_noise_v2_check.py --part live"""
import argparse, json, math, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parents[1]
NOISE = ROOT / "results" / "obsv2_noise_v2.json"
wrap = lambda a: (np.asarray(a) + 180) % 360 - 180
q2 = lambda x: "/".join(f"{v:.1f}" for v in np.quantile(x, (.5, .9)))


def runs():
    import pickle
    from hexa_nogyro_pose import HP
    V = np.load(ROOT / "results" / "hexa_vo_turns.npz"); out = []
    for r in pickle.load(open(HP / "data/pose_diag_2026-12-29/live.pkl", "rb")):
        k = V["run"] == r["t"]
        if r["bearing"] is not None and np.isfinite(r["gyro"]).all() and k.sum() == len(r["act"]) - 1:
            out.append((r, np.where(np.isfinite(V["cam"][k]), V["cam"][k], V["table"][k]), V["ok"][k]))
    return out


def rel(r, t):
    x, y, w = r["true"][t].astype(float); d = np.vstack([np.nan_to_num(r["cans"][t].astype(float), nan=9.0), [[-.75, 0], [.75, 0]]]) - (x, y)
    return np.stack([np.cos(w) * d[:, 0] + np.sin(w) * d[:, 1], -np.sin(w) * d[:, 0] + np.cos(w) * d[:, 1]], -1)


def table(name, C):
    """C: rows of (group, level)"""
    for g in sorted({c[0] for c in C}):
        l = np.array([c[1] for c in C if c[0] == g]); print(f"  {name:6}{g:22} n {len(l):6}  unsure {100 * np.mean(l == 1):5.1f} %  sure {100 * np.mean(l == 2):5.1f} %")


def group(R, inside, held, pan, i):
    from sim.percept_noise import GOAL_BORDERS, GOAL_CLASSES
    b = math.degrees(math.atan2(R[i, 1], R[i, 0]))
    return ("can " if held else "no can ") + ("view " + GOAL_CLASSES[int(np.searchsorted(GOAL_BORDERS, math.hypot(*R[i]), side="right"))] if inside[i] else "edge" if abs(wrap(b - pan)) < 45 else "away")


def live(draws=4):
    from hexa_nogyro_pose import replay
    from robot.planner.gyro_pose import GyroPose, GyroPoseParams
    from robot.profile import live_defaults  # noqa: F401  (same package as the robot)
    from sim.percept_noise import PerceptNoise, visible
    from robot.capture import CaptureParams
    M, rng, L, C, P = PerceptNoise(NOISE), np.random.default_rng(0), runs(), {"live": [], "model": []}, {}
    lv = lambda v: int(v > .5) + int(v > .9)

    def err(k, r, p):
        m = r["ok"]; P.setdefault(k, []).append((100 * np.hypot(*(p[m, :2] - r["true"][m, :2]).T), np.abs(wrap(np.degrees(p[m, 2] - r["true"][m, 2])))))
    for r, cam, ok in L:
        T, g = len(r["act"]), np.diff(r["gyro"].astype(float))
        RL = [rel(r, t) for t in range(T)]; see = [visible(RL[t], float(r["pan_true"][t])) for t in range(T)]
        err("gyro, live sightings", r, replay(r, g)); err("pictures, live sightings", r, replay(r, cam, np.where(ok, 1.5, 6.0)))
        for t in np.flatnonzero(r["ok"] & (np.abs(r["pan_true"]) < 7.5)):
            C["live"] += [(group(RL[t], see[t], r["inside"][t].any(), float(r["pan_true"][t]), i), lv(r["vis"][t, i])) for i in (4, 5)]
        for d in range(draws):
            E = M.episode(rng, CaptureParams()); pf = {k: GyroPose(pan_max=7.5, yaw0=float(r["est"][0][2]), params=GyroPoseParams(), rail_pose=True) for k in ("gyro, model", "pictures, model")}
            before, ang, out = None, {k: 0.0 for k in pf}, {k: [] for k in pf}
            for f in pf.values():
                f.pose[:2] = r["est"][0][:2]
            for t in range(T):
                pan = float(r["pan_true"][t]); pos, vis, bear = E.sight(RL[t], np.asarray(r["inside"][t], bool), np.zeros(4, bool), pan)
                e, before, sd = M.turn.step(rng, before)
                if t:
                    ang["gyro, model"] += g[t - 1]; ang["pictures, model"] += g[t - 1] + e
                for k, f in pf.items():
                    f.gyro(ang[k], None if k[0] == "g" else sd)
                    if t:
                        f.move(int(r["act"][t - 1]), float(r["cyc"][t - 1]))
                    f.goal_factor = 1.27 if r["inside"][t].any() else 1.0
                    f.bearing(bear[4:], bear[:4]); f.observe(pos, vis, pan, 0.0); out[k].append(f.pose.copy())
                if r["ok"][t] and abs(pan) < 7.5:
                    C["model"] += [(group(RL[t], see[t], r["inside"][t].any(), pan, i), lv(vis[i])) for i in (4, 5)]
            for k in pf:
                err(k, r, np.array(out[k]))
    print(len(L), "runs,", draws, "draws")
    for k in C:
        table(k, C[k])
    for k, v in P.items():
        c, d = (np.concatenate([x[j] for x in v]) for j in (0, 1)); per = [q2(np.concatenate([x[1] for x in v[j::draws]])) for j in range(draws)] if "model" in k else ""
        print(f"  {k:26} cm {q2(c):12} deg {q2(d):12} over 20 deg {100 * np.mean(d > 20):4.1f} %  median of the run medians, deg {np.median([np.median(x[1]) for x in v]):.1f}  {'single draws ' + ' '.join(per) if per else ''}")


def false_cans(d, r, rng):
    """cans.false hidden / edge / away of the new file on the true way of a run -> per frame {can: None or (bearing, distance)}; errors last as long as the sighting"""
    from sim.percept_noise import _False, visible
    out, where, on, keep = [], [None] * 4, [False] * 4, [None] * 4
    for t in range(len(r["act"])):
        R, pan, ins = rel(r, t), float(r["pan_true"][t]), np.asarray(r["inside"][t], bool); see, o = visible(R, pan), {}
        for i in np.flatnonzero(~(see[:4] | ins)):
            far = np.full((6, 2), (-9.0, 0.0)); far[i] = R[i]; b, l = math.degrees(math.atan2(R[i, 1], R[i, 0])), math.hypot(*R[i]); w = d["another can in the pusher" if ins.any() else "pusher empty"]
            g = "hidden" if visible(far, pan)[i] else "edge" if abs(wrap(b - pan)) < 45 else "away"; c = w[g]
            if g != where[i]:
                keep[i] = None
            p = c["p"] if g != where[i] else c["p_after_seen"] if on[i] else c["p_after_missed"]; where[i], on[i] = g, rng.random() < p; o[i] = None
            if not on[i]:
                keep[i] = None; continue
            if keep[i] is None:
                q = c if "reported_range_m_q10_50_90" in c else w
                keep[i] = ("true", rng.normal(0, c["error"]["bearing_sd_deg"]), math.exp(rng.normal(0, c["error"]["range_sd"]))) if g != "away" and rng.random() < c["near_true"] else (_False._draw(q["reported_bearing_deg_q10_50_90"], rng.random()), max(.05, _False._draw(q["reported_range_m_q10_50_90"], rng.random())))
            k = keep[i]; off = float(wrap(b - pan)); o[i] = k if k[0] != "true" else (pan + off - math.copysign(c["error"]["toward_middle_deg"], off) + k[1], l * c["error"]["range_ratio"] * k[2])
        for i in np.flatnonzero(see[:4] | ins):
            where[i], on[i], keep[i] = None, False, None
        out.append(o)
    return out


def mix(draws=2, full=False):
    """Where does the larger position error of the model come from? With the gyro; one part from the model, the rest as recorded."""
    from robot.capture import CaptureParams
    from robot.planner.gyro_pose import GyroPose, GyroPoseParams
    from sim.percept_noise import PerceptNoise, visible
    M, L = PerceptNoise(NOISE), runs(); P = {}; FC = json.loads(NOISE.read_text(encoding="utf-8"))["cans"]["false"]
    GT = ("live", "all", "cans", "goals", "cans in view", "false cans", "goals seen or not", "goal range", "goal bearing") if full else ("live", "false cans", "false cans, new file") if "hidden" in FC["pusher empty"] else ("live", "cans", "cans in view", "false cans", "live without false cans")
    err_r, err_b = {"live": [], "model": []}, {"live": [], "model": []}
    for r, _, _ in L:
        T, g = len(r["act"]), np.r_[0, np.cumsum(np.diff(r["gyro"].astype(float)))]; RL = [rel(r, t) for t in range(T)]
        for d in range(draws):
            E = M.episode(np.random.default_rng([d, r["t"]]), CaptureParams()); D = [E.sight(RL[t], np.asarray(r["inside"][t], bool), np.zeros(4, bool), float(r["pan_true"][t])) for t in range(T)]
            NF = false_cans(FC, r, np.random.default_rng([d, 7, r["t"]])) if "hidden" in FC["pusher empty"] else None
            for k in GT:
                f = GyroPose(pan_max=7.5, yaw0=float(r["est"][0][2]), params=GyroPoseParams(), rail_pose=True); f.pose[:2] = r["est"][0][:2]; out = []
                for t in range(T):
                    a = np.arctan2(r["pos"][t][:, 1], r["pos"][t][:, 0]).astype(float); ld, lb, lv = r["dist"][t].astype(float), r["bearing"][t, 0].astype(float), r["vis"][t].astype(float)
                    lp = np.stack([ld * np.cos(a), ld * np.sin(a)], -1); mp, mv, mb = D[t]; held = r["inside"][t].any()
                    pos, vis, b = lp.copy(), lv.copy(), lb.copy()
                    if k in ("all", "cans"):
                        pos[:4], vis[:4], b[:4] = mp[:4], mv[:4], mb[:4]
                    if k in ("all", "goals"):
                        pos[4:], vis[4:], b[4:] = mp[4:], mv[4:], mb[4:]
                    see = visible(RL[t], float(r["pan_true"][t])); see[:4] |= np.asarray(r["inside"][t], bool)
                    if k in ("cans in view", "false cans", "live without false cans"):
                        for i in range(4):
                            if see[i] == (k == "cans in view"):
                                pos[i], vis[i], b[i] = (mp[i], mv[i], mb[i]) if k[0] != "l" else (lp[i], 0.0, lb[i])
                    if k == "false cans, new file":
                        for i, x in NF[t].items():
                            vis[i] = float(x is not None)
                            if x is not None:
                                b[i], pos[i] = x[0], (x[1] * math.cos(math.radians(x[0])), x[1] * math.sin(math.radians(x[0])))
                    for i in (4, 5):
                        true = np.hypot(*RL[t][i]); tb = np.degrees(np.arctan2(RL[t][i, 1], RL[t][i, 0])); w, md = lv[i] > .9 and see[i], np.hypot(*mp[i])
                        if k == "goals seen or not":             # same seen / not seen as the model where both are possible
                            vis[i] = lv[i] if mv[i] > .9 or lv[i] <= .9 else 0.0
                        if k in ("goal range", "goal bearing") and w:
                            if mv[i] <= .9:
                                continue
                            if k == "goal range":
                                pos[i] = lp[i] / ld[i] * md
                            else:
                                b[i] = mb[i]
                        if k == "all" and see[i] and abs(r["pan_true"][t]) < 7.5 and r["ok"][t]:
                            h = 1.27 if held else 1.0
                            if lv[i] > .9 and d == 0:
                                err_r["live"].append((np.log(ld[i] / true), held, true)); err_b["live"].append((float(wrap(lb[i] * h - tb)), held, true))
                            if mv[i] > .9:
                                err_r["model"].append((np.log(md / true), held, true)); err_b["model"].append((float(wrap(mb[i] * h - tb)), held, true))
                    f.gyro(g[t])
                    if t:
                        f.move(int(r["act"][t - 1]), float(r["cyc"][t - 1]))
                    f.goal_factor = 1.27 if held else 1.0; f.bearing(b[4:], b[:4]); f.observe(pos, vis, float(r["pan_true"][t]), 0.0); out.append(f.pose.copy())
                m = r["ok"]; P.setdefault(k, []).append(100 * np.hypot(*(np.array(out)[m, :2] - r["true"][m, :2]).T))
    for k, v in P.items():
        print(f"  from the model: {k:20} cm {q2(np.concatenate(v))}")
    for n, E_ in () if not full else (("range, % off", err_r), ("bearing, deg", err_b)):
        for k, v in E_.items():
            v = np.array(v, float)
            print("  ", n, k, " | ".join(f"{'can' if h else 'no can'} {lo}-{hi} m: mean {(100 if E_ is err_r else 1) * v[j, 0].mean():.1f} sd {(100 if E_ is err_r else 1) * v[j, 0].std():.1f}" for h in (0, 1) for lo, hi in ((0, .3), (.3, .6), (.6, 1), (1, 2)) for j in [(v[:, 1] == h) & (v[:, 2] >= lo) & (v[:, 2] < hi)]))


def cans(write=""):
    def mixed(i, b, r, D, t, side=1):
        """reported at the place of ANOTHER can (1 + its number), the same measure as for the true one; 0 = no. side=-1: control, reported bearing mirrored"""
        ok = [(abs(wrap(side * D["bear"][t, i] - b[j])), j) for j in range(4) if j != i and D["cv"][t, j] and .6 < D["dist"][t, i] / max(r[j], .01) < 1.6]
        return 1 + min(ok)[1] if ok and min(ok)[0] < 25 else 0
    """What are the false cans live? A can that the geometry says is not to be seen, not in the pusher, standing; as reported.
    write: new noise file = obsv2_noise_v2 plus cans.false[case].hidden / edge / away: p, p_after_seen, p_after_missed (chain inside the class),
    near_true (share of the reported ones that are the true can) with its error, and where the others are reported."""
    from sim.percept_noise import visible
    import hexa_obsv2_noise as Q
    import torch
    from netresearch import hexa_res as X
    torch.set_num_threads(4); L = [D for D in Q.load(argparse.Namespace(enc="v18c@1", bear="b1@0", last_learned=1798101895, cip_after=1798025531, until=1798413317)) if "vis" in D]; S = []
    for D in L:
        T = len(D["ok"]); v = X.labels(D["true"], np.stack([D["pan"], np.zeros(T)], -1))[2]
        for t in np.flatnonzero(D["ok"] & (np.abs(D["pan"]) < 7.5)):
            for i in range(4):
                if D["cv"][t, i] and not D["cip"][t, i] and not v[t, i] and not (i == 0 and D["lie"][t]):
                    b, r = np.degrees(np.arctan2(D["true"][t, :, 1], D["true"][t, :, 0])), np.hypot(D["true"][t, :, 0], D["true"][t, :, 1])
                    far = np.full((6, 2), (-9.0, 0.0)); far[i] = D["true"][t, i]; hid = bool(visible(far, float(D["pan"][t]))[i])      # alone it would be in the picture
                    S.append((D["run"], t, i, D["vis"][t, i], b[i], r[i], D["bear"][t, i], D["dist"][t, i], 0 if hid else 1 if abs(b[i]) < 45 else 2, D["cip"][t].any(), mixed(i, b, r, D, t), mixed(i, b, r, D, t, -1)))
    S = np.array(S, float); near = (np.abs(wrap(S[:, 6] - S[:, 4])) < 25) & (S[:, 7] / S[:, 5] > .6) & (S[:, 7] / S[:, 5] < 1.6)
    if write:
        d = json.loads(NOISE.read_text(encoding="utf-8")); S0 = S.copy(); S0[:, 0] = S0[:, 0] * 10 + S0[:, 2]; r3 = lambda x: round(float(x), 4)
        for h, w in ((0, "pusher empty"), (1, "another can in the pusher")):
            for g, n in enumerate(("hidden", "edge", "away")):
                k = (S[:, 9] == h) & (S[:, 8] == g); o = np.lexsort((S0[k, 1], S0[k, 0])); q, tr = S0[k][o], near[k][o]; on = q[:, 3] > 0
                j = (np.diff(q[:, 1]) == 1) & (np.diff(q[:, 0]) == 0); a_, b_ = on[:-1][j], on[1:][j]; m = on.mean(); t_, f_ = on & tr, on & ~tr
                x = {"n": len(q), "p": r3(m), "p_after_seen": r3((b_[a_].sum() + 2 * m) / (a_.sum() + 2)), "p_after_missed": r3((b_[~a_].sum() + 2 * m) / ((~a_).sum() + 2)), "near_true": r3(t_.sum() / max(1, on.sum()))}
                if n != "away":
                    e, l = -wrap(q[t_, 6] - q[t_, 4]) * np.sign(q[t_, 4]), np.log(q[t_, 7] / q[t_, 5]); x["error"] = {"n": int(t_.sum()), "toward_middle_deg": r3(e.mean()), "bearing_sd_deg": r3(e.std()), "range_ratio": r3(np.exp(np.median(l))), "range_sd": r3(l.std())}
                if f_.sum() >= 20:
                    x["reported_bearing_deg_q10_50_90"], x["reported_range_m_q10_50_90"] = ([r3(v) for v in np.quantile(q[f_, c], (.1, .5, .9))] for c in (6, 7))
                if n == "edge":
                    x["max_bearing_deg"] = 45.0
                d["cans"]["false"][w][n] = x; print(w, n, json.dumps(x))
        d["made_with"]["false_cans"] = "scripts/hexa_noise_v2_check.py --part cans --write"
        assert write != NOISE.stem
        (ROOT / "results" / f"{write}.json").write_text(json.dumps(d, indent=1), encoding="utf-8")
    for h in (0, 1):
        for g, n in enumerate(("behind another can", "edge, under 45 deg", "elsewhere")):
            k = (S[:, 9] == h) & (S[:, 8] == g); o = k & (S[:, 3] > 0); w = o & near; e = -wrap(S[w, 6] - S[w, 4]) * np.sign(S[w, 4]); l = np.log(S[w, 7] / S[w, 5])
            print("  can held " if h else "  no can   ", f"{n:20} steps {k.sum():6} reported {o.sum():5} ({100 * o.sum() / max(1, k.sum()):4.1f} %) of them the true can {w.sum():5}" + (f" | toward the middle {e.mean():5.1f} sd {e.std():4.1f} deg, range ratio {np.exp(np.median(l)):.2f} sd {l.std():.2f}" if w.sum() > 9 else ""))
    o = (S[:, 3] > 0) & ~near; free = o & (S[:, 10] > 0)
    print("  reported, but not the true can", int(o.sum()), "| at the place of another can", int(free.sum()), "| control, left and right swapped", int((o & (S[:, 11] > 0)).sum()), "| by class hidden / edge / elsewhere", [f"{int((free & (S[:, 8] == g)).sum())} of {int((o & (S[:, 8] == g)).sum())}" for g in range(3)])
    print("  all reported", int((S[:, 3] > 0).sum()), "the true can", int(((S[:, 3] > 0) & near).sum()))


def asm():
    from hexa_goal_vis_noise import EDGE, Q, level, near_true, rows
    S, _ = rows(); q = S[(S[:, 8] == 0) & (np.abs(S[:, 4]) < EDGE) & (level(S[:, 3]) > 0)]
    j = (np.diff(q[:, 1]) == 1) & (np.diff(q[:, 0]) == 0); nt = near_true(q); a, b = nt[:-1][j], nt[1:][j]
    print("edge: pairs of successive sightings", int(j.sum()), "| true board again after true", round(float(b[a].mean()), 2), "| after not true", round(float(b[~a].mean()), 2) if (~a).any() else None)
    e = -Q.wrap(q[:, 6] - q[:, 4]) * np.sign(q[:, 4]); l = np.log(q[:, 7] / q[:, 5]); k = j & nt[:-1] & nt[1:]
    print("  correlation of the error from step to step (both true, n", int(k.sum()), ") bearing", round(float(np.corrcoef(e[:-1][k], e[1:][k])[0, 1]), 2), "range", round(float(np.corrcoef(l[:-1][k], l[1:][k])[0, 1]), 2))
    mv, ok, er = [], [], []
    for r, cam, o in runs():
        mv.append(np.abs(np.diff(r["pan_true"].astype(float))) > .5); ok.append(o); er.append(cam - np.diff(r["gyro"].astype(float)))
    mv, ok, er = map(np.concatenate, (mv, ok, er))
    print("pictures: head moved in", round(100 * mv.mean(), 1), "% of the steps; valid then", round(100 * ok[mv].mean(), 1), "%, else", round(100 * ok[~mv].mean(), 1), "% | rms error, no valid picture: head moved", round(float(np.sqrt(np.mean(er[mv & ~ok] ** 2))), 2), "head still", round(float(np.sqrt(np.mean(er[~mv & ~ok] ** 2))), 2))


def _env(job):
    name, seed, gyro, noise = job
    import torch
    torch.set_num_threads(1)
    from netresearch import hexa_rl2 as RL
    from sim.percept_noise import visible
    env = RL.make_env(noise + ":1", net=RL.policy_net(name)); C, tr = [], []
    import sim.percept_noise as N
    old = N.EpisodeNoise.sight

    def sight(self, R, held, lying, pan, tilt=0.0):
        o = old(self, R, held, lying, pan, tilt)
        if abs(pan) < 7.5:
            see = visible(R, pan, tilt); C.extend((group(R, see, bool(held.any()), pan, i), int(o[1][i] > .5) + int(o[1][i] > .9)) for i in (4, 5))
        return o
    N.EpisodeNoise.sight = sight; move = env._move

    def noted(a):
        p = env.stack.pf.pose; tr.append((100 * math.hypot(*(p[:2] - env.pose[:2])), abs(math.degrees(math.remainder(p[2] - env.pose[2], math.tau))))); return move(a)   # before the step: the pose belongs to this frame
    env._move, env.gyro_p = noted, float(gyro)
    try:
        info = env.rollout(seed=seed)
    finally:
        N.EpisodeNoise.sight = old; env.close()
    return bool(info["gyro"]), C, tr, bool(info["true"]), info["reason"]


def env(n, workers):
    import multiprocessing as mp
    from netresearch import hexa_rl2 as RL
    RL.hexapush()
    with mp.get_context("spawn").Pool(workers) as p:
        R = p.map(_env, [("o2m_p1_s3", 911_000_000 + i, g, NOISE.stem) for i in range(n // 2) for g in (1, 0)], chunksize=2)
    table("env", [c for r in R for c in r[1]])
    for g in (True, False):
        v = [r for r in R if r[0] == g]; c, d = (np.array([x[j] for r in v for x in r[2]]) for j in (0, 1))
        print("  env", "gyro    " if g else "pictures", len(v), "episodes, solved", sum(r[3] for r in v), "| cm", q2(c), "deg", q2(d), "over 20 deg", round(100 * float(np.mean(d > 20)), 1), "%")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--part", default="live", choices=["live", "mix", "cans", "asm", "env"]); ap.add_argument("--n", type=int, default=90); ap.add_argument("--write", default=""); ap.add_argument("--noise", default="obsv2_noise_v2"); ap.add_argument("--workers", type=int, default=3); a = ap.parse_args()
    NOISE = ROOT / "results" / f"{a.noise}.json"
    sys.path[:0] = [str(ROOT), str(ROOT.parent / "HexaPush")]
    live() if a.part == "live" else mix() if a.part == "mix" else cans(a.write) if a.part == "cans" else asm() if a.part == "asm" else env(a.n, a.workers)
