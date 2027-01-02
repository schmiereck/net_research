"""Step 6.2, rule 3 of PLAN_PUSH_62.md: does the chosen net beat the start net on set B? Written before set B was read.

    python scripts/hexa_rl62_judge.py <rows.jsonl> o62_s13 [--out results/hexa_rl62_judge.json]
"""
import argparse, json
from math import comb
from pathlib import Path

START, ROBOT = "o2m_p1_s3", "e6_t2r2_s35.npz"
KINDS = ("goal", "rail", "point", "grab", "avoid", "second", "hidden")
ap = argparse.ArgumentParser()
ap.add_argument("rows"); ap.add_argument("net"); ap.add_argument("--n", type=int, default=2000); ap.add_argument("--out", default="")
a = ap.parse_args()
R = [json.loads(x) for x in Path(a.rows).read_text(encoding="utf-8").splitlines()]
T = {n: {r["seed"]: r for r in R if r["policy"] == n} for n in (a.net, START, ROBOT)}
S = sorted(T[START])
assert len(S) == a.n and all(sorted(t) == S for t in T.values()), "not the same tasks for every net"
assert all(len({(t[s]["kind"], t[s]["gait"], t[s]["gyro"]) for t in T.values()}) == 1 for s in S), "tasks differ"


def tail(w, l):
    """One-sided sign test: chance of at least w wins out of w + l if both nets were equal."""
    return sum(comb(w + l, k) for k in range(w, w + l + 1)) / 2 ** (w + l) if w + l else 1.0


def pair(x, y, sel=lambda r: True, ok=lambda r: bool(r["alone"])):
    q = [s for s in S if sel(T[START][s])]
    u, v = [ok(T[x][s]) for s in q], [ok(T[y][s]) for s in q]
    w, l = sum(i and not j for i, j in zip(u, v)), sum(j and not i for i, j in zip(u, v))
    return {"n": len(q), "net%": round(100 * sum(u) / len(q), 2), "other%": round(100 * sum(v) / len(q), 2),
            "diff": round(100 * (w - l) / len(q), 2), "won": w, "lost": l, "p_better": round(tail(w, l), 4), "p_worse": round(tail(l, w), 4)}


parts = {"all": lambda r: True, **{k: (lambda r, k=k: r["kind"] == k) for k in KINDS},
         "gyro": lambda r: r["gyro"], "no_gyro": lambda r: not r["gyro"],
         "short_steps": lambda r: r["gait"] < 0.87, "long_steps": lambda r: r["gait"] >= 0.98}
out = {"net": a.net, "vs_start": {k: pair(a.net, START, f) for k, f in parts.items()},
       "vs_robot": {k: pair(a.net, ROBOT, f) for k, f in parts.items()}, "start_vs_robot": {k: pair(START, ROBOT, f) for k, f in parts.items()}}
v = out["vs_start"]
out["rule3a"] = v["all"]["diff"] >= 2 and v["all"]["p_better"] < 0.05
out["rule3b"] = all(v[k]["diff"] >= -5 for k in ("goal", "rail", "second"))
out["rule3"] = out["rule3a"] and out["rule3b"]
out["reported"] = {n: {
    "hidden_asked": [len(h := [r for r in t.values() if r["kind"] == "hidden" and r["net_steps"] > 0]), round(100 * sum(r["alone"] for r in h) / len(h), 1)],
    "beside14%": {k: round(100 * sum(bool(r["true"] or r.get("beside")) for r in q) / len(q), 1) for k in ("second",) for q in [[r for r in t.values() if r["kind"] == k]]},  # the environment counts up to 14 cm only here
    "foreign_over5cm%": {k: round(100 * sum(r["foreign_moved_cm"] > 5 for r in q) / len(q), 1) for k in ("goal", "rail", "point", "second", "hidden") for q in [[r for r in t.values() if r["kind"] == k]]},
    "ends": {k: dict(sorted(c.items(), key=lambda x: -x[1])) for k in ("goal", "point", "hidden") for c in [{z: sum(("ok" if r["alone"] else r["reason"]) == z for r in t.values() if r["kind"] == k) for z in {("ok" if r["alone"] else r["reason"]) for r in t.values() if r["kind"] == k}}]},
} for n, t in T.items()}
for w in ("vs_start", "vs_robot", "start_vs_robot"):
    print(w)
    for k, x in out[w].items():
        print(f"  {k:12s}", x)
print(json.dumps(out["reported"], indent=1)); print({k: out[k] for k in ("rule3a", "rule3b", "rule3")})
if a.out:
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
