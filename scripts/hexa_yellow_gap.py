"""Why is the yellow can missed at 20 to 80 cm? (HighLevel 2027-01-02, live check of robot_v6; before the plan for yellow.) Diagnosis without
forecast, no training, local only, numbers only.

    python scripts/hexa_yellow_gap.py cut --part 0/3          pictures of a third of the live runs from vd14 on -> cache (48x48 cuts, local)
    python scripts/hexa_yellow_gap.py read --nets v18c@1 evC@0 --part a        nets -> cache
    python scripts/hexa_yellow_gap.py tell --out results/hexa_yellow_gap.json

Counted: can k known to the overhead camera, in view and not covered by another can, not in the pusher, at most 20 deg beside the camera axis,
by distance from the robot's centre. found = the net reports k (p > 0.5); logits are kept, so other thresholds and averages of nets can be read.
false = the net reports k where k is known and really out of view or more than 25 cm from the reported place."""
import argparse, glob, json, sys
from pathlib import Path

import numpy as np
import torch

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import hexa_near_color as N  # noqa: E402

S, R, COL = N.S, N.R, N.COL
CACHE = S.LV.HX / "data" / "yellow_gap"
FROM, VD16, TEST0, NEW8 = 1798368952, 1798401425, 1798607450, 1798878000
ZONES = ((.13, .20), (.20, .35), (.35, .50), (.50, .80), (.80, 1.2))
KEEP = ("fov_ep", "per_ep", "fov_u48", "per", "fov_r48", "head", "pos", "know", "hold", "cip", "run", "step", "pan_cmd", "tilt_cmd", "cans_ok")


def files():
    return [f for f in sorted(glob.glob(str(S.LV.RAW / "*.npz")), key=lambda f: int(f[-14:-4])) if int(f[-14:-4]) >= FROM]


def cut(part):
    k, n = map(int, part.split("/")); CACHE.mkdir(exist_ok=True)
    for f in files()[k::n]:
        q = N.one(f)
        if q is not None:
            np.savez(CACHE / f"cut_{f[-14:-4]}.npz", **{m: q[m] for m in KEEP if m in q})


def load():
    Q = [np.load(f) for f in sorted(CACHE.glob("cut_*.npz"))]
    return {k: np.concatenate([q[k] for q in Q]) for k in Q[0].files}


def read(nets):
    torch.set_num_threads(1); D = load()
    for n in nets:
        P = S.net(n, D); np.savez(CACHE / f"net_{n}.npz", p=P["p"], pos=P["pos"]); print(n, flush=True)


def tell(out):
    D = load(); r, ok, d, _ = N.classes(D["pos"], D["head"], D["know"], D["cip"]); b, _, _ = R.labels(D["pos"], D["head"]); ok &= np.abs(b[:, :4]) <= 20
    P = {f.stem[4:]: np.load(f) for f in sorted(CACHE.glob("net_*.npz"))}; P = {n: (q["p"][:, :4], q["pos"][:, :4]) for n, q in P.items()}
    e6 = [n for n in P if n.startswith("e61")]
    P["mean of " + "+".join(e6)] = tuple(np.mean([P[n][k] for n in e6], 0) for k in (0, 1))
    sets = {"vd14/15": D["run"] < VD16, "vd16+": (D["run"] >= VD16) & (D["run"] < TEST0), "30 test runs": (D["run"] >= TEST0) & (D["run"] < NEW8), "8 new": D["run"] >= NEW8}
    res = {"frames": len(r), "runs": {s: int(len(np.unique(D["run"][m]))) for s, m in sets.items()}, "nets": {}}
    known, seen = D["know"][:, :4], R.labels(D["pos"], D["head"])[2][:, :4]
    for n, (p, pos) in P.items():
        q = {}; res["nets"][n] = q; off = np.linalg.norm(pos - D["pos"][:, :4], axis=-1)
        at = np.linalg.norm(pos[:, None] - D["pos"][:, :4, None], axis=-1) < .12                     # [t, true k, reported j]
        for z, (lo, hi) in enumerate(ZONES):
            w = {}
            for k, c in enumerate(COL):
                i = ok[:, k] & (r[:, k] >= lo) & (r[:, k] < hi); other = (at[:, k] & (p > 0) & (d[:, k] > .25))[i].any(1); miss = p[i, k] <= 0
                w[c] = [int(i.sum()), round(100 * float(1 - miss.mean()), 1), round(100 * float((miss & other).mean()), 1)]
            q[f"{100 * lo:.0f}-{100 * hi:.0f} cm [n, found %, missed and another colour reported there %]"] = w
        i = ok[:, 3] & (r[:, 3] >= .2) & (r[:, 3] < .8)
        q["yellow 20-80 by set [n, runs, found %]"] = {s: [int((i & m).sum()), int(len(np.unique(D["run"][i & m]))), round(100 * float((p[i & m, 3] > 0).mean()), 1)] for s, m in sets.items() if (i & m).any()}
        bad = lambda k, t: (p[:, k] > t) & known[:, k] & ~D["cip"][:, k] & (~seen[:, k] | (off[:, k] > .25))
        q["thresholds (logit) for yellow: [found % 20-80, false % of steps]"] = {t: [round(100 * float((p[i, 3] > t).mean()), 1), round(100 * float(bad(3, t).sum() / known[:, 3].sum()), 2)] for t in (0, -.5, -1, -2, -3, -4)}
        q["false % of steps per colour"] = {c: round(100 * float(bad(k, 0).sum() / known[:, k].sum()), 2) for k, c in enumerate(COL)}
        q["yellow logit where missed, quartiles"] = np.round(np.quantile(p[i & (p[:, 3] <= 0), 3], [.25, .5, .75]), 1).tolist()
        side = np.where(D["pos"][:, 4, 0] < D["pos"][:, 5, 0], "looks to A", "looks to B")
        q["yellow 20-80 by gaze"] = {s: [int((i & (side == s)).sum()), round(100 * float((p[i & (side == s), 3] > 0).mean()), 1)] for s in np.unique(side)}
        per = [(int(u), int((i & (D["run"] == u)).sum()), round(100 * float((p[i & (D["run"] == u), 3] > 0).mean()))) for u in np.unique(D["run"][i])]
        q["yellow 20-80 per run"] = [x for x in per if x[1] >= 8]
    Path(out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(res["frames"], res["runs"])
    for n, q in res["nets"].items():
        print("\n" + n)
        for k, v in q.items():
            if k != "yellow 20-80 per run":
                print("  ", k, v)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["cut", "read", "tell"]); ap.add_argument("--part", default="0/1"); ap.add_argument("--nets", nargs="*"); ap.add_argument("--out", default="")
    a = ap.parse_args()
    cut(a.part) if a.cmd == "cut" else read(a.nets) if a.cmd == "read" else tell(a.out)


if __name__ == "__main__":
    main()
