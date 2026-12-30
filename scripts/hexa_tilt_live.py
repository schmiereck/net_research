"""Does the robot recognise a lying can in the pusher when it looks down? Step B of antigravity, rule and forecast fixed in LOGBUCH
("Laufend", 2026-12-28), recorded by ProveNet on 2026-12-30: robot standing, 17 set-ups (4 colours x lying along / across / slanted /
standing, and none), 5 pictures with the head straight and 5 lowered by 9.93 degrees. Pusher head of evC@0 at its vd16 thresholds.
A set-up counts as recognised if at least 3 of 5 pictures report the right colour, as wrong if at least 3 of 5 report another one.

p is computed again here from the stored camera pictures and compared with what the server answered on the day.
Not part of the rule: p >= 0.5, evC@1 (thresholds of vd16 from hexa_lie_score), the discarded take, and how many of the 2304 cells
change by more than 20 grey levels against the empty set-up with the same head tilt (robot and light unchanged is assumed, not checked).
Pictures stay local, scores only.   python scripts/hexa_tilt_live.py --out results/hexa_tilt_live.json"""
import argparse, json, sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT.parent / "HexaPush")]
from netresearch.hexa_code import CIP_THR, Reader  # noqa: E402
from netresearch.hexa_res import retina  # noqa: E402

COL = ["red", "green", "blue", "yellow"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=r"C:\Users\thomas\OneDrive\Dokumente\#Projekte\NetResearch\data\hexapush\lying_tilt")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    R = {n: Reader(n) for n in ("evC@0", "evC@1")}
    old = json.loads((ROOT / "results" / "hexa_lie_score.json").read_text(encoding="utf-8"))["nets"]["evC@1"]["standing"]
    T = {"evC@0": np.array(CIP_THR["evC@0"]), "evC@1": np.array([old[c]["thr"] for c in COL])}
    files = sorted(Path(a.dir).glob("*.npz")) + sorted((Path(a.dir) / "verworfen").glob("*.npz"))
    Z, rows, worst = {}, [], 0.0
    for f in files:
        with np.load(f) as z:
            Z[f] = {k: z[k] for k in ("rgb", "tilt_deg", "pan_deg", "p", "thr_color", "color", "pose", "cip_encoder", "netresearch", "hexapush")}
    cells = {f: np.stack([retina(x, "u48")[0] for x in z["rgb"]]).astype(int) for f, z in Z.items()}
    e = next(f for f, z in Z.items() if str(z["color"]) == "none")
    down = lambda z: z["tilt_deg"] < -5
    empty = {d: np.median(cells[e][down(Z[e]) == d], 0) for d in (False, True)}
    for f, z in Z.items():
        assert len(z["rgb"]) == 10 and down(z).sum() == 5 and str(z["cip_encoder"]) == "evC@0" and np.allclose(z["thr_color"], T["evC@0"])
        c = str(z["color"])
        k = COL.index(c) if c in COL else None
        r = {"color": c, "pose": str(z["pose"]), "discarded": f.parent.name == "verworfen", "versions": [str(z["netresearch"]), str(z["hexapush"])]}
        P = {n: np.stack([q.cip({"fovea_rgb": None, "rgb": x, "periph_rgb": retina(x, "u48")[1], "head_pan_deg": float(pa), "head_tilt_deg": float(t)})
                          for x, pa, t in zip(z["rgb"], z["pan_deg"], z["tilt_deg"])]) for n, q in R.items()}
        worst = max(worst, float(np.abs(P["evC@0"] - z["p"]).max()))
        for name, d in (("straight", False), ("lowered", True)):
            m = down(z) == d
            hit = lambda p, th: (p[m] >= th).sum(0).tolist()
            r[name] = {"n of 5": hit(P["evC@0"], T["evC@0"]), "server": hit(z["p"], T["evC@0"]), "p": np.round(P["evC@0"][m], 3).tolist(), ">=0.5": hit(P["evC@0"], .5), "evC@1": hit(P["evC@1"], T["evC@1"]),
                       "changed cells": int(np.median((np.abs(cells[f][m] - empty[d]).max(1) > 20).sum((1, 2))))}
        r["k"] = k
        rows.append(r)

    def count(key, S):
        q = {}
        for h in ("straight", "lowered"):
            ok = lambda r: r["k"] is not None and r[h][key][r["k"]] >= 3
            q[h] = {"lying": sum(ok(r) for r in S if r["pose"] not in ("steht", "leer")), "standing": sum(ok(r) for r in S if r["pose"] == "steht"),
                    "wrong": sum(any(n >= 3 for j, n in enumerate(r[h][key]) if j != r["k"]) for r in S), "wrong, any picture": sum(any(n for j, n in enumerate(r[h][key]) if j != r["k"]) for r in S)}
        return q
    S = [r for r in rows if not r["discarded"]]
    assert len(S) == 17 and len({(r["color"], r["pose"]) for r in S}) == 17
    out = {"largest difference to the server's p": worst, **{n: count(k, S) for n, k in (("evC@0", "n of 5"), ("server", "server"), ("evC@0 at 0.5", ">=0.5"), ("evC@1", "evC@1"))}, "rows": rows}
    q = out["evC@0"]
    out["rule"] = {"lying lowered >= 6 of 12": q["lowered"]["lying"] >= 6, "at least twice straight": q["lowered"]["lying"] >= 2 * q["straight"]["lying"],
                   "standing lowered >= 3 of 4": q["lowered"]["standing"] >= 3, "wrong lowered <= 1 of 17": q["lowered"]["wrong"] <= 1}
    out["passed"] = all(out["rule"].values())
    for r in rows:
        print(f"{r['color']:7s}{r['pose']:9s}{'DISCARDED ' if r['discarded'] else ''}" + "   ".join(f"{h}: {r[h]['n of 5']} >=.5 {r[h]['>=0.5']} evC@1 {r[h]['evC@1']} cells {r[h]['changed cells']}" for h in ("straight", "lowered")), r["versions"])
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
