"""HexaPush homing (user idea 2026-12-04): after an episode the robot walks back by itself to a start pose between the
two goals, so episodes can run back to back. Agreed with ProveNet: code v0 stays unchanged; a separate 12-bit homing
code h0 is read only in the home phase.

Homing code h0 (read per frame from OUR perception, body frame, head pan folded in):
    bit 0       goal A visible (vis > 0.5); goal A = the task goal of the finished episode
    bits 1-3    goal A bearing, 8 sectors of 45 deg as in code v0 (sector8; ahead = boundary between 3 and 4)
    bits 4-5    goal A distance body centre -> goal centre: 0 < 0.40 m, 1 < 0.60, 2 < 0.90, 3 farther
                (arena half-length = 0.75 m, so at the midpoint both goals read 2)
    bit 6       goal B visible (the other goal)
    bits 7-9    goal B bearing (sector8)
    bits 10-11  goal B distance (bins as goal A)
Bits 1-5 are 0 when goal A is not visible, bits 7-11 when goal B is not visible.
Port word as in code v0: word = h0 | (safety_bits << 12).

Episode (sim_s1_v5, the same 80 scenes as hexa_code):
    1. capture phase: a code-v0 controller (default ProveNet fsm_v5b_scan30) with our encoder, --steps steps
       (stops early on success / wrong can in goal / can off table)
    2. release: 3 x BACKWARD (through the safety shield)
    3. home phase: the homing player for --home-steps gait cycles (STOP / LOOK count 1 each). A machine with an
       "amount" table (ProveNet home_h4) holds a locomotion action amount * amount_unit_cycles cycles without a new
       decision or shield check (as robot/live_fsm.py); the FSM ticks once per decision
With --start far the capture is skipped and the robot is put at a random far pose (|x| 0.40-0.62 m, |y| < 0.28 m,
any yaw, >= 0.18 m from every can).
Target pose: arena midpoint (0, 0), facing goal B. Score at the end: position error (cm), yaw error (deg), share within
10 cm and 15 deg, steps blocked by the shield.

Homing players:
    fsm:<file.npz>    a state machine as DATA on h0 from our encoder (ProveNet export, as in hexa_code)
    pol:<tag>         learned GRU homing policy (results/hexa_policy/<tag>.npz, hexa_policy --task home)
    fsmgt:<file.npz>  the same machine on h0 from the simulation's truth (control)
    oracle            go-to-pose with the TRUE pose (yardstick: what the gait allows); does not avoid cans, the
                      shield blocks it instead; its log carries h0 from the truth
    stop              does nothing (baseline: error right after the release)

    python -m netresearch.hexa_home eval --players oracle stop fsmgt:path.npz fsm:path.npz --encoder v5look_aug
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import torch

from .hexa_code import FSM, Reader, gt_percept, sector8
from .hexa_world import HEXAPUSH

ROOT = Path(__file__).resolve().parents[1]
BACKWARD, FORWARD, TURN_LEFT, TURN_RIGHT, STOP, LOOK_HOME = 2, 1, 3, 4, 0, 12
LOCOMOTION = range(1, 9)
TOL_CM, TOL_DEG = 10.0, 15.0


def dist_bin(d):
    return 0 if d < 0.40 else 1 if d < 0.60 else 2 if d < 0.90 else 3


def code_h0(pos, vis, target_goal):
    """pos [6,2] robot frame (goals at 4, 5), vis [6] -> int 0..4095."""
    c = 0
    for k, (g, sh) in enumerate(((4 + target_goal, 0), (4 + 1 - target_goal, 6))):
        if vis[g] > 0.5:
            x, y = pos[g]
            c |= (1 | sector8(math.degrees(math.atan2(y, x))) << 1 | dist_bin(math.hypot(x, y)) << 4) << sh
    return c


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def target_yaw(goals_xy, tg):
    gx, gy = goals_xy[1 - tg]
    return math.atan2(gy, gx)


def oracle(sim, tg):
    """Go-to-pose with the true pose: turn towards the midpoint, walk, then turn to face goal B."""
    x, y, yaw = sim.robot_pose()
    if sim.pan != 0.0:
        return LOOK_HOME
    d = math.hypot(x, y)
    if d > 0.04:
        e = wrap(math.atan2(-y, -x) - yaw)
        if abs(e) > math.radians(15) and abs(wrap(e - math.pi)) > math.radians(15):
            return TURN_LEFT if e > 0 else TURN_RIGHT
        return FORWARD if abs(e) < math.pi / 2 else BACKWARD
    e = wrap(target_yaw(sim.gt()["gt_goals_xy"], sim.target_goal) - yaw)
    if abs(e) > math.radians(7):
        return TURN_LEFT if e > 0 else TURN_RIGHT
    return STOP


def evaluate(a):
    torch.set_num_threads(a.threads)
    sys.path.append(str(HEXAPUSH))
    from sim.hexapush_sim import HexaPushSim, SimConfig
    from sim.safety_detector import apply_safety_shield_v1
    reader = Reader(a.encoder, a.seed)
    res, logs = {}, {}
    for player in a.players:
        rows, log = [], []
        for e in range(a.episodes):
            sim = HexaPushSim(SimConfig(max_steps=10_000, spec=a.spec), seed=a.scene_seed * 100_000 + e)
            task = e % 8
            obs = sim.reset(task)
            tg = task % 2
            if a.start == "far":    # no capture: put the robot at a far random pose (>= 0.18 m from every can)
                rng = np.random.default_rng(a.scene_seed * 1000 + e)
                cans = sim.cans_xyz()[:, :2]
                while True:
                    px, py = rng.choice([-1, 1]) * rng.uniform(0.40, 0.62), rng.uniform(-0.28, 0.28)
                    if np.min(np.hypot(cans[:, 0] - px, cans[:, 1] - py)) >= 0.18:
                        break
                sim.set_robot_pose(px, py, rng.uniform(-math.pi, math.pi))
                obs, _, _ = sim.step(STOP)
            else:
                cap = FSM(a.capture)
                for t in range(a.steps):
                    word = reader(obs) | (int(obs["safety_bits"]) << 12)
                    obs, done, reason = sim.step(apply_safety_shield_v1(cap.step(word), obs["safety_bits"]))
                    if done:
                        break
                for _ in range(3):
                    obs, _, _ = sim.step(apply_safety_shield_v1(BACKWARD, obs["safety_bits"]))
            ctl, pol, prev = None, None, 13
            if player.startswith("pol:"):        # learned L1 homing policy (netresearch.hexa_policy --task home)
                from .hexa_policy import load_policy
                kind, pol = "pol", load_policy(player[4:])
            elif ":" in player:
                kind, path = player.split(":", 1)
                ctl = FSM(path)
            x0, y0, _ = sim.robot_pose()
            blocked = 0
            used, t = 0, 0              # budget in gait cycles (ProveNet 2026-12-05): a held action costs its cycles
            while used < a.home_steps:
                if player in ("oracle", "stop"):   # log h0 from the truth: oracle traces = teacher data
                    code = code_h0(*gt_percept(sim), tg)
                    p = oracle(sim, tg) if player == "oracle" else STOP
                else:
                    pos, vis = gt_percept(sim) if kind == "fsmgt" else reader.percept(obs)
                    code = code_h0(pos, vis, tg)
                    word = code | (int(obs["safety_bits"]) << 12)
                    p = pol.step(word, prev) if pol is not None else ctl.step(word)
                x = apply_safety_shield_v1(p, obs["safety_bits"])
                blocked += x != p
                prev = x
                rx, ry, ryaw = sim.robot_pose()
                log.append((e, t, code, int(obs["safety_bits"]), p, x, round(rx * 1000), round(ry * 1000),
                            round(math.degrees(ryaw)), code_h0(*gt_percept(sim), tg)))
                hold = 1
                if ctl is not None and x == p and x in LOCOMOTION:   # amount: hold without a new decision / shield check
                    hold = ctl.cycles
                    assert hold == int(hold) and hold >= 1, f"fractional gait cycles not in the sim yet: {hold}"
                    hold = min(int(hold), a.home_steps - used)
                for _ in range(hold):
                    obs, _, _ = sim.step(x)
                used += hold
                t += 1
            rx, ry, ryaw = sim.robot_pose()
            perr = 100 * math.hypot(rx, ry)
            yerr = abs(math.degrees(wrap(target_yaw(sim.gt()["gt_goals_xy"], tg) - ryaw)))
            rows.append({"pos_cm": perr, "yaw_deg": yerr, "ok": perr <= TOL_CM and yerr <= TOL_DEG,
                         "start_cm": 100 * math.hypot(x0, y0), "blocked": blocked, "decisions": t})
            sim.close()
        P = np.array([r["pos_cm"] for r in rows])
        Y = np.array([r["yaw_deg"] for r in rows])
        res[player] = {"n": a.episodes, "ok_rate": round(float(np.mean([r["ok"] for r in rows])), 3),
                       "pos_cm_median": round(float(np.median(P)), 1), "pos_cm_p90": round(float(np.percentile(P, 90)), 1),
                       "yaw_deg_median": round(float(np.median(Y)), 1),
                       "start_cm_median": round(float(np.median([r["start_cm"] for r in rows])), 1),
                       "blocked_steps": int(sum(r["blocked"] for r in rows)),
                       "decisions_mean": round(float(np.mean([r["decisions"] for r in rows])), 1)}
        logs[player.replace(":", "_").replace("/", "_").replace("\\", "_")] = np.array(log, np.int64)
        print(player, json.dumps(res[player]), flush=True)
    row = {"kind": "home_h0_eval", "start": a.start, "sim": a.spec, "encoder": a.encoder, "capture": Path(a.capture).name,
           "steps": a.steps, "home_steps": a.home_steps, "budget": "gait_cycles", "scene_seed": a.scene_seed, "tol": [TOL_CM, TOL_DEG],
           "players": res}
    with Path(a.out).open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
    if a.log:
        np.savez_compressed(a.log, columns=np.array(["episode", "t", "code", "safety_bits", "proposed", "executed",
                                                     "x_mm", "y_mm", "yaw_deg", "gt_code"]), **logs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["eval"])
    ap.add_argument("--players", nargs="+", default=["oracle", "stop"])
    ap.add_argument("--capture", default=str(HEXAPUSH / "exports" / "hexapush_fsm_v5b_scan30.npz"))
    ap.add_argument("--encoder", default="v5look_aug")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--episodes", type=int, default=80)
    ap.add_argument("--steps", type=int, default=60)
    ap.add_argument("--home-steps", type=int, default=80)
    ap.add_argument("--scene-seed", type=int, default=7)
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--log", default=None)
    ap.add_argument("--out", default=str(ROOT / "results" / "hexa_home.jsonl"))
    ap.add_argument("--spec", default="sim_s1_v5", choices=["sim_s1_v4", "sim_s1_v5"])
    ap.add_argument("--start", default="episode", choices=["episode", "far"],
                    help="episode: capture + release; far: random pose 0.40-0.62 m along x from the midpoint")
    a = ap.parse_args()
    evaluate(a)


if __name__ == "__main__":
    main()
