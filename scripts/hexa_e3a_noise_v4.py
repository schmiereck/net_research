"""E3a noise model v4 for the State-Env: v2 nominal plus a persistent per-can world-map offset (HexaPush cecd2b5:
E3aNoiseParams.can_bias_sd_m / can_bias_ar_rho / can_bias_redraw_after / can_bias_redraw_p / can_clear_misses).

Stage 1 (grid): same metrics and loss as scripts/hexa_e3a_noise_v3.py (measure_state_env, ppo_b, 240 steps, 32 ep.)
against the live E3a can-map metrics. Stage 2 (--cands N): writes the N best candidates as noise JSON (nominal + stress,
stress = v2 stress + the same bias fields) to --cand-dir, for hexa_rl evals with HEXA_RL_NOISE=<abs path>.

    python scripts/hexa_e3a_noise_v4.py --out results/e3a_noise_v4_fit.jsonl --cands 3 --cand-dir <dir>
"""
import argparse, itertools, json, sys
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent))
from hexa_e3a_noise_v3 import TARGETS, loss, run, val  # noqa: E402

GRID = {"can_bias_sd_m": [0.06, 0.10, 0.14, 0.18], "can_bias_ar_rho": [0.7, 0.9, 0.98],
        "can_bias_redraw_p": [0.0, 0.1], "can_clear_misses": [0, 6]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", default="results/e3a_map_metrics_live.json")
    ap.add_argument("--policy", default="ppo_b")
    ap.add_argument("--episodes", type=int, default=32)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--out", default="results/e3a_noise_v4_fit.jsonl")
    ap.add_argument("--cands", type=int, default=0)
    ap.add_argument("--cand-dir", default="")
    a = ap.parse_args()
    live = json.load(open(a.live))
    keys = list(GRID)
    jobs = [(dict(zip(keys, v)), a.policy, a.episodes) for v in itertools.product(*GRID.values())]
    with get_context("spawn").Pool(a.workers) as pool:
        res = pool.map(run, jobs, chunksize=1)
    rows = []
    for over, r in res:
        rows.append({"over": over, "policy": a.policy, "loss": round(loss(r, live), 4),
                     "foreign": {f"{k}{'_' + q if q else ''}": val(r["foreign"], k, q) for k, q in TARGETS},
                     "yaw_p90": r["foreign"]["yaw_err_deg"]["p90"], "known_rate": r["foreign"]["known_rate"],
                     "known_flip_per_100": r["foreign"]["known_flip_per_100_can_steps"]})
    rows.sort(key=lambda x: x["loss"])
    with open(a.out, "a") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    print("live", {f"{k}{'_' + q if q else ''}": val(live["foreign"], k, q) for k, q in TARGETS},
          "known_flip", live["foreign"]["known_flip_per_100_can_steps"])
    for row in rows[:8]:
        print(row["loss"], row["over"], row["foreign"], "flip", row["known_flip_per_100"])
    if a.cands:
        from netresearch.hexa_percept import share_dir
        v2 = json.load(open(share_dir() / "e3a_noise_v2.json"))
        d = Path(a.cand_dir); d.mkdir(parents=True, exist_ok=True)
        for i, row in enumerate(rows[:a.cands]):
            out = json.loads(json.dumps(v2))
            for prof in ("nominal", "stress"):
                if prof in out:
                    out[prof].update(row["over"])
            out["v4"] = {"fit": row, "live": a.live, "note": "v2 + persistent per-can map bias (HexaPush cecd2b5)"}
            (d / f"v4_c{i}.json").write_text(json.dumps(out, indent=1))
            print("wrote", d / f"v4_c{i}.json")


if __name__ == "__main__":
    main()
