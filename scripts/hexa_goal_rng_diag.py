"""Diagnosis (2026-12-23): how well does an encoder's range head read the goal distance on the live temporal holdout
(cip_live_v1, stamp >= 1797840622, goal within 22 deg of the camera axis)? Distance robot centre -> goal point (overhead
truth), median abs error / bias / p90 abs error in cm per distance bin, for the class and the geometry read-out.

    python scripts/hexa_goal_rng_diag.py v18c@1 v17s
"""
import sys, numpy as np, torch
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from netresearch import hexa_percept as hp
from hexa_range_eval import load_enc
torch.set_num_threads(4)
d = np.load(hp.share_dir() / "cip_live_v1.npz")
st = d["stamp"]; sel = np.flatnonzero(st >= 1797840622)
pos = d["pos"][sel]; head = d["head"][sel]
pan = head[:, 0]
for tag in sys.argv[1:]:
    t, s = (tag.split("@") + ["0"])[:2]
    E, Rg = load_enc(t, int(s))
    if Rg is None: print(tag, "no rng head"); continue
    with torch.no_grad():
        P, V, R = hp.rng_predict(E, Rg, d["fov"][sel], d["per"][sel], head)
    rows = []
    for g in (4, 5):
        rc, b = hp.cam_rel(pos[:, g], pan)
        r = np.linalg.norm(pos[:, g], axis=-1)
        inv = (np.abs(b) < 22) & (pos[:, g, 0] > 0)
        rows.append((r[inv], R["dist_cls"][inv, g], R["dist_geo"][inv, g], np.linalg.norm(P[inv, g], axis=-1)))
    r = np.concatenate([x[0] for x in rows]); reads = {k: np.concatenate([x[i] for x in rows]) for i, k in ((1, "cls"), (2, "geo"), (3, "pos"))}
    print(tag, "goal-in-view frames", len(r))
    for lo, hi in ((0.1, 0.2), (0.2, 0.35), (0.35, 0.5), (0.5, 0.7)):
        m = (r >= lo) & (r < hi)
        if m.sum() < 5: continue
        print(f"  r {lo}-{hi} n={m.sum()}", {k: (round(float(np.median(np.abs(v[m]-r[m]))*100),1), round(float(np.median(v[m]-r[m])*100),1), round(float(np.percentile(np.abs(v[m]-r[m]),90)*100),1)) for k, v in reads.items() if k != "pos"})
