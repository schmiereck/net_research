"""Live confirmation of evC@0 as pusher net (series vd17, profile robot_v4), by the criterion written before the series (LOGBUCH,
open line of 2026-12-30). Votes of the rule that drove (recorded values of evC@0, threshold per colour, no pixel bit needed) against
v17s with its rule of today on the same stored pictures; truth is the overhead camera. Local, numbers only.

    python scripts/hexa_cip_vd17.py --out results/hexa_cip_vd17.json"""
import argparse, json, sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT.parent / "HexaPush")]
import hexa_cip_unseen as U  # noqa: E402
from robot.capture import capture_vote  # noqa: E402

RUNS = (1798607450, 1798607575, 1798607685, 1798607840, 1798608474, 1798608600, 1798611407, 1798611761)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    torch.set_num_threads(4)
    v17, new, rows, grabs = U.net("v17s"), replace(U.PAR, head_needs_pixel=False), [], []
    for s in RUNS:
        f, = U.EP.glob(f"live_fsm_live_*_{s}.npz")
        z = dict(np.load(f, allow_pickle=True))
        assert str(z["cip_encoder"]) == "evC@0" and str(z["profile"]) == "robot_v4"
        thr, raw = z["learned_cip_thr_color"], z["learned_cip_p"].astype(float)
        p = np.nan_to_num(np.where((raw >= .5) & (raw < thr), .4999, raw))
        q = U.p_of(*v17, {"fov": z["fovea_rgb"], "per": z["periph_rgb"], "head": np.stack([z["head_pan_deg"], z["head_tilt_deg"]], -1).astype(np.float32)})
        tc, ok = U.ordered(z), z["gt_valid"].astype(bool) & (np.abs(z["gt_dt_ms"]) <= 150)
        in_p, pix, pose = z["gt_can_in_pusher"].astype(bool), (z["safety_bits"].astype(int) >> 2) & 1, z["gt_robot_xy_yaw"].astype(float)
        c, sn = np.cos(pose[:, 2]), np.sin(pose[:, 2])
        d = z["gt_cans_xy"].astype(float) - pose[:, None, :2]
        rel = np.stack([c[:, None] * d[..., 0] + sn[:, None] * d[..., 1], -sn[:, None] * d[..., 0] + c[:, None] * d[..., 1]], -1)
        rel[~z["gt_cans_valid"].astype(bool)] = np.nan
        for t in range(len(tc)):
            k = int(tc[t])
            if k < 0 or not ok[t] or str(z["stack_phase"][t]) in U.OFF or (not in_p[t, k] and not np.isfinite(rel[t, k]).all()):
                continue
            gate = U.PAR.pixel_gate if k in U.GATE else None
            rows.append(dict(run=s, t=t, k=k, truth=bool(in_p[t, k]), pix=int(pix[t]), p=round(float(raw[t, k]), 3), q=round(float(q[t, k]), 3), lost=not np.isfinite(raw[t]).all(),
                             new=bool(capture_vote(bool(pix[t]), p[t], k, .5, gate, head_needs_pixel=False)[0]),
                             old=bool(capture_vote(bool(pix[t]), q[t], k, .5, gate, head_needs_pixel=k in U.GATE)[0]),
                             rel=[None if not np.isfinite(x) else round(100 * float(x), 1) for x in rel[t, k]], pan=round(float(z["head_pan_deg"][t]), 1), tilt=round(float(z["head_tilt_deg"][t]), 1),
                             others=[[U.COL[j]] + [round(100 * float(x), 1) for x in rel[t, j]] for j in range(4) if j != k and np.isfinite(rel[t, j]).all() and np.hypot(*rel[t, j]) < .22], phase=str(z["stack_phase"][t])))
        for t, x in json.loads(str(z["cmd_log"])):            # GRAB ended with the can in the gripper: was it there?
            if x.startswith("<DONE _ <IS <can ") and "<gripper" in x:
                k, w = U.COL.index(x.split("<can ")[1].split()[0]), slice(max(0, t - 2), t + 2)
                grabs.append(dict(run=s, t=t, k=U.COL[k], ok=bool(in_p[w, k].any()), overhead=int(ok[w].sum()), rel=[None if not np.isfinite(v) else round(100 * float(v), 1) for v in rel[min(t, len(rel) - 1), k]]))
    R = {k: np.array([r[k] for r in rows]) for k in ("k", "truth", "new", "old", "run", "lost")}
    res = {"steps": len(rows), "without_value": int(R["lost"].sum()), "grabs": grabs, "colours": {}}
    for k, n in enumerate(U.COL):
        i, o = (R["k"] == k) & R["truth"], (R["k"] == k) & ~R["truth"]
        res["colours"][n] = {"in": int(i.sum()), "evC%": round(100 * R["new"][i].mean(), 1), "v17s%": round(100 * R["old"][i].mean(), 1), "out": int(o.sum()), "false_evC": int(R["new"][o].sum()), "false_v17s": int(R["old"][o].sum())}
    o = ~R["truth"]
    res["false"] = {"evC": int(R["new"][o].sum()), "v17s": int(R["old"][o].sum()), "of": int(o.sum()), "evC%": round(100 * R["new"][o].mean(), 2)}
    res["false_steps"] = [r for r in rows if r["new"] and not r["truth"]]
    if a.out:
        (ROOT / a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "false_steps"}, indent=None))
    for r in res["false_steps"]:
        print(r["run"], r["t"], U.COL[r["k"]], "p", r["p"], "v17s", r["q"], "pix", r["pix"], "rel cm", r["rel"], "pan/tilt", r["pan"], r["tilt"], "near", r["others"], r["phase"])


if __name__ == "__main__":
    main()
