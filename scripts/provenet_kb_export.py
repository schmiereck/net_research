"""K-B exports for ProveNet's bit-exact check (results/provenet/SPEC.md): the boards the oracle was asked about in a
cg_value run (row field kb_queries) with our outputs, and (K-B v1) the triples (me, op, uncertain) of look_kbsafe with
safe_legal = legal & ~uncertain & legal(uncertain as opponent) & legal(uncertain as empty).
K-B v3: the rows (me, op, uncertain, moves, probs) of look_kbprob with p_cap, p_rep, p_ill (probs per uncertain
point q as q:p_empty/p_me/p_op, the weights renormalized over all 3^|uncertain| completions).
K-B v2: the rows (me, op, uncertain, moves) of look_kbpess with cap_certain and reply_cap_any.
usage: python scripts/provenet_kb_export.py RUNS.jsonl TAG"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from netresearch.cg_value import kb_oracle, kb_pess, kb_prob, NP  # noqa: E402

runs, tag = sys.argv[1], sys.argv[2]
out = Path(__file__).resolve().parents[1] / "results" / "provenet"
Q, U, PS, PR = set(), set(), set(), set()
for line in open(runs, encoding="utf-8"):
    r = json.loads(line)
    Q |= {tuple(x) for x in r.get("kb_queries", [])}
    U |= {tuple(x) for x in r.get("kb_uncertain", [])}
    PS |= {tuple(x) for x in r.get("kb_pess", [])}
    PR |= {(x[0], x[1], x[2], x[3], tuple(tuple(p) for p in x[4])) for x in r.get("kb_prob", [])}
Q = sorted(Q)
with open(out / f"kb_queries_{tag}.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["me", "op"])
    w.writerows(Q)
with open(out / f"kb_queries_{tag}_expected.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["me", "op", "legal", "cap"] + [f"reply_cap_{a}" for a in range(NP)])
    for me, op in Q:
        lg, cp, rep = kb_oracle(me, op)
        w.writerow([me, op, lg, cp] + rep)
if U:
    with open(out / f"kb_uncertain_{tag}_expected.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["me", "op", "uncertain", "legal", "legal_pess", "legal_opt", "safe_legal"])
        for me, op, u in sorted(U):
            lg, lp, lo = kb_oracle(me, op)[0], kb_oracle(me & ~u, op | u)[0], kb_oracle(me & ~u, op & ~u)[0]
            w.writerow([me, op, u, lg, lp, lo, lg & ~u & lp & lo & ((1 << NP) - 1)])
if PS:                                   # K-B v2: pessimistic tactics over uncertain (the 6 least certain points)
    with open(out / f"kb_pess_{tag}_expected.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["me", "op", "uncertain", "moves", "cap_certain"] + [f"reply_cap_any_{a}" for a in range(NP)])
        for me, op, u, mv in sorted(PS):
            c, rep = kb_pess(me, op, u, mv)
            w.writerow([me, op, u, mv, c] + rep)
    print(len(PS), "pessimistic tactics rows")
if PR:                                   # K-B v3: weighted completions (reader probabilities per uncertain point)
    with open(out / f"kb_prob_{tag}_expected.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["me", "op", "uncertain", "moves", "probs"] + [f"{k}_{a}" for k in ("p_cap", "p_rep", "p_ill")
                                                                  for a in range(NP)])
        for me, op, u, mv, pq in sorted(PR):
            us = [q for q in range(NP) if (u >> q) & 1]
            probs = dict(zip(us, pq))
            pc, pr, pi = kb_prob(me, op, u, mv, probs)
            w.writerow([me, op, u, mv, ";".join(f"{q}:{a}/{b}/{c}" for q, (a, b, c) in probs.items())]
                       + [f"{x:.9f}" for x in pc + pr + pi])
    print(len(PR), "weighted tactics rows")
print(len(Q), "boards,", len(U), "uncertain triples ->", out)
