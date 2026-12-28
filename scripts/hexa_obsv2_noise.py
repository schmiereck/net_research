"""Noise parameters for RLPushEnvV2 (contract obs_v2, ProveNet wiki/20 section 12.7), measured on live runs: what GyroPose and
robot.capture really get. Request HighLevel 2026-12-28. Measurement, no forecast, local, only numbers are stored. Run again with
the winner of the encoder comparison: same format, other file name (--last-learned = last run that net has learned from).

  sightings   head straight (|pan| < 7.5 deg, as GyroPose takes them), ROBOT frame (body centre). Seen yes / no and distance from
              --enc (range head), bearing from --bear for goals AND cans, WITHOUT the factor 1.27 of the profile.
              Classes: distance from the body centre; goals: with / without a can in the pusher. In view = hexa_res.labels.
     p_seen, p_seen_after_seen / _after_missed   chain of the sightings of one thing in view
     bearing     reported = scale * true + bias + e; e: with p_gross drawn from N(0, sd_gross), else N(0, sd); e_t correlates with
                 e_t-1 (rho); run_bias_sd: spread of the mean error between runs, already contained in sd
     range       reported / true = ratio * exp(e), e ~ N(0, sd), rho as above, run_sd between runs
     false       thing NOT in view, reported all the same: rate per step, chain, and where it is reported
  cip         per colour 6 states = 3 * pixel bit + head level (0: p < gate 0.1, 1: 0.1 to 0.5, 2: p >= 0.5): capture_vote runs
              unchanged behind it. Transition matrix per step (row = from), head within 2 deg, pixel bit = that of the ordered
              colour. Cases: standing / lying (in the pusher), near (not in it, under 25 cm), empty, other (another can in it).
     dist_le1    share of the steps with the pixel bit whose distance field is <= 1 (needed by capture_pixel_strong)
     run_vote    vote per step in single runs (20 steps or more). It varies more between runs than one chain does, hence
     episode_sd  draw u ~ N(0, episode_sd) once per episode, multiply the matrix columns (and "start") of the states that give a
                 vote by exp(u), normalise the rows again: this gives the spread of run_vote seen live
     in_pusher (cans) = the overhead camera says it is in the pusher; class "under 14 cm" of GyroPose
    python scripts/hexa_obsv2_noise.py --name obsv2_noise_v0
  --cip evC@0  another pusher net than the recorded v17s, run on the raw pictures of the 20 runs it has never seen (vd14 - vd16);
               head level 2 = p >= its own threshold per colour (hexa_cip_even.THR), "vote" with --head-alone: green and yellow
               need no pixel bit for the head (capture_head_needs_pixel off)
    python scripts/hexa_obsv2_noise.py --cip evC@0 --head-alone --fill obsv2_noise_v0 --name obsv2_noise_v1
    python scripts/hexa_obsv2_noise.py --cip evC@0 --head-alone --standing --fill obsv2_noise_v0 --name obsv2_noise_v1b
               (v1 took false votes at a LYING red can for those at any red can; v1b leaves such steps out of near / empty)
  --fill       cases with fewer than 30 steps and missing episode_sd are taken from that file and marked "from" / "episode_sd_from\""""
import argparse, glob, json, sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from hexa_range_eval import load_enc  # noqa: E402
from netresearch import hexa_bearing as B, hexa_percept as hp, hexa_res as R  # noqa: E402

COL = ["red", "green", "blue", "yellow"]
LYING = {1798197799: 40, 1798377444: 50, 1798413317: 35}      # red lies on its side from this step on
GOALS = np.array([[-.75, 0], [.75, 0]])
CANS = (("14-27", .14, .27), ("27-60", .27, .60), ("60-125", .60, 1.25))
GOAL = (("<30", 0, .30), ("30-60", .30, .60), ("60-100", .60, 1.0), (">100", 1.0, 2.0))
CASES = ("standing", "lying", "near", "empty", "other")
HEAD_ALONE = False
wrap = lambda a: (a + 180) % 360 - 180
r3 = lambda x, n=3: None if x is None or not np.isfinite(x) else round(float(x), n)


