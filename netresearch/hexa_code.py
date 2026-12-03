"""HexaPush: readable 12-bit code v0 (interim step, user 2026-12-03) and the A/B harness for memory modules.

The code is read per frame from OUR perception (the encoder's position and visibility heads), never from gt:
    bit 0       target can visible (vis > 0.5)
    bits 1-3    bearing of the target can relative to the body, 8 sectors of 45 deg, sector 0 = [-180, -135)
                (counter-clockwise; ahead is the boundary between sectors 3 and 4: 3 = slightly right, 4 = slightly left)
    bits 4-5    distance body front edge -> can centre: 0 < 0.15 m, 1 < 0.30, 2 < 0.60, 3 farther
    bit 6       another (non-target) visible can lies in the path: 0 < x - 0.085 < 0.35 m and |y| < 0.10 m
    bit 7       target goal visible
    bits 8-9    target goal bearing: 0 right (< -20 deg), 1 ahead-right, 2 ahead-left, 3 left (> +20 deg)
    bits 10-11  head pan: 0 centre (|pan| < 7.5), 1 left, 2 right, 3 at the limit (|pan| >= 60)
Bits 1-6 are 0 when the target can is not visible, bits 8-9 when the goal is not visible.
Port word for a controller (SPEC latent_port_v1): obs_u16 = code | (safety_bits << 12).

Controllers in the harness (same 80 scenes of sim_s1_v4 as the live checks, shield as on the robot):
    fsm:<file.npz>   a state machine as DATA (ProveNet export): arrays next_state [n_states, 65536] and
                     action [n_states, 65536] (uint), initial state 0; no foreign code is executed
    table:<file.csv> a stateless table code,action for code = 0..65535 (K2 format)
    gru              our learned memory + look2 planner (hexa_memory, needs --mem-tag)
    babble           random actions as in the data
Every step is logged (code, safety bits, proposed and executed action, gt can in pusher) to --log (npz) as data for
ProveNet (teacher traces for distillation).

    python -m netresearch.hexa_code eval --players babble gru fsm:path.npz --encoder v4_aug --mem-tag mem_v4
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import torch

from . import hexa_percept as hp
from .hexa_world import HEXAPUSH

ROOT = Path(__file__).resolve().parents[1]
FRONT = 0.085


def sector8(ang_deg):
    return int(((ang_deg + 180.0) // 45.0) % 8)


def code_v0(pos, vis, pan, target_can, target_goal):
    """pos [6,2] robot frame (cans 0..3, goals 4..5), vis [6] probabilities, pan deg -> int 0..4095."""
    c = 0
    tx, ty = pos[target_can]
    if vis[target_can] > 0.5:
        c |= 1
        c |= sector8(math.degrees(math.atan2(ty, tx))) << 1
        d = math.hypot(tx, ty) - FRONT
        c |= (0 if d < 0.15 else 1 if d < 0.30 else 2 if d < 0.60 else 3) << 4
        for k in range(4):
            if k != target_can and vis[k] > 0.5:
                x, y = pos[k]
                if 0 < x - FRONT < 0.35 and abs(y) < 0.10:
                    c |= 1 << 6
                    break
    g = 4 + target_goal
    if vis[g] > 0.5:
        c |= 1 << 7
        a = math.degrees(math.atan2(pos[g][1], pos[g][0]))
        c |= (0 if a < -20 else 1 if a < 0 else 2 if a <= 20 else 3) << 8
    p = 3 if abs(pan) >= 60 else 0 if abs(pan) < 7.5 else 1 if pan > 0 else 2
    return c | (p << 10)


class Reader:
    """Our perception -> code v0 for one observation."""

    def __init__(self, encoder_tag, seed=0):
        self.E = hp.Encoder()
        self.E.load_state_dict(torch.load(hp.enc_path(encoder_tag, seed), map_location="cpu")["state_dict"])
        self.E.eval()

    @torch.no_grad()
    def __call__(self, obs):
        head = torch.tensor([[obs["head_pan_deg"], obs["head_tilt_deg"]]], dtype=torch.float32)
        _, pos, vl = self.E(torch.from_numpy(obs["fovea_rgb"][None]), torch.from_numpy(obs["periph_rgb"][None]), head)
        task = int(obs["task_id"])
        return code_v0(pos[0].numpy(), torch.sigmoid(vl[0]).numpy(), float(obs["head_pan_deg"]), task // 2, task % 2)


class FSM:
    def __init__(self, path):
        d = np.load(path)
        self.next, self.act = d["next_state"], d["action"]
        assert self.next.shape == self.act.shape and self.next.shape[1] == 65536
        self.reset()

    def reset(self):
        self.s = 0

    def step(self, word):
        a = int(self.act[self.s, word])
        self.s = int(self.next[self.s, word])
        return a


class Table:
    def __init__(self, path):
        t = np.loadtxt(path, delimiter=",", skiprows=1, dtype=np.int64)
        self.act = np.zeros(65536, np.int64)
        self.act[t[:, 0]] = t[:, 1]

    def reset(self):
        pass

    def step(self, word):
        return int(self.act[word])


def evaluate(a):
    torch.set_num_threads(a.threads)
    sys.path.append(str(HEXAPUSH))
    from sim.generate import run_episode
    from sim.hexapush_sim import SIM_SPEC_VERSION, HexaPushSim, SimConfig
    from sim.policies import Babble
    from sim.safety_detector import apply_safety_shield_v1
    reader = Reader(a.encoder, a.seed)
    planner = None
    res, logs = {}, {}
    for player in a.players:
        hits, rows, log = 0, [], []
        for e in range(a.episodes):
            sim = HexaPushSim(SimConfig(max_steps=a.steps), seed=a.scene_seed * 100_000 + e)
            task = e % 8
            state = {"prev": 13, "t": 0}
            if player == "babble":
                bab = Babble(np.random.default_rng(e))
                choose = lambda s, o, w: bab(s, o)  # noqa: E731
            elif player == "gru":
                if planner is None:
                    from .hexa_memory import MemPlanner
                    planner = MemPlanner(a.mem_tag, a.seed)
                planner.reset()

                def choose(s, o, w):
                    planner.observe(o, state["prev"])
                    return planner.plan(int(o["task_id"]) // 2, 2)
            else:
                kind, path = player.split(":", 1)
                ctl = FSM(path) if kind == "fsm" else Table(path)
                ctl.reset()
                choose = lambda s, o, w, ctl=ctl: ctl.step(w)  # noqa: E731

            def pol(s, o, choose=choose, state=state, e=e):
                code = reader(o)
                word = code | (int(o["safety_bits"]) << 12)
                p = int(choose(s, o, word))
                x = apply_safety_shield_v1(p, o["safety_bits"])
                state["prev"] = x
                log.append((e, state["t"], code, int(o["safety_bits"]), p, x))
                state["t"] += 1
                return p
            ep, reason = run_episode(sim, pol, task_id=task)
            sim.close()
            tc = task // 2
            cip = ep["gt_can_in_pusher"][:, tc]
            hit = bool(cip[1:].any()) and not cip[0]
            hits += hit
            rows.append({"hit": hit, "reason": reason})
        L = np.array(log, np.int64)
        res[player] = {"hit_rate": round(hits / a.episodes, 3), "n": a.episodes,
                       "wrong_can_in_goal": sum(r["reason"] == "wrong_can_in_goal" for r in rows),
                       "success": sum(r["reason"] == "success" for r in rows),
                       "codes_distinct": int(len(np.unique(L[:, 2]))),
                       "target_visible_share": round(float((L[:, 2] & 1).mean()), 3)}
        logs[player.replace(":", "_").replace("/", "_").replace("\\", "_")] = L
        print(player, json.dumps(res[player]), flush=True)
    row = {"kind": "code_v0_eval", "sim": SIM_SPEC_VERSION, "encoder": a.encoder, "mem_tag": a.mem_tag,
           "steps": a.steps, "scene_seed": a.scene_seed, "players": res}
    with Path(a.out).open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
    if a.log:
        np.savez_compressed(a.log, columns=np.array(["episode", "t", "code", "safety_bits", "proposed", "executed"]),
                            **logs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["eval"])
    ap.add_argument("--players", nargs="+", default=["babble", "gru"])
    ap.add_argument("--encoder", default="v4_aug")
    ap.add_argument("--mem-tag", default="mem_v4")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--episodes", type=int, default=80)
    ap.add_argument("--steps", type=int, default=60)
    ap.add_argument("--scene-seed", type=int, default=7)
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--log", default=None)
    ap.add_argument("--out", default=str(ROOT / "results" / "hexa_code.jsonl"))
    a = ap.parse_args()
    evaluate(a)


if __name__ == "__main__":
    main()
