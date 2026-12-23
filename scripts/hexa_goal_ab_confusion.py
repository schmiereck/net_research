"""Goal A read as goal B (and vice versa) close to the board with a can in the pusher (HighLevel 2026-12-23, live vd1 L2
live_fsm_live_task0_1798045488 t148-213). Diagnosis, no new net.

All HexaPush live_fsm runs with overhead truth; v18c@1 outputs from the e3a cache (missing ones are computed once, one
process). Frame used: overhead ok, goal g truly ahead of the camera (|bearing to the camera axis| <= 25 deg, actual pan),
distance robot centre -> goal point < 0.5 m. Outcome: own goal vis > 0.5 and other <= 0.5 = right; other > 0.5 and own
<= 0.5 = swapped; both; none. By goal, distance bin, can in the pusher (gt_can_in_pusher), holdout (stamp >= 1797840622,
not in the encoder's training) vs older.
Probe (diagnostic only): logistic regression A vs B on the encoder latent of goal-ahead frames, trained on the older
runs, tested on the holdout. If the latent separates A/B near the board, a head retrain could fix it; if not, only the
encoder (or memory) can.

    python scripts/hexa_goal_ab_confusion.py [--png]
"""
import argparse, glob, json, sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
from hexa_e3a_bench import cache  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402