def load(a):
    E, Rg = load_enc(*(lambda s: (s[0], int(s[1])))(a.enc.split("@")))
    H, name = B.load_head(a.bear)
    assert str(name) == a.enc, f"{a.bear} belongs to {name}"
    out = []
    for f in sorted(glob.glob(str(ROOT.parent / "HexaPush" / "data" / "episodes" / "live_fsm" / "live_fsm_live_*.npz"))):
        s = int(f[:-4].split("_")[-1])
        if s <= min(a.last_learned, a.cip_after) or s > a.until:
            continue
        z = np.load(f, allow_pickle=True)
        if "gt_can_in_pusher" not in z.files or bool(z["dry_run"]):
            continue
        z = {k: z[k] for k in z.files}
        T = len(z["action_id"])
        head = hp.live_head(np.stack([z["head_pan_deg"], z["head_tilt_deg"]], -1).astype(np.float32))
        D = dict(run=s, ok=z["gt_valid"].astype(bool) & (np.abs(z["gt_dt_ms"]) <= 60), pan=head[:, 0], cip=z["gt_can_in_pusher"].astype(bool),
                 cv=z["gt_cans_valid"].astype(bool), p=z["learned_cip_p"], pix=(z["safety_bits"].astype(int) >> 2) & 1,
                 dist2=(z["code_v0_raw"].astype(int) >> 4) & 3, lie=np.arange(T) >= LYING.get(s, 10 ** 9), z=z)
        w = np.concatenate([z["gt_cans_xy"].astype(float), np.broadcast_to(GOALS, (T, 2, 2))], 1)
        D["true"] = np.stack([hp.to_robot(w[t], z["gt_robot_xy_yaw"][t].astype(float)) for t in range(T)])
        if s > a.last_learned:
            vis, dist = [], []
            for j in range(0, T, 512):
                fo, pe, h = (torch.from_numpy(np.ascontiguousarray(x[j:j + 512])) for x in (z["fovea_rgb"], z["periph_rgb"], head))
                with torch.no_grad():
                    la, f1, p1 = E.feats(fo, pe, h)
                    vis.append(torch.sigmoid(E.vis(la)).numpy() > .5)
                    dist.append(hp.rng_decode(Rg(la, f1, p1, E.head_in(h)), h.numpy())["dist_cls"])
            D["vis"], D["dist"] = np.concatenate(vis), np.concatenate(dist)
            D["bear"] = B.predict(E, H, z["fovea_rgb"], z["periph_rgb"], head)[0]
            if str(z["encoder"]) == a.enc:
                m = np.isfinite(z["percept_dist"]).all(1)
                D["chk"] = np.abs(D["dist"] - z["percept_dist"])[m].max(1) if m.any() else np.zeros(0)
        out.append(D)
    return out


def rho(e, run, t):
    j = (np.diff(t) == 1) & (np.diff(run) == 0)
    return r3(np.corrcoef(e[:-1][j], e[1:][j])[0, 1], 2) if j.sum() >= 30 else None


def run_sd(e, run):
    """spread of the run means beyond what their own scatter explains"""
    q = [e[run == r] for r in np.unique(run) if (run == r).sum() >= 10]
    return r3(np.sqrt(max(0.0, np.var([x.mean() for x in q], ddof=1) - np.mean([x.var() / len(x) for x in q]))), 2) if len(q) >= 5 else None


def chain(on, run, t):
    j = (np.diff(t) == 1) & (np.diff(run) == 0)
    a, b = on[:-1][j], on[1:][j]
    return {"after_seen": r3(b[a].mean()) if a.sum() >= 10 else None, "after_missed": r3(b[~a].mean()) if (~a).sum() >= 10 else None}


def sight(S, clip=60):
    """S columns: run, step, colour / goal, seen, true bearing, true range, reported bearing, reported range"""
    run, t, seen = S[:, 0], S[:, 1], S[:, 3] > 0
    o = {"n": len(S), "tracks": len(np.unique(run)), "p_seen": r3(seen.mean()) if len(S) else None}
    if len(S) < 30 or seen.sum() < 30:
        return o
    c = chain(seen, run, t)
    o["p_seen_after_seen"], o["p_seen_after_missed"] = c["after_seen"], c["after_missed"]
    V = S[seen]
    tb, rb = V[:, 4], V[:, 6]
    e, k = wrap(rb - tb), np.ones(len(V), bool)
    for _ in range(5):                                          # least squares without the gross errors
        A = np.stack([tb[k], np.ones(k.sum())], 1)
        sc, bi = np.linalg.lstsq(A, tb[k] + e[k], rcond=None)[0]
        res = wrap(rb - (sc * tb + bi))
        sd = 1.4826 * np.median(np.abs(res[k] - np.median(res[k])))
        k = np.abs(res) < 3 * sd
    o["bearing_deg"] = {"scale": r3(sc, 2), "bias": r3(bi, 1), "sd": r3(res[k].std(), 1), "p_gross": r3(1 - k.mean()), "sd_gross": r3(np.sqrt((res[~k] ** 2).mean()), 1) if (~k).sum() >= 5 else None,
                        "rho": rho(np.clip(res, -clip, clip), V[:, 0], V[:, 1]), "run_bias_sd": run_sd(res[k], V[k, 0]),
                        "error_med_p90": [r3(q, 1) for q in np.quantile(np.abs(e), [.5, .9])]}
    q = np.log(np.maximum(V[:, 7], .02) / V[:, 5])
    m = np.median(q)
    o["range"] = {"ratio": r3(np.exp(m), 2), "sd": r3(1.4826 * np.median(np.abs(q - m)), 2), "p90": r3(np.quantile(np.abs(q - m), .9), 2), "rho": rho(np.clip(q - m, -1, 1), V[:, 0], V[:, 1]), "run_sd": run_sd(np.clip(q - m, -1, 1), V[:, 0])}
    return o


