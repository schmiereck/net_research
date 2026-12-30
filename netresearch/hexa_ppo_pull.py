"""How hard do the policy term and the value term of hexa_rl2's PPO pull at the shared body? A rollout of a finished net with its own
trained value head, then the gradients of both terms at the very start of an update, minibatch by minibatch. Nothing is learned.

    python -m netresearch.hexa_ppo_pull run --workers 14 --out results/hexa_ppo_pull.jsonl"""
import argparse, json, multiprocessing as mp
from pathlib import Path

import numpy as np

from .hexa_rl import hexapush, pin_hexapush, rl_dir
from .hexa_rl2 import make_env

GAMMA, LAM, VF, ENT, CLIP = 0.99, 0.95, 0.05, 0.01, 0.5       # as in hexa_rl2


def roll(job):
    name, seed, n, noise = job
    import torch
    torch.set_num_threads(1)
    torch.manual_seed(seed)
    hexapush()
    from robot.planner.rl_push import load_rl_checkpoint
    net, env = load_rl_checkpoint(rl_dir() / f"{name}.pt")[0], make_env(noise)

    def fresh(s=None):
        o, i = env.reset(s)
        while env.done:
            o, i = env.reset()
        return o, i["legal_mask"]
    val = lambda o: float(net(torch.from_numpy(np.asarray(o, np.float32))[None])[1])
    R = {k: [] for k in ("o", "m", "a", "v", "r", "d", "nv")}
    with torch.no_grad():
        o, m = fresh(2_000_000_000 + 100_000 * seed)
        for _ in range(n):
            lg, v = net(torch.from_numpy(np.asarray(o, np.float32))[None])
            act = int(torch.distributions.Categorical(logits=lg.masked_fill(~torch.from_numpy(np.asarray(m, bool))[None], -1e9)).sample())
            o2, r, d, i = env.step(act)
            nv = 0.0 if d and not i["truncated"] else val(o2)
            for k, x in zip(R, (np.array(o, np.float32), np.array(m, bool), act, float(v), float(r), bool(d), nv)):
                R[k].append(x)
            o, m = fresh() if d else (o2, i["legal_mask"])
    env.close()
    R, adv, g = {k: np.array(x) for k, x in R.items()}, np.zeros(n, np.float32), 0.0
    for t in range(n - 1, -1, -1):
        g = R["r"][t] + GAMMA * R["nv"][t] - R["v"][t] + GAMMA * LAM * (not R["d"][t]) * g
        adv[t] = g
    return R["o"], R["m"], R["a"], R["v"].astype(np.float32), adv


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--nets", nargs="+", default=["o2m_p1_s3", "o2m_p1_s1", "o2m_p1_s2"])
    ap.add_argument("--workers", type=int, default=14)
    ap.add_argument("--steps", type=int, default=1100, help="per process")
    ap.add_argument("--noise", default="obsv2_noise_v2b:0.8,obsv2_noise_v0:0.2")
    ap.add_argument("--out", default="")
    ap.add_argument("--hexapush-commit", default="")
    a = ap.parse_args()
    head = pin_hexapush(a.hexapush_commit)
    hexapush()
    import torch
    import torch.nn.functional as F
    from robot.planner.rl_push import load_rl_checkpoint
    for name in a.nets:
        with mp.get_context("spawn").Pool(a.workers) as p:
            O, M, A, V, Ad = (torch.from_numpy(np.concatenate(x)) for x in zip(*p.map(roll, [(name, s, a.steps, a.noise) for s in range(a.workers)])))
        net = load_rl_checkpoint(rl_dir() / f"{name}.pt")[0]
        body, every, Rt = list(net.body.parameters()), list(net.parameters()), Ad + V
        with torch.no_grad():
            old = torch.distributions.Categorical(logits=net(O)[0].masked_fill(~M, -1e9)).log_prob(A)
        flat = lambda loss, ps: torch.cat([(torch.zeros_like(p) if g is None else g).flatten() for p, g in zip(ps, torch.autograd.grad(loss, ps, retain_graph=True, allow_unused=True))])
        N = []
        for i in torch.randperm(len(O)).split(1024):
            if len(i) < 1024:
                continue
            lg, v = net(O[i])
            dist = torch.distributions.Categorical(logits=lg.masked_fill(~M[i], -1e9))
            ad = (Ad[i] - Ad[i].mean()) / (Ad[i].std() + 1e-8)
            pl = -((dist.log_prob(A[i]) - old[i]).exp() * ad).mean() - ENT * dist.entropy().mean()
            vl = VF * F.mse_loss(v, Rt[i])
            p, q, whole = flat(pl, body), flat(vl, body), flat(pl + vl, every)
            N.append([float(p.norm()), float(q.norm()), float(whole.norm()), float(torch.cosine_similarity(p, q, 0)), float(vl), float((ad * 0 + pl).mean())])
        n = np.median(np.array(N), 0)
        row = {"stage": "pull", "net": name, "steps": len(O), "minibatches": len(N), "value_explained": round(1 - float((Ad).var() / Rt.var()), 2), "return_var": round(float(Rt.var()), 1),
               "body_grad_policy": round(n[0], 4), "body_grad_value": round(n[1], 4), "value_over_policy": round(float(np.median([x[1] / x[0] for x in N])), 1), "cos": round(n[3], 2),
               "whole_grad": round(n[2], 3), "step_shrunk_by_clip": round(max(1.0, n[2] / CLIP), 1), "value_loss_term": round(n[4], 3), "hexapush": head}
        print(json.dumps(row), flush=True)
        if a.out:
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
