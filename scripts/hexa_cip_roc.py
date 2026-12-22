"""Diagnosis (2026-12-22): yellow cip head v17s, old vs retrained (temporal holdout >= 1797840622), recall at matched
stop-range false alarm (yellow 0.20-0.27 m ahead, not in pusher) and AUC in-pusher vs stop range."""
import sys, json, numpy as np, torch
sys.path.insert(0, "."); sys.path.insert(0, "scripts")
import hexa_overhead_export as ex
from hexa_cip_tune import fit, latents, load_frames
from netresearch import hexa_percept as hp
torch.set_num_threads(12)
D = load_frames()
te = np.array([int(u.split(":")[1]) >= 1797840622 for u in D["run"]])
Y = torch.from_numpy(D["cip"].astype(np.float32)); out = {}
ck = torch.load(hp.enc_path("v17s", 0), map_location="cpu")
E = hp.Encoder(); E.load_state_dict(ck["state_dict"]); E.eval()
C0 = torch.nn.Linear(hp.LAT, 4); C0.load_state_dict(ck["cip_head"])
H = latents(E, D)
for yw in (1.0, 4.0, 8.0):
    Wn = D["cip_m"].astype(np.float32)
    for k in (1, 3):
        r = np.linalg.norm(D["pos"][:, k], axis=-1)
        hard = ((D["safety"] >> 2) & 1 == 1) & D["cip_m"][:, k] & ~D["cip"][:, k] & (r > 0.22)
        Wn[:, k] *= np.where(D["cip"][:, k] | hard, yw, 1.0)
    C = fit(H[torch.from_numpy(~te)], Y[torch.from_numpy(~te)], torch.from_numpy(Wn)[torch.from_numpy(~te)], C0, 1e-3)
    heads = {"old": C0, f"new_yw{yw:g}": C} if yw == 1.0 else {f"new_yw{yw:g}": C}
    for nm, h in heads.items():
        with torch.no_grad(): p = torch.sigmoid(h(H)).numpy()
        k = 3; r = np.linalg.norm(D["pos"][:, k], axis=-1)
        pos = te & D["cip"][:, k] & D["cip_m"][:, k]
        neg = te & ~D["cip"][:, k] & D["cip_m"][:, k]
        stop = neg & (D["pos"][:, k, 0] > 0) & (r >= 0.20) & (r < 0.27)
        near = neg & (D["pos"][:, k, 0] > 0) & (r > 0.15) & (r < 0.40)
        res = {}
        for fa in (0.03, 0.067, 0.10, 0.15):
            thr = float(np.quantile(p[stop, k], 1 - fa))
            res[f"stopfa{fa}"] = {"thr": round(thr, 3), "rec": round(float((p[pos, k] >= thr).mean()), 3),
                                  "near_fa": round(float((p[near, k] >= thr).mean()), 3)}
        # AUC pos vs stop
        a = p[pos, k][:, None]; b = p[stop, k][None, :]
        res["auc_pos_vs_stop"] = round(float((a > b).mean() + 0.5 * (a == b).mean()), 3)
        out[nm] = res; print(nm, json.dumps(res), flush=True)
json.dump(out, open("results/hexa_cip_roc_y.json", "w"), indent=1)
