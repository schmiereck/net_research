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
    fsmgt:<file.npz> the same machine fed with code v0 from the simulation's truth (control, yardstick only)
    fsm:<file.npz>   a state machine as DATA (ProveNet export): arrays next_state [n_states, 65536] and
                     action [n_states, 65536] (uint), initial state 0; no foreign code is executed
    table:<file.csv> a stateless table code,action for code = 0..65535 (K2 format)
    gru              our learned memory + look2 planner (hexa_memory, needs --mem-tag)
    babble           random actions as in the data
    pol:<tag>        a learned GRU policy on the port word (netresearch.hexa_policy, results/hexa_policy/<tag>.npz)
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


# Pusher thresholds per colour (red, green, blue, yellow) of nets that need others than 0.5, fixed on series vd16 with at most
# 0.5 % false steps (LOGBUCH 2026-12-28, results/hexa_even_bg.json)
CIP_THR = {"evC@0": (0.817, 0.747, 0.893, 0.883)}


class Reader:
    """Our perception -> code v0 for one observation."""

    def __init__(self, encoder_tag, seed=0, pan_map="live"):
        """encoder_tag may carry the seed as "<tag>@<seed>" (e.g. "v18c@1", policy_server hexa_load); it wins over seed.
        pan_map (camera-frame encoders v18+ only): "live" = the head pan in obs / head is the COMMANDED pan and the
        head turns less (real robot, and sim_s1_v7 since HexaPush d43759d: gain 0.60-0.68), mapped to the actual pan
        with hp.pan_actual; "sim" = the head turns 1:1 as commanded (older sims, e.g. sim_s1 v4-v6)."""
        if "@" in str(encoder_tag):
            encoder_tag, seed = encoder_tag.split("@")[0], int(encoder_tag.split("@")[1])
        ck = torch.load(hp.enc_path(encoder_tag, seed), map_location="cpu")
        self.E = hp.Encoder()
        self.E.load_state_dict(ck["state_dict"])
        self.E.eval()
        self.even = ck.get("fov_key") == "fovea_u48"   # evenly spread fovea: cut from the camera picture (obs["rgb"])
        self.cip_thr_color = CIP_THR.get(f"{encoder_tag}@{seed}")
        assert pan_map in ("live", "sim")
        self.pan_map = pan_map
        self.C, self.cip_thr = None, None     # pusher head (encoders from v13 on), kept apart in the checkpoint
        if "cip_head" in ck:
            self.C = torch.nn.Linear(hp.LAT, 4)
            self.C.load_state_dict(ck["cip_head"])
            self.C.eval()
            self.cip_thr = float(ck.get("cip_thr", 0.5))
        self.Bh = None                        # bearing head, only after load_bearing
        self.Rg = None                        # range head (encoders from v16 on), also kept apart
        if "rng_head" in ck:
            self.Rg = hp.RangeHead()
            self.Rg.load_state_dict(ck["rng_head"])
            self.Rg.eval()

    def rng(self, fov, per, head):
        """Batch [n,...] numpy -> (pos, vis, dict dist_cls [n,6], dist_geo [n,6], any_p [n,NAB], any_d [n,NAB]); the
        dict is None without the range head."""
        if self.Rg is None:
            return None
        return hp.rng_predict(self.E, self.Rg, fov, per, self.head(head))

    def load_bearing(self, tag, name=None):
        """Optional bearing head (netresearch/hexa_bearing.py, "<tag>@<seed>" or a .pt path); pos, vis, latent and all
        other heads stay as they are. name = this encoder as "<tag>@<seed>": refuses a head made for another encoder."""
        from .hexa_bearing import load_head
        self.Bh, enc = load_head(tag)
        if name is not None and (str(name).split("@") + ["0"])[:2] != (enc.split("@") + ["0"])[:2]:
            raise ValueError(f"bearing head {tag} belongs to {enc}, not {name}")

    def bearing(self, fov, per, head):
        """Batch [n,...] numpy -> (bearing [n,6], sd [n,6]) in deg from the robot centre, left positive; None without
        the head. Only meaningful where vis reports the object."""
        if self.Bh is None:
            return None
        from .hexa_bearing import predict
        return predict(self.E, self.Bh, fov, per, self.head(head))

    def head(self, head):
        """[n,2] (pan, tilt) as given -> what the encoder expects (actual pan for camera-frame encoders, live)."""
        head = np.asarray(head, np.float32)
        return hp.live_head(head) if self.E.cam_frame and self.pan_map == "live" else head

    @torch.no_grad()
    def cip(self, obs):
        """-> p [4]: probability that can k (red, green, blue, yellow) is in the pusher; None without the head."""
        if self.C is None:
            return None
        head = torch.from_numpy(self.head([[obs["head_pan_deg"], obs["head_tilt_deg"]]]))
        fov = obs["fovea_rgb"]
        if self.even:
            if obs.get("rgb") is None:
                raise ValueError("this net needs the camera picture (rgb), not the warped fovea")
            from .hexa_res import fovea
            fov = fovea(np.asarray(obs["rgb"]), 48, even=True)
        h, _, _ = self.E(torch.from_numpy(fov[None]), torch.from_numpy(obs["periph_rgb"][None]), head)
        return torch.sigmoid(self.C(h))[0].numpy()

    @torch.no_grad()
    def percept(self, obs):
        """-> pos [6,2] robot frame (cans 0..3, goals 4..5), vis [6] probabilities."""
        if self.even:
            raise ValueError("nets with the evenly spread fovea are served as cip_encoder only")
        head = torch.from_numpy(self.head([[obs["head_pan_deg"], obs["head_tilt_deg"]]]))
        _, pos, vl = self.E(torch.from_numpy(obs["fovea_rgb"][None]), torch.from_numpy(obs["periph_rgb"][None]), head)
        return pos[0].numpy(), torch.sigmoid(vl[0]).numpy()

    def __call__(self, obs):
        pos, vis = self.percept(obs)
        task = int(obs["task_id"])
        return code_v0(pos, vis, float(obs["head_pan_deg"]), task // 2, task % 2)


def gt_percept(sim):
    """pos [6,2], vis [6] from the simulation's truth (geometric field of view, no occlusion)."""
    x, y, yaw = sim.robot_pose()
    pose = np.array([x, y, yaw])
    pos = np.zeros((6, 2))
    pos[:4] = hp.to_robot(sim.cans_xyz()[:, :2], pose)
    pos[4:] = hp.to_robot(sim.gt()["gt_goals_xy"], pose)
    vis = np.array([hp.in_view(pos[k], sim.pan, sim.tilt, 0.0, 0.11 if k < 4 else 0.15) for k in range(6)], float)
    return pos, vis


def gt_code(sim, obs):
    """Control only (yardstick): code v0 from the simulation's truth instead of our perception."""
    x, y, yaw = sim.robot_pose()
    pose = np.array([x, y, yaw])
    pos = np.zeros((6, 2))
    pos[:4] = hp.to_robot(sim.cans_xyz()[:, :2], pose)
    pos[4:] = hp.to_robot(sim.gt()["gt_goals_xy"], pose)
    vis = np.array([hp.in_view(pos[k], sim.pan, sim.tilt, 0.0, 0.11 if k < 4 else 0.15) for k in range(6)], float)
    task = int(obs["task_id"])
    return code_v0(pos, vis, float(obs["head_pan_deg"]), task // 2, task % 2)


class FSM:
    def __init__(self, path):
        d = np.load(path)
        self.next, self.act = d["next_state"], d["action"]
        assert self.next.shape == self.act.shape and self.next.shape[1] == 65536
        # optional (ProveNet home_h4, HexaPush 4de54d8): how long to hold a locomotion action, in amount_unit_cycles
        self.amount = d["amount"] if "amount" in d.files else None
        self.unit = float(d["amount_unit_cycles"]) if "amount_unit_cycles" in d.files else 1.0
        self.cycles = 1.0
        self.reset()

    def reset(self):
        self.s = 0

    def step(self, word):
        a = int(self.act[self.s, word])
        self.cycles = 1.0 if self.amount is None else float(self.amount[self.s, word]) * self.unit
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
            sim = HexaPushSim(SimConfig(max_steps=a.steps, spec=a.spec), seed=a.scene_seed * 100_000 + e)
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
            elif player.startswith("pol:"):        # learned GRU policy on the port word (hexa_policy, L1)
                from .hexa_policy import load_policy
                pol = load_policy(player.split(":", 1)[1])
                pol.reset()
                choose = lambda s, o, w, pol=pol, state=state: pol.step(w, state["prev"])  # noqa: E731
            else:
                kind, path = player.split(":", 1)
                ctl = FSM(path) if kind in ("fsm", "fsmgt") else Table(path)
                ctl.reset()
                choose = lambda s, o, w, ctl=ctl: ctl.step(w)  # noqa: E731

            gtcode = player.startswith("fsmgt:")

            def pol(s, o, choose=choose, state=state, e=e, gtcode=gtcode):
                code = gt_code(s, o) if gtcode else reader(o)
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
            rel = hp.to_robot(ep["gt_cans_xy"][0, tc], ep["gt_robot_xy_yaw"][0])
            v0 = hp.in_view(rel, *ep["gt_head_pan_tilt_deg"][0], 0.0, 0.11)
            rows.append({"hit": hit, "end": bool(cip[-1]) and not cip[0], "reason": reason, "vis0": bool(v0)})
        L = np.array(log, np.int64)
        res[player] = {"hit_rate": round(hits / a.episodes, 3), "n": a.episodes,
                       "in_pusher_at_end": round(float(np.mean([r["end"] for r in rows])), 3),
                       "wrong_can_in_goal": sum(r["reason"] == "wrong_can_in_goal" for r in rows),
                       "success": sum(r["reason"] == "success" for r in rows),
                       "codes_distinct": int(len(np.unique(L[:, 2]))),
                       "target_visible_share": round(float((L[:, 2] & 1).mean()), 3),
                       "hit_rate_vis0": round(float(np.mean([r["hit"] for r in rows if r["vis0"]])), 3),
                       "hit_rate_hidden0": round(float(np.mean([r["hit"] for r in rows if not r["vis0"]])), 3),
                       "n_vis0": sum(r["vis0"] for r in rows)}
        logs[player.replace(":", "_").replace("/", "_").replace("\\", "_")] = L
        print(player, json.dumps(res[player]), flush=True)
    row = {"kind": "code_v0_eval", "sim": a.spec, "encoder": a.encoder, "mem_tag": a.mem_tag,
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
    ap.add_argument("--spec", default="sim_s1_v5", choices=["sim_s1_v4", "sim_s1_v5"])  # HexaPush sim version
    a = ap.parse_args()
    evaluate(a)


if __name__ == "__main__":
    main()