EP = r"C:/Users/thomas/Projekte/HexaPush/data/episodes/live_fsm/live_fsm_live_*.npz"
GOALS = np.array([[-0.75, 0.0], [0.75, 0.0]])
HOLD = 1797840622
KEYS = ("gt_robot_xy_yaw", "gt_valid", "gt_dt_ms", "gt_can_in_pusher", "head_pan_deg")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--png", action="store_true")
    a = ap.parse_args()
    rows, X, Y, H, D, C = [], [], [], [], [], []
    for fp in sorted(glob.glob(EP)):
        st = Path(fp).stem.split("_")[-1]
        z = np.load(fp)
        if "gt_robot_xy_yaw" not in z.files or "gt_can_in_pusher" not in z.files:
            continue
        e = {k: z[k] for k in KEYS}
        o = cache("v18c@1", st)
        g = e["gt_robot_xy_yaw"]
        ok = e["gt_valid"] & (np.abs(e["gt_dt_ms"]) <= 60.0)
        pan = hp.pan_actual(e["head_pan_deg"].astype(np.float32))
        for t in np.where(ok)[0]:
            c, s = np.cos(g[t, 2]), np.sin(g[t, 2])
            for k in (0, 1):
                d = GOALS[k] - g[t, :2]
                rel = np.array([c * d[0] + s * d[1], -s * d[0] + c * d[1]])
                r = float(np.hypot(*rel))
                _, b = hp.cam_rel(rel, float(pan[t]))
                if r >= 0.5 or abs(float(b)) > 25 or rel[0] <= 0:
                    continue
                vo, vx = float(o["vis"][t, 4 + k]), float(o["vis"][t, 5 - k])
                out = "right" if vo > 0.5 >= vx else "swapped" if vx > 0.5 >= vo else "both" if vo > 0.5 else "none"
                can = bool(e["gt_can_in_pusher"][t].any())
                rows.append({"st": st, "t": int(t), "goal": "AB"[k], "r": r, "can": can, "hold": int(st) >= HOLD,
                             "out": out, "dist_other": float(o["dist"][t, 5 - k]), "pan": float(e["head_pan_deg"][t])})
                X.append(o["latent"][t].astype(np.float32)); Y.append(k); H.append(int(st) >= HOLD); D.append(r); C.append(can)
    print(len({r["st"] for r in rows}), "runs,", len(rows), "goal-ahead frames < 0.5 m")
    res = {"n_runs": len({r["st"] for r in rows}), "table": []}
    for hold in (True, False):
        for can in (True, False):
            for goal in "AB":
                for lo, hi in ((0.0, 0.25), (0.25, 0.35), (0.35, 0.5)):
                    R = [r for r in rows if r["hold"] == hold and r["can"] == can and r["goal"] == goal and lo <= r["r"] < hi]
                    if not R:
                        continue
                    cnt = {k: sum(r["out"] == k for r in R) for k in ("right", "swapped", "both", "none")}
                    row = {"holdout": hold, "can_in_pusher": can, "goal": goal, "r": [lo, hi], "n": len(R),
                           "runs": len({r["st"] for r in R}), **cnt,
                           "runs_with_swap": len({r["st"] for r in R if r["out"] == "swapped"})}
                    res["table"].append(row)
                    print(json.dumps(row))
    # linear probe on the latent
    import torch
    X, Y, H, D, C = (np.asarray(v) for v in (X, Y, H, D, C))
    tr, te = ~H, H
    xt = torch.from_numpy(X[tr]); mu, sd = xt.mean(0), xt.std(0) + 1e-6
    lin = torch.nn.Linear(X.shape[1], 1)
    opt = torch.optim.Adam(lin.parameters(), lr=1e-2, weight_decay=1e-4)
    yt = torch.from_numpy(Y[tr].astype(np.float32))
    w = torch.where(yt > 0.5, 0.5 / yt.mean(), 0.5 / (1 - yt.mean()))
    for _ in range(600):
        opt.zero_grad()
        loss = torch.nn.functional.binary_cross_entropy_with_logits(lin((xt - mu) / sd)[:, 0], yt, weight=w)
        loss.backward(); opt.step()
    with torch.no_grad():
        p = (lin((torch.from_numpy(X[te]) - mu) / sd)[:, 0] > 0).numpy().astype(int)
    probe = {"train_frames": int(tr.sum()), "test_frames": int(te.sum())}
    for name, m in (("all<0.5", np.ones(te.sum(), bool)), ("<0.35", D[te] < 0.35),
                    ("<0.35_can", (D[te] < 0.35) & C[te]), ("<0.35_can_A", (D[te] < 0.35) & C[te] & (Y[te] == 0)),
                    ("<0.35_can_B", (D[te] < 0.35) & C[te] & (Y[te] == 1))):
        if m.any():
            probe[name] = {"n": int(m.sum()), "acc": round(float((p[m] == Y[te][m]).mean()), 3)}
    trm = tr & (D < 0.35) & C
    probe["train_<0.35_can"] = {"n": int(trm.sum()), "A": int((trm & (Y == 0)).sum()), "B": int((trm & (Y == 1)).sum())}
    print("probe", json.dumps(probe))
    res["probe"] = probe
    with open(Path(__file__).parents[1] / "results" / "hexa_goal_ab_confusion.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(res) + "\n")
    if a.png:
        from PIL import Image
        outd = Path(r"C:/Users/thomas/AppData/Local/Temp/claude/s/610701227671/scratchpad/goal_ab")
        outd.mkdir(exist_ok=True)
        pick = [r for r in rows if r["st"] == "1798045488" and r["t"] in (148, 161, 175, 190)]
        for goal in "AB":
            pick += [r for r in rows if r["hold"] and r["can"] and r["goal"] == goal and r["r"] < 0.3 and r["out"] == "right"][:2]
        for r in pick:
            z = np.load(next(Path(EP).parent.glob(f"live_fsm_live_*_{r['st']}.npz")))
            im = np.transpose(z["fovea_rgb"][r["t"]], (1, 2, 0))
            pe = np.transpose(z["periph_rgb"][r["t"]], (1, 2, 0))
            big = np.concatenate([np.kron(im, np.ones((4, 4, 1), np.uint8)),
                                  np.kron(pe, np.ones((12, 12, 1), np.uint8))], 1)
            Image.fromarray(big).save(outd / f"{r['st']}_t{r['t']}_{r['goal']}_{r['out']}_r{int(r['r'] * 100)}.png")
        print("png ->", outd)


if __name__ == "__main__":
    main()
