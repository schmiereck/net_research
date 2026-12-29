"""What would a better FIXED way per step bring (per action, with and without a can)? On HighLevel's recordings of the present robot
(HexaPush data/pose_diag_2026-12-29; measurement, nothing trained). Way in the robot frame at half the turn, mm. Three fixed ways:
  today   0.9 x commanded way                                  (the two rail rules of GyroPose are left out)
  can     one mean way per action and can / no can, fitted on other runs
  action  one mean way per action only
  still   today, but 0 for every step that really stays under 10 mm (upper bound of a perfect standstill detector)
  still3  today, but 0 where three walking steps in a row stay under 10 mm each; found in 44 %, false alarm in 2.4 % of the steps
          (the rates of the image measure in results/hexa_standstill_accept.json, drawn per standstill, not a real detector)
Fitted on the goal scenes of the simulator, tested on its other scenes; live: fitted on the simulator and, by run, on live itself.
The can flag is the truth. Growth = length of the summed error over 10 / 20 / 30 steps in a row, cm, median and p90; turn taken as true.
    python scripts/hexa_step_table.py --out results/hexa_step_table.json"""
import argparse, json, pickle
from pathlib import Path

import numpy as np

import hexa_goal_err_corr as H

TODAY = {1: 31.5, 2: -29.7, 5: 21.6, 6: 21.6}
wrap = lambda a: (a + np.pi) % (2 * np.pi) - np.pi


def steps(T, act, can, ok, order, run):
    d, turn = 1000 * (T[1:, :2] - T[:-1, :2]), wrap(T[1:, 2] - T[:-1, 2]); th = T[:-1, 2] + turn / 2; c, s = np.cos(th), np.sin(th)
    t = np.arange(len(d)); k = ok[:-1] & ok[1:]
    return np.c_[np.full(len(t), run), t, act[:-1], can[:-1], c * d[:, 0] + s * d[:, 1], -s * d[:, 0] + c * d[:, 1], th, order[:-1]][k]


def sim(f):
    out = []
    for i, x in enumerate(pickle.load(open(H.D / f, "rb"))):
        F = x["frames"]; n = len(F)
        todo = [F[j + 1]["todo"] if j + 1 < n else (0, 0.) for j in range(n)]
        act = np.array([a if c > 0 else 0 for a, c in todo])
        out.append((x["r"]["set"], steps(np.array([q["true"] for q in F]), act, np.array([bool(np.any(q["inside"])) for q in F]), np.ones(n, bool), np.array([q.get("order") == "TRANSPORT" for q in F]), i)))
    return out


def live(lo):
    out = []
    for i, r in enumerate(pickle.load(open(H.D / "live.pkl", "rb"))):
        if r["t"] >= lo:
            out.append(("live", steps(r["true"].astype(float), np.where(r["cyc"] > 0, r["act"], 0).astype(int), r["inside"].any(1), np.asarray(r["ok"], bool), np.zeros(len(r["act"])), i)))
    return out


def table(A, by_can):
    t = {}
    for a in range(1, 9):
        for c in (0, 1):
            m = (A[:, 2] == a) & ((A[:, 3] == c) if by_can else True)
            m = m if m.sum() >= 20 else A[:, 2] == a
            t[a, c] = A[m][:, 4:6].mean(0) if m.any() else np.zeros(2)
    return lambda B: np.array([t.get((int(a), int(c)), np.zeros(2)) for a, c in B[:, 2:4]])


def still(B, P, long):
    """-> P with 0 where the robot stands: every such step (upper bound), or long ones at the rates of the image measure"""
    q = (np.hypot(*B[:, 4:6].T) < 10) & np.isin(B[:, 2], (1, 2, 5, 6))
    if not long:
        return np.where(q[:, None], 0., P)
    rng, out, i = np.random.default_rng(0), rng_false(B), 0
    while i < len(q):
        k = i
        while k < len(q) and q[k] and B[k, 0] == B[i, 0] and B[k, 1] - B[i, 1] == k - i:
            k += 1
        if k - i >= 3 and rng.random() < .44:
            out[i:k] = True
        i = max(k, i + 1)
    return np.where(out[:, None], 0., P)


