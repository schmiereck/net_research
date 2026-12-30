"""Why does the student copy the teacher so badly (rule 3 of PLAN_OBSV2_LEHRER.md stopped the run)? Only the labelled steps of the
rounds are used, nothing drives. Every variant learns from the same training episodes and is measured on the same held-out ones:

    size of the net     2x128 (as in the run), 2x512, 3x1024
    amount of data      a quarter, half, all of the training episodes
    what is learned     both teachers, or the planner's steps only
    who answers         told to the net as one more input ("flag"; it follows from the robot's map)

Train and held-out figures at the epoch with the best held-out loss and at the end. No checkpoint is written.

    python -m netresearch.hexa_teach_why run --tag t1 --workers 14 --out results/hexa_teach_why.jsonl"""
import argparse, json, math, multiprocessing as mp, time
from pathlib import Path

import numpy as np

from .hexa_rl import hexapush, pin_hexapush, rl_dir
from .hexa_teach import BASE

#          name              hidden layers  start   data  planner only
VARIANTS = [("as_run",        [128, 128],    True,   1.0,  False),
            ("as_run_half",   [128, 128],    True,   0.5,  False),
            ("as_run_quarter", [128, 128],   True,   0.25, False),
            ("planner_only",  [128, 128],    True,   1.0,  True),
            ("as_run_flag",   [128, 128],    True,   1.0,  False),
            ("w512_flag",     [512, 512],    False,  1.0,  False),
            ("w1024_flag",    [1024] * 3,    False,  1.0,  False),
            ("w128_scratch",  [128, 128],    False,  1.0,  False),
            ("w512",          [512, 512],    False,  1.0,  False),
            ("w512_planner_only", [512, 512], False, 1.0,  True),
            ("w1024",         [1024] * 3,    False,  1.0,  False),
            ("w1024_half",    [1024] * 3,    False,  0.5,  False),
            ("w1024_quarter", [1024] * 3,    False,  0.25, False)]


def load(tag, rounds):
    parts, off = [], 0
    for k in range(rounds):
        z = np.load(rl_dir() / f"{tag}_r{k}_data.npz")
        d = {n: z[n] for n in ("obs", "mask", "goal", "costs", "weight", "episode_id")}
        d["episode_id"] = d["episode_id"] + off
        off = int(d["episode_id"].max()) + 1
        d["round"] = np.full(len(d["obs"]), k)
        parts.append(d)
    return {n: np.concatenate([p[n] for p in parts]) for n in parts[0]}


def figures(logits, d, s):
    """agreement and extra steps of the best action on the steps s, split by what the robot is doing"""
    act = np.where(d["mask"][s], logits, -1e9).argmax(1)
    c, w, g, held = d["costs"][s], d["weight"][s], d["goal"][s], d["obs"][s][:, 37] > 0.5
    q = np.isfinite(c).any(1)
    e = np.zeros(len(c))
    full = np.where(np.isfinite(c[q]), c[q], np.inf)
    e[q] = np.minimum(full[np.arange(q.sum()), act[q]] - full.min(1), 20.0)
    same = act == g.argmax(1)
    out = {"base_agree%": round(100 * float(same[~q].mean()), 1)} if (~q).any() else {}
    for n, m in (("asked", q), ("grab", q & ~held), ("transport", q & held), ("matters", q & (w > 1))):
        out[n] = {"n": int(m.sum()), "agree%": round(100 * float(same[m].mean()), 1), "excess": round(float(e[m].mean()), 2), "excess>1.5%": round(100 * float((e[m] > 1.5).mean()), 1)}
    return out


