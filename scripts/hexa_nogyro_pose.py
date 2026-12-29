"""How good is the own pose without a gyro, live? (measurement 2026-12-29, nothing trained; question of antigravity / HighLevel)
Replay of the recorded sightings and actions through the robot's GyroPose (HexaPush, goals from 0.9 on) with different sources of the turn, on the
live runs that have raw pictures and a gyro; truth = overhead camera. Feeds nothing back: the driving is that of the recorded run.
  gyro      as on the robot                    vo        turn from the pictures (hexa_vo_turns.npz), table per action where they say nothing
  vo+sd     the same, filter told the truth: 1.5 deg per step, 6 where the pictures say nothing
  command   no turn at all, GyroPose uses the commanded one    h1   the old net E3aH1 (h8all s1, as in robot/profile.py), "without gyro" in bench/accept_obs_v2
  env       gyro + N(0, 1.2 deg) per step: what RLPushEnvV2 calls "without gyro"
  env fit   gyro + errors as measured for vo: per step picture says nothing? (chain), heavier tails, a part that stays the same in a run
  env trace gyro + the error of the picture turn over a stretch of ANOTHER run, played as recorded (5 draws): keeps what hangs together
  env fit+sd  the same with the filter of vo+sd
--write NAME puts the numbers of "env fit" into results/NAME.json as "turn_pictures": start_valid, matrix [[invalid -> invalid, valid], [valid -> ...]],
error_deg = quantiles of (picture turn - gyro turn) per step at the shares in "at", for a step with / without a valid picture.
"new" = runs after 1798269768, not used to develop the picture turn. h8all has learned from part of the runs, which can only help h1.
    python scripts/hexa_nogyro_pose.py --out results/hexa_nogyro_pose.json"""
import argparse, json, pickle, sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]; HP = ROOT.parent / "HexaPush"
sys.path[:0] = [str(ROOT), str(HP)]
from robot.planner.gyro_pose import GyroPose, GyroPoseParams  # noqa: E402

wrap = lambda a: (np.asarray(a) + 180) % 360 - 180


def replay(r, turn, sds=None, seed=0):
    """turn: deg per step (None = no gyro) -> pose per frame"""
    T = len(r["act"]); pf = GyroPose(pan_max=7.5, yaw0=float(r["est"][0][2]), params=GyroPoseParams(), rail_pose=True)
    pf.pose[:2] = r["est"][0][:2]; ang = None if turn is None else np.r_[0.0, np.cumsum(turn)]; out = []
    for t in range(T):
        pf.gyro(None if ang is None else ang[t])
        if t:
            pf.move(int(r["act"][t - 1]), float(r["cyc"][t - 1]))
            if sds is not None:
                pf.p.turn_sd_deg = float(sds[t - 1])
        b = r["bearing"][t, 0]; pf.goal_factor = 1.27 if r["inside"][t].any() else 1.0
        pf.bearing(b[4:], b[:4]); p = r["pos"][t].astype(float); a = np.arctan2(p[:, 1], p[:, 0]); d = r["dist"][t]
        pf.observe(np.stack([d * np.cos(a), d * np.sin(a)], -1), r["vis"][t], float(r["pan_true"][t]), 0.0); out.append(pf.pose.copy())
    return np.array(out)


