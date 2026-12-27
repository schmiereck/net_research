"""What the perception really delivers live, for the noise model of obs_v2 (request antigravity 2026-12-27; diagnosis, no
forecast, no training). The 35 live runs with raw pictures up to 1798269768; truth from the overhead camera.

(1) pose the planner used against the truth: with the gyro filter and without (E3a), free / near a rail, by step in the run;
    how the error moves from step to step; delay of the pose against the truth
(2) single can sightings of v18c@1 (position head, head straight): miss, bearing error, and whether errors repeat
(3) can in the pusher (learned): missed and false per colour, length of the gaps
(4) "held" while a TRANSPORT runs: how often the can really is in the pusher

    python scripts/hexa_obsv2_live.py --out results/hexa_obsv2_live.json"""
import argparse, json, sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_e3a_turn_diag as TD  # noqa: E402
from hexa_e3a_bench import epfile  # noqa: E402
from hexa_range_eval import load_enc  # noqa: E402
from netresearch import hexa_percept as hp, hexa_res as R  # noqa: E402

COL = ["red", "green", "blue", "yellow"]
wrap = lambda a: (a + 180) % 360 - 180
q = lambda x: dict(n=len(x), med=round(float(np.median(x)), 2), p90=round(float(np.quantile(x, .9)), 2)) if len(x) else dict(n=0)


