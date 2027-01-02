"""The simulation episodes of the encoder recipe v18c once more, with the fovea ALSO cut into evenly spread cells (u48),
for the encoder comparison r48 against u48 (LOGBUCH "Laufend", 2026-12-27).

HexaPush's own generator runs unchanged (commit, seeds and split over 14 processes as in 2026-12-11: gen_v7_expert /
gen_v7_babble); only the rendered picture is caught on its way into the retina. It is averaged to 320x240 like the live
picture and cut by hexa_res.fovea(even). Per episode one npz as before plus fovea_u48; both arms learn from THESE files, so
both see the same pictures even where the drive differs from the original (another CPU: some drives part after a while).
Reported: how many episodes repeat the original on the share (same drive; largest grey difference of the r48 fovea).

    python -m netresearch.jobs submit --module hexa_gen_even --workers 14 gen_even -- --hexapush 6b743bb
    python -m netresearch.hexa_gen_even run --set expert --episodes 14 --limit-seeds 2 --workers 2 --root <dir>   (test)

The episodes stay on the computing machine in <repo>/data/hexapush_even/<set>/ (about 8 GB)."""
import argparse
import json
import os
import shutil
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from . import hexa_percept as hp

SPLIT = 14                                           # processes of the original run: fixes seeds and episodes per seed
SETS = {"expert": dict(policy="gt_expert", episodes=6000, max_steps=80, seed=15, old="s1_v7_expert"),
        "babble": dict(policy="babble_head", episodes=10000, max_steps=40, seed=16, old="s1_v7_babble")}
# lying and toppling cans (HexaPush 692293e or later); no originals to compare with. "lie": (can_lying_p, can_topple_p)
LIE = {"expert_lie": dict(policy="gt_expert", episodes=6000, max_steps=80, seed=35, old="none", lie=(0.3, 0.05)),
       "babble_lie": dict(policy="babble_head", episodes=4000, max_steps=40, seed=36, old="none", lie=(0.3, 0.05)),
       "expert_lie_test": dict(policy="gt_expert", episodes=168, max_steps=80, seed=95, old="none", lie=(0.3, 0.05))}     # own seeds, never trained on

# pairs (2027-01-02, PLAN_YELLOW.md): two or three cans close together, most of them at a goal, the robot 25 to 85 cm away and looking at them.
# In the sets above a pair at a goal hardly ever comes (10 of 5318 cans in view), live the yellow can is missed just there.
LIE |= {"pairs": dict(policy="babble_head", episodes=10000, max_steps=24, seed=41, old="none", lie=(0.0, 0.0), pairs=True),
        "pairs_test": dict(policy="babble_head", episodes=280, max_steps=24, seed=97, old="none", lie=(0.0, 0.0), pairs=True)}        # own seeds, never trained on


def root():
    return hp.ROOT / "data" / "hexapush_even"


def pair_scene(g, cans):
    """-> cans [4, 2] and robot (x, y, yaw) in metres; cans = the places drawn by the simulator, kept for the cans left over"""
    lim = np.array([.75 - .042, .40 - .042])
    while True:
        c = np.array(cans, float); order = g.permutation(4)
        if g.random() < .7 and 3 not in order[:2]:                         # yellow belongs to 7 of 10 pairs at least
            order[np.flatnonzero(order == 3)[0]], order[0] = order[0], 3
        at_goal, s = g.random() < .6, g.choice([-1., 1.])
        p = np.array([s * (.75 - g.uniform(.045, .13)), g.uniform(-.11, .11)]) if at_goal else g.uniform([-.5, -.28], [.5, .28])
        n = 3 if g.random() < .2 else 2
        q = [p]
        for _ in range(n - 1):
            w = (np.pi / 2 * g.choice([-1, 1]) + g.uniform(-.6, .6)) if at_goal else g.uniform(-np.pi, np.pi)
            q.append(q[-1] + g.uniform(.079, .15) * np.array([np.cos(w), np.sin(w)]))
        q = np.array(q); mid = q.mean(0)
        a = (0 if s < 0 else np.pi) + g.uniform(-1, 1) if at_goal else g.uniform(-np.pi, np.pi)
        rob = mid + g.uniform(.25, .85) * np.array([np.cos(a), np.sin(a)])
        c[order[:n]] = q
        for k in order[n:]:                                                 # the others: where they were, or somewhere free
            if min(np.hypot(*(c[k] - rob)), *(np.hypot(*(c[k] - x)) for x in q)) < .2:
                c[k] = g.uniform(-lim, lim)
        d = np.hypot(*(c[:, None] - c[None]).transpose(2, 0, 1)) + np.eye(4)
        if d.min() >= .078 and (np.abs(c) <= lim).all() and np.abs(rob[0]) < .6 and np.abs(rob[1]) < .27 and np.hypot(*(c - rob).T).min() > .2:
            return c, (*rob, np.arctan2(*(mid - rob)[::-1]) + g.normal(0, .2))


