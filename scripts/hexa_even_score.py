"""Encoder comparison r48 against u48, scoring on the 12 test runs vd14 + vd15 (never trained on). Written and frozen
BEFORE the training (LOGBUCH "Laufend", 2026-12-27). Local only, scores only.

Every net sees the pictures it is made for: A (warped) and B / C (evenly spread) cut from the raw picture, v18c@1, v17s
and b1@0 the stored warped fovea. Truth: overhead camera, at most 60 ms off.

  bear / dist   hexa_res.score as in the resolution study: things in view, mean |bearing error| from the lens (deg) and mean
                |distance error| (%); the reported bearing is cut at the picture edge (+-HFOV/2): positions guessed right
                at the lens give any angle and would rule the mean (seen on v18c@1 and v17s before the training); zones all, near (< 0.3 m), far (>= 0.8 m) and close = 14-27 cm (from the lens)
  cip           can k in the pusher, all colours known to the overhead camera: found at the net's own threshold with 1 %
                false alarms per colour (rule A against B); and at p >= 0.5, head straight (rule for the robot)
  goal          goals the net itself reports (p > 0.5, less than 30 deg off, head within 7.5 deg): bearing relative to the
                head, true / reported (least squares), error, distance bias; with / without a can, under / over 30 cm
  range         range head: share of true distances inside its own 68 % interval
Rules (fixed):
  X beats A     bearing all or far smaller in both seeds and by >= 10 % on average, AND close: bearing and distance on
                average at most 5 % worse, AND no colour found more than 5 points less (mean of the seeds)
  robot         yellow at p >= 0.5, head straight, at least twice v17s with at most its false alarms per step; no other
                colour more than 5 points less than v17s (mean of the seeds)

    python scripts/hexa_even_score.py --nets evA@0 evA@1 evB@0 evB@1 evC@0 evC@1 --out results/hexa_even_score.json"""
import argparse, glob, json, sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import torch

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import hexa_res_live as LV  # noqa: E402
from netresearch import hexa_bearing as BH, hexa_percept as hp, hexa_res as R  # noqa: E402

TEST = (1798368952, 1798369077, 1798369445, 1798369733, 1798376640, 1798377284, 1798377444, 1798395066, 1798399834,
        1798400048, 1798401272, 1798401424)
# extra sets, fixed 2026-12-28 before the training started; reported next to the 12 runs, decide nothing:
# all of vd16, and the steps in which red lay on its side (run: first step; 1798377444 is also one of the 12)
VD16 = (1798410783, 1798410987, 1798411142, 1798411492, 1798411789, 1798412501, 1798413064, 1798413317)
LYING = {1798377444: 50, 1798413317: 35}
COL = ["red", "green", "blue", "yellow"]
R.ZONES["close"] = lambda b, r: (r >= 0.14) & (r < 0.27)


def one(f):
    q = LV.one((f, ["r48", "u48"]))
    import hexa_e3a_turn_diag as D
    from hexa_e3a_bench import epfile
    st = f[-14:-4]
    e, z = D.load(st), np.load(epfile(st))
    ok = D.ok_steps(e)
    with np.load(f) as w:
        t = np.array([s for s in w["step"] if s < len(ok) and ok[s]])
    q["cip"], q["cans_ok"] = z["gt_can_in_pusher"][t].astype(bool), z["gt_cans_valid"][t].astype(bool)
    q["step"] = t
    q["pan_cmd"], q["tilt_cmd"] = z["head_pan_deg"][t], z["head_tilt_deg"][t]
    assert np.array_equal(q["fov_ep"], z["fovea_rgb"][t])
    return q


