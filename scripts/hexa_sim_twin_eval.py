"""Compare an encoder on live frames and their sim twins (scripts/hexa_sim_twin.py -> sim_twin_v1.npz): per object
recall, median position error, signed bearing and distance error on real / look / plain (series s2-s9, cans without s5,
goals without frames at the side edge of the view).

    python scripts/hexa_sim_twin_eval.py v8live
    python scripts/hexa_sim_twin_eval.py v8live sim_twin_v6scan.npz     (variants of hexa_sim_twin.py --scan)
"""
import sys, numpy as np, torch
sys.path.insert(0, '.')
from netresearch.hexa_percept import Encoder, enc_path, share_dir
tag = sys.argv[1] if len(sys.argv) > 1 else 'v8live'
d = dict(np.load(share_dir() / (sys.argv[2] if len(sys.argv) > 2 else 'sim_twin_v1.npz')))
E = Encoder(); E.load_state_dict(torch.load(enc_path(tag, 0), map_location='cpu')['state_dict']); E.eval()
def rd(f, p):
    with torch.no_grad():
        out = [E(torch.from_numpy(f[i:i+512]), torch.from_numpy(p[i:i+512]), torch.from_numpy(d['head'][i:i+512])) for i in range(0, len(f), 512)]
    return np.concatenate([o[1].numpy() for o in out]), np.concatenate([torch.sigmoid(o[2]).numpy() for o in out])
SETS = [('real', '')] + ([(str(v), f'_{i}') for i, v in enumerate(d['variants'])] if 'variants' in d else [('look', '_look'), ('plain', '_plain')])
R = {k: rd(d['fov' + s], d['per' + s]) for k, s in SETS}
ser = d['series']; good = np.isin(ser, ['s2','s3','s4','s5','s6','s7','s8','s9'])
names = ['red','green','blue','yellow','A','B']
for o in range(6):
    k = good & d['m'][:, o] & d['vis'][:, o] & ~d['edge'][:, o]
    if o < 4: k &= ~np.isin(ser, ['s5'])
    line = f'{names[o]:6} n={k.sum():4}'
    for nm, (pos, vis) in R.items():
        rec = (vis[k, o] > .5).mean()
        sv = k & (vis[:, o] > .5)
        pe = np.median(np.linalg.norm(pos[sv, o] - d['pos'][sv, o], axis=-1)) * 100 if sv.sum() > 3 else np.nan
        tb = np.degrees(np.arctan2(d['pos'][sv, o, 1], d['pos'][sv, o, 0])); rb = np.degrees(np.arctan2(pos[sv, o, 1], pos[sv, o, 0]))
        be = np.median((rb - tb + 180) % 360 - 180) if sv.sum() > 3 else np.nan
        de = np.median(np.linalg.norm(pos[sv, o], axis=-1) - np.linalg.norm(d['pos'][sv, o], axis=-1)) * 100 if sv.sum() > 3 else np.nan
        line += f' | {nm}: rec {rec:.2f} pos {pe:5.1f}cm bear {be:+5.1f} dist {de:+5.1f}'
    print(line)
# false alarms (not in view, labelled)
for o in (4, 5):
    k = good & d['m'][:, o] & ~d['vis'][:, o] & ~d['edge'][:, o]
    print(names[o], 'FA', {nm: round(float((v[k, o] > .5).mean()), 3) for nm, (p, v) in R.items()})
