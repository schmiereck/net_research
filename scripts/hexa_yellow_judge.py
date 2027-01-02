"""Judgement of the yellow training (PLAN_YELLOW.md), written BEFORE any of its nets was scored. Local, numbers only.

  gap       yellow (and every colour) with another can closer than 15 cm, alone (> 30 cm), 50-80 cm, on the 64 live runs of the diagnosis.
            For points 1 to 4 of the forecast, decides nothing: the gap was found on these runs. Nets first through hexa_yellow_gap.py read.
  select    on vd16 only: seed of arm P with the highest mean of "near right" and "middle right"; within 1 point the one with fewer
            pictures with green as yellow
  standing  rules 1 and 2 on the new standing pictures, ONCE, needs --final. A picture is right for a can if its colour is reported and no
            colour outside the set-up is reported nearer than 80 cm.
            1  yellow cans: at least 15 points more pictures right than v18c@1, sign-flip test over the set-ups one-sided p < 0.05
            2  the other colours: at most 3 points fewer; green as yellow in at most 3 pictures more
Rules 3 to 5: hexa_enc61_judge.py heads / final (there 3 and "green" of 2, 5, 4; its "near >= 90.9" does not count here).

    python scripts/hexa_yellow_judge.py gap --nets yelP@0 yelP@1 yelP@2 yelL@0 yelL@1 yelL@2
    python scripts/hexa_yellow_judge.py select --nets yelP@0 yelP@1 yelP@2
    python scripts/hexa_yellow_judge.py standing --final --set <folder> --nets v18c@1 yelP@0"""
import argparse, json, sys
from pathlib import Path

import numpy as np
import torch

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
REF, NEAR_M = "v18c@1", .80


def gap(a):
    import hexa_yellow_gap as Y
    D = Y.load(); r, ok, d, _ = Y.N.classes(D["pos"], D["head"], D["know"], D["cip"]); b, _, _ = Y.R.labels(D["pos"], D["head"]); ok &= np.abs(b[:, :4]) <= 20
    d = np.where(np.isfinite(d), d, 9.).min(-1); z = ok & (r >= .2) & (r < .8)
    Q = {"neighbour < 15 cm": z & (d < .15), "alone > 30 cm": z & (d >= .3), "50-80 cm, all": z & (r >= .5)}; out = {}
    for n in dict.fromkeys([REF, "e61G@0", "e61G@1", "e61G@2"] + a.nets):
        p = np.load(Y.CACHE / f"net_{n}.npz")["p"][:, :4] > 0
        out[n] = {q: {c: round(100 * float(p[m[:, k], k].mean()), 1) for k, c in enumerate(Y.COL)} for q, m in Q.items()}
        per = [(int(m.sum()), float(p[m, 3].mean())) for u in np.unique(D["run"]) for m in [Q["neighbour < 15 cm"][:, 3] & (D["run"] == u)] if m.sum() >= 5]
        out[n]["yellow with neighbour, mean over runs"] = [len(per), round(100 * float(np.mean([x for _, x in per])), 1)]
        print(n, json.dumps(out[n]), flush=True)
    for arm in sorted({n.split("@")[0] for n in out}):
        v = [w for n, w in out.items() if n.startswith(arm + "@")]
        print(arm, "mean of", len(v), {q: round(float(np.mean([w[q]["yellow"] for w in v])), 1) for q in Q}, flush=True)
    return {"yellow n / runs": {q: [int(m[:, 3].sum()), int(len(np.unique(D["run"][m[:, 3]])))] for q, m in Q.items()}, "nets": out}


def select(a):
    import hexa_enc61_judge as J
    a.procs = 3; out = J.select(a); T = {n: r for n, r in out["rows"].items() if n != REF}
    top = max(r["mean"] for r in T.values())
    out["chosen"] = min((n for n in T if T[n]["mean"] > top - 1), key=lambda n: (T[n]["green"][0], -T[n]["mean"]))
    print("rule of PLAN_YELLOW.md chooses", out["chosen"]); return out


def flip(d, n=50000):
    F = np.random.default_rng(20270102).choice([-1, 1], (n, len(d))); return float(((F @ d >= d.sum() - 1e-9).sum() + 1) / (n + 1))


def standing(a):
    import hexa_even_score as S, hexa_near_goal as G
    D = G.load(a.set); D |= {"fov_ep": D["fov_r48"], "per_ep": D["per"], "pan_cmd": D["cmd"][:, 0], "tilt_cmd": D["cmd"][:, 1]}
    own, out, R = D["own"], {"set": a.set, "set-ups": int(D["setup"].max() + 1), "nets": {}}, {}
    for n in a.nets:
        P = S.net(n, D); hit, pos = P["p"][:, :4] > 0, P["pos"][:, :4]
        foreign = hit & ~own & (np.hypot(pos[..., 0], pos[..., 1]) < NEAR_M); right = hit & ~foreign.any(1)[:, None]; g = own[:, 1] & ~own[:, 3]
        R[n] = right; o = own.copy(); o[:, 3] = False; pair = own.sum(1) > 1
        out["nets"][n] = {"yellow % right": round(100 * float(right[own[:, 3], 3].mean()), 1), "yellow in a pair / alone": [round(100 * float(right[own[:, 3] & (pair == q), 3].mean()), 1) if (own[:, 3] & (pair == q)).any() else None for q in (True, False)],
                          "other colours % right": round(100 * float(right[o].mean()), 1), "per colour": {c: round(100 * float(right[own[:, k], k].mean()), 1) for k, c in enumerate(G.COL) if own[:, k].any()},
                          "green as yellow": [int(foreign[g, 3].sum()), int(g.sum())]}
    a0 = out["nets"][a.nets[0]]
    for n in a.nets[1:]:
        x, s = out["nets"][n], np.unique(D["setup"][own[:, 3]])
        d = np.array([float(R[n][(D["setup"] == u), 3].sum() - R[a.nets[0]][(D["setup"] == u), 3].sum()) for u in s]); p = flip(d)
        gain, lost = x["yellow % right"] - a0["yellow % right"], a0["other colours % right"] - x["other colours % right"]
        x["rule 1"] = {"points more": round(gain, 1), "p": round(p, 4), "set-ups": len(s), "ok": bool(gain >= 15 and p < .05)}
        x["rule 2"] = {"points fewer": round(lost, 1), "green as yellow more": x["green as yellow"][0] - a0["green as yellow"][0], "ok": bool(lost <= 3 and x["green as yellow"][0] <= a0["green as yellow"][0] + 3)}
    for n, x in out["nets"].items():
        print(n, json.dumps(x), flush=True)
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("stage", choices=("gap", "select", "standing")); ap.add_argument("--nets", nargs="+", default=[])
    ap.add_argument("--set", default="lernen"); ap.add_argument("--final", action="store_true"); ap.add_argument("--out", default=""); a = ap.parse_args()
    if a.stage == "standing" and a.set != "lernen" and not a.final:
        ap.error("the new test pictures are counted once, at the end: --final")
    torch.set_num_threads(3); out = {"gap": gap, "select": select, "standing": standing}[a.stage](a)
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
