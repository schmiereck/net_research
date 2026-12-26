"""Diagnosis without forecast (antigravity's roadmap step 2, 2026-12-26): how well does the robot's own turn show in two
successive live pictures, with plain picture geometry, no training and no knowledge of the room? Local only: the raw
pictures show the room; nothing but scores is written. Needs cv2 (system python, not the .venv).

Per step t -> t+1: SIFT matches, each match gives a change of azimuth in the body frame (head pan and camera pitch taken
out); the turn is the densest 2 deg window of these changes, then their median. Things that ride along (pusher, held can)
stand still in the picture and vote for 0; far things vote for the turn, near ones carry parallax. Arms: all matches,
only above the horizon ("up"), only below ("down"), and the picture shrunk to 160x120 / 80x60 / 48x36.
References: gyro (gyro_angle), and the median turn of the same action over the OTHER runs ("table").
Truth: overhead camera. Standstill: a motion was commanded, the truth moved < 1 cm and < 1.5 deg; score = AUC of the
median picture displacement of the matches against steps that moved > 2 cm or > 4 deg.

    python scripts/hexa_vo_check.py --out results/hexa_vo_check.json
"""
import argparse, glob, json, math
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

HX = Path(__file__).resolve().parents[2] / "HexaPush" / "data"
FOVY, PITCH = 41.0, -4.5
FY = 120 / math.tan(math.radians(FOVY / 2))           # focal length in px at 320x240
SCALES = {"320": 1.0, "160": 0.5, "80": 0.25, "48": 0.15}


def pan_actual(c):
    """commanded -> actual head pan, deg (as netresearch/hexa_percept.py, which needs torch)."""
    a = np.interp(c, [-30.0, -15.0, 0.0, 15.0, 30.0], [-18.6, -9.4, 0.0, 7.0, 18.4])
    return np.where(c > 30, 18.4 + 0.61 * (c - 30), np.where(c < -30, -18.6 + 0.61 * (c + 30), a))


def rays(uv, pan, tilt):
    """picture points (320x240 px) -> azimuth (left positive) and elevation in the body frame, deg."""
    x, y = -(uv[:, 0] - 159.5) / FY, -(uv[:, 1] - 119.5) / FY
    p = math.radians(PITCH + tilt)
    fwd, up = math.cos(p) - y * math.sin(p), math.sin(p) + y * math.cos(p)
    return np.degrees(np.arctan2(x, fwd)) + pan, np.degrees(np.arctan2(up, np.hypot(x, fwd)))


def turn(d, half=1.0):
    """densest window of the azimuth changes -> (turn, votes)."""
    if len(d) < 4:
        return np.nan, 0
    n = (np.abs(d[:, None] - d[None]) <= half).sum(1)
    k = np.abs(d - d[n.argmax()]) <= half
    return float(np.median(d[k])), int(k.sum())