def runs_of(m):
    """lengths of the stretches of True"""
    e = np.flatnonzero(np.diff(np.r_[0, m.astype(int), 0]))
    return (e[1::2] - e[::2]).tolist()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--until", type=int, default=1798269768)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    torch.set_num_threads(6)
    E, _ = load_enc("v18c", 1)
    fs = sorted((hp.ROOT.parent / "HexaPush/data/raw/live_fsm").glob("*.npz"), key=lambda f: int(f.stem.split("_")[-1]))
    P, S, C, H = [], [], [], []
    lag = {k: {d: [] for d in range(-2, 4)} for k in ("yaw", "pos")}
    for f in fs:
        s = int(f.stem.split("_")[-1])
        if s > a.until:
            continue
        z = np.load(epfile(s), allow_pickle=True)
        T = len(z["action_id"])
        g, ok = z["gt_robot_xy_yaw"].astype(float), TD.ok_steps({k: z[k] for k in ("gt_valid", "gt_dt_ms")})
        est, gyro = z["stack_pose_xy_yaw"].astype(float), str(z["stack_e3a"]) == "gyro"
        pan = z["head_pan_deg"].astype(float)
        valid = ok & z["stack_pose_valid"].astype(bool) & np.isfinite(est).all(1)
        ep, ey = np.linalg.norm(est[:, :2] - g[:, :2], axis=1) * 100, wrap(np.degrees(est[:, 2] - g[:, 2]))
        rail = np.minimum(0.75 - np.abs(g[:, 0]), 0.40 - np.abs(g[:, 1])) < 0.17
        for t in np.flatnonzero(valid):
            P.append((s, t, gyro, rail[t], ep[t], ey[t], ep[t - 1] if t and valid[t - 1] else np.nan, ey[t - 1] if t and valid[t - 1] else np.nan,
                      *(est[t, :2] - g[t, :2]) * 100))
        if gyro:                                              # does the pose follow the truth late?
            for d in lag["yaw"]:
                t = np.arange(max(3, 3 - d), T - 4)
                t = t[valid[t] & ok[np.clip(t - d, 0, T - 1)]]
                m = np.abs(wrap(np.degrees(g[t + 1, 2] - g[t - 1, 2]))) > 8      # while it turns
                lag["yaw"][d] += (wrap(np.degrees(est[t, 2] - g[t - d, 2]))[m]).tolist()
                w = np.linalg.norm(g[t + 1, :2] - g[t - 1, :2], axis=1) > 0.03   # while it walks: error along the way
                u = (g[t + 1, :2] - g[t - 1, :2]) / np.maximum(np.linalg.norm(g[t + 1, :2] - g[t - 1, :2], axis=1), 1e-6)[:, None]
                lag["pos"][d] += (((est[t, :2] - g[t - d, :2]) * u).sum(1) * 100)[w].tolist()
        # sightings
        hd = hp.live_head(np.stack([z["head_pan_deg"], z["head_tilt_deg"]], -1).astype(np.float32))
        with torch.no_grad():
            la = torch.cat([E.latent(torch.from_numpy(z["fovea_rgb"][j:j + 512]), torch.from_numpy(z["periph_rgb"][j:j + 512]), torch.from_numpy(hd[j:j + 512])) for j in range(0, T, 512)])
            pos, vis = E.pos_out(la, torch.from_numpy(hd)).numpy(), torch.sigmoid(E.vis(la)).numpy()
        gc, cv, cip = z["gt_cans_xy"].astype(float), z["gt_cans_valid"].astype(bool), z["gt_can_in_pusher"].astype(bool)
        true = np.stack([hp.to_robot(gc[t], g[t]) for t in range(T)])
        for k in range(4):
            r, b = np.hypot(*true[:, k].T), np.degrees(np.arctan2(true[:, k, 1], true[:, k, 0]))
            eb = wrap(np.degrees(np.arctan2(pos[:, k, 1], pos[:, k, 0])) - b)
            er = (np.hypot(pos[:, k, 0], pos[:, k, 1]) - r) * 100
            use = ok & cv[:, k] & (np.abs(pan) < 7.5) & (np.abs(b) < 22) & (r > 0.14) & (r < 1.25) & ~cip.any(1)
            for t in np.flatnonzero(use):
                S.append((s, t, k, r[t], b[t], vis[t, k] > 0.5, eb[t], er[t], eb[t - 1] if t and use[t - 1] and vis[t - 1, k] > 0.5 else np.nan))
        # pusher
        lp = z["learned_cip_p"].astype(float)
        thr = np.asarray(z["learned_cip_thr"], dtype=float).reshape(-1)
        for k in range(4):
            on = lp[:, k] > (thr[k] if len(thr) == 4 else thr[0])
            C.append((k, on, cip[:, k], ok & (np.abs(pan) < 2), cip.any(1), true[:, k]))
        # held during TRANSPORT: colour of the last GRAB before it
        tx, ix = [str(x) for x in z["cmd_texts"]], z["cmd_index"].astype(int)
        col = [next((COL.index(c) for c in COL if f"<can {c} " in x), None) if x.startswith("<GRAB") else None for x in tx]
        for i, x in enumerate(tx):
            if not x.startswith("<TRANSPORT"):
                continue
            k = next((col[j] for j in range(i - 1, -1, -1) if col[j] is not None), None)
            m = (ix == i) & ok & cv[:, k] if k is not None else None
            if m is not None and m.sum() > 3:
                inn = cip[:, k]
                away = np.hypot(true[:, k, 0] - 0.135, true[:, k, 1]) > 0.12
                H.append((s, k, int(m.sum()), int((inn & m).sum()), int((away & m).sum()), runs_of((away & m)[ix == i])))
    out = {}
    p = np.array(P, float)
    for nm, m in (("gyro", p[:, 2] == 1), ("without gyro (E3a)", p[:, 2] == 0)):
        o = {"runs": len(np.unique(p[m, 0]))}
        for z_, w in (("all", m), ("free", m & (p[:, 3] == 0)), ("rail < 17 cm", m & (p[:, 3] == 1)), ("step < 50", m & (p[:, 1] < 50)),
                      ("step 50-150", m & (p[:, 1] >= 50) & (p[:, 1] < 150)), ("step > 150", m & (p[:, 1] >= 150))):
            o[z_] = {"pos_cm": q(p[w, 4]), "yaw_deg": q(np.abs(p[w, 5]))}
        d = m & np.isfinite(p[:, 7])
        dy = wrap(p[d, 5] - p[d, 7])
        o["yaw change of the error per step"] = {**q(np.abs(dy)), "over 15 deg %": round(100 * float((np.abs(dy) > 15).mean()), 2)}
        o["pos change per step > 5 cm %"] = round(100 * float((np.abs(p[d, 4] - p[d, 6]) > 5).mean()), 2)
        per = [np.median(np.abs(p[m & (p[:, 0] == r), 5])) for r in np.unique(p[m, 0])]
        pp = [np.median(p[m & (p[:, 0] == r), 4]) for r in np.unique(p[m, 0])]
        o["median per run, range"] = {"pos_cm": [round(float(np.quantile(pp, x)), 1) for x in (0, .25, .5, .75, 1)], "yaw_deg": [round(float(np.quantile(per, x)), 1) for x in (0, .25, .5, .75, 1)]}
        rho = []
        for r in np.unique(p[m, 0]):
            x = p[m & (p[:, 0] == r)]
            for c in (8, 9):
                u, v = x[:-1, c], x[1:, c]
                j = np.diff(x[:, 1]) == 1
                rho.append(np.sum(u[j] * v[j]) / np.sum(u[j] ** 2))
        o["pos AR rho (median over runs, axes)"] = round(float(np.median(rho)), 3)
        out["pose " + nm] = o
    out["delay: spread (deg / cm, robust sd) of the pose error against the truth d steps earlier"] = {
        k: {str(d): [round(1.4826 * float(np.median(np.abs(np.array(v) - np.median(v)))), 2), round(float(np.median(v)), 2), len(v)] for d, v in lag[k].items()} for k in lag}
    sgt = np.array(S, float)
    see = {}
    for nm, lo, hi in (("14-27 cm", .14, .27), ("27-60 cm", .27, .6), ("60-125 cm", .6, 1.25)):
        w = (sgt[:, 3] >= lo) & (sgt[:, 3] < hi)
        v = w & (sgt[:, 5] == 1)
        e, e0 = sgt[v, 6], sgt[v, 8]
        j = np.isfinite(e0)
        big = np.abs(e) > 15
        see[nm] = {"n": int(w.sum()), "missed %": round(100 * float(1 - sgt[w, 5].mean()), 1), "bearing_err": q(np.abs(e)), "bias (median, left +)": round(float(np.median(e)), 1),
                   "over 15 deg %": round(100 * float(big.mean()), 1), "over 15 deg after one over 15 %": round(100 * float(big[j & (np.abs(e0) > 15)].mean()), 1),
                   "over 15 deg after a good one %": round(100 * float(big[j & (np.abs(e0) <= 15)].mean()), 1),
                   "corr with the step before (clipped 30)": round(float(np.corrcoef(np.clip(e[j], -30, 30), np.clip(e0[j], -30, 30))[0, 1]), 2),
                   "range_err_cm": q(np.abs(sgt[v, 7])), "range bias": round(float(np.median(sgt[v, 7])), 1),
                   "bias per colour": {COL[k]: [round(float(np.median(sgt[v & (sgt[:, 2] == k), 6])), 1), int((v & (sgt[:, 2] == k)).sum())] for k in range(4)}}
    out["sightings v18c@1"] = see
    cp = {}
    for k in range(4):
        c = [x for x in C if x[0] == k]
        on, tr, use, anyc = (np.concatenate([x[i] for x in c]) for i in (1, 2, 3, 4))
        gaps = [g for x in c for g in runs_of(x[2] & ~x[1] & x[3])]
        a1 = np.concatenate([(x[2] & x[3])[1:] & (x[2] & x[3])[:-1] for x in c])
        miss, prev = np.concatenate([~x[1][1:] for x in c]), np.concatenate([~x[1][:-1] for x in c])
        cp[COL[k]] = {"in pusher": int((tr & use).sum()), "missed %": round(100 * float((~on)[tr & use].mean()), 1) if (tr & use).any() else None,
                      "missed after missed %": round(100 * float(miss[a1 & prev].mean()), 1) if (a1 & prev).any() else None,
                      "missed after seen %": round(100 * float(miss[a1 & ~prev].mean()), 1) if (a1 & ~prev).any() else None, "gap steps": q(gaps),
                      "false, pusher empty %": round(100 * float(on[use & ~anyc].mean()), 2), "false, other can in it %": round(100 * float(on[use & anyc & ~tr].mean()), 1)}
    out["cip learned"] = cp
    n = sum(h[2] for h in H)
    out["held during TRANSPORT"] = {"commands": len(H), "steps": n, "can in the pusher %": round(100 * sum(h[3] for h in H) / n, 1),
                                    "can > 12 cm beside the pusher %": round(100 * sum(h[4] for h in H) / n, 1),
                                    "stretches away, steps": sorted([x for h in H for x in h[5]], reverse=True)[:15],
                                    "per colour in %": {COL[k]: [round(100 * sum(h[3] for h in H if h[1] == k) / max(1, sum(h[2] for h in H if h[1] == k)), 1), sum(h[2] for h in H if h[1] == k)] for k in range(4)}}
    print(json.dumps(out, indent=1))
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