def false(S):
    run, t, on = S[:, 0], S[:, 1], S[:, 3] > 0
    o = {"n": len(S), "p": r3(on.mean(), 4)}
    if on.sum() >= 10:
        c = chain(on, run, t)
        o["p_after_false"], o["p_after_none"] = c["after_seen"], c["after_missed"]
        o["reported_bearing_deg_q10_50_90"] = [r3(x, 1) for x in np.quantile(S[on, 6], [.1, .5, .9])]
        o["reported_range_m_q10_50_90"] = [r3(x, 2) for x in np.quantile(S[on, 7], [.1, .5, .9])]
    return o


def ordered(z):
    from hexa_cip_unseen import ordered as f
    return f(z)


def vote(st, k):
    """capture_vote of robot_v3 for the ordered colour k: gate and 'head needs pixel' only for green and yellow"""
    px, lv = st // 3 > 0, st % 3
    return (px & (lv >= 1)) | (HEAD_ALONE & (lv == 2)) if k in (1, 3) else (px | (lv == 2))


def gaps(v, new):
    """lengths of the stretches without a vote; new: first step of a stretch"""
    out, n = [], 0
    for a, b in zip(v, new):
        if b or a:
            if n:
                out.append(n)
            n = 0
        if not a:
            n += 1
    return np.array(out + ([n] if n else []))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--enc", default="v18c@1")
    ap.add_argument("--bear", default="b1@0")
    ap.add_argument("--last-learned", type=int, default=1798101895, help="sightings only from later runs (b1 learned up to here)")
    ap.add_argument("--cip-after", type=int, default=1798025531, help="cip only from later runs (new for v17s, recorded p)")
    ap.add_argument("--until", type=int, default=1798413317)
    ap.add_argument("--cip", default="", help="pusher net to run instead of the recorded one")
    ap.add_argument("--head-alone", action="store_true")
    ap.add_argument("--fill", default="")
    ap.add_argument("--standing", action="store_true", help="near / empty / other: without the steps in which the ordered can lies on its side")
    ap.add_argument("--name", default="")
    a = ap.parse_args()
    torch.set_num_threads(4)
    global HEAD_ALONE
    HEAD_ALONE = a.head_alone
    L, new = load(a), {}
    if a.cip:
        import hexa_cip_even as CE
        new = CE.probs(a.cip, CE.S.TEST + CE.S.VD16)
        for D in L:
            D["p"] = new.get(D["run"], np.full_like(D["p"], np.nan))   # nan: left out below
    out = {"schema": "HexaObsV2Noise v0", "made_with": {"sightings": a.enc, "bearing": a.bear + " without factor", "cip": "v17s as recorded live"},
           "units": "m, deg, per planner step; bearings in the robot frame, left positive", "goal_index": {"A": 4, "B": 5}, "about": "scripts/hexa_obsv2_noise.py explains every key"}
    # ---- sightings
    S, chk = [], []
    for D in L:
        if "vis" not in D:
            continue
        chk.append(D.get("chk", np.zeros(0)))
        T = len(D["ok"])
        zh = np.stack([D["pan"], np.zeros(T)], -1)
        v = R.labels(D["true"], zh)[2]
        rr, bb = np.hypot(D["true"][..., 0], D["true"][..., 1]), np.degrees(np.arctan2(D["true"][..., 1], D["true"][..., 0]))
        for t in np.flatnonzero(D["ok"] & (np.abs(D["pan"]) < 7.5)):
            for i in range(6):
                if i < 4 and not D["cv"][t, i]:
                    continue
                S.append((D["run"], t, i, D["vis"][t, i], bb[t, i], rr[t, i], D["bear"][t, i], D["dist"][t, i], v[t, i], D["cip"][t].any(), i < 4 and D["cip"][t, i], D["lie"][t]))
    S = np.array(S, float)
    S = S[np.lexsort((S[:, 1], S[:, 2], S[:, 0]))]
    S[:, 0] = S[:, 0] * 10 + S[:, 2]                            # one row of steps per run and thing
    g, inv, held = S[:, 2] >= 4, S[:, 8] > 0, S[:, 9] > 0
    chk = np.concatenate(chk)
    out["check_distance_recomputed_against_recorded_m_med_p99"] = [r3(q, 5) for q in np.quantile(chk, [.5, .99])]
    lying = (S[:, 11] > 0) & (S[:, 2] == 0)
    can = ~g & ~lying
    P = S[can & (S[:, 10] > 0)]
    out["cans"] = {"in_pusher": sight(P), **{n: sight(S[can & inv & (S[:, 10] == 0) & (S[:, 5] >= lo) & (S[:, 5] < hi)]) for n, lo, hi in CANS},
                   "14-27 by colour": {COL[k]: sight(S[can & inv & (S[:, 10] == 0) & (S[:, 2] == k) & (S[:, 5] >= .14) & (S[:, 5] < .27)]) for k in range(4)},
                   "false": {"pusher empty": false(S[can & ~inv & ~held & (S[:, 10] == 0)]), "another can in the pusher": false(S[can & ~inv & held & (S[:, 10] == 0)])}}
    out["cans"]["lying red"] = {"in_pusher": sight(S[lying & (S[:, 10] > 0)]), "beside, in view": sight(S[lying & (S[:, 10] == 0) & inv])}
    out["goals"] = {c: {**{n: sight(S[g & inv & (held == h) & (S[:, 5] >= lo) & (S[:, 5] < hi)]) for n, lo, hi in GOAL},
                        "false": {"A": false(S[(S[:, 2] == 4) & ~inv & (held == h)]), "B": false(S[(S[:, 2] == 5) & ~inv & (held == h)])}} for c, h in (("no_can", False), ("with_can", True))}
    # false goal: is the OTHER board in view at that moment (mix-up) or none?
    key = {(int(x[0]) // 10, int(x[1]), int(x[2])): (x[3] > 0, x[8] > 0) for x in S[g]}
    mix = {"other goal in view": [0, 0], "no goal in view": [0, 0]}
    for (r, t, i), (on, v) in key.items():
        if not v and (r, t, 9 - i) in key:
            q = mix["other goal in view" if key[r, t, 9 - i][1] else "no goal in view"]
            q[0] += on
            q[1] += 1
    out["goals"]["false_mixup"] = {k: {"p": r3(v[0] / max(v[1], 1), 4), "n": v[1]} for k, v in mix.items()}
    # ---- pusher
    C = []                                                       # colour, case, state, run, step, dist2
    for D in L:
        if D["run"] <= a.cip_after:
            continue
        tc = ordered(D["z"])
        rr = np.hypot(D["true"][..., 0], D["true"][..., 1])
        for t in np.flatnonzero(D["ok"] & (tc >= 0) & (np.abs(D["pan"]) < 2) & np.isfinite(D["p"]).all(1)):
            k = int(tc[t])
            if not D["cv"][t, k] and not D["cip"][t].any():
                continue
            if a.standing and D["lie"][t] and k == 0 and not D["cip"][t, k]:
                continue
            case = ("lying" if D["lie"][t] and k == 0 else "standing") if D["cip"][t, k] else "other" if D["cip"][t].any() else "near" if rr[t, k] < .25 else "empty"
            C.append((k, CASES.index(case), 3 * D["pix"][t] + int(np.searchsorted([.1, .5], D["p"][t, k], side="right")), D["run"], t, D["dist2"][t]))
    C = np.array(C)
    out["cip"] = {"states": "3 * pixel + head level (0: p < 0.1, 1: 0.1-0.5, 2: >= 0.5)"}
    if a.cip:
        out["made_with"]["cip"] = f"{a.cip} on raw pictures of {len(new)} runs it has never seen"
        out["cip"] = {"states": "3 * pixel + head level (0: p < 0.1, 1: 0.1 to thr, 2: >= thr)", "thr": dict(zip(COL, CE.THR[a.cip])), "head_needs_pixel": not a.head_alone}
    rng = np.random.default_rng(0)
    for k in range(4):
        o = out["cip"][COL[k]] = {}
        for ci, cn in enumerate(CASES):
            q = C[(C[:, 0] == k) & (C[:, 1] == ci)]
            if len(q) < 30:
                o[cn] = {"n": len(q)}
                continue
            st, j = q[:, 2], (np.diff(q[:, 4]) == 1) & (np.diff(q[:, 3]) == 0)
            new = np.r_[True, ~j]
            marg = np.bincount(st, minlength=6) / len(st)
            M = np.zeros((6, 6))
            np.add.at(M, (st[:-1][j], st[1:][j]), 1)
            M = (M + 2 * marg) / (M.sum(1, keepdims=True) + 2)   # rows seen rarely lean on the overall shares
            v = vote(st, k)
            pr = [(int(r), r3(v[q[:, 3] == r].mean(), 2), int((q[:, 3] == r).sum())) for r in np.unique(q[:, 3]) if (q[:, 3] == r).sum() >= 20]
            first = np.bincount(st[new], minlength=6) + 2 * marg
            row = {"n": len(q), "runs": len(np.unique(q[:, 3])), "share": [r3(x) for x in marg], "start": [r3(x) for x in first / first.sum()],
                   "matrix": [[r3(x, 4) for x in w] for w in M], "vote": r3(v.mean()), "dist_le1": r3((q[st >= 3, 5] <= 1).mean()) if (st >= 3).sum() >= 10 else None,
                   "run_vote": [x[1:] for x in pr]}
            if cn in ("standing", "lying"):                      # does one chain give the real gaps and the real spread between runs?
                sim, rs, g_ = [], [], []
                cum, c0 = np.cumsum(M, 1), np.cumsum(np.array(first / first.sum()))
                for _ in range(20):
                    s_ = np.zeros(len(st), int)
                    for t in range(len(st)):
                        s_[t] = min(5, int(np.searchsorted(c0 if new[t] else cum[s_[t - 1]], rng.random())))
                    w = vote(s_, k)
                    g_.append(gaps(w, new))
                    sim.append(w.mean())
                    rs.append(np.std([w[q[:, 3] == x[0]].mean() for x in pr]) if len(pr) > 2 else np.nan)
                rg, sg = gaps(v, new), np.concatenate(g_)
                row["check"] = {"vote live / chain": [r3(v.mean()), r3(np.mean(sim))], "gap steps live mean p90 max": [r3(rg.mean(), 1), r3(np.quantile(rg, .9), 1), int(rg.max())] if len(rg) else None,
                                "gap steps chain mean p90 max": [r3(sg.mean(), 1), r3(np.quantile(sg, .9), 1), r3(np.mean([x.max() if len(x) else 0 for x in g_]), 1)] if len(sg) else None,
                                "spread of run_vote live / chain": [r3(np.std([x[1] for x in pr])) if len(pr) > 2 else None, r3(np.nanmean(rs)) if len(pr) > 2 else None]}
                if len(pr) >= 8:
                    live, best = np.std([x[1] for x in pr]), None
                    votes = np.array([bool(vote(np.array([i]), k)[0]) for i in range(6)])
                    runs = [q[:, 3] == x[0] for x in pr]
                    for sd in np.arange(0, 1.81, .15):
                        r2, w_ = np.random.default_rng(1), []
                        for _ in range(12):
                            m_ = []
                            for g0 in runs:
                                f = np.where(votes, np.exp(sd * r2.normal()), 1.0)
                                Mf, sf = M * f, first * f
                                cm, cs = np.cumsum(Mf / Mf.sum(1, keepdims=True), 1), np.cumsum(sf / sf.sum())
                                x, n_ = 0, 0
                                for nw in new[g0]:
                                    x = min(5, int(np.searchsorted(cs if nw else cm[x], r2.random())))
                                    n_ += votes[x]
                                m_.append(n_ / g0.sum())
                            w_.append(np.std(m_))
                        if best is None or abs(np.mean(w_) - live) < best[0]:
                            best = (abs(np.mean(w_) - live), sd, np.mean(w_))
                    row["episode_sd"] = r3(best[1], 2)
                    row["check"]["spread of run_vote with episode_sd"] = r3(best[2])
            o[cn] = row
    if a.fill:
        old = json.loads((ROOT / "results" / (a.fill + ".json")).read_text(encoding="utf-8"))["cip"]
        for c in COL:
            for cn in CASES:
                q, w = out["cip"][c][cn], old[c][cn]
                if "matrix" not in q and "matrix" in w:
                    out["cip"][c][cn] = {**w, "from": a.fill}
                elif "matrix" in q and "episode_sd" not in q and "episode_sd" in w:
                    q["episode_sd"], q["episode_sd_from"] = w["episode_sd"], a.fill
    out["runs"] = {"sightings": len({D["run"] for D in L if "vis" in D}), "cip": len(np.unique(C[:, 3]))}
    print(json.dumps(out, indent=1))
    if a.name:
        (ROOT / "results" / (a.name + ".json")).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
