"""Round trip of the policy_server E3a ops (hexa_load e3a=h1, hexa_e3a_reset, hexa_e3a_step) on one live episode,
compared with netresearch.hexa_e3a.E3aServer in this process.

  python scripts/hexa_e3a_server_check.py [--stamp 1797450691] [--kind h1]
  python scripts/hexa_e3a_server_check.py --stamp 1798037678 --encoder v18c@1 --weights <share>/e3a_h8all_v18c@1_s1.pt \
      --reset-at 105      (mid-run hexa_e3a_reset with the overhead pose, E3aBridge)
"""
import argparse, subprocess, sys, time
from multiprocessing.connection import Client
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from policy_server import recv, send  # noqa: E402
import hexa_overhead_export as ex  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--stamp", default="1797450691")
ap.add_argument("--kind", default="h1")
ap.add_argument("--port", type=int, default=6077)
ap.add_argument("--encoder", default="v17t")
ap.add_argument("--weights", default=None)
ap.add_argument("--reset-at", type=int, default=-1)
a = ap.parse_args()
e = np.load(next(ex.EP.glob(f"live_fsm_*_{a.stamp}.npz")))
srv = subprocess.Popen([sys.executable, str(ROOT / "scripts" / "policy_server.py"), "--port", str(a.port)])
try:
    for _ in range(60):
        try:
            c = Client(("127.0.0.1", a.port), authkey=b"netresearch-live")
            break
        except OSError:
            time.sleep(1)
    send(c, {"op": "hexa_load", "encoder": a.encoder, "e3a": a.kind, "e3a_weights": a.weights}); print(recv(c)[0])
    send(c, {"op": "hexa_e3a_reset", "yaw0": 0.0}); print(recv(c)[0])
    from netresearch.hexa_code import Reader
    from netresearch.hexa_e3a import E3aServer
    loc = E3aServer(Reader(a.encoder), a.encoder, a.kind, a.weights)
    head = np.stack([e["head_pan_deg"], e["head_tilt_deg"]], -1).astype(np.float32)
    dmax = 0.0
    for t in range(len(e["action_id"])):
        if t == a.reset_at:
            pose = [float(v) for v in e["gt_robot_xy_yaw"][t]]
            cans = [[float(v) for v in e["gt_cans_xy"][t, k]] if e["gt_cans_valid"][t, k] and k != 3 else None
                    for k in range(4)]                       # can 3 left unknown on purpose
            send(c, {"op": "hexa_e3a_reset", "cans": cans}); print("cans without pose:", recv(c)[0])
            send(c, {"op": "hexa_e3a_reset", "yaw0": 0.0, "pose": pose, "cans": cans})
            print("reset", t, pose, recv(c)[0])
            loc.reset(0.0, pose, None, cans)
        prev = int(e["action_id"][t - 1]) if t else 13
        cyc = float(e["amount_cycles"][t - 1]) if t else 1.0
        send(c, {"op": "hexa_e3a_step"}, {"fov": e["fovea_rgb"][t:t + 1], "per": e["periph_rgb"][t:t + 1],
                                          "head": head[t:t + 1], "prev": np.array([prev], np.int64),
                                          "cycles": np.array([cyc], np.float32)})
        h, s = recv(c)
        r = loc.step(e["fovea_rgb"][t], e["periph_rgb"][t], head[t], prev, cyc)
        for k in ("pose_xy_yaw", "cov_pose", "cans_world_xy", "cans_body_xy", "goals_body_xy"):
            dmax = max(dmax, float(np.nanmax(np.abs(np.nan_to_num(s[k]) - np.nan_to_num(r[k])))))
    g = e["gt_robot_xy_yaw"][-1]
    print(f"steps {len(e['action_id'])} max diff server vs local {dmax:.2e}; last pose {np.round(s['pose_xy_yaw'], 3)} "
          f"gt {np.round(g, 3)}; keys {sorted(s)}")
    send(c, {"op": "quit"})
finally:
    time.sleep(1)
    srv.kill()