def pairs_reset(H, seen, seed):
    """the simulator's own reset, then the cans and the robot are put as in pair_scene"""
    import mujoco
    first, g = H.HexaPushSim.reset, np.random.default_rng([seed, 2027])

    def reset(self, *a, **k):
        first(self, *a, **k)
        c, rob = pair_scene(g, self.cans_xyz()[:, :2])
        for i, q in enumerate(self.can_adr):
            self.data.qpos[q:q + 2] = c[i]
        for n, v in zip(("rx", "ry", "ryaw"), rob):
            self.data.qpos[self.j[n]] = v
        self.data.ctrl[:] = rob
        self.data.qvel[:] = 0
        mujoco.mj_forward(self.model, self.data)
        for _ in range(100):
            mujoco.mj_step(self.model, self.data)
        seen.clear()                                                        # the picture of the first reset does not count
        return self._observe(0)

    def ends(self):
        """cans standing in a goal are wanted here: only a can off the table or the time ends a drive"""
        self.in_goal = lambda: np.zeros((4, 2), bool)
        try:
            return last(self)
        finally:
            del self.in_goal
    last = H.HexaPushSim._termination
    H.HexaPushSim.reset, H.HexaPushSim._termination = reset, ends


def part(job):
    hx, name, i, n, out = job
    c = {**SETS, **LIE}[name]
    sys.path.insert(0, str(hx))
    from . import hexa_res as R
    import sim.generate as G
    import sim.hexapush_sim as H
    if "lie" in c:                                         # scenes otherwise as in v18c's data: no yellow corner (113b69e)
        rand = G.Randomization
        G.Randomization = lambda **k: rand(**{**k, "yellow_corner_p": 0.0})
    old, out = hp.share_dir() / c["old"], Path(out)
    ret, seen = H.extract_retina_v1, []

    def grab(img):
        seen.append(R.fovea(np.rint(img.reshape(240, 2, 320, 2, 3).mean((1, 3))).astype(np.uint8), 48, True))
        return ret(img)
    H.extract_retina_v1 = grab
    if c.get("pairs"):
        pairs_reset(H, seen, c["seed"] * 1000 + i)
    save, stat = np.savez_compressed, {"episodes": 0, "frames": 0, "same": 0, "same_moves": 0, "no_old": 0, "maxdiff": 0}

    def store(f, **ep):
        """called by the generator once per episode, with everything it recorded"""
        T = len(ep["action_id"])
        if len(seen) != T:
            raise RuntimeError(f"{f}: {len(seen)} pictures, {T} steps")
        p = old / Path(f).name
        if p.exists():
            with np.load(p) as z:
                mv = z["gt_robot_xy_yaw"].shape == ep["gt_robot_xy_yaw"].shape and np.allclose(z["gt_robot_xy_yaw"], ep["gt_robot_xy_yaw"], atol=1e-5)
                stat["same_moves"] += int(mv)
                if mv:
                    d = int(np.abs(z["fovea_rgb"].astype(int) - ep["fovea_rgb"]).max())
                    stat["same"] += int(d == 0)
                    stat["maxdiff"] = max(stat["maxdiff"], d)
        else:
            stat["no_old"] += 1
        ep["fovea_u48"] = np.stack(seen)
        seen.clear()
        stat["episodes"] += 1
        stat["frames"] += T
        tmp = Path(f).with_suffix(".tmp.npz")
        save(tmp, **ep)
        os.replace(tmp, f)
    G.np = type("NP", (), {"__getattr__": lambda s, k: store if k == "savez_compressed" else getattr(np, k)})()
    G._worker((c["seed"] * 1000 + i, n, c["policy"], str(out), c["max_steps"], True, "sim_s1_v6", "real", False, True, *c.get("lie", ())))
    return stat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", nargs="?", choices=["run"])
    ap.add_argument("--hexapush", default="", help="HexaPush commit (worker only); empty: HEXAPUSH_DIR as it is")
    ap.add_argument("--set", nargs="+", default=list(SETS), choices=[*SETS, *LIE])
    ap.add_argument("--episodes", type=int, default=0, help="test: only the first n episodes per process")
    ap.add_argument("--limit-seeds", type=int, default=SPLIT, help="test: only the first n of the 14 processes")
    ap.add_argument("--workers", type=int, default=14)
    ap.add_argument("--root", default="")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    from . import hexa_rl as RL
    if a.hexapush:
        from .hexa_remote import ensure_packages
        ensure_packages()
    head = RL.pin_hexapush(a.hexapush) if a.hexapush else "as is: " + str(RL.HEXAPUSH)
    base = Path(a.root) if a.root else root()
    base.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(base).free / 1e9
    if free < 25 and not a.episodes:
        raise SystemExit(f"only {free:.0f} GB free on {base}, 25 wanted")
    for name in a.set:
        t0, n = time.time(), {**SETS, **LIE}[name]["episodes"]
        out = base / name
        out.mkdir(parents=True, exist_ok=True)
        per = [n // SPLIT + (i < n % SPLIT) for i in range(SPLIT)]
        jobs = [(RL.HEXAPUSH, name, i, a.episodes or per[i], str(out)) for i in range(a.limit_seeds)]
        with Pool(a.workers) as p:
            st = p.map(part, jobs, chunksize=1)
        row = {"task": "gen_even", "set": name, "hexapush": head, "minutes": round((time.time() - t0) / 60, 1), "files": sum(1 for _ in out.glob("*.npz")),
               **{k: (max if k == "maxdiff" else sum)(s[k] for s in st) for k in st[0]}}
        print(json.dumps(row), flush=True)
        if a.out:
            with open(a.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
