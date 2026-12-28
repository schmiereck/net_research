"""policy_server with evC@0 as cip_encoder: same p as the offline scoring on real pictures, refusal without the camera picture,
old pusher net v17s unchanged (recorded p). Scores only.   python scripts/hexa_cip_even_server_check.py"""
import glob, io, subprocess, sys, time
from multiprocessing.connection import Client
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from policy_server import recv, send  # noqa: E402


def main():
    import hexa_cip_even as CE
    s, port = 1798400048, 6079
    ref = CE.probs("evC@0", (s,), 1)[s]
    z = np.load(next(CE.U.EP.glob(f"live_fsm_live_*_{s}.npz")), allow_pickle=True)
    with np.load(glob.glob(str(CE.S.LV.RAW / f"*_{s}.npz"))[0]) as q:
        J, o, st = q["jpeg"], q["offsets"], q["step"]
    srv = subprocess.Popen([sys.executable, str(ROOT / "scripts" / "policy_server.py"), "--port", str(port)])
    try:
        for _ in range(60):
            try:
                c = Client(("127.0.0.1", port), authkey=b"netresearch-live")
                break
            except OSError:
                time.sleep(1)
        ask = lambda h, a=None: (send(c, h, a) if a else send(c, h), recv(c))[1]
        idx = list(range(0, len(st), 5))
        head = np.stack([z["head_pan_deg"], z["head_tilt_deg"]], -1).astype(np.float32)
        A = lambda i: {"fov": z["fovea_rgb"][st[i]][None], "per": z["periph_rgb"][st[i]][None], "head": head[st[i]][None], "task": np.zeros(1, np.int64)}
        print(ask({"op": "hexa_load", "encoder": "v18c@1", "mem": None, "cip_encoder": "evC@0"})[0])
        print("without rgb:", ask({"op": "hexa_cip"}, A(0))[0])
        d, t0 = [], time.time()
        for i in idx:
            rgb = np.asarray(Image.open(io.BytesIO(J[o[i]:o[i + 1]].tobytes())).convert("RGB"))
            h, a = ask({"op": "hexa_cip"}, {**A(i), "rgb": rgb[None]})
            p = a["p"][0]
            d.append(np.abs(np.where((p >= .5) & (p < np.array(h["thr_color"])), .4999, p) - ref[st[i]]).max())
        print(h, "steps", len(idx), "largest difference to the scoring", float(np.max(d)), "ms per call", round(1000 * (time.time() - t0) / len(idx), 1))
        print(ask({"op": "hexa_load", "encoder": "v18c@1", "mem": None, "cip_encoder": "v17s"})[0])
        r = z["learned_cip_p"]
        q = [(ask({"op": "hexa_cip"}, A(i)), r[st[i]]) for i in idx if np.isfinite(r[st[i]]).all()]
        print("v17s:", q[0][0][0], "steps", len(q), "largest difference to the recording", float(max(np.abs(x[1]["p"][0] - y).max() for x, y in q)))
        ask({"op": "quit"})
    finally:
        srv.terminate()


if __name__ == "__main__":
    main()