def one(job):
    name, hidden, warm, part, planner, a = job
    import torch
    import torch.nn as nn
    torch.manual_seed(0)
    torch.set_num_threads(a.threads)
    hexapush()
    from robot.planner.rl_push import load_rl_checkpoint
    d, t0 = load(a.tag, a.rounds), time.time()
    ids = np.unique(d["episode_id"])
    np.random.default_rng(0).shuffle(ids)                     # the split of the run (seed 0)
    n_va = max(1, len(ids) // 10)
    va = np.isin(d["episode_id"], ids[:n_va])
    keep = ids[n_va:][:int(round(part * (len(ids) - n_va)))]
    tr = np.isin(d["episode_id"], keep)
    q = np.isfinite(d["costs"]).any(1)
    use_tr, use_va = np.flatnonzero(tr & q if planner else tr), np.flatnonzero(va & q if planner else va)
    X, M, G, W = (torch.from_numpy(d[k]) for k in ("obs", "mask", "goal", "weight"))
    if name.endswith("flag"):
        X = torch.cat([X, torch.from_numpy(q.astype(np.float32))[:, None]], 1)
    if warm:
        b = load_rl_checkpoint(rl_dir() / f"{BASE}.pt")[0]
        if X.shape[1] > b.obs_dim:
            f = nn.Linear(X.shape[1], b.hidden)
            with torch.no_grad():
                f.weight[:] = torch.cat([b.body[0].weight, torch.zeros(b.hidden, 1)], 1)
                f.bias[:] = b.body[0].bias
            b.body[0] = f
        net = nn.Sequential(b.body, b.policy)
    else:
        size, L = [X.shape[1]] + hidden, []
        for i, o in zip(size, size[1:]):
            L += [nn.Linear(i, o), nn.Tanh()]
        net = nn.Sequential(*L, nn.Linear(size[-1], 7))
    epochs = a.epochs if len(hidden) == 2 else a.epochs_big
    lr = 1e-3 if hidden[0] < 1024 else 3e-4
    opt = torch.optim.Adam(net.parameters(), lr=lr)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs, eta_min=lr / 20)

    def ce(i):
        lp = torch.log_softmax(net(X[i]).masked_fill(~M[i], -1e9), -1)
        return -(G[i] * lp).sum(1)

    def look(i):
        with torch.no_grad():
            i = torch.from_numpy(i)
            return float((torch.cat([ce(j) for j in i.split(20000)]) * W[i]).sum() / W[i].sum())

    def table(s):
        with torch.no_grad():
            return figures(torch.cat([net(X[j]) for j in torch.from_numpy(s).split(20000)]).numpy(), d, s)
    tr_ids = torch.from_numpy(use_tr)
    best, curve = (math.inf, 0, None), []
    for e in range(1, epochs + 1):
        for j in tr_ids[torch.randperm(len(tr_ids))].split(1024):
            loss = (ce(j) * W[j]).sum() / W[j].sum()
            opt.zero_grad(); loss.backward(); opt.step()
        sched.step()
        v = look(use_va)
        curve.append(round(v, 3))
        if v < best[0]:
            best = (v, e, {"train": table(np.flatnonzero(tr)), "val": table(np.flatnonzero(va))})
    H = lambda i: float((-(d["goal"][i] * np.log(np.maximum(d["goal"][i], 1e-12))).sum(1) * d["weight"][i]).sum() / d["weight"][i].sum())
    return {"stage": "why", "variant": name, "hidden": hidden, "from_base": warm, "data_part": part, "planner_only": planner, "lr": lr, "epochs": epochs,
            "episodes": len(keep), "n_train": len(use_tr), "ce_floor_val": round(H(use_va), 3), "ce_train_end": round(look(use_tr), 3), "ce_val_best": round(best[0], 3), "ce_val_end": curve[-1],
            "best_epoch": best[1], "best": best[2], "end": {"train": table(np.flatnonzero(tr)), "val": table(np.flatnonzero(va))}, "curve": curve[::5], "minutes": round((time.time() - t0) / 60, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--tag", default="t1")
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--workers", type=int, default=14)
    ap.add_argument("--threads", type=int, default=3)
    ap.add_argument("--epochs", type=int, default=60)
    ap.add_argument("--epochs-big", type=int, default=30)
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--out", default="")
    ap.add_argument("--hexapush-commit", default="", help="worker PC: check HexaPush out at this commit first")
    a = ap.parse_args()
    head = pin_hexapush(a.hexapush_commit)
    jobs = [(*v, a) for v in sorted(VARIANTS, key=lambda v: -v[1][0] * v[3]) if not a.only or v[0] in a.only]

    def say(r):
        r = {**r, "chain": a.tag, "hexapush": head}
        print(json.dumps(r), flush=True)
        if a.out:
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(r) + "\n")
    d = load(a.tag, a.rounds)
    q = np.isfinite(d["costs"]).any(1)
    from .hexa_rl2 import policy_net
    base = policy_net(BASE)
    say({"stage": "why", "variant": "base_net_itself", "best": {"all": figures(np.concatenate([base.logits(d["obs"][i:i + 20000]) for i in range(0, len(q), 20000)]), d, np.arange(len(q)))}})
    n = max(1, a.workers // a.threads)
    if n == 1:
        for j in jobs:
            say(one(j))
        return
    with mp.get_context("spawn").Pool(n, maxtasksperchild=1) as pool:
        for r in pool.imap_unordered(one, jobs, chunksize=1):
            say(r)


if __name__ == "__main__":
    main()
