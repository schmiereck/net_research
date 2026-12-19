"""Yellow false alarm when the robot looks at the light table corner at about (-0.7, +0.3) (2026-12-16, vh08/vh09):
per series, share of yellow p > 0.5 on trusted yellow negatives (overhead GT out of view) overall and with the corner
inside the camera's field of view; bearing error (median |deg|, share > 15 deg) per colour on in-view frames seen
with p > 0.5 (yellow also < 0.35 m: 'n'); 'pull' = yellow and corner both in view (>= 10 deg apart), share of
frames with yellow p > 0.5 whose predicted yellow bearing lies nearer the corner than the true can; yellow and R/G/B recall (p > 0.5 on trusted in-view frames).
  python scripts/hexa_corner_fa.py --series vh08,vh09 --tags v17s v17t [--out results/hexa_corner_fa.jsonl]"""
import argparse, json, math, sys
import numpy as np
sys.path.insert(0, "scripts"); sys.path.insert(0, ".")
import hexa_overhead_export as ex
from hexa_range_eval import load_enc
from netresearch import hexa_percept as hp

CORNER = np.array([-0.70, 0.25])          # sight line hits the table edge at x = -0.7, y = +0.16..+0.35 (ProveNet)
NAMES = "RGBY"


def bearing(rel):
    return np.degrees(np.arctan2(rel[..., 1], rel[..., 0] - hp.CAM_X))


def corner_in_view(D):
    out = np.zeros(len(D["frame"]), bool)
    for i in range(len(out)):
        rel = hp.to_robot(CORNER, D["robot_abs"][i])
        b = math.degrees(math.atan2(rel[1], rel[0] - hp.CAM_X)) - float(D["head"][i, 0])
        out[i] = abs((b + 180) % 360 - 180) < hp.HFOV / 2
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", required=True)
    ap.add_argument("--tags", nargs="+", required=True)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    encs = {t: load_enc(*(t.split("@")[0], int(t.split("@")[1])) if "@" in t else (t,)) for t in a.tags}   # tag@seed
    acc = {t: {k: [0, 0] for k in ["fa_all", "fa_corner", "pull"] + [f"rec_{c}" for c in NAMES] + [f"fa_{c}" for c in NAMES]}
           for t in a.tags}
    berr = {t: {c: [] for c in NAMES + "n"} for t in a.tags}   # |bearing error| deg, seen (p > 0.5) and in view; n = yellow < 0.35 m
    for se in a.series.split(","):
        for st in ex.LATER[se].split():
            D = ex.export_run(st, st, 150.0)
            cv = corner_in_view(D)
            raw = {t: hp.rng_predict(*e, D["fov"], D["per"], hp.live_head(D["head"]) if e[0].cam_frame else D["head"])
                   for t, e in encs.items()}   # camera-frame encoders: commanded -> actual pan
            outs = {t: r[1] for t, r in raw.items()}
            # yellow in view together with the corner, at least 10 deg apart: is the predicted yellow bearing nearer the
            # corner than the true can (pulled to the corner)?
            bc = np.array([bearing(hp.to_robot(CORNER, D["robot_abs"][i])) for i in range(len(cv))])
            bg = bearing(D["pos"][:, 3])
            both = D["vis"][:, 3] & D["m"][:, 3] & D["pm"][:, 3] & cv & (np.abs(bg - bc) > 10)
            neg = (D["vis"][:, 3] == 0) & D["m"][:, 3]
            row = [se, st, "n", len(cv), "neg", int(neg.sum()), "corner_neg", int((neg & cv).sum())]
            for t, V in outs.items():
                y = V[:, 3] > 0.5
                bp = bearing(raw[t][0][:, 3])
                pl = both & y & (np.abs(bp - bc) < np.abs(bp - bg))
                acc[t]["pull"][0] += int(pl.sum()); acc[t]["pull"][1] += int((both & y).sum())
                for key, sel in [("fa_all", neg), ("fa_corner", neg & cv)]:
                    acc[t][key][0] += int((y & sel).sum()); acc[t][key][1] += int(sel.sum())
                for k, c in enumerate(NAMES):
                    rk = np.linalg.norm(D["pos"][:, k], axis=-1)
                    sel = D["vis"][:, k] & D["m"][:, k] & D["pm"][:, k] & (V[:, k] > 0.5) & (rk > 0.1)
                    e = np.abs((bearing(raw[t][0][:, k]) - bearing(D["pos"][:, k]) + 180) % 360 - 180)
                    berr[t][c] += e[sel].tolist()
                    if k == 3:
                        berr[t]["n"] += e[sel & (rk < 0.35)].tolist()
                    pos = D["vis"][:, k] & D["m"][:, k]
                    ng = ~D["vis"][:, k] & D["m"][:, k]
                    acc[t][f"rec_{c}"][0] += int(((V[:, k] > 0.5) & pos).sum()); acc[t][f"rec_{c}"][1] += int(pos.sum())
                    acc[t][f"fa_{c}"][0] += int(((V[:, k] > 0.5) & ng).sum()); acc[t][f"fa_{c}"][1] += int(ng.sum())
                row += [t, f"{(y & neg & cv).sum()}/{(neg & cv).sum()} pull {pl.sum()}/{(both & y).sum()}"]
            print(*row)
    res = {"series": a.series, "corner": CORNER.tolist(), "thr": 0.5,
           "by_tag": {t: {k: [round(v[0] / max(v[1], 1), 3), v[1]] for k, v in d.items()} for t, d in acc.items()}}
    res["bearing_err"] = {t: {c: [round(float(np.median(v)), 1) if v else None, round(float(np.mean(np.array(v) > 15)), 3)
                                  if v else None, len(v)] for c, v in d.items()} for t, d in berr.items()}
    for t, d in res["by_tag"].items():
        print(t, " ".join(f"{k} {v[0]:.3f}/{v[1]}" for k, v in d.items()))
        print("  bearing err median / >15 deg / n:", " ".join(f"{c} {v[0]}/{v[1]}/{v[2]}" for c, v in res["bearing_err"][t].items()))
    if a.out:
        with open(a.out, "a", encoding="utf-8") as f:
            f.write(json.dumps(res) + "\n")


if __name__ == "__main__":
    main()
