"""E3a noise model v3 for the State-Env: v2 nominal (pose / yaw already match live) with the can sighting noise refitted
so that the State-Env reproduces the LIVE can-map metrics (results/e3a_map_metrics_live.json, scripts/hexa_e3a_map_metrics.py),
measured with the same code (HexaPush tools/measure_e3a_foreign_noise.measure_state_env, ppo_b policy, 240 steps, 32 ep).

Grid over the polar sighting noise (range sd, bearing sd, bearing outlier share); loss = sum of squared log ratios
State/live over the foreign-can targets. Writes e3a_noise_v3.json (profiles nominal, stress = v2 stress with the same
can noise) to --json.

    python scripts/hexa_e3a_noise_v3.py --live results/e3a_map_metrics_live.json --out results/e3a_noise_v3_fit.jsonl
"""
import argparse, dataclasses, itertools, json, math, sys
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from netresearch.hexa_rl import hexapush, noise_params, rl_dir  # noqa: E402

TARGETS = [("err_body_in_view_m", "med"), ("err_body_in_view_m", "p90"), ("err_body_m", "med"), ("err_body_m", "p90"),
           ("ghost_body_gt25cm_rate", None), ("jump_body_gt10cm_rate", None)]


def val(block, k, q):
    return block[k][q] if q else block[k]


def run(job):
    over, policy, eps = job
    hexapush()
    from tools.measure_e3a_foreign_noise import measure_state_env
    p = dataclasses.replace(noise_params("nominal"), **over)
    return over, measure_state_env(rl_dir() / f"{policy}.pt", p, n_episodes=eps)


def loss(res, live):
    return sum(math.log(max(val(res["foreign"], k, q), 1e-4) / max(val(live["foreign"], k, q), 1e-4)) ** 2
               for k, q in TARGETS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", default="results/e3a_map_metrics_live.json")
    ap.add_argument("--policy", default="ppo_b")
    ap.add_argument("--episodes", type=int, default=32)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--range-sd", nargs="+", type=float, default=[0.034, 0.07, 0.11])
    ap.add_argument("--bearing-sd", nargs="+", type=float, default=[7.35, 13.0, 20.0])
    ap.add_argument("--outlier-p", nargs="+", type=float, default=[0.26, 0.45])
    ap.add_argument("--out", default="results/e3a_noise_v3_fit.jsonl")
    ap.add_argument("--json", default="", help="write the best candidate as noise JSON (nominal + stress)")
    a = ap.parse_args()
    live = json.load(open(a.live))
    jobs = [({"can_meas_range_sd_m": r, "can_meas_bearing_sd_deg": b, "can_meas_bearing_outlier_p": o}, a.policy, a.episodes)
            for r, b, o in itertools.product(a.range_sd, a.bearing_sd, a.outlier_p)]
    with get_context("spawn").Pool(a.workers) as pool:
        res = pool.map(run, jobs, chunksize=1)
    rows = []
    for over, r in res:
        row = {"over": over, "policy": a.policy, "loss": round(loss(r, live), 4),
               "foreign": {f"{k}{'_' + q if q else ''}": val(r["foreign"], k, q) for k, q in TARGETS},
               "yaw_p90": r["foreign"]["yaw_err_deg"]["p90"], "known_rate": r["foreign"]["known_rate"]}
        rows.append(row)
    rows.sort(key=lambda x: x["loss"])
    with open(a.out, "a") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    print("live", {f"{k}{'_' + q if q else ''}": val(live["foreign"], k, q) for k, q in TARGETS})
    for row in rows[:6]:
        print(row["loss"], row["over"], row["foreign"])
    if a.json:
        from netresearch.hexa_percept import share_dir
        v2 = json.load(open(share_dir() / "e3a_noise_v2.json"))
        out = json.loads(json.dumps(v2))
        for prof in ("nominal", "stress"):
            if prof in out:
                out[prof].update(rows[0]["over"])
        out["v3"] = {"fit": rows[0], "live": a.live, "note": "can sighting noise refitted to live E3a map metrics"}
        Path(a.json).write_text(json.dumps(out, indent=1))
        print("wrote", a.json)


if __name__ == "__main__":
    main()
