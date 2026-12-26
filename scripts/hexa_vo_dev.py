"""netresearch/hexa_vo.py on the 35 live runs with raw pictures (local only, scores only; system python, needs cv2).

Settings are compared on every second run ("dev"); the chosen one is then scored on the others ("held"). Both halves had
been seen in hexa_vo_check.py, so this is development, not the acceptance (that needs new runs).

Arms per setting: camera alone (prior = table per action from the other runs), camera + gyro (prior = gyro, i.e. gyro only
where the picture is silent); references gyro and table. Drift = |summed turn - truth| over n steps in a row, the same
windows for every arm, windows inside one run, truth and gyro present at every step.

    python scripts/hexa_vo_dev.py --out results/hexa_vo_dev.json
    python scripts/hexa_vo_dev.py --settings "160,200,8,3" --half held --out results/hexa_vo_held.json
    python scripts/hexa_vo_dev.py --settings "120,150,8,3" --half new --out results/hexa_vo_accept.json   (acceptance)
"""
import argparse, glob, json, sys, time
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "netresearch"))     # not the package: that needs torch
from hexa_vo import TurnVO  # noqa: E402
from hexa_vo_check import HX, pan_actual  # noqa: E402

DEV = ["320,300,8,1", "160,200,8,1", "160,200,8,3", "160,200,6,3", "160,120,8,3", "120,150,8,3", "80,120,8,3"]


def wrap(x):
    return (x + 180) % 360 - 180


def truth(f):
    st = Path(f).stem.split("_")[-1]
    E = glob.glob(str(HX / "episodes" / "live_fsm" / f"*{st}.npz"))
    if not E:
        return None
    z = np.load(E[0])
    if "gt_valid" not in z.files:
        return None
    ok = z["gt_valid"] & (np.abs(z["gt_dt_ms"]) <= 60)
    y = np.degrees(z["gt_robot_xy_yaw"][:, 2].astype(float))
    n = len(y)
    gy = z["gyro_angle"].astype(float) if "gyro_angle" in z.files else np.full(n, np.nan)
    T = np.where(ok[1:] & ok[:-1], wrap(np.diff(y)), np.nan)
    return {"run": int(st), "a": z["action_id"].astype(int)[:-1], "cyc": z["amount_cycles"].astype(float)[:-1], "true": T,
            "gyro": np.diff(gy), "pan": pan_actual(z["head_pan_deg"].astype(float)), "tilt": z["head_tilt_deg"].astype(float)}


def one(job):
    f, table, settings = job
    cv2.setNumThreads(1)
    e = truth(f)
    with np.load(f) as q:
        J, o, step = q["jpeg"], q["offsets"], q["step"]
    where = {int(s): i for i, s in enumerate(step)}
    n = len(e["true"])
    tab = np.array([table.get((e["run"], a), 0.0) if c == 1 else 0.0 for a, c in zip(e["a"], e["cyc"])])
    out = {"run": np.full(n, e["run"]), "t": np.arange(n), "true": e["true"], "gyro": e["gyro"], "table": tab,
           "pan_moved": np.abs(np.diff(e["pan"])) > 0.5}
    im = [cv2.cvtColor(cv2.imdecode(J[o[where[t]]:o[where[t] + 1]], cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB) if t in where else None
          for t in range(n + 1)]
    for s in settings:
        w, k, m, b = map(int, s.split(","))
        for arm, prior in (("cam", tab), ("cam+gyro", np.where(np.isfinite(e["gyro"]), e["gyro"], tab))):
            vo, d, v, c, bk = TurnVO(w, k, m, b), np.full(n, np.nan), np.zeros(n, bool), np.zeros(n), np.zeros(n, int)
            for t in range(n + 1):
                if im[t] is None:                                # no raw picture: start again behind the gap
                    vo.reset()
                    continue
                t0 = time.perf_counter()
                r = vo.step(im[t], e["pan"][t], e["tilt"][t], prior[t - 1] if t else 0.0)
                if t:
                    c[t - 1] = 1e3 * (time.perf_counter() - t0)
                    d[t - 1], v[t - 1], bk[t - 1] = (r.delta_yaw_deg, r.valid, r.back) if im[t - 1] is not None else (prior[t - 1], False, 0)
            out[f"{s}|{arm}"], out[f"{s}|{arm}|ok"], out[f"{s}|{arm}|ms"], out[f"{s}|{arm}|back"] = d, v, c, bk
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--settings", nargs="+", default=DEV)
    ap.add_argument("--half", choices=["dev", "held", "new"], default="dev", help="new: only runs after --cutoff, table from the runs up to it")
    ap.add_argument("--cutoff", type=int, default=1798269768, help="last run seen during development")
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    F = [f for f in sorted(glob.glob(str(HX / "raw" / "live_fsm" / "*.npz"))) if truth(f) is not None]
    E = [truth(f) for f in F]
    table = {}
    for e in E:                                                  # median turn of the action over the OTHER runs
        for k in np.unique(e["a"]):
            x = np.concatenate([q["true"][(q["a"] == k) & (q["cyc"] == 1)] for q in E if q["run"] != e["run"] and q["run"] <= a.cutoff])
            x = x[np.isfinite(x)]
            if len(x) >= 5:
                table[e["run"], int(k)] = float(np.median(x))
    new = [f for f in F if int(Path(f).stem[-10:]) > a.cutoff]
    F = new if a.half == "new" else [f for f in F if f not in new][0 if a.half == "dev" else 1::2]
    if not F:
        raise SystemExit("no runs")
    with Pool(a.procs) as p:
        R = p.map(one, [(f, table, a.settings) for f in F], chunksize=1)
    D = {k: np.concatenate([r[k] for r in R]) for k in R[0]}
    T = D["true"]
    names = ["gyro", "table"] + [f"{s}|{m}" for s in a.settings for m in ("cam", "cam+gyro")]
    step = np.isfinite(T) & np.isfinite(D["gyro"])
    out = {"half": a.half, "runs": len(F), "steps": int(step.sum()), "windows": {}, "arms": {k: {} for k in names}}
    for k in names:
        e = np.abs(D[k] - T)[step]
        out["arms"][k]["step_med_p90"] = [round(float(q), 2) for q in np.nanquantile(e, [.5, .9])]
        if "|" in k:
            ok = D[k + "|ok"] & step
            out["arms"][k].update({"valid%": round(100 * float(ok.sum() / step.sum()), 1),
                                   "valid_med_p90": [round(float(q), 2) for q in np.quantile(np.abs(D[k] - T)[ok], [.5, .9])],
                                   "from_older%": round(100 * float((ok & (D[k + "|back"] > 1)).sum() / step.sum()), 1),
                                   "ms_med_p99": [round(float(q), 1) for q in np.quantile(D[k + "|ms"][D[k + "|ms"] > 0], [.5, .99])]})
    for n in (10, 30):
        W = [i for i in range(0, len(T) - n + 1, n // 2) if D["run"][i] == D["run"][i + n - 1] and step[i:i + n].all()]
        out["windows"][n] = len(W)
        out["windows_runs_" + str(n)] = len({D["run"][i] for i in W})
        for k in names:
            e = [abs((D[k][i:i + n] - T[i:i + n]).sum()) for i in W]
            if len(e) >= 5:
                out["arms"][k][f"drift{n}_med_p90"] = [round(float(q), 1) for q in np.quantile(e, [.5, .9])]
    print({k: v for k, v in out.items() if k != "arms"})
    for k, v in out["arms"].items():
        print(k.ljust(24), json.dumps(v))
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
