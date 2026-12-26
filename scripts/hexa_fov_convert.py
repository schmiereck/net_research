"""Can the 592 old live runs, stored only with the warped 48x48 fovea (retina_v1), be converted to evenly spread cells
(u48)? Checked on the runs that also have raw pictures: the STORED fovea converted (hexa_res.to_even) against u48 cut from
the raw picture, by grey levels and by what the sim-trained u48 nets make of both. No training; local only, scores only.

    python scripts/hexa_fov_convert.py --synthetic                                    # function test, no live pictures
    python scripts/hexa_fov_convert.py --out results/hexa_fov_convert.json"""
import argparse, json, sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
import hexa_res_live as LV  # noqa: E402
from netresearch import hexa_percept as hp, hexa_res as R  # noqa: E402

KEYS = ("both_all", "both_near", "both_mid", "both_far", "both_core", "both_edge", "cans_near", "cans_far", "goals_far")


def synthetic():
    for mode in ("linear", "const"):
        for d in (240, 320):
            assert np.allclose(R._to_even(d, mode).sum(1), 1)
    y, x = np.mgrid[0:240, 0:320]
    ramp = np.stack([x * 0.7, y * 1.0, (x + y) * 0.4], -1)
    a, b = R.fovea(ramp, 48, True).astype(int), R.to_even(R.fovea(ramp, 48)[None])[0].astype(int)
    print("ramp, linear: max difference", np.abs(a - b)[:, 2:-2, 2:-2].max(), "inside,", np.abs(a - b).max(), "with the border")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="+", default=[2, 3, 4, 5])
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--after", type=int, default=0, help="only runs after this one (acceptance on new runs: 1798269768)")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    synthetic()
    if a.synthetic:
        return
    torch.set_num_threads(6)
    with Pool(a.procs) as p:
        Q = [q for q in p.imap(LV.one, [(str(f), ["u48"]) for f in sorted(LV.RAW.glob("*.npz")) if int(f.stem.split("_")[-1]) > a.after]) if q is not None]
    if not Q:
        return print("no runs")
    D = {k: np.concatenate([q[k] for q in Q]) for k in Q[0]}
    D["b"], D["r"], D["v"] = R.labels(D["pos"], D["head"])
    M = D["know"] & ~(D["hold"][:, None] & (D["r"] < 0.13))
    F = {"true": D["fov_u48"], "linear": R.to_even(D["fov_ep"]), "const": R.to_even(D["fov_ep"], "const")}
    # core: evenly spread cells that lie inside the warp's fine middle
    e = [R.edges(d, 48)[[8, 40]] / d * 48 for d in (240, 320)]
    core = np.zeros((48, 48), bool)
    core[int(np.ceil(e[0][0])):int(e[0][1]), int(np.ceil(e[1][0])):int(e[1][1])] = True
    out = {"runs": len(np.unique(D["run"])), "frames": len(D["b"]), "grey": {}, "nets": {}}
    for m in ("linear", "const"):
        d = np.abs(F[m].astype(int) - F["true"])
        out["grey"][m] = {"core": round(float(d[:, :, core].mean()), 2), "outside": round(float(d[:, :, ~core].mean()), 2)}
    print(json.dumps(out), flush=True)
    for s in a.seeds:
        for arm, src in (("u48", "true"), ("u48", "linear"), ("u48", "const"), ("r48", "stored")):
            ck = torch.load(hp.share_dir() / f"hexa_res_{arm}_s{s}.pt", map_location="cpu")
            N = R.Net(arm)
            N.load_state_dict(ck["state_dict"])
            q = R.score(D, R.predict(N.eval(), {**D, "fov": D["fov_ep"] if arm == "r48" else F[src]}), None, M)
            out["nets"][f"{arm}@{s} {src}"] = {k: q[k] for k in KEYS}
    g = lambda n, k, m: [out["nets"][f"{n.split()[0]}@{s} {n.split()[1]}"][k][m] for s in a.seeds]
    for k in KEYS:
        for m in ("bear", "dist%", "recall"):
            t = np.mean(g("u48 true", k, m))
            print(f"{k:10s} {m:6s} true {t:.3f}", *(f"| {n} {np.mean(g(n, k, m)):.3f} {100 * (np.mean(g(n, k, m)) / t - 1):+.1f}% "
                  f"{sum(x > y for x, y in zip(g(n, k, m), g('u48 true', k, m)))}/{len(a.seeds)} higher" for n in ("u48 linear", "u48 const", "r48 stored")))
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
