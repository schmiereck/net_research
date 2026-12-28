"""Policy server: stored NetResearch nets answer gaze steps for a program in another Python (e.g. the MuJoCo
simulator of the robot project, which has no torch). Used by rdf_thalamus_sml/src/pc_cvnn/netresearch_live_loop.py.

    python scripts/policy_server.py --port 6071

Protocol (multiprocessing.connection, bytes only, so the two sides need not share numpy versions): every message
is a JSON header followed by one raw byte block per array named in the header ("arrays": [[name, dtype, shape]]).
Requests:
    {"op": "load", "task": ..., "model": ..., "ckpt": ..., "seed": ...}       -> {"ok": true}
    {"op": "cue", "arrays": [["refs", "uint8", [G, n, 3, 16, 16]]]}        G cue steps with the goal pictures
    {"op": "step", "arrays": [["views", "uint8", [n, 3, 32, 32]]]}         -> arrays [["steps", "int64", [n, 2]]]
    {"op": "load_sleep", "case": "robot_eye_<device>", "seed": ..., "draw": ..., "source": ..., "pred_tag": ...,
     "holdout": true, "loop": 0}                                            -> {"ok": true, "row": ..., "loop2a": ...}
        stage 2b of Phase F (PLAN_TRAINER): the net of a latent sleep episode (latent_sleep.episode, W + S after
        the last night) for the gaze calibration <device>; source "base" = the base net without adaptation,
        "oracle" = the device applied to the true step. Recomputed here (deterministic up to thread order), so no
        hooked net has to be pickled. With loop > 0 also the closed loop of stage 2a on that many stored images
        (latent_loop.py) for the same net, as a cross-check offline vs live.
    {"op": "eye_step", "arrays": [["views", "uint8", [n, 3, 16, 16]], (oracle: ["true", "int64", [n, 2]])]}
        -> arrays [["cmd", "int64", [n, 2]], ["move", "int64", [n, 2]]]: the command and the gaze move it causes
        through the device as a plant (latent_loop.plant)
    {"op": "load_arm", "plan": <path of arm_plan_s<seed>.pt>}                   -> {"ok": true}
        Phase F at the arm, R2 (netresearch/arm_plan.py): wake net, latent world model, success and value heads
    {"op": "arm_act", "kind": "wake" | "look<d>" | "random", "arrays": [["views", "uint8", [n, 3, 16, 16]]]}
        -> arrays [["act", "int64", [n]]]: 0 = stay, 1..8 = 1.5 cm towards k * 45 degrees (table plane)
    {"op": "arm_cells", "arrays": [["views", "uint8", [n, 3, 16, 16]]]}  (plan with the robot_handcell encoder)
        -> arrays [["cells", "int64", [n, 2]]]: the hand's fovea cell (col, row; 16 = out of view) as the frozen net
        reads it (ProveNet coupling K-A (b), PLAN_TRAINER section 10)
    {"op": "hexa_load", "encoder": "v4_aug", "mem": "mem_v4" | null, "cip_encoder": "v13" | null}  -> {"ok": true}
        encoder names may carry the seed: "v18c@1" = v18c seed 1 (default seed 0)
        HexaPush (PLAN_TRAINER section 10): our perception encoder (hexa_percept) and optionally the GRU memory planner
        (hexa_memory); resets the memory; cip_encoder: a second encoder used only for op hexa_cip (its pusher head),
        so the code stays with "encoder"
    {"op": "hexa_code", "arrays": [["fov", "uint8", [n, 3, 48, 48]], ["per", "uint8", [n, 3, 16, 16]],
     ["head", "float32", [n, 2]], ["task", "int64", [n]]]}  -> arrays [["code", "int64", [n]]]
        the readable 12-bit code v0 (netresearch/hexa_code.py) per frame; port word = code | (safety_bits << 12)
    {"op": "hexa_home_code", arrays as hexa_code}                                  -> arrays [["code", "int64", [n]]]
        the 12-bit homing code h0 (netresearch/hexa_home.py, goal A = task % 2) per frame, same encoder; home phase only
    {"op": "hexa_percept", arrays as hexa_code}  -> arrays [["pos", "float32", [n, 6, 2]], ["vis", "float32", [n, 6]]]
        the raw percept of the "encoder" (Reader.percept): positions in the robot frame (m; cans red, green, blue,
        yellow, goals A, B) and visibility probabilities; for a memory layer between encoder and FSM (task unused).
        Encoders with the range head (v16 on) add ["dist_cls", "float32", [n, 6]] (distance robot centre -> object
        from distance bins), ["dist_geo", "float32", [n, 6]] (from the foot elevation and the camera geometry),
        ["any_p", "float32", [n, 12]] (a game can of any colour in bearing bin b) and ["any_d", "float32", [n, 12]]
        (its distance); head "any_bins_deg" = bin centres relative to the camera axis (add pan for the body frame)
        hexa_load with "bearing": "<tag>@<seed>" | <path> (default null = off) adds ["bear_deg", "float32", [n, 6]] and
        ["bear_sd_deg", "float32", [n, 6]]: bearing from the robot centre (deg, left positive) and its standard
        deviation from the separate bearing head (netresearch/hexa_bearing.py); pos, vis and E3a do not change
    {"op": "hexa_cip", arrays as hexa_code}          -> {"ok": true, "thr": <recommended threshold>}, arrays [["p", "float32", [n, 4]]]
        the pusher head (encoders from v13 on): probability that can k (red, green, blue, yellow) is in the pusher;
        {"ok": false} if the loaded encoder has no such head
        nets with the evenly spread fovea (evC@0) also need ["rgb", "uint8", [n, H, W, 3]], the camera picture as it comes from
        the robot; the server cuts it as in training ({"ok": false} without it). Their answer also has "thr_color": [4 floats],
        the threshold per colour; "thr" is then the largest of them, for clients that know only one
    {"op": "hexa_reset"}                                                              -> {"ok": true}  new episode
    {"op": "hexa_gru_act", "arrays": [fov [1,...], per, head, task [1], ["prev", "int64", [1]]]}
        -> arrays [["act", "int64", [1]]]: our GRU memory + look2 planner (stateful over the episode; prev = the
        action EXECUTED after the previous frame, 13 at the episode start); the caller applies the safety shield
    {"op": "hexa_load", ..., "e3a": "h1" | "b1" | "b1_unanchored" | null, "e3a_weights": <path> | null,
     "e3a_yaw_var_scale": null, "e3a_goal_gate": null}
        optional E3a space memory (HexaPush SPEC 0.3 section 7.2, netresearch/hexa_e3a.py) on the "encoder":
        h1 = E3aH1 (learned pose + explicit can map; weights default share e3a_h2_<encoder>_s0.pt, fallback
        e3a_h1_<encoder>_s1.pt; only trained for v17t and home starts; e3a_yaw_var_scale default 1.5),
        b1 = E3aB1 home prior, b1_unanchored = E3aB1 with 12 yaw hypotheses
        e3a_goal_gate: null = off (as before) or {"near": 0.6, "far": 1.0, "n_exit": null, "sd_exit": 0.5}: a goal
        sighting closer than near is not taken when the current pose puts that goal farther than far and the other
        goal closer (netresearch.hexa_e3a.GoalGate; vis masked for the whole E3a)
    {"op": "hexa_e3a_reset", "yaw0": 0.0}                                             -> {"ok": true}
        new episode; yaw0 = start yaw (0 when the robot starts facing goal B, i.e. tasks with target goal A; pi else)
        optional "pose": [x m, y m, yaw rad] given from outside (e.g. after FAILED), "cov": [sd x m, sd y m, sd yaw rad]
        (default 0.10, 0.10, 15 deg), "cans": [4] of [x, y] table frame or null (only with pose): E3aBridge (h1: E3aB1
        at the pose for 15 steps, E3aH1 restarted with yaw0 = the given yaw blended in over 20 steps; can map dropped,
        given cans enter as just seen). The pose is the pose at the next frame. -> {"ok": true, "pose": [x, y, yaw]}
        (a server without this would ignore pose). Without "pose" exactly as before.
    {"op": "hexa_e3a_step", "arrays": [fov [1,...], per [1,...], head [1,2] (commanded pan, tilt deg),
     ["prev", "int64", [1]] (action EXECUTED after the previous frame, 13 at the episode start),
     optional ["cycles", "float32", [1]] (its gait cycles, default 1)]}
        -> {"ok": true, "pose_valid": bool}, arrays E3aState: pose_xy_yaw [3], cov_pose [3,3], cans_body_xy [4,2],
        cov_cans_body [4,2,2], cans_world_xy [4,2], cov_cans_world [4,2,2], can_conf [4], can_age_steps [4] (int32),
        goals_body_xy [2,2] (world frame raw_goal_b_plus_x, NaN for unknown cans); stateful over the episode
    {"op": "quit"}
The steps follow scripts/finds_loop_eval.py exactly: cue steps with a blank image and the picture of goal k, then
every view with a blank picture and the kept state; the answer is decode_step of the step output.
"""
import argparse
import json
import sys
from multiprocessing.connection import Listener
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from netresearch.tasks.registry import TASKS  # noqa: E402
from netresearch.tasks.servo import decode_step  # noqa: E402
from netresearch.train import load_checkpoint, run_sequence  # noqa: E402