def rng_false(B):
    return np.random.default_rng(1).random(len(B)) < .024


def score(B, preds):
    preds = {**preds, "still": still(B, preds["today"], False), "still3": still(B, preds["today"], True)}
    res = {}
    for can in (1, 0):
        for n in (10, 20, 30):
            W = {k: [] for k in preds}
            for r in np.unique(B[:, 0]):
                i = np.where(B[:, 0] == r)[0]
                for s in range(0, len(i) - n + 1, max(1, n // 5)):
                    w = i[s:s + n]
                    if B[w[-1], 1] - B[w[0], 1] != n - 1 or np.isin(B[w, 2], range(1, 9)).mean() < .8 or not (B[w, 3].mean() >= .8 if can else B[w, 3].mean() <= .2):
                        continue
                    c, s_ = np.cos(B[w, 6]), np.sin(B[w, 6])
                    for k, P in preds.items():
                        e = P[w] - B[w, 4:6]; W[k].append((np.hypot((c * e[:, 0] - s_ * e[:, 1]).sum(), (s_ * e[:, 0] + c * e[:, 1]).sum()) / 10, r))
            if len(W["today"]) >= 20:
                res[f"growth/{n}/{'can' if can else 'no_can'}"] = {"windows": len(W["today"]), "runs": len({r for _, r in W["today"]}), **{k: [round(float(v), 1) for v in np.quantile([e for e, _ in w], (.5, .9))] for k, w in W.items()}}
    return res


def ways(B):
    out = {}
    for a in range(1, 9):
        for c in (0, 1):
            v = B[(B[:, 2] == a) & (B[:, 3] == c)][:, 4:6]
            if len(v) >= 20:
                out[f"action {a} {'can' if c else 'no_can'}"] = {"n": len(v), "today": TODAY.get(a, 0), "mean": round(float(v[:, 0].mean()), 1), "quartiles": [round(float(q), 1) for q in np.quantile(v[:, 0], (.25, .5, .75))], "side_mean": round(float(v[:, 1].mean()), 1), "under_10mm%": round(100 * float((np.hypot(*v.T) < 10).mean()))}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/hexa_step_table.json")
    a = ap.parse_args()
    today = lambda B: np.array([(TODAY.get(int(x), 0.), 0.) for x in B[:, 2]])
    j = lambda L: np.concatenate([x for _, x in L])
    O, E, L = sim("o2m.pkl"), sim("e6.pkl"), live(H.VD14)
    print({k: sum(s == k for s, _ in O + E) for k in {s for s, _ in O + E}}, "o2m", len(O), "e6", len(E), "live", len(L))
    fit = j([x for x in O + E if x[0] == "goal"])
    out = {"ways": {"sim_o2m": ways(j(O)), "sim_e6": ways(j(E)), "live_vd14_16": ways(j(L))}, "fitted_on_goal_scenes": {}}
    for nm, X in (("o2m_other_scenes", [x for x in O if x[0] != "goal"]), ("e6_other_scenes", [x for x in E if x[0] != "goal"]), ("live_vd14_16", L)):
        if X:
            B = j(X); out["fitted_on_goal_scenes"][nm] = score(B, {"today": today(B), "can": table(fit, True)(B), "action": table(fit, False)(B)})
    B = j(L); P = {"today": today(B), "can": np.zeros((len(B), 2)), "action": np.zeros((len(B), 2))}
    for r in np.unique(B[:, 0]):
        m = B[:, 0] == r
        P["can"][m], P["action"][m] = table(B[~m], True)(B[m]), table(B[~m], False)(B[m])
    out["live_fitted_on_other_live_runs"] = score(B, P)
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    for k, v in out.items():
        for q, w in v.items():
            print("##", k, q)
            for z, y in (w.items() if isinstance(next(iter(w.values())), dict) else [("", w)]):
                print("   ", z, json.dumps(y))


if __name__ == "__main__":
    main()
