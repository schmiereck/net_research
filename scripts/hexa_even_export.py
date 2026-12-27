"""Live training pictures for the encoder comparison r48 against u48 (LOGBUCH "Laufend", 2026-12-27). Labels exactly as in
hexa_overhead_export.export_run; only the fovea is exchanged.

  real_even_A_r48.npz   the 35 runs with raw pictures up to 1798269768, warped 48x48 cut from the raw picture
  real_even_B_u48.npz   the same frames, evenly spread 48x48 cut from the raw picture
  real_even_C_u48.npz   B plus real_overhead_v21 (older runs, stored warped only) converted with hexa_res.to_even("const")
  real_goal_even_C.npz  real_goal_frames_v4 converted the same way

Frames without a raw picture are left out of A and B. Only 48x48 / 16x16 exports leave this PC, no raw picture.

    python scripts/hexa_even_export.py"""
import glob, io, sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import hexa_overhead_export as X  # noqa: E402
from netresearch import hexa_percept as hp, hexa_res as R  # noqa: E402

HX = hp.ROOT.parent / "HexaPush"
LAST = 1798269768


def one(f):
    from PIL import Image
    R.add_path(HX)
    st = Path(f).stem[-10:]
    q = X.export_run(st, st, 150.0)
    with np.load(f) as z:
        J, o, at = z["jpeg"], z["offsets"], {int(s): i for i, s in enumerate(z["step"])}
    k = np.array([int(t) in at for t in q["frame"]])
    q = {n: v[k] for n, v in q.items()}
    a, b = [], []
    for t in q["frame"]:
        i = at[int(t)]
        im = np.asarray(Image.open(io.BytesIO(J[o[i]:o[i + 1]].tobytes())).convert("RGB"))
        a.append(R.retina(im, "r48")[0])
        b.append(R.fovea(im, 48, True))
    q["series"] = np.full(k.sum(), "raw35")
    return st, int((~k).sum()), q, np.stack(a), np.stack(b)


def even(fov):
    return np.concatenate([R.to_even(fov[j:j + 2000], "const") for j in range(0, len(fov), 2000)])


def main():
    F = [f for f in sorted(glob.glob(str(HX / "data" / "raw" / "live_fsm" / "*.npz"))) if int(Path(f).stem[-10:]) <= LAST]
    with Pool(4) as p:
        Q = p.map(one, F, chunksize=1)
    print("runs", len(Q), "frames", sum(len(q[3]) for q in Q), "without raw picture", sum(q[1] for q in Q), flush=True)
    M = {n: np.concatenate([q[2][n] for q in Q]) for n in Q[0][2]}
    a, b = (np.concatenate([q[i] for q in Q]) for i in (3, 4))
    print("r48 from the raw JPEG against the stored fovea, mean grey", round(float(np.abs(a.astype(int) - M["fov"]).mean()), 2))
    S = hp.share_dir()
    np.savez_compressed(S / "real_even_A_r48.npz", **{**M, "fov": a})
    np.savez_compressed(S / "real_even_B_u48.npz", **{**M, "fov": b})
    with np.load(S / "real_overhead_v21.npz") as z:
        O = {n: z[n] for n in z.files}
    assert set(O) == set(M), set(O) ^ set(M)
    O["fov"] = even(O["fov"])
    np.savez_compressed(S / "real_even_C_u48.npz", **{n: np.concatenate([O[n], {**M, "fov": b}[n]]) for n in O})
    with np.load(S / "real_goal_frames_v4.npz") as z:
        G = {n: z[n] for n in z.files}
    G["fov"] = even(G["fov"])
    np.savez_compressed(S / "real_goal_even_C.npz", **G)
    print("labelled in view, raw35:", (M["vis"] & M["m"]).sum(0).tolist(), "in the pusher:", (M["cip"] & M["cip_m"]).sum(0).tolist(),
          "head down in the pusher:", (M["cip"] & M["cip_m"] & (M["head"][:, 1:] < -5)).sum(0).tolist(), "old:", len(O["run"]), "frames")


if __name__ == "__main__":
    main()
