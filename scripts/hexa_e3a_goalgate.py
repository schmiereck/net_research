"""Offline check of the E3a goal gate (netresearch.hexa_e3a.GoalGate; HighLevel 2026-12-23): close sightings of the
goal the pose puts far away are masked. H8all-s1 on v18c@1 replayed on all live runs with overhead truth from stamp
1797840622 (encoder outputs from the e3a cache), gate applied exactly as in E3aServer.step.
Parts: (a) steps before the first yaw flip of the run WITHOUT gate (yaw error > 45 deg; runs without flip: all steps),
(b) steps from that flip on. Pose median / p90, share of yaw error > 45 deg, old (off) against variants. Masked
sightings: right (the overhead puts the masked goal > 1 m away) or wrong.

    python scripts/hexa_e3a_goalgate.py
"""
import glob, json, math, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_e3a_learn as L  # noqa: E402
from hexa_e3a_reanchor import inputs  # noqa: E402
from netresearch.hexa_e3a import E3aH1, GOALS, GoalGate, wrap  # noqa: E402

EP = r"C:/Users/thomas/Projekte/HexaPush/data/episodes/live_fsm/live_fsm_live_*.npz"
VARIANTS = {"off": None, "gate": {}, "gate_n5": {"n_exit": 5}, "gate_sd0.5": {"sd_exit": 0.5},
            "gate_n5_sd0.5": {"n_exit": 5, "sd_exit": 0.5}}


def main():
    wp = str(L.SHARE / "e3a_h8all_v18c@1_s1.pt")
    cdir = L.SHARE / "e3a_cache_v18c@1"
    res = {v: {"a": [], "b": [], "mask_right": 0, "mask_wrong": 0} for v in VARIANTS}
    vd1 = {}
    for fp in sorted(glob.glob(EP)):
        st = Path(fp).stem.split("_")[-1]
        if int(st) < 1797840622 or not (cdir / f"{st}.npz").exists():
            continue
        z = np.load(fp)
        if "gt_robot_xy_yaw" not in z.files:
            continue
        e = {k: z[k] for k in ("action_id", "amount_cycles", "head_pan_deg", "head_tilt_deg", "task_id",
                               "gt_robot_xy_yaw", "gt_valid", "gt_dt_ms")}
        with np.load(cdir / f"{st}.npz") as c:
            o = {k: c[k] for k in ("pos", "vis", "dist")}
        g = e["gt_robot_xy_yaw"]
        ok = e["gt_valid"] & (np.abs(e["gt_dt_ms"]) <= 60.0)
        T = len(e["action_id"])
        errs, flip_t = {}, None
        for name, kw in VARIANTS.items():
            f = E3aH1(wp, yaw0=L.base_yaw0(e))
            gate = GoalGate(**kw) if kw is not None else None
            last, pe, ye = None, np.full(T, np.nan), np.full(T, np.nan)
            for t in range(T):
                inp = inputs(_E(e), o, t)
                if gate is not None:
                    new = gate.apply(inp, last)
                    if new is not inp and ok[t]:
                        for k in (0, 1):
                            if new["vis_prob"][4 + k] != inp["vis_prob"][4 + k]:
                                far = float(np.hypot(*(GOALS[k] - g[t, :2]))) > 1.0
                                res[name]["mask_right" if far else "mask_wrong"] += 1
                    inp = new
                last = f.step(inp)
                if ok[t]:
                    x = last["pose_xy_yaw"].astype(float)
                    pe[t] = float(np.hypot(*(x[:2] - g[t, :2])))
                    ye[t] = abs(math.degrees(wrap(x[2] - g[t, 2])))
            if name == "off":
                fl = np.where(ok & (ye > 45))[0]
                flip_t = int(fl[0]) if len(fl) else T
            a, b = ok & (np.arange(T) < flip_t), ok & (np.arange(T) >= flip_t)
            res[name]["a"] += list(zip(pe[a], ye[a]))
            res[name]["b"] += list(zip(pe[b], ye[b]))
            errs[name] = (pe, ye)
        if st == "1798045488":
            vd1 = {n: {"pos_cm_med_t148_213": round(float(np.nanmedian(pe[148:214])) * 100, 1),
                       "yaw_deg_med_t148_213": round(float(np.nanmedian(ye[148:214])), 1),
                       "pos_cm_end": round(float(pe[ok][-1]) * 100, 1)} for n, (pe, ye) in errs.items()}
        print(st, "flip at", flip_t, "of", T, {n: round(float(np.nanmedian(v[0])) * 100, 1) for n, v in errs.items()},
              flush=True)
    out = {"variants": VARIANTS, "vd1_L2": vd1}
    for name in VARIANTS:
        d = {}
        for part in ("a", "b"):
            v = np.array(res[name][part])
            if len(v):
                d[part] = {"n": len(v), "pos_cm_med": round(float(np.median(v[:, 0])) * 100, 1),
                           "pos_cm_p90": round(float(np.percentile(v[:, 0], 90)) * 100, 1),
                           "yaw_gt45": round(float((v[:, 1] > 45).mean()), 3)}
        d["mask_right"], d["mask_wrong"] = res[name]["mask_right"], res[name]["mask_wrong"]
        out[name] = d
        print(name, json.dumps(d))
    print("vd1 L2", json.dumps(vd1))
    with open(Path(__file__).parents[1] / "results" / "hexa_e3a_goalgate.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(out) + "\n")


class _E(dict):
    """dict with .files like an NpzFile (for hexa_e3a_reanchor.inputs)."""
    @property
    def files(self):
        return list(self.keys())


if __name__ == "__main__":
    main()