def h1(r):
    from netresearch.hexa_e3a import E3aH1
    from netresearch.hexa_percept import share_dir
    e, out = E3aH1(share_dir() / "e3a_h8all_v18c@1_s1.pt", yaw0=float(r["est"][0][2]), yaw_var_scale=1.5), []
    for t in range(len(r["act"])):
        i = {"pos": r["pos"][t], "dist_cls": r["dist"][t], "vis_prob": r["vis"][t], "head_pan_deg": float(r["pan_true"][t]), "head_tilt_deg": 0.0}
        if t:
            i.update(prev_action_id=int(r["act"][t - 1]), prev_amount_cycles=float(r["cyc"][t - 1]))
        e.step(i); out.append(np.array(e.map.x[:3], float))
    return np.array(out)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="results/hexa_nogyro_pose.json"); ap.add_argument("--write", default=""); a = ap.parse_args()
    V = np.load(ROOT / "results" / "hexa_vo_turns.npz"); L = {r["t"]: r for r in pickle.load(open(HP / "data/pose_diag_2026-12-29/live.pkl", "rb"))}
    J, S = [], {}
    for run in np.unique(V["run"]):
        k, r = V["run"] == run, L.get(int(run))
        if r is None or r["bearing"] is None or not np.isfinite(r["gyro"]).all() or k.sum() != len(r["act"]) - 1:
            continue
        cam = np.where(np.isfinite(V["cam"][k]), V["cam"][k], V["table"][k]); J.append((r, cam, V["ok"][k], np.diff(r["gyro"].astype(float)), V["true"][k]))
    print(len(J), "runs", sum(len(j[0]["act"]) for j in J), "frames")
    # ---- error of the turn per step
    e = np.concatenate([np.where(np.isfinite(j[4]), j[1] - j[3], np.nan) for j in J]); ok = np.concatenate([j[2] for j in J]); rn = np.concatenate([[i] * len(j[2]) for i, j in enumerate(J)])
    f = np.isfinite(e); q = lambda x: [round(float(v), 2) for v in np.quantile(np.abs(x), (.5, .9, .99))]
    j = rn[1:] == rn[:-1]; P = {"p_valid": float(ok.mean()), "valid_after_valid": float(ok[1:][j & ok[:-1]].mean()), "valid_after_invalid": float(ok[1:][j & ~ok[:-1]].mean())}
    res = {"runs": len(J), "turn_error_deg": {**{k: round(v, 3) for k, v in P.items()}, "valid abs q50/90/99": q(e[f & ok]), "invalid abs q50/90/99": q(e[f & ~ok]), "rms valid / invalid": [round(float(np.sqrt(np.mean(e[f & k] ** 2))), 2) for k in (ok, ~ok)],
           "mean per run, sd between runs": round(float(np.std([np.nanmean(e[rn == i]) for i in range(len(J)) if f[rn == i].any()])), 3), "env N(0,1.2) abs q50/90/99": [0.81, 1.97, 3.09]}}
    g0 = np.concatenate([j[1] - j[3] for j in J]); at = [0, .005, .02, .05, .1, .2, .3, .4, .5, .6, .7, .8, .9, .95, .98, .995, 1]
    pool = {v: [round(float(x), 2) for x in np.quantile(g0[ok == v], at)] for v in (True, False)}
    if a.write:
        w = ROOT / "results" / f"{a.write}.json"; d = json.loads(w.read_text(encoding="utf-8")); u, v = P["valid_after_invalid"], P["valid_after_valid"]
        d["turn_pictures"] = {"start_valid": round(P["p_valid"], 3), "matrix": [[round(1 - u, 3), round(u, 3)], [round(1 - v, 3), round(v, 3)]], "at": at, "error_deg": {"valid": pool[True], "invalid": pool[False]},
                              "filter_turn_sd_deg": {"valid": 1.5, "invalid": 6.0}, "about": "scripts/hexa_nogyro_pose.py", "runs": len(J), "steps": len(ok)}
        w.write_text(json.dumps(d, indent=1), encoding="utf-8")
    # ---- drift of the summed turn, all sources against the gyro
    for n in (10, 30, 100):
        W, M = [], []
        rng = np.random.default_rng(1)
        for (_, cam, o, g, _) in J:
            d = cam - g
            W += [abs(d[i:i + n].sum()) for i in range(0, len(d) - n + 1, n // 2)]; M += [abs(rng.normal(0, 1.2, n).sum()) for i in range(0, len(d) - n + 1, n // 2)]
        res["turn_error_deg"][f"sum over {n} steps, median/p90: pictures | env"] = [round(float(v), 1) for v in (*np.quantile(W, (.5, .9)), *np.quantile(M, (.5, .9)))]
    # ---- pose
    rng = np.random.default_rng(0)

    def fit(o):
        s, x, ov = np.zeros(len(o)), rng.random() < P["p_valid"], np.zeros(len(o), bool)
        for t in range(len(o)):
            s[t], ov[t] = np.interp(rng.random(), at, pool[bool(x)]), x; x = rng.random() < (P["valid_after_valid"] if x else P["valid_after_invalid"])
        return s, ov
    tr = [c - g for _, c, _, g, _ in J]

    def trace(i, n, sd=False):
        w = rng.choice([k for k in range(len(tr)) if k != i]); x = np.roll(tr[w], -rng.integers(len(tr[w]))); k = np.resize(np.arange(len(x)), n)
        return x[k]
    # does the error follow the turn itself?
    g_, e_, o_ = np.concatenate([j[3] for j in J]), np.concatenate(tr), ok
    for n, k in (("valid", o_), ("invalid", ~o_)):
        m = k & (np.abs(g_) > 5); res["turn_error_deg"][f"{n}, turning over 5 deg: share, mean error / turn, picture turn"] = [round(float(m.mean()), 3), round(float((e_[m] / g_[m]).mean()), 3)]
        m = k & (np.abs(g_) <= 5); res["turn_error_deg"][f"{n}, turning less: rms"] = round(float(np.sqrt(np.mean(e_[m] ** 2))), 2)
    for i, (r, cam, o, g, _) in enumerate(J):
        (e1, _), (e2, o2) = fit(o), fit(o)
        A = {"recorded": r["est"], "gyro": replay(r, g), "vo": replay(r, cam), "vo+sd": replay(r, cam, np.where(o, 1.5, 6.0)), "command": replay(r, None), "h1": h1(r),
             "env": replay(r, g + rng.normal(0, 1.2, len(g))), "env fit": replay(r, g + e1), "env fit+sd": replay(r, g + e2, np.where(o2, 1.5, 6.0)), **{f"env trace {j}": replay(r, g + trace(i, len(g))) for j in range(5)}}
        for k, p in A.items():
            m = r["ok"]; S.setdefault("env trace" if "trace" in k else k, []).append((100 * np.hypot(*(p[m, :2] - r["true"][m, :2]).T), np.abs(wrap(np.degrees(p[m, 2] - r["true"][m, 2]))), r["t"] > 1798269768))
    res["pose"] = {}
    for k, v in [*S.items(), *((k + " new", [x for x in v if x[2]]) for k, v in S.items())]:
        c, d = np.concatenate([x[0] for x in v]), np.concatenate([x[1] for x in v])
        res["pose"][k] = {"cm med/p90": [round(float(z), 1) for z in np.quantile(c, (.5, .9))], "deg med/p90": [round(float(z), 1) for z in np.quantile(d, (.5, .9))], "over 8 cm %": round(100 * float((c > 8).mean())), "over 20 deg %": round(100 * float((d > 20).mean())),
                          "runs": len(v), "median run, deg": round(float(np.median([np.median(x[1]) for x in v])), 1), "runs with smaller median deg than vo+sd": int(sum(np.median(x[1]) < np.median(w[1]) for x, w in zip(v, S["vo+sd"] if len(v) == len(J) else [w for w in S["vo+sd"] if w[2]]))) if "trace" not in k else None}
    for k, v in res["turn_error_deg"].items():
        print(k, v)
    for k, v in res["pose"].items():
        print(k.ljust(13), json.dumps(v))
    Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