@torch.no_grad()
def net(name, D):
    tag, s = name.split("@")
    ck = torch.load(hp.enc_path(tag, s), map_location="cpu")
    E = hp.Encoder()
    E.load_state_dict(ck["state_dict"])
    E.eval()
    C = torch.nn.Linear(hp.LAT, 4)
    C.load_state_dict(ck["cip_head"])
    Rg = None
    if "rng_head" in ck:
        Rg = hp.RangeHead()
        Rg.load_state_dict(ck["rng_head"])
        Rg.eval()
    old = "fov_key" not in ck                                 # nets from before the comparison: stored fovea
    F, P = (D["fov_ep"], D["per_ep"]) if old else (D["fov_u48" if ck["fov_key"] == "fovea_u48" else "fov_r48"], D["per"])
    # robot-frame nets (v17s) were trained with the commanded pan as input, camera-frame nets with the actual one
    H = D["head"] if E.cam_frame else np.stack([D["pan_cmd"], D["tilt_cmd"]], -1).astype(np.float32)
    o = [[], [], [], [], []]
    for j in range(0, len(F), 1024):
        hd = torch.from_numpy(H[j:j + 1024])
        h, f, p = E.feats(torch.from_numpy(F[j:j + 1024]), torch.from_numpy(P[j:j + 1024]), hd)
        o[0].append(E.pos_out(h, hd).numpy())
        o[1].append(E.vis(h).numpy())
        o[2].append(torch.sigmoid(C(h)).numpy())
        if Rg is not None:
            w = torch.softmax(Rg(h, f, p, E.head_in(hd))["od"], -1).numpy()
            m = (w * hp.DB_C).sum(-1)
            o[3].append(m)
            o[4].append(np.sqrt((w * (hp.DB_C - m[..., None]) ** 2).sum(-1)))
    x = [np.concatenate(q) if q else None for q in o]
    b, r, _ = R.labels(x[0], D["head"])
    b = b.clip(-R.HFOV / 2, R.HFOV / 2)
    return {"b": b, "r": r, "p": x[1], "pos": x[0], "cip": x[2], "ld": x[3], "lsd": x[4], "E": E, "F": F, "P": P}


def cip(D, p):
    out, st = {}, np.abs(D["pan_cmd"]) < 2
    for k, c in enumerate(COL):
        i, j = D["cip"][:, k] & D["cans_ok"][:, k], ~D["cip"][:, k] & D["cans_ok"][:, k]
        if not i.any() or not j.any():                        # small extra sets only; never in the 12 runs
            continue
        th = float(np.quantile(p[j, k], 0.99))
        out[c] = {"n": int(i.sum()), "found_1%fa": round(100 * float((p[i, k] > th).mean()), 1), "thr_1%fa": round(th, 4),
                  "found_.5_straight": round(100 * float((p[i & st, k] >= .5).mean()), 1), "false_.5_steps": int((p[j, k] >= .5).sum()),
                  "false_.5%": round(100 * float((p[j, k] >= .5).mean()), 2), "n_out": int(j.sum())}
    return out


