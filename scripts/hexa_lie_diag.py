"""Why does evD find few lying cans in the pusher even in simulation? (diagnosis after hexa_lie_score, LOGBUCH 2026-12-28)
Own simulated test episodes (expert_lie_test), head straight, thresholds: the net's own from live vd16, 0.5, and the value that
gives 0.5 % false steps IN SIMULATION. Visible: cells of the can's colour in the u48 fovea's lower half, against the same colour
count in frames without that can in the pusher; under 12 cells counts as practically invisible (as in hexa_tilt_lying).

    python scripts/hexa_lie_diag.py --sim <dir of expert_lie_test> --score results/hexa_lie_score.json --out results/hexa_lie_diag.json"""
import argparse, colorsys, glob, json, sys
from pathlib import Path
import numpy as np
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import hexa_lie_score as L  # noqa: E402
from netresearch import hexa_percept as hp  # noqa: E402

HUE = {"red": (-20, 18), "green": (90, 150), "blue": (180, 250), "yellow": (30, 68)}      # degrees
SAT = {"red": .45, "green": .22, "blue": .35, "yellow": .4}      # measured on standing cans in the pusher (centre patch)


def cells(f, c):
    x = f.astype(np.float32) / 255
    mx, mn = x.max(1), x.min(1)
    d = np.maximum(mx - mn, 1e-6)
    r, g, b = x[:, 0], x[:, 1], x[:, 2]
    h = np.where(mx == r, (g - b) / d % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    lo, hi = HUE[c]
    ok = ((h - lo) % 360 <= hi - lo) & (d / np.maximum(mx, 1e-6) > SAT[c]) & (mx > .2)
    return ok[:, 24:].sum((1, 2))                                                          # lower half only


a = argparse.ArgumentParser()
a.add_argument("--sim"), a.add_argument("--score"), a.add_argument("--out")
a = a.parse_args()
hp.FOV_KEY = "fovea_u48"
D = hp.load(a.sim)
D["lying"] = np.concatenate([np.load(f)["gt_can_lying"].astype(bool) for f in sorted(glob.glob(a.sim + "/*.npz"))])
S, st, y = json.load(open(a.score))["nets"], (np.abs(D["head"]) < 2).all(1), D["cip"].astype(bool)
N = np.stack([cells(D["fov"], c) for c in L.S.COL], 1)
out = {"cells_median": {}, "nets": {}}
for k, c in enumerate(L.S.COL):
    q = {"lying": y[:, k] & D["lying"][:, k] & st, "standing": y[:, k] & ~D["lying"][:, k] & st, "outside": ~y[:, k] & st}
    out["cells_median"][c] = {w: [float(np.median(N[m, k])), round(100 * float((N[m, k] < 12).mean()), 1), int(m.sum())] for w, m in q.items()}
s4 = st[:, None] & np.ones((1, 4), bool)
ly, sd, no = y & D["lying"] & s4, y & ~D["lying"] & s4, ~y & s4
vis = N >= 12
for n in S:
    p = L.sim_net(n, D)
    th = {"live": np.array([S[n]["standing"][c]["thr"] for c in L.S.COL]), "0.5": np.full(4, .5),
          "sim_0.5%": np.array([np.quantile(p[no[:, k], k], .995) for k in range(4)])}
    r = {}
    for t, v in th.items():
        h = p >= v
        r[t] = {"thr": [round(float(x), 3) for x in v], "false%": L.pc(h[no]), "standing": L.pc(h[sd]), "lying": L.pc(h[ly]),
                "lying_visible": L.pc(h[ly & vis]), "lying_invisible": L.pc(h[ly & ~vis])}
    r["per_colour_sim_0.5%"] = {c: {w: [L.pc((p >= th["sim_0.5%"])[m[:, k], k]), int(m[:, k].sum())] for w, m in {"lying_visible": ly & vis, "lying_invisible": ly & ~vis}.items()} for k, c in enumerate(L.S.COL)}
    neg = np.sort(p[no])
    r["auc_lying"] = round(float(np.searchsorted(neg, p[ly]).mean() / len(neg)), 3)
    r["auc_lying_visible"] = round(float(np.searchsorted(neg, p[ly & vis]).mean() / len(neg)), 3)
    out["nets"][n] = r
out["n_lying"], out["n_lying_visible"] = int(ly.sum()), int((ly & vis).sum())
print(json.dumps(out, indent=1))
Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
