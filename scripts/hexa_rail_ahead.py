"""How exact could a distance to the rail straight ahead be, with a can in the pusher? (HighLevel 2026-12-29; no net trained)
Distances count from the middle of the robot along the viewing direction (head straight), as in HighLevel's replay.
 view    geometry on the recorded steps (HexaPush data/pose_diag_2026-12-29): which part of the rail's picture width shows its top edge
         or its foot, given the real can positions. Lens 14 cm as in the simulator, 13 cm as measured on the robot.
 probe   linear (ridge) probe on the stored v18c@1 latents, as hexa_rail_probe.py, but by distance and with / without a can;
         "_near" is fitted only on frames below 90 cm with the same can state (the fairer number for this use).
    python scripts/hexa_rail_ahead.py --out results/hexa_rail_ahead.json"""
import argparse, glob, json, pickle, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import hexa_goal_err_corr as H  # noqa: E402

BANDS = ((.15, .25), (.25, .40), (.40, .60), (.60, .90))
TX, TY, RAIL_H, CAN_R, CAN_H, LENS_X, PITCH, FOVY = .75, .40, .045, .0375, .11, .045, -7.5, 41.0
band = lambda a, b: f"{int(100 * a)}-{int(round(100 * b))}cm"


def hit(p, a):
    c, s = np.cos(a), np.sin(a)
    with np.errstate(divide="ignore"):
        return np.minimum(np.where(c > 0, TX - p[0], -TX - p[0]) / np.where(np.abs(c) < 1e-9, 1e-9, c), np.where(s > 0, TY - p[1], -TY - p[1]) / np.where(np.abs(s) < 1e-9, 1e-9, s))


def view(T, pan, cans, lens_z):
    """-> distance from the robot's middle, [top, foot] share of the picture width where it shows, [top, foot] seen straight ahead."""
    th = T[2] + np.radians(pan)
    p = T[:2] + LENS_X * np.array([np.cos(th), np.sin(th)])
    tv = np.tan(np.radians(FOVY / 2)); tu = tv * 4 / 3
    az = np.arctan(np.linspace(-tu, tu, 107))
    D = hit(p, th + az)
    leave = np.zeros(len(az))                                  # how far away the sight line leaves the last can before the rail
    for c in cans:
        d = c - p
        along, across = d[0] * np.cos(th + az) + d[1] * np.sin(th + az), -d[0] * np.sin(th + az) + d[1] * np.cos(th + az)
        m = (along > 0) & (np.abs(across) < CAN_R) & (along < D)
        leave = np.where(m, np.maximum(leave, along + np.sqrt(np.maximum(CAN_R ** 2 - across ** 2, 0))), leave)
    out = []
    for z in (RAIL_H, 0.0):
        x, y, h = D * np.cos(az), D * np.sin(az), z - lens_z
        k = np.radians(PITCH); fwd, up = x * np.cos(k) + h * np.sin(k), -x * np.sin(k) + h * np.cos(k)
        inside = (np.abs(up / fwd) <= tv) & (np.abs(y / fwd) <= tu) & (fwd > 0)
        out.append(inside & (lens_z + h * np.minimum(leave / D, 1) >= np.where(leave > 0, CAN_H, -1)))
    mid = np.abs(np.degrees(az)) < 1.5
    return float(hit(T[:2], np.array([th]))[0]), [o.mean() for o in out], [o[mid].mean() > .5 for o in out]


def views():
    res = {}
    S = [(np.asarray(q["true"], float), q["pan"], q["pan_true"], q["cans"], bool(np.any(q["inside"]))) for f in ("o2m.pkl", "e6.pkl") for x in pickle.load(open(H.D / f, "rb")) for q in x["frames"]]
    L = [(r["true"][t].astype(float), r["pan"][t], float(r["pan_true"][t]), np.nan_to_num(r["cans"][t], nan=9.0), bool(r["inside"][t].any())) for r in pickle.load(open(H.D / "live.pkl", "rb")) if r["t"] >= H.VD14 for t in range(len(r["act"])) if r["ok"][t]]
    for name, rows, z in (("pixel_sim_lens14", S, .14), ("live_vd14_16_lens13", L, .13)):
        for can in (True, False):
            V = [view(T, pt, c, z) for T, pc, pt, c, i in rows if abs(pc) < 7.5 and i == can and abs(T[0]) < TX and abs(T[1]) < TY]
            d = np.array([v[0] for v in V]); w = np.array([v[1] for v in V], float); m = np.array([v[2] for v in V], float)
            for a, b in BANDS:
                k = (d >= a) & (d < b)
                if k.sum() >= 20:
                    res[f"{name}/{'can' if can else 'no_can'}/{band(a, b)}"] = {"n": int(k.sum()), "of_all_steps%": round(100 * k.mean()), "top_hidden_straight_ahead%": round(100 * (1 - m[k, 0].mean())), "foot_hidden_straight_ahead%": round(100 * (1 - m[k, 1].mean())),
                        "top_shows_median_width%": round(100 * float(np.median(w[k, 0]))), "foot_shows_median_width%": round(100 * float(np.median(w[k, 1]))), "top_shows_in_under_10%_of_width": round(100 * float((w[k, 0] < .1).mean())), "foot_shows_in_under_10%_of_width": round(100 * float((w[k, 1] < .1).mean()))}
    return res