def goals(D, vis, bear, dist):
    """bear [n,2] deg from the robot centre relative to the head, dist [n,2] m from the robot centre"""
    P = D["pos"][:, 4:6]
    w = lambda x: (x + 180) % 360 - 180
    tr, d = w(np.degrees(np.arctan2(P[..., 1], P[..., 0])) - D["head"][:, :1]), np.hypot(P[..., 0], P[..., 1])
    ok = (vis > 0.5) & (np.abs(w(tr - bear)) < 30) & (np.abs(D["head"][:, :1]) <= 7.5)
    can, out = np.repeat(D["cip"].any(1)[:, None], 2, 1), {}
    for n1, c in (("can", can), ("no can", ~can)):
        for n2, z in (("<30cm", d < .3), (">=30cm", d >= .3), ("all", d > 0)):
            s = ok & c & z
            if s.sum() < 20:
                continue
            e = np.abs(tr[s] - bear[s])
            out[f"{n1} {n2}"] = {"n": int(s.sum()), "true/reported": round(float((tr[s] * bear[s]).sum() / (bear[s] ** 2).sum()), 2),
                                 "err_med_p90": [round(float(q), 1) for q in np.quantile(e, [.5, .9])],
                                 "dist_bias_cm": round(100 * float(np.median(dist[s] - d[s])), 1) if dist is not None else None}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nets", nargs="*", default=[])
    ap.add_argument("--vd16", action="store_true", help="score on the extra set vd16 instead")
    ap.add_argument("--lying", action="store_true", help="score on the steps with a lying can instead")
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    torch.set_num_threads(4)
    test = LYING if a.lying else VD16 if a.vd16 else TEST
    F = [f for f in sorted(glob.glob(str(LV.RAW / "*.npz"))) if int(f[-14:-4]) in test]
    assert len(F) == len(test)
    with Pool(a.procs) as p:
        Q = p.map(one, F, chunksize=1)
    D = {k: np.concatenate([q[k] for q in Q]) for k in Q[0]}
    if a.lying:
        k = D["step"] >= np.array([LYING[int(x)] for x in D["run"]])
        D = {n: x[k] for n, x in D.items()}
    D["b"], D["r"], D["v"] = R.labels(D["pos"], D["head"])
    M = D["know"] & ~(D["hold"][:, None] & (D["r"] < 0.13))
    turned = np.abs(D["head"][:, 0]) > 7.5
    out = {"runs": len(F), "frames": len(D["b"]), "turned_frames": int(turned.sum()), "nets": {}}
    for n in ["v18c@1", "v17s@0"] + a.nets:
        P = net(n, D)
        s = R.score(D, P, None, M)
        row = {"zones": {k: v for k, v in s.items() if isinstance(v, dict)},
               "turned": {k: v for k, v in R.score(D, P, None, M & turned[:, None]).items() if k == "both_all"} if turned.any() else {}, "cip": cip(D, P["cip"])}
        g = P["pos"][:, 4:6]
        row["goal"] = goals(D, 1 / (1 + np.exp(-P["p"][:, 4:6])), np.degrees(np.arctan2(g[..., 1], g[..., 0])) - D["head"][:, :1], np.hypot(g[..., 0], g[..., 1]))
        if P["ld"] is not None:
            w = D["v"] & M
            row["range_in_68%"] = {k: round(100 * float((np.abs(P["ld"] - np.log(np.maximum(np.hypot(D["pos"][..., 0], D["pos"][..., 1]), .05))) < P["lsd"])[:, c][w[:, c]].mean()), 1)
                                   for k, c in (("cans", slice(0, 4)), ("goals", slice(4, 6)))}
        out["nets"][n] = row
        if n == "v18c@1":
            H, _ = BH.load_head("b1@0")
            bb = BH.predict(P["E"], H, P["F"], P["P"], D["head"])[0][:, 4:6] - D["head"][:, :1]
            out["b1@0 goal"] = goals(D, 1 / (1 + np.exp(-P["p"][:, 4:6])), bb, None)
    N = out["nets"]
    by = {}
    for n in a.nets:
        by.setdefault(n.split("@")[0], []).append(n)
    z = lambda t, k, m: np.array([N[n]["zones"][k][m] for n in sorted(by[t])])
    c = lambda t, k, m: float(np.mean([N[n]["cip"][k][m] for n in (by[t] if t in by else [t])]))
    if "evA" in by and not a.lying:                           # lying cans: red only, no rule there (added after the training)
        out["rule"] = {}
        for t in [x for x in by if x != "evA"]:
            win = {k: {"change%": round(100 * float(z(t, k, "bear").mean() / z("evA", k, "bear").mean() - 1), 1),
                       "smaller_in_seeds": int((z(t, k, "bear") < z("evA", k, "bear")).sum())} for k in ("both_all", "both_far")}
            near = {m: round(100 * float(z(t, "both_close", m).mean() / z("evA", "both_close", m).mean() - 1), 1) for m in ("bear", "dist%")}
            pts = {k: round(c(t, k, "found_1%fa") - c("evA", k, "found_1%fa"), 1) for k in COL}
            a1 = any(v["change%"] <= -10 and v["smaller_in_seeds"] == len(by[t]) for v in win.values())
            out["rule"][t] = {"bearing": win, "close_change%": near, "cip_points": pts,
                              "beats_A": bool(a1 and max(near.values()) <= 5 and min(pts.values()) >= -5)}
        for t in by:
            pts = {k: round(c(t, k, "found_.5_straight") - c("v17s@0", k, "found_.5_straight"), 1) for k in COL[:3]}
            y, y0 = c(t, "yellow", "found_.5_straight"), c("v17s@0", "yellow", "found_.5_straight")
            f, f0 = c(t, "yellow", "false_.5%"), c("v17s@0", "yellow", "false_.5%")
            out["rule"].setdefault(t, {})["robot"] = {"yellow": [round(y, 1), round(y0, 1)], "yellow_false%": [round(f, 2), round(f0, 2)],
                                                      "others_points": pts, "ok": bool(y >= 2 * y0 and f <= f0 and min(pts.values()) >= -5)}
    print(json.dumps(out, indent=1))
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