def one(f):
    cv2.setNumThreads(1)
    st = Path(f).stem.split("_")[-1]
    E = glob.glob(str(HX / "episodes" / "live_fsm" / f"*{st}.npz"))
    if not E:
        return []
    z = np.load(E[0])
    if "gt_valid" not in z.files:
        return []
    with np.load(f) as q:
        J, o, step = q["jpeg"], q["offsets"], q["step"]
    where = {int(s): i for i, s in enumerate(step)}
    ok = z["gt_valid"] & (np.abs(z["gt_dt_ms"]) <= 60)
    g, a, cyc = z["gt_robot_xy_yaw"].astype(float), z["action_id"].astype(int), z["amount_cycles"]
    pan, tilt = pan_actual(z["head_pan_deg"].astype(float)), z["head_tilt_deg"].astype(float)
    gy = z["gyro_angle"] if "gyro_angle" in z.files else np.full(len(a), np.nan)
    sift, bf, C, rows = cv2.SIFT_create(600, contrastThreshold=0.015), cv2.BFMatcher(), {}, []

    def feat(t, s):
        if (t, s) not in C:
            i = where[t]
            im = cv2.imdecode(J[o[i]:o[i + 1]], cv2.IMREAD_GRAYSCALE)
            if im.shape != (240, 320):
                im = cv2.resize(im, (320, 240), interpolation=cv2.INTER_AREA)
            if SCALES[s] < 1:                         # information thrown away, then blown up again so SIFT finds blobs
                w = int(320 * SCALES[s])
                im = cv2.resize(cv2.resize(im, (w, w * 3 // 4), interpolation=cv2.INTER_AREA), (320, 240), interpolation=cv2.INTER_CUBIC)
            k, d = sift.detectAndCompute(im, None)
            C[t, s] = (np.array([q.pt for q in k]).reshape(-1, 2), d)
        return C[t, s]

    for t in range(len(a) - 1):
        if not (ok[t] and ok[t + 1] and t in where and t + 1 in where):
            continue
        r = {"run": int(st), "t": t, "a": int(a[t]), "cyc": float(cyc[t]), "pan_moved": bool(abs(pan[t + 1] - pan[t]) > 1),
             "true": (math.degrees(g[t + 1, 2] - g[t, 2]) + 180) % 360 - 180,
             "move_cm": 100 * float(np.hypot(*(g[t + 1, :2] - g[t, :2]))), "gyro": float(gy[t + 1] - gy[t])}
        for s in SCALES:
            (p0, d0), (p1, d1) = feat(t, s), feat(t + 1, s)
            C.pop((t - 1, s), None)
            r["vo" + s] = r["n" + s] = np.nan
            if d0 is None or d1 is None or len(d0) < 2 or len(d1) < 2:
                r["n" + s] = 0
                continue
            m = [q[0] for q in bf.knnMatch(d0, d1, k=2) if len(q) == 2 and q[0].distance < 0.75 * q[1].distance]
            i, j = np.array([q.queryIdx for q in m], int), np.array([q.trainIdx for q in m], int)
            az0, el0 = rays(p0[i], pan[t], tilt[t])
            az1, el1 = rays(p1[j], pan[t + 1], tilt[t + 1])
            keep = np.abs(el1 - el0) < 6              # a turn on the level floor leaves the elevation of far things alone
            d = (az0 - az1)[keep]
            r["vo" + s], r["n" + s] = turn(d)
            if s == "320":
                e = el0[keep]
                r["vo_up"], r["n_up"] = turn(d[e > 1])
                r["vo_down"], r["n_down"] = turn(d[e < -1])
                r["flow"] = float(np.median(np.hypot(*(p1[j] - p0[i]).T))) if len(i) >= 4 else np.nan
        rows.append(r)
    return rows


def auc(p, n):
    p, n = p[np.isfinite(p)], n[np.isfinite(n)]
    return round(float((p[:, None] > n[None]).mean() + 0.5 * (p[:, None] == n[None]).mean()), 3) if len(p) and len(n) else None


def drift(D, votes=8):
    """error of the summed turn over n steps in a row (no pose fix): median / p90 of |sum - truth|. Pictures with too
    few votes fall back to the table."""
    T, tab, out = D["true"], np.nan_to_num(D["table"]), {}
    X = {"gyro": D["gyro"], "table": tab}
    for s in SCALES:
        X["vo" + s] = np.where((D["n" + s] >= votes) & np.isfinite(D["vo" + s]), D["vo" + s], tab)
    for n in (10, 30, 100):
        W = [i for i in range(0, len(T) - n, n // 2) if D["run"][i] == D["run"][i + n - 1] and D["t"][i + n - 1] - D["t"][i] == n - 1
             and np.isfinite(D["gyro"][i:i + n]).all()]       # the same windows for every arm
        if len(W) < 5:
            continue
        out[n] = {"windows": len(W)}
        for k, x in X.items():
            e = np.array([abs((x[i:i + n] - T[i:i + n]).sum()) for i in W])
            out[n][k] = [round(float(np.median(e)), 1), round(float(np.quantile(e, 0.9)), 1)]
    out["fallback%"] = {s: round(100 * float((~((D["n" + s] >= votes) & np.isfinite(D["vo" + s]))).mean()), 1) for s in SCALES}
    return out


def measure(A):
    F = sorted(glob.glob(str(HX / "raw" / "live_fsm" / "*.npz")))
    F = F[::max(1, len(F) // A.runs)] if A.runs else F
    with Pool(A.procs) as p:
        R = [r for q in p.imap(one, F, chunksize=1) for r in q]
    D = {k: np.array([r[k] if k in r else np.nan for r in R], float) for k in sorted({k for r in R for k in r})}
    D["table"] = np.full(len(R), np.nan)
    for r in np.unique(D["run"]):
        for a in np.unique(D["a"]):
            q = (D["a"] == a) & (D["cyc"] == 1)
            if (q & (D["run"] != r)).sum() >= 5:
                D["table"][q & (D["run"] == r)] = np.median(D["true"][q & (D["run"] != r)])
    return D


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--runs", type=int, default=0)
    ap.add_argument("--out", default="")
    ap.add_argument("--steps", default="", help="npz for the per-step numbers (not for git)")
    ap.add_argument("--load", action="store_true", help="score the --steps file again, no pictures")
    A = ap.parse_args()
    if A.load:
        with np.load(A.steps) as q:
            D = {k: q[k] for k in q.files}
    else:
        D = measure(A)
        if A.steps:
            np.savez(A.steps, **D)
    T = D["true"]
    zone = {"all": np.ones(len(T), bool), "turns": np.abs(T) > 6, "small": np.abs(T) <= 6, "pan_moved": D["pan_moved"] == 1}
    out = {"runs": len(np.unique(D["run"])), "steps": len(T), "zones": {}}
    for z, m in zone.items():
        out["zones"][z] = {"n": int(m.sum())}
        for k in ("gyro", "table", "vo320", "vo_up", "vo_down", "vo160", "vo80", "vo48"):
            x, q = D[k], m & np.isfinite(D[k])
            e = x[q] - T[q]
            if len(e) < 5:
                continue
            out["zones"][z][k] = {"has%": round(100 * float(q.sum() / m.sum()), 1), "bias": round(float(np.mean(e)), 2),
                                  "med": round(float(np.median(np.abs(e))), 2), "p90": round(float(np.quantile(np.abs(e), 0.9)), 2),
                                  ">5deg%": round(100 * float((np.abs(e) > 5).mean()), 1),
                                  "slope": round(float(np.polyfit(T[q], x[q], 1)[0]), 3)}
    same = np.isfinite(D["gyro"]) & np.isfinite(D["vo320"])
    out["vo320_vs_gyro"] = {"n": int(same.sum()), "med": round(float(np.median(np.abs(D["vo320"] - D["gyro"])[same])), 2),
                            "p90": round(float(np.quantile(np.abs(D["vo320"] - D["gyro"])[same], 0.9)), 2)}
    vote = {}
    for lo, hi in ((0, 8), (8, 15), (15, 30), (30, 9999)):
        q = same & (D["n320"] >= lo) & (D["n320"] < hi)
        if q.any():
            e = np.abs(D["vo320"] - D["gyro"])[q]
            vote[f"{lo}-{hi}"] = {"n": int(q.sum()), "med": round(float(np.median(e)), 2), ">5deg%": round(100 * float((e > 5).mean()), 1)}
    out["vo320_vs_gyro_by_votes"] = vote
    out["drift"] = drift(D)
    drive = (D["a"] > 0) & (D["pan_moved"] == 0)
    still, went = drive & (D["move_cm"] < 1) & (np.abs(T) < 1.5), drive & ((D["move_cm"] > 2) | (np.abs(T) > 4))
    straight = went & (np.abs(T) < 4)
    out["standstill"] = {"still": int(still.sum()), "moved": int(went.sum()), "moved_without_turn": int(straight.sum()),
                         "auc_flow": auc(D["flow"][went], D["flow"][still]), "auc_flow_without_turn": auc(D["flow"][straight], D["flow"][still]),
                         "auc_gyro": auc(np.abs(D["gyro"][went]), np.abs(D["gyro"][still])),
                         "auc_gyro_without_turn": auc(np.abs(D["gyro"][straight]), np.abs(D["gyro"][still])),
                         "flow_px_still_med_p90": [round(float(v), 2) for v in np.nanquantile(D["flow"][still], [.5, .9])],
                         "flow_px_without_turn_p10_med": [round(float(v), 2) for v in np.nanquantile(D["flow"][straight], [.1, .5])]}
    print(json.dumps(out, indent=1))
    if A.out:
        Path(A.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
