"""Data for the bearing head of the new u48 encoder (PLAN_ENCODER_61.md): as hexa_bearing_export.py (recipe of b1), but
  - every fovea evenly spread: cut from the raw picture where there is one, else the stored warped fovea turned with hexa_res.to_even
    ("const"), as the live pictures of evC; cell labels on the even grid;
  - live runs up to vd15 (1798401424), without the provoked stalls; every 8th run is validation (split 1), the rest training;
  - plus the standing pictures near_goal/lernen (training). vd16, the test runs and near_goal/pruefen stay out (asserted).

    python scripts/hexa_enc61_bearing_export.py --out bearing_enc61_u48.npz"""
import argparse, glob, io, sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import hexa_bearing_export as X, hexa_goal_bg_test as G  # noqa: E402
from netresearch import hexa_percept as hp, hexa_res as R  # noqa: E402

RAW = hp.ROOT.parent / "HexaPush" / "data" / "raw" / "live_fsm"
LAST = 1798401424
EVEN = np.meshgrid((np.arange(48) + .5) * 640 / 48, (np.arange(48) + .5) * 480 / 48)


def items():
    st = sorted(s for s in (int(Path(f).stem.split("_")[-1]) for f in glob.glob(X.D.EP)) if X.FIRST <= s <= LAST)
    out = [(str(s), 1, 1 if n % 8 == 7 else 0) for n, s in enumerate(st)]
    for d in X.SIMS:
        out += [(f, 0, 1 if i % 10 == 9 else 0) for i, f in enumerate(sorted(glob.glob(str(hp.share_dir() / d / "*.npz"))))]
    return out


def relabel(q):
    q["MF"] = np.stack([G.label_cells(EVEN, p[4], p[5], h[0], h[1]) for p, h in zip(q["pos"], q["head"])]).astype(np.uint8)


def one(a):
    try:
        q = X.one(a)
    except KeyError as e:
        print("left out", a[1][0][-60:], "no field", e, flush=True)
        return None
    if q is None:
        return None
    step, raw = q.pop("step"), glob.glob(str(RAW / f"*_{a[1][0]}.npz")) if a[1][1] else []
    even, n = R.to_even(q["fov"], "const"), 0
    if raw:
        from PIL import Image
        with np.load(raw[0]) as z:
            J, o, at = z["jpeg"], z["offsets"], {int(s): i for i, s in enumerate(z["step"])}
        for j, t in enumerate(step):
            if int(t) in at:
                i = at[int(t)]
                even[j] = R.fovea(np.asarray(Image.open(io.BytesIO(J[o[i]:o[i + 1]].tobytes())).convert("RGB")), 48, True)
                n += 1
    q["fov"] = even
    relabel(q)
    q["cut"] = np.full(len(step), n > 0)
    return q


def standing():
    import hexa_near_goal as NG
    D = NG.load("lernen")
    r = np.linalg.norm(D["pos"], axis=-1)
    m = D["vis"] & D["m"] & (r > .15) & (r < 1.4)
    k = np.flatnonzero(m.any(1))
    q = {"fov": D["fov_u48"][k], "per": D["per"][k], "head": D["head"][k], "pos": D["pos"][k], "m": m[k], "hold": np.zeros(len(k), bool)}
    relabel(q)
    (_, _), (pu, pv) = G.cell_centres()
    q["MP"] = np.stack([G.label_cells((pu, pv), p[4], p[5], h[0], h[1]) for p, h in zip(q["pos"], q["head"])]).astype(np.uint8)
    return {**q, "run": 1000 + D["setup"][k].astype(np.int64), "live": np.ones(len(k), bool), "split": np.zeros(len(k), np.uint8), "cut": np.ones(len(k), bool)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="bearing_enc61_u48.npz")
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0, help="every n-th item only, stores nothing (a try)")
    a = ap.parse_args()
    it = list(enumerate(items()))
    with Pool(a.procs) as p:
        got = [q for q in p.imap(one, it[::a.limit] if a.limit else it, chunksize=4) if q is not None]
    got.append(standing())
    out = {k: np.concatenate([q[k] for q in got]) for k in got[0]}
    assert out["run"][out["live"]].max() <= LAST
    g = out["m"][:, 4:].any(1)
    for nm, v in (("live", True), ("sim", False)):
        for s in (0, 1):
            q = (out["live"] == v) & (out["split"] == s)
            print(nm, ("train", "val")[s], "runs", len(np.unique(out["run"][q])), "frames", int(q.sum()), "goal in view", int((q & g).sum()), "with can", int((q & g & out["hold"]).sum()),
                  "cut from the raw picture", int((q & out["cut"]).sum()), flush=True)
    if not a.limit:
        out.pop("cut")
        np.savez_compressed(hp.share_dir() / a.out, **out)
        print("stored", a.out, round((hp.share_dir() / a.out).stat().st_size / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