def recv(conn):
    head = json.loads(conn.recv_bytes().decode())
    arrays = {}
    for name, dtype, shape in head.get("arrays", []):
        arrays[name] = np.frombuffer(conn.recv_bytes(), dtype=dtype).reshape(shape)
    return head, arrays


def send(conn, head, arrays=None):
    arrays = arrays or {}
    head = dict(head, arrays=[[k, str(v.dtype), list(v.shape)] for k, v in arrays.items()])
    conn.send_bytes(json.dumps(head).encode())
    for v in arrays.values():
        conn.send_bytes(np.ascontiguousarray(v).tobytes())


CELLS_NET = None
CODE_NET = None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=6071)
    ap.add_argument("--cells-net", default=None, help="K1 at the arm: writer net for op arm_cells")
    ap.add_argument("--code-net", default=None, help="K2 at the arm: encoder writing the free B-bit code (op arm_code)")
    a = ap.parse_args()
    global CELLS_NET, CODE_NET
    CELLS_NET, CODE_NET = a.cells_net, a.code_net
    torch.set_num_threads(2)
    model, task, state, eye, arm, arm_rng = None, None, None, None, None, None
    hexa = None
    with Listener(("127.0.0.1", a.port), authkey=b"netresearch-live") as lst:
        print(f"policy server on port {a.port}", flush=True)
        with lst.accept() as conn:
            while True:
                head, arr = recv(conn)
                op = head["op"]
                if op == "quit":
                    send(conn, {"ok": True})
                    break
                if op == "load":
                    task = TASKS[head["task"]]()
                    model = load_checkpoint(head["model"], head.get("ckpt") or head["task"], int(head["seed"]))
                    if model is None:
                        send(conn, {"ok": False, "error": "no checkpoint"})
                        continue
                    model.eval()
                    state = None
                    send(conn, {"ok": True, "stateful": bool(model.stateful)})
                elif op == "cue":
                    refs = torch.tensor(arr["refs"].astype(np.float32) / 255.0)          # [G, n, 3, 16, 16]
                    n = refs.shape[1]
                    blank = torch.zeros(1, n, 3, 32, 32)
                    st = None
                    with torch.no_grad():
                        for k in range(refs.shape[0]):
                            _, st = run_sequence(model, blank, state=st if model.stateful else None, ref=refs[k:k + 1])
                    state = st if model.stateful else None
                    send(conn, {"ok": True})
                elif op == "step":
                    x = torch.tensor(arr["views"].astype(np.float32) / 255.0)[None]       # [1, n, 3, 32, 32]
                    with torch.no_grad():
                        lg, st = run_sequence(model, x, state=state, ref=torch.zeros(1, x.shape[1], 3, 16, 16))
                    state = st if model.stateful else None
                    steps = np.asarray(decode_step(lg[0][:, task.spec.out_slice].numpy(), task.spec), np.int64)
                    send(conn, {"ok": True}, {"steps": steps})
                elif op == "load_sleep":
                    import os
                    from netresearch import latent_loop as ll
                    from netresearch import latent_sleep as ls
                    from netresearch.adapt import CASES, spec_of
                    if head.get("label_map_tag") is not None:
                        os.environ["NETRESEARCH_LABEL_MAP_TAG"] = head["label_map_tag"]
                        ls._completer.clear()
                    case, src = head["case"], head["source"]
                    device = case.split("robot_eye_")[-1]
                    base = CASES[case][0]
                    eye = {"device": device, "spec": spec_of(base), "plant": ll.plant(device), "source": src}
                    info = {"ok": True}
                    if src == "oracle":
                        eye["net"] = None
                    elif src == "base":
                        eye["net"] = ls.net(head.get("model", "layer_s"), base, int(head["seed"]))
                    else:
                        keep = {}
                        row = ls.episode(case, int(head["seed"]), int(head["draw"]), head.get("model", "layer_s"),
                                         sources=[src], pred_tag=head.get("pred_tag", ""),
                                         holdout=bool(head.get("holdout", True)), keep_nets=keep)
                        eye["net"] = keep[src]
                        info["row"] = row[src]
                    if head.get("loop") and eye["net"] is not None:
                        info["loop2a"] = ll.run(ll.net_policy(eye["net"], eye["spec"]), device, int(head["loop"]))
                    model = None
                    send(conn, info)
                elif op == "eye_step":
                    from netresearch import latent_loop as ll
                    from netresearch.tasks.servo import DEVICES
                    if eye["net"] is None:
                        t = arr["true"]
                        cx, cy = DEVICES[eye["device"]](t[:, 0], t[:, 1])
                        cmd = np.stack([ll.wrap(cx), ll.wrap(cy)], -1)
                    else:
                        cmd = np.asarray(ll.net_policy(eye["net"], eye["spec"])(np.asarray(arr["views"])), np.int64)
                    move = eye["plant"][cmd[:, 0] + 8, cmd[:, 1] + 8]
                    send(conn, {"ok": True}, {"cmd": cmd.astype(np.int64), "move": move.astype(np.int64)})
                elif op == "load_arm":
                    from netresearch.arm_plan import Planner
                    arm = Planner(head["plan"])
                    if CELLS_NET:                           # K1 at the arm: a writer net writes the hand cell
                        from netresearch.train import load_checkpoint
                        arm.cells_net = load_checkpoint("layer_s", "robot_handcell", 0, path=CELLS_NET).eval()
                    arm_rng = np.random.default_rng(int(head.get("seed", 0)))
                    send(conn, {"ok": True})
                elif op == "arm_cells":                     # ProveNet K-A (b): hand cell read by the net
                    send(conn, {"ok": True}, {"cells": np.asarray(arm.cells(np.asarray(arr["views"])), np.int64)})
                elif op == "arm_code":                      # K2 at the arm: the free code our encoder writes
                    if not hasattr(arm, "code_net"):
                        from netresearch.train import load_checkpoint
                        arm.code_bits = int(torch.load(CODE_NET, map_location="cpu", weights_only=True)["bits"])
                        arm.code_net = load_checkpoint("layer_s", "robot_handcell", 0, path=CODE_NET).eval()
                    from netresearch.arm_code import codes_of
                    send(conn, {"ok": True}, {"code": np.asarray(codes_of(arm.code_net, np.asarray(arr["views"]),
                                                                          arm.code_bits), np.int64)})
                elif op == "arm_act":
                    act = arm.act(np.asarray(arr["views"]), head["kind"], arm_rng)
                    send(conn, {"ok": True}, {"act": np.asarray(act, np.int64)})
                elif op == "hexa_load":
                    from netresearch.hexa_code import Reader
                    hexa = {"reader": Reader(head["encoder"]), "planner": None}
                    hexa["cip_reader"] = Reader(head["cip_encoder"]) if head.get("cip_encoder") else hexa["reader"]
                    if head.get("e3a"):
                        from netresearch.hexa_e3a import E3aServer
                        hexa["e3a"] = E3aServer(hexa["reader"], head["encoder"], head["e3a"], head.get("e3a_weights"),
                                                head.get("e3a_yaw_var_scale"), head.get("e3a_goal_gate"))
                    if head.get("bearing"):
                        hexa["reader"].load_bearing(head["bearing"], head["encoder"])
                    if head.get("mem"):
                        from netresearch.hexa_memory import MemPlanner
                        hexa["planner"] = MemPlanner(head["mem"])
                    send(conn, {"ok": True})
                elif op in ("hexa_code", "hexa_home_code"):
                    from netresearch.hexa_home import code_h0
                    rd, out = hexa["reader"], []
                    for i in range(len(arr["task"])):
                        o = {"fovea_rgb": np.ascontiguousarray(arr["fov"][i]), "periph_rgb": np.ascontiguousarray(arr["per"][i]),
                             "head_pan_deg": float(arr["head"][i, 0]), "head_tilt_deg": float(arr["head"][i, 1]),
                             "task_id": int(arr["task"][i])}
                        out.append(rd(o) if op == "hexa_code" else code_h0(*rd.percept(o), int(arr["task"][i]) % 2))
                    send(conn, {"ok": True}, {"code": np.asarray(out, np.int64)})
                elif op == "hexa_percept":
                    rd, P, V = hexa["reader"], [], []
                    for i in range(len(arr["task"])):
                        o = {"fovea_rgb": np.ascontiguousarray(arr["fov"][i]), "periph_rgb": np.ascontiguousarray(arr["per"][i]),
                             "head_pan_deg": float(arr["head"][i, 0]), "head_tilt_deg": float(arr["head"][i, 1])}
                        p, v = rd.percept(o)
                        P.append(p)
                        V.append(v)
                    out = {"pos": np.asarray(P, np.float32).reshape(-1, 6, 2), "vis": np.asarray(V, np.float32).reshape(-1, 6)}
                    info = {"ok": True}
                    if rd.Rg is not None:           # range head (v16 on): extra arrays, pos / vis unchanged
                        from netresearch.hexa_percept import AB_C
                        _, _, R = rd.rng(arr["fov"], arr["per"], arr["head"])
                        out.update({k: R[k].astype(np.float32) for k in ("dist_cls", "dist_geo", "any_p", "any_d")})
                        info["any_bins_deg"] = [float(x) for x in AB_C]
                    if rd.Bh is not None:           # bearing head (opt-in at hexa_load)
                        bd, bs = rd.bearing(arr["fov"], arr["per"], arr["head"])
                        out.update({"bear_deg": bd.astype(np.float32), "bear_sd_deg": bs.astype(np.float32)})
                    send(conn, info, out)
                elif op == "hexa_cip":
                    rd = hexa["cip_reader"]
                    if rd.C is None:
                        send(conn, {"ok": False, "error": "encoder has no pusher head"})
                    elif rd.even and "rgb" not in arr:
                        send(conn, {"ok": False, "error": "this pusher net needs the camera picture (array rgb)"})
                    else:
                        out = []
                        for i in range(len(arr["task"])):
                            o = {"fovea_rgb": np.ascontiguousarray(arr["fov"][i]), "periph_rgb": np.ascontiguousarray(arr["per"][i]),
                                 "head_pan_deg": float(arr["head"][i, 0]), "head_tilt_deg": float(arr["head"][i, 1])}
                            if rd.even:
                                o["rgb"] = np.asarray(arr["rgb"][i])
                            out.append(rd.cip(o))
                        tc = rd.cip_thr_color
                        send(conn, {"ok": True, "thr": rd.cip_thr} if tc is None else {"ok": True, "thr": max(tc), "thr_color": list(tc)}, {"p": np.asarray(out, np.float32).reshape(-1, 4)})
                elif op == "hexa_reset":
                    if hexa["planner"] is not None:
                        hexa["planner"].reset()
                    send(conn, {"ok": True})
                elif op == "hexa_e3a_reset":
                    if not hexa or not hexa.get("e3a"):
                        send(conn, {"ok": False, "error": "no e3a loaded (hexa_load with e3a)"})
                    else:
                        pose, cans = head.get("pose"), head.get("cans")
                        try:
                            hexa["e3a"].reset(float(head.get("yaw0", 0.0)),
                                              None if pose is None else [float(v) for v in pose],
                                              None if head.get("cov") is None else [float(v) for v in head["cov"]],
                                              None if cans is None else [None if c is None else [float(v) for v in c]
                                                                         for c in cans])
                        except ValueError as ex:
                            send(conn, {"ok": False, "error": str(ex)})
                        else:
                            send(conn, {"ok": True} if pose is None else {"ok": True, "pose": [float(v) for v in pose]})
                elif op == "hexa_e3a_step":
                    if not hexa or not hexa.get("e3a"):
                        send(conn, {"ok": False, "error": "no e3a loaded (hexa_load with e3a)"})
                    else:
                        cyc = float(arr["cycles"][0]) if "cycles" in arr else 1.0
                        s = hexa["e3a"].step(np.ascontiguousarray(arr["fov"][0]), np.ascontiguousarray(arr["per"][0]),
                                             arr["head"][0], int(arr["prev"][0]), cyc)
                        send(conn, {"ok": True, "pose_valid": bool(s["pose_valid"])},
                             {k: np.asarray(v) for k, v in s.items() if k != "pose_valid"})
                elif op == "hexa_gru_act":
                    pl = hexa["planner"]
                    o = {"fovea_rgb": np.ascontiguousarray(arr["fov"][0]), "periph_rgb": np.ascontiguousarray(arr["per"][0]),
                         "head_pan_deg": float(arr["head"][0, 0]), "head_tilt_deg": float(arr["head"][0, 1])}
                    pl.observe(o, int(arr["prev"][0]))
                    send(conn, {"ok": True}, {"act": np.asarray([pl.plan(int(arr["task"][0]) // 2, 2)], np.int64)})
                else:
                    send(conn, {"ok": False, "error": f"unknown op {op}"})


if __name__ == "__main__":
    sys.exit(main())
