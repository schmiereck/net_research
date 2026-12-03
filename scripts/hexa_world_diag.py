import sys, numpy as np, torch, collections
sys.path.insert(0, r"C:/Users/thomas/Projekte/NetResearch")
sys.path.insert(0, r"C:\Users\thomas\Projekte\HexaPush")
from netresearch import hexa_world as hw, hexa_percept as hp
from sim.hexapush_sim import HexaPushSim, SimConfig
from sim.safety_detector import apply_safety_shield_v1
torch.set_num_threads(2)
pl = hw.Planner("short")
acts = collections.Counter(); rows = []
for e in range(16):
    sim = HexaPushSim(SimConfig(max_steps=40), seed=7 * 100_000 + e)
    obs = sim.reset(e % 8); k = (e % 8) // 2
    for t in range(40):
        z = pl.latent(obs)
        with torch.no_grad():
            s = torch.sigmoid(pl.S(z))[0, k].item(); v = pl.V(z)[0, k].item()
        a = pl.act(obs, 2); acts[a] += 1
        rel = sim.to_robot(sim.cans_xyz()[k, :2])
        rows.append((e, t, a, round(s, 2), round(v, 2), round(float(np.hypot(*rel)), 2), round(float(np.degrees(np.arctan2(rel[1], rel[0]))))))
        obs, done, _ = sim.step(apply_safety_shield_v1(a, obs["safety_bits"]))
        if done: break
    sim.close()
print("actions", sorted(acts.items()))
for r in rows[:40]: print(r)
r = np.array([x[3:] for x in rows], float)
print("corr V vs dist", np.corrcoef(r[:, 1], r[:, 2])[0, 1], "V mean", r[:, 1].mean(), "V range", r[:, 1].min(), r[:, 1].max())
