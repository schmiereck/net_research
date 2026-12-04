import sys, glob, numpy as np, torch, math
sys.path.insert(0, r"C:/Users/thomas/Projekte/NetResearch")
from netresearch import hexa_percept as hp
from netresearch.hexa_code import sector8
torch.set_num_threads(4)
E = hp.Encoder(); ENC = sys.argv[1] if len(sys.argv) > 1 else "v4_aug"
DATA = sys.argv[2] if len(sys.argv) > 2 else "s1_babble_v4"
E.load_state_dict(torch.load(hp.enc_path(ENC, 0), map_location="cpu")["state_dict"]); E.eval()
files = sorted(glob.glob(str(hp.share_dir() / DATA / "*.npz")))[-600:]   # held-out tail (test split when DATA is the encoder's last folder)
rows = []
with torch.no_grad():
    for f in files:
        d = hp.load_one(f)
        _, pos, vl = E(torch.from_numpy(d["fov"]), torch.from_numpy(d["per"]), torch.from_numpy(d["head"]))
        pos, vis = pos.numpy(), torch.sigmoid(vl).numpy()
        for t in range(len(d["act"])):
            for k in range(4):
                if d["vis"][t, k]:
                    gb = math.degrees(math.atan2(*d["pos"][t, k][::-1])); pb = math.degrees(math.atan2(*pos[t, k][::-1]))
                    rows.append((abs(d["head"][t, 0]), vis[t, k] > 0.5, sector8(gb) == sector8(pb), abs(((pb - gb) + 180) % 360 - 180)))
R = np.array(rows, float)
for lo, hi in ((0, 1), (1, 20), (20, 40), (40, 61)):
    m = (R[:, 0] >= lo) & (R[:, 0] < hi)
    s = m & (R[:, 1] > 0)
    print(f"|pan| {lo:2d}-{hi:2d}: n={int(m.sum()):6d} detected={R[m,1].mean():.2f} sector_ok={R[s,2].mean():.2f} bearing_err_median={np.median(R[s,3]):.1f} deg")