def probe():
    import hexa_rail_probe as R
    live, vd = [], []
    def add(lst, ep):
        if ep is not None:
            ep["run"] = np.full(len(ep["dist"]), len(lst)); ep["step"] = np.arange(len(ep["dist"])); lst.append(ep)
    for fp in sorted(glob.glob(R.D.EP)):
        st = int(Path(fp).stem.split("_")[-1])
        k = any(lo <= st <= hi for lo, hi in R.D.RECENT.values())
        if k or st < R.VD1:
            add(vd if k else live, R.episode(str(st), str(st)))
    tr, va, _, _, _ = R.L.stack_episodes(push=False, live2=True, headlook=True, live_all=True)
    simt, simv = [], []
    for lst, src in ((simt, tr), (simv, va)):
        for f in src:
            if "e3a_stack_sim" in f:
                add(lst, R.episode(f, Path(f).stem))
    J = {k: R.stack(v)[0] for k, v in (("live", live), ("vd", vd), ("sim", simt), ("sim_val", simv))}
    print({k: len(v["dist"]) for k, v in J.items()}, flush=True)
    res = {}
    for a, tests in (("live", ("vd", "sim_val")), ("sim", ("vd", "live", "sim_val"))):
        A = J[a]; da = A["dist"] + R.CAM_X
        fits = {"": lambda c, f=R.fit(A["lat"], A["dist"][:, None], 1000.0): f}
        near = {c: R.fit(A["lat"][(A["cip"] == c) & (da < .9)], A["dist"][(A["cip"] == c) & (da < .9)][:, None], 1000.0) for c in (True, False)}
        fits["_near"] = lambda c: near[c]
        for t in tests:
            B = J[t]; db = B["dist"] + R.CAM_X
            for tag, get in fits.items():
                for c in (True, False):
                    m = (B["cip"] == c) & (db < .9)
                    if m.sum() < 30:
                        continue
                    e = 100 * (get(c)(B["lat"][m])[:, 0] - B["dist"][m]); d, run, step = db[m], B["run"][m], B["step"][m]
                    row = {}
                    for lo, hi in BANDS:
                        k = (d >= lo) & (d < hi)
                        if k.sum() >= 20:
                            row[band(lo, hi)] = {"n": int(k.sum()), "runs": len(set(run[k])), "median": round(float(np.median(e[k])), 1), "spread": round(H.sd68(e[k]), 1), "abs_median": round(float(np.median(np.abs(e[k]))), 1), "abs_p90": round(float(np.quantile(np.abs(e[k]), .9)), 1), "constant_guess_abs_median": round(float(np.median(np.abs(100 * (d[k] - np.median(d))))), 1)}
                    k = d < .6
                    at = {(r, s): v for r, s, v in zip(run[k], step[k], e[k])}
                    lag = {}
                    for n in (1, 5, 10):
                        p = np.array([(v, at[(r, s + n)]) for (r, s), v in at.items() if (r, s + n) in at])
                        if len(p) >= 60:
                            lag[n] = round(float(np.corrcoef(p.T)[0, 1]), 2)
                    res[f"{a}->{t}{tag}/{'can' if c else 'no_can'}"] = {"bands": row, "correlation_after_steps_below60cm": lag}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/hexa_rail_ahead.json")
    a = ap.parse_args()
    out = {"view": views()}
    for k, v in out["view"].items():
        print(k, json.dumps(v), flush=True)
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    out["probe"] = probe()
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    for k, v in out["probe"].items():
        print(k, v["correlation_after_steps_below60cm"])
        for b, r in v["bands"].items():
            print("   ", b, json.dumps(r))


if __name__ == "__main__":
    main()
