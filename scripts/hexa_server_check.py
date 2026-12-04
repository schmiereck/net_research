import sys, json, subprocess, time, numpy as np
from multiprocessing.connection import Client
sys.path.insert(0, r"C:/Users/thomas/Projekte/NetResearch/scripts")
from policy_server import recv, send
srv = subprocess.Popen([r"C:/Users/thomas/Projekte/NetResearch/.venv/Scripts/python.exe", r"C:/Users/thomas/Projekte/NetResearch/scripts/policy_server.py", "--port", "6075"])
time.sleep(25)
c = Client(("127.0.0.1", 6075), authkey=b"netresearch-live")
send(c, {"op": "hexa_load", "encoder": "v4_aug", "mem": "mem_v4"}); print(recv(c)[0])
d = np.load(r"C:/Users/thomas/Projekte/HexaPush/data/calib/real_arena_goals_360_1796303579.npz")
n = len(d["labels"])
head = np.stack([d["head_pan_deg"], d["head_tilt_deg"]], -1).astype(np.float32)
for task in (0, 1):   # task 0: can 0 (red) -> goal A; task 1: can 0 -> goal B
    send(c, {"op": "hexa_code"}, {"fov": d["fovea_rgb"], "per": d["periph_rgb"], "head": head, "task": np.full(n, task, np.int64)})
    h, a = recv(c)
    for lab, code in zip(d["labels"], a["code"]):
        print(task, lab, f"{code:012b}", "can_vis", code & 1, "goal_vis", (code >> 7) & 1)
send(c, {"op": "hexa_reset"}); recv(c)
send(c, {"op": "hexa_gru_act"}, {"fov": d["fovea_rgb"][:1], "per": d["periph_rgb"][:1], "head": head[:1], "task": np.zeros(1, np.int64), "prev": np.array([13])})
print("gru act", recv(c)[1]["act"])
send(c, {"op": "quit"}); recv(c); srv.wait()
