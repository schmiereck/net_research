"""evC@0 as pusher net: what is left of its gain behind the live rule, with and without capture_head_needs_pixel (request of
antigravity 2026-12-28)? 12 test runs vd14 + vd15 (vd16 next to it: the thresholds come from there). All were driven with v17s:
the pictures and pixel bits are v17s', the grab window runs open loop behind both nets (hexa_cip_unseen.grabs, robot/capture.py
unchanged). Pictures: u48 from the raw picture. Thresholds per colour are applied by moving p in [0.5, thr) just under 0.5, so
capture_vote and the gate at 0.1 stay as they are. Local, scores only.

    python scripts/hexa_cip_even.py --net evC@0 --out results/hexa_cip_even.json"""
import argparse, glob, io, json, sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT.parent / "HexaPush")]
import hexa_cip_unseen as U  # noqa: E402
import hexa_even_score as S  # noqa: E402
from hexa_range_eval import load_enc  # noqa: E402
from netresearch import hexa_percept as hp, hexa_res as R  # noqa: E402
from netresearch.hexa_code import CIP_THR  # noqa: E402
from robot.capture import capture_vote  # noqa: E402

THR = CIP_THR
COL = U.COL


def pictures(s):
    """u48 fovea and periphery of every step of a run (steps without a raw picture: converted from the stored fovea)"""
    from PIL import Image
    R.add_path(S.LV.HX)
    f, = glob.glob(str(S.LV.RAW / f"*_{s}.npz"))
    e, = U.EP.glob(f"live_fsm_live_*_{s}.npz")
    z = np.load(e, allow_pickle=True)
    fov, per = R.to_even(z["fovea_rgb"], "const"), z["periph_rgb"].copy()
    with np.load(f) as q:
        J, o, st = q["jpeg"], q["offsets"], q["step"]
    n = 0
    for i, t in enumerate(st):
        if t < len(fov):
            fov[t], per[t] = R.retina(np.asarray(Image.open(io.BytesIO(J[o[i]:o[i + 1]].tobytes())).convert("RGB")), "u48")
            n += 1
    return s, fov, per, np.stack([z["head_pan_deg"], z["head_tilt_deg"]], -1).astype(np.float32), len(fov) - n


def probs(name, runs, procs=3):
    """{run: p of the pusher head [T,4]}, thresholds moved to 0.5"""
    tag, s = name.split("@")
    E, _ = load_enc(tag, int(s))
    C = torch.nn.Linear(hp.LAT, 4)
    C.load_state_dict(torch.load(hp.enc_path(tag, s), map_location="cpu")["cip_head"])
    thr, out, missing = np.array(THR[name]), {}, 0
    with Pool(procs) as pool:
        for r, fov, per, head, miss in pool.imap(pictures, runs):
            missing += miss
            h = torch.from_numpy(hp.live_head(head) if E.cam_frame else head)
            with torch.no_grad():
                p = np.concatenate([torch.sigmoid(C(E.feats(torch.from_numpy(fov[j:j + 512]), torch.from_numpy(per[j:j + 512]), h[j:j + 512])[0])).numpy() for j in range(0, len(h), 512)])
            out[r] = np.where((p >= .5) & (p < thr), .4999, p)
    print("steps without a raw picture:", missing, "of", sum(map(len, out.values())), flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--net", default="evC@0")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    torch.set_num_threads(4)
    PAR = {"with_pixel": U.PAR, "without": replace(U.PAR, head_needs_pixel=False)}
    P, res = probs(a.net, S.TEST + S.VD16), {}
    for set_, runs in (("vd14+15", S.TEST), ("vd16", S.VD16)):
        X, G, V = [], {}, {}
        for s in runs:
            e, = U.EP.glob(f"live_fsm_live_*_{s}.npz")
            z = dict(np.load(e, allow_pickle=True))
            tc, ok = U.ordered(z), z["gt_valid"].astype(bool) & (np.abs(z["gt_dt_ms"]) <= 150)
            in_p, pix, pose = z["gt_can_in_pusher"].astype(bool), (z["safety_bits"].astype(int) >> 2) & 1, z["gt_robot_xy_yaw"].astype(float)
            c = np.stack([pose[:, 0] + U.AHEAD * np.cos(pose[:, 2]), pose[:, 1] + U.AHEAD * np.sin(pose[:, 2])], -1)
            dist, body = (np.linalg.norm(z["gt_cans_xy"] - q[:, None], axis=-1) for q in (c, pose[:, :2]))
            for q in (dist, body):
                q[~z["gt_cans_valid"].astype(bool)] = np.nan
            p17 = np.nan_to_num(z["learned_cip_p"])
            nets = {"v17s with_pixel": (p17, "with_pixel"), "v17s without": (p17, "without"),
                    a.net + " with_pixel": (P[s], "with_pixel"), a.net + " without": (P[s], "without")}
            for n, (p, m) in nets.items():
                U.PAR = PAR[m]
                G.setdefault(n, []).extend((s,) + g for g in U.grabs(p, z, tc, ok, in_p, dist))
            for t in np.flatnonzero(ok & (tc >= 0) & ~np.isin(z["stack_phase"].astype(str), U.OFF)):
                k = int(tc[t])
                if not in_p[t, k] and not np.isfinite(body[t, k]):
                    continue
                X.append((s, k, in_p[t, k], pix[t], body[t, k], P[s][t, k], p17[t, k]))
                for n, (p, m) in nets.items():
                    g = k in U.GATE
                    V.setdefault(n, []).append(capture_vote(bool(pix[t]), p[t], k, .5, U.PAR.pixel_gate if g else None, head_needs_pixel=g and m == "with_pixel")[0])
        X = np.array(X, float)
        res[set_] = {}
        for k, c in enumerate(COL):
            i, j, d = (X[:, 1] == k) & (X[:, 2] > 0), (X[:, 1] == k) & (X[:, 2] == 0), X[:, 4]
            row = {"n_in": int(i.sum()), "pixel_in%": round(100 * X[i, 3].mean(), 1), a.net + " head_in%": round(100 * (X[i, 5] >= .5).mean(), 1),
                   "n_out <20/20-30/>30cm": [int((j & (d >= lo) & (d < hi)).sum()) for lo, hi in ((0, .2), (.2, .3), (.3, 9))]}
            for n, v in V.items():
                v, g = np.array(v), [x for x in G[n] if x[1] == k]
                dl = [x[3] - x[2] for x in g if x[4] == "ok" and x[2] is not None]
                row[n] = {"vote_in%": round(100 * v[i].mean(), 1), "vote_out% <20/20-30/>30cm": [round(100 * float(v[q].mean()), 1) if (q := j & (d >= lo) & (d < hi)).any() else None for lo, hi in ((0, .2), (.2, .3), (.3, 9))],
                          "votes_out": int(v[j].sum()), "grabs": {q: sum(x[4] == q for x in g) for q in ("ok", "early", "false", "unknown", "none")},
                          "delay_med_p90": [round(float(q), 1) for q in np.quantile(dl, [.5, .9])] if dl else None, "false_at": [(x[0], x[3]) for x in g if x[4] == "false"]}
            res[set_][c] = row
    if a.out:
        (ROOT / a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    for s, r in res.items():
        for c, row in r.items():
            print(s, c, {k: v for k, v in row.items() if not isinstance(v, dict)})
            for n, v in row.items():
                if isinstance(v, dict):
                    print("   ", n, json.dumps(v))


if __name__ == "__main__":
    main()
