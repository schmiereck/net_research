"""Bearing / position of cans and goals with the head panned (ProveNet's live pan scans ps1-ps3, 2026-12-17: robot
standing at 3 places, head commanded -45..+45 deg in 15 deg steps, overhead truth incl. the head marker). Held out of
every encoder training. Per |commanded pan| (0, 15, 30, 45): objects in the field of view (geometry with the ACTUAL
pan: overhead head marker, else pan_actual(cmd)), r > 0.15 m, cans with valid truth. Seen = vis p > 0.5.
Robot-frame encoders get the commanded pan as always; camera-frame encoders (v18+) the mapped pan (pan_actual, as the
Reader does live) and, as a diagnosis, the measured pan ('@gt').
  python scripts/hexa_pan_eval.py --tags v17t v17t@1 v17v v17v@1 v18c v18c@1 [--out results/hexa_pan_eval.jsonl]"""
import argparse, glob, json, sys
import numpy as np
sys.path.insert(0, "scripts"); sys.path.insert(0, ".")
from hexa_range_eval import load_enc
from netresearch import hexa_percept as hp

FILES = sorted(glob.glob(r"C:\Users\thomas\Projekte\HexaPush\data\episodes\live_scan\live_scan_live_ps*.npz"))


def bearing(rel):
    return np.degrees(np.arctan2(rel[..., 1], rel[..., 0] - hp.CAM_X))


def frames():
    out = {k: [] for k in ("fov", "per", "head", "gt_pan", "pos", "inv", "ok")}
    for f in FILES:
        d = np.load(f)
        ok = d["gt_valid"]
        for t in np.flatnonzero(ok):
            pose = d["gt_robot_xy_yaw"][t]
            cmd, tilt = float(d["head_pan_deg"][t]), float(d["head_tilt_deg"][t])
            g = float(d["gt_head_pan_tilt_deg"][t, 0])
            act = g if np.isfinite(g) else float(hp.pan_actual(cmd))
            pos = np.concatenate([hp.to_robot(d["gt_cans_xy"][t], pose), hp.to_robot(d["gt_goals_xy"], pose)])
            valid = np.concatenate([d["gt_cans_valid"][t].astype(bool), [True, True]])
            inv = np.array([hp.in_view(pos[k], act, tilt, 0.0, 0.11 if k < 4 else 0.15) for k in range(6)])
            out["fov"].append(d["fovea_rgb"][t]); out["per"].append(d["periph_rgb"][t])
            out["head"].append([cmd, tilt]); out["gt_pan"].append(act); out["pos"].append(pos)
            out["inv"].append(inv & valid & (np.linalg.norm(pos, axis=-1) > 0.15)); out["ok"].append(valid)
    return {k: np.array(v, np.float32 if k in ("head", "gt_pan", "pos") else None) for k, v in out.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tags", nargs="+", required=True)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    D = frames()
    lev = np.abs(np.round(D["head"][:, 0] / 15.0)).astype(int) * 15
    print("frames", len(lev), {int(l): int((lev == l).sum()) for l in np.unique(lev)}, flush=True)
    rows = []
    for t in a.tags:
        tag, seed = (t.split("@")[0], int(t.split("@")[1])) if "@" in t else (t, 0)
        E, Rg = load_enc(tag, seed)
        modes = [("cmd", D["head"])] if not E.cam_frame else [
            ("map", hp.live_head(D["head"])), ("gt", np.stack([D["gt_pan"], D["head"][:, 1]], -1).astype(np.float32))]
        for mode, head in modes:
            P, V, _ = hp.rng_predict(E, Rg, D["fov"], D["per"], head)
            e = np.abs((bearing(P) - bearing(D["pos"]) + 180) % 360 - 180)
            sgn = (bearing(P) - bearing(D["pos"]) + 180) % 360 - 180
            pe = np.linalg.norm(P - D["pos"], axis=-1)
            row = {"tag": t, "mode": mode, "cam_frame": E.cam_frame, "by_pan": {}}
            for l in (0, 15, 30, 45):
                L = (lev == l)[:, None] & D["inv"]
                S = L & (V > 0.5)
                row["by_pan"][l] = {"n_inview": int(L.sum()), "recall": round(float(S.sum() / max(L.sum(), 1)), 3),
                                    "bear_med": round(float(np.median(e[S])), 1), "bear_gt15": round(float(np.mean(e[S] > 15)), 3),
                                    "pos_med_cm": round(float(np.median(pe[S])) * 100, 1)}
            S = D["inv"] & (V > 0.5)
            x = np.repeat(D["gt_pan"][:, None], 6, 1)[S]
            row["slope_err_vs_pan"] = round(float(np.polyfit(x, sgn[S], 1)[0]), 3)
            pn = (lev > 0)[:, None] & S
            row["panned"] = {"bear_med": round(float(np.median(e[pn])), 1), "bear_gt15": round(float(np.mean(e[pn] > 15)), 3),
                             "pos_med_cm": round(float(np.median(pe[pn])) * 100, 1),
                             "recall": round(float(pn.sum() / max(((lev > 0)[:, None] & D["inv"]).sum(), 1)), 3)}
            rows.append(row)
            print(t, mode, "slope", row["slope_err_vs_pan"], "panned", row["panned"],
                  " | ".join(f"{l}: {v['bear_med']}/{v['bear_gt15']}/{v['pos_med_cm']}cm r{v['recall']}" for l, v in row["by_pan"].items()), flush=True)
    if a.out:
        with open(a.out, "a", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
