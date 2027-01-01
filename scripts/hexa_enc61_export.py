"""Live training pictures for step 6.1 (PLAN_ENCODER_61.md, "Lernen"): real_enc61_u48.npz = real_even_C_u48 (the live pictures of evC)
+ the 12 runs vd14 / vd15 + the standing pictures near_goal/lernen (series near_goalA / near_goalB). Evenly spread 48x48 cuts only, no
raw picture leaves this PC. Nothing of vd16, of the test runs or of near_goal/pruefen gets in: asserted below.

    python scripts/hexa_enc61_export.py"""
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import hexa_even_export as E, hexa_even_score as S, hexa_near_goal as G  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402


def standing(D):
    n = len(D["setup"])
    own, no4 = D["own"], np.zeros((n, 4), bool)
    return {"fov": D["fov_u48"], "per": D["per"], "head": D["cmd"].astype(np.float32),         # commanded, as in the runs; load turns it
            "pos": D["pos"], "vis": D["vis"], "m": D["m"], "pm": D["m"].copy(), "run": np.char.add("ng_", D["name"]).astype("<U40"),
            "frame": D["frame"].astype(np.int64), "task": np.full(n, -1), "series": np.char.add("near_goal", D["goal"]), "edge": D["edge"],
            "cip": no4, "cip_m": own.copy(), "safety": np.zeros(n, np.int64), "robot_abs": D["robot"], "cans_abs": D["cans"],
            "moved": np.zeros(n, bool), "phase": np.full(n, "", "<U8")}


def main():
    F = [next((E.HX / "data" / "raw" / "live_fsm").glob(f"*_{s}.npz")) for s in S.TEST]
    with Pool(3) as p:
        Q = p.map(E.one, [str(f) for f in F], chunksize=1)
    M = {n: np.concatenate([q[2][n] for q in Q]) for n in Q[0][2]}
    M["fov"] = np.concatenate([q[4] for q in Q])
    M["series"] = np.full(len(M["fov"]), "vd1415")
    N = standing(G.load("lernen"))
    sh = hp.share_dir()
    with np.load(sh / "real_even_C_u48.npz") as z:
        assert set(z.files) == set(M) == set(N), (set(z.files) ^ set(M), set(z.files) ^ set(N))
        new = {k: np.concatenate([z[k], M[k].astype(z[k].dtype) if z[k].dtype.kind != "U" else M[k], N[k].astype(z[k].dtype) if z[k].dtype.kind != "U" else N[k]])
               for k in z.files}
    runs = [int(r) for r in np.unique(new["run"]) if r.isdigit() and len(r) == 10]
    assert max(runs) < S.VD16[0], max(runs)
    np.savez_compressed(sh / "real_enc61_u48.npz", **new)
    print("frames: runs vd14/15", len(M["fov"]), "without raw picture", sum(q[1] for q in Q), "standing", len(N["fov"]), "all", len(new["fov"]))
    print("labelled in view, vd14/15", (M["vis"] & M["m"]).sum(0).tolist(), "standing", (N["vis"] & N["m"]).sum(0).tolist(), "latest run", max(runs))


if __name__ == "__main__":
    main()
