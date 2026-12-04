"""Near-field check of HexaPush encoders (LOGBUCH 2026-12-04, v5near forecast).

(a) sim: last 200 episodes of s1_expert_v5, visible cans 0-0.3 m from the body front: median position error.
(b) real: ProveNet live run 6 (HexaPush/data/episodes/live_fsm/..._1796391128.npz), steps 26-59 with the red can in
    the pusher (user-confirmed): share of frames with vis > 0.5 and with code sector 3 or 4 (ahead).
    python scripts/hexa_near_check.py v4head_aug v5near_aug
"""
import glob
import math
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from netresearch import hexa_percept as hp  # noqa: E402
from netresearch.hexa_code import sector8  # noqa: E402

RUN6 = r"C:/Users/thomas/Projekte/HexaPush/data/episodes/live_fsm/live_fsm_live_task0_1796391128.npz"
torch.set_num_threads(4)
files = sorted(glob.glob(str(hp.share_dir() / "s1_expert_v5" / "*.npz")))[-200:]
for tag in sys.argv[1:]:
    E = hp.Encoder()
    E.load_state_dict(torch.load(hp.enc_path(tag, 0), map_location="cpu")["state_dict"])
    E.eval()
    err = []
    with torch.no_grad():
        for f in files:
            d = hp.load_one(f)
            _, pos, _ = E(torch.from_numpy(d["fov"]), torch.from_numpy(d["per"]), torch.from_numpy(d["head"]))
            for c in range(4):
                m = d["vis"][:, c] > 0.5
                r = np.hypot(*d["pos"][:, c].T) - 0.085
                m &= r < 0.3
                if m.any():
                    err += list(np.linalg.norm(pos[:, c].numpy()[m] - d["pos"][m, c], axis=1))
        r6 = np.load(RUN6)
        sl = slice(26, 60)
        head = np.stack([r6["head_pan_deg"], r6["head_tilt_deg"]], -1).astype(np.float32)
        _, pos, vl = E(torch.from_numpy(r6["fovea_rgb"][sl]), torch.from_numpy(r6["periph_rgb"][sl]),
                       torch.from_numpy(head[sl]))
    v = torch.sigmoid(vl[:, 0]).numpy()
    sec = np.array([sector8(math.degrees(math.atan2(p[1], p[0]))) for p in pos[:, 0].numpy()])
    print(f"{tag}: (a) sim near 0-0.3 m median {100 * np.median(err):.1f} cm (n={len(err)}); "
          f"(b) run 6 in-pusher n={len(v)} vis>0.5 {np.mean(v > 0.5):.2f}, "
          f"sector 3/4 {np.mean((v > 0.5) & np.isin(sec, (3, 4))):.2f}, sectors {np.bincount(sec[v > 0.5], minlength=8)}")
