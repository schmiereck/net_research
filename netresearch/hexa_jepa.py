"""Step 6.3b, stage A (PLAN_JEPA_63B.md): an encoder that learns without labels to say the latent of the next picture from this picture and the
robot's own movement (action, amount, head, gyro), and the same net blind for the movement.

    python -m netresearch.hexa_jepa run --steps 8000 --seeds 0,1,2 --workers 14 --out ...

Teacher = moving average of the student; the teacher's last state is what counts. Loss: squared distance in the latent + variance hinge (std 1)
+ covariance. Data: jepa63_u48.npz (scripts/hexa_jepa63_export.py). Nets: hexa_jepa_<arm>_s<seed>.pt on the share."""
import argparse, copy, json, math, time
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import torch
from torch import nn

from . import hexa_percept as hp

NU = 21


def encoder():
    """the encoder of evC (camera frame), without the last tanh"""
    E = hp.Encoder()
    E.body[-1] = nn.Identity()
    E.cam.fill_(1.0)
    return E


class Predictor(nn.Module):
    def __init__(self, lat=hp.LAT, hidden=512):
        super().__init__()
        self.f = nn.Sequential(nn.Linear(lat + NU, hidden), nn.GELU(), nn.Linear(hidden, lat))

    def forward(self, z, u):
        return z + self.f(torch.cat([z, u], -1))


def spread(z):
    """variance hinge and covariance term of a batch of latents"""
    c = z - z.mean(0)
    var = torch.relu(1 - torch.sqrt(c.var(0) + 1e-4)).mean()
    C = (c.T @ c) / (len(z) - 1)
    return var, (C - torch.diag(torch.diag(C))).pow(2).sum() / z.shape[1]


def rank(z):
    """effective rank of the variances: exp(entropy of the squared singular values)"""
    s = np.linalg.svd(z - z.mean(0), compute_uv=False) ** 2
    p = s / s.sum()
    return float(np.exp(-(p * np.log(p + 1e-12)).sum()))


def path(arm, seed):
    return hp.share_dir() / f"hexa_jepa_{arm}_s{seed}.pt"


def train(job):
    arm, seed, a, threads = job
    torch.set_num_threads(threads); torch.manual_seed(seed); g = np.random.default_rng(seed); hp.AUG_STRONG = True
    with np.load(hp.share_dir() / a["data"]) as z:
        F, P, H = z["fov"], z["per"], torch.from_numpy(z["head"]); I, J, U, new = z["i"], z["j"], z["u"], z["new"]
    groups = (np.flatnonzero(new), np.flatnonzero(~new)); blind = arm.endswith("blind")
    E, Q = encoder(), Predictor(); T = copy.deepcopy(E).requires_grad_(False)
    opt = torch.optim.AdamW([*E.parameters(), *Q.parameters()], lr=a["lr"], weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, a["lr"], total_steps=a["steps"])
    look = lambda net, k: net.latent(*hp.augment(torch.from_numpy(F[k]), torch.from_numpy(P[k]), g), H[k])
    log, t0 = [], time.time()
    for s in range(a["steps"]):
        b = np.concatenate([q[g.integers(0, len(q), a["batch"] // 2)] for q in groups]); u = torch.from_numpy(U[b])
        z = look(E, I[b])
        with torch.no_grad():
            y = look(T, J[b])
        d = (Q(z, torch.zeros_like(u) if blind else u) - y).pow(2).mean(); var, cov = spread(z)
        loss = d + a["var_w"] * var + 0.04 * cov
        opt.zero_grad(); loss.backward(); opt.step(); sched.step()
        tau = 0.9995 - (0.9995 - 0.996) * 0.5 * (1 + math.cos(math.pi * s / a["steps"]))
        with torch.no_grad():
            for p, q in zip(T.parameters(), E.parameters()):
                p.lerp_(q, 1 - tau)
        if (s + 1) % a["log"] == 0 or s + 1 == a["steps"]:
            log.append({"step": s + 1, "next": round(d.item(), 4), "var": round(var.item(), 4), "cov": round(cov.item(), 4), "rank": round(rank(z.detach().numpy()), 1), "minutes": round((time.time() - t0) / 60, 1)})
            print(arm, seed, json.dumps(log[-1]), flush=True)
    torch.save({"teacher": T.state_dict(), "student": E.state_dict(), "predictor": Q.state_dict(), "arm": arm, "seed": seed, "args": a}, path(arm, seed))
    return {"stage": "jepa", "tag": f"{arm}_s{seed}", "arm": arm, "seed": seed, "args": a, "log": log, "minutes": round((time.time() - t0) / 60, 1)}


def arrived(name, minutes=90):
    """the share may still be copying the file (first start 2027-01-02: EOFError): wait until every array can be read"""
    for k in range(minutes * 2):
        try:
            with np.load(hp.share_dir() / name) as z:
                return [z[n].shape for n in z.files]
        except Exception as e:
            print("waiting for", name, type(e).__name__, flush=True) if k % 4 == 0 else None
            time.sleep(30)
    raise SystemExit(f"{name} did not arrive")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--data", default="jepa63_u48.npz"); ap.add_argument("--arms", default="J1,J1blind"); ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--steps", type=int, default=8000); ap.add_argument("--batch", type=int, default=256); ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--var-w", type=float, default=1.0); ap.add_argument("--log", type=int, default=250)
    ap.add_argument("--workers", type=int, default=2); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    jobs = [(arm, int(s)) for s in a.seeds.split(",") for arm in a.arms.split(",")]; par = min(len(jobs), a.workers)
    args = {k: getattr(a, k) for k in ("data", "steps", "batch", "lr", "var_w", "log")}
    print("data", arrived(a.data), flush=True)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with get_context("spawn").Pool(par) as p:
        for row in p.imap_unordered(train, [(*j, args, max(1, a.workers // par)) for j in jobs]):
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
