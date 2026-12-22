"""E3a noise model v5: v2 nominal + per-can map bias and sighting outliers split by target / foreign can
(HexaPush bbb0116 E3aNoiseParams *_target / *_foreign). Fitted with ppo_b in the State-Env against the LIVE phase-split
metrics (results/e3a_map_phase.json, phase 'free' = target can not in the pusher), same code as
scripts/hexa_e3a_map_phase.py. Writes the grid to --out and the best candidate as noise JSON to --json.

    python scripts/hexa_e3a_noise_v5.py --out results/e3a_noise_v5_fit.jsonl --json results/e3a_noise_v5.json
"""
import argparse, itertools, json, math, sys
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
from hexa_e3a_map_phase import state  # noqa: E402

TARGETS = [("target", "err_body_in_view_m", "med"), ("target", "err_body_in_view_m", "p90"), ("target", "err_body_m", "med"),
           ("foreign", "err_body_in_view_m", "med"), ("foreign", "err_body_in_view_m", "p90"),
           ("foreign", "err_body_m", "med"), ("foreign", "err_body_m", "p90"), ("foreign", "ghost_body_gt25cm_rate", None)]
GRID = {"can_bias_sd_m_target": [0.03, 0.06, 0.09], "can_meas_bearing_outlier_p_target": [0.26, 0.45],
        "can_bias_sd_m_foreign": [0.10, 0.14, 0.18], "can_bias_redraw_p": [0.0, 0.1], "can_clear_misses": [0, 6]}


def val(ph, who, k, q):
    b = ph[who][k]
    return b[q] if q else b


def loss(free, live_free):
    return sum(math.log(max(val(free, *t), 1e-4) / max(val(live_free, *t), 1e-4)) ** 2 for t in TARGETS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", default="results/e3a_map_phase.json")
    ap.add_argument("--base", default="", help="v2 noise JSON (default: share e3a_noise_v2.json)")
    ap.add_argument("--policy", default="ppo_b")
    ap.add_argument("--episodes", type=int, default=32)
    ap.add_argument("--workers", type=int, default=14)
    ap.add_argument("--out", default="results/e3a_noise_v5_fit.jsonl")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    from netresearch.hexa_percept import share_dir
    base = a.base or str(share_dir() / "e3a_noise_v2.json")
    live = json.load(open(a.live))["live"]["free"]
    keys = list(GRID)
    jobs = [(json.dumps(o), base, a.policy, a.episodes, 240, 0.5, 700, dict(o, can_bias_ar_rho=0.9))
            for o in (dict(zip(keys, v)) for v in itertools.product(*GRID.values()))]
    with get_context("spawn").Pool(a.workers) as pool:
        res = pool.map(state, jobs, chunksize=1)
    rows = []
    for name, pol, out in res:
        over = json.loads(name); over["can_bias_ar_rho"] = 0.9
        f = out["free"]
        rows.append({"over": over, "policy": pol, "loss": round(loss(f, live), 4), "delivered32": out["delivered"],
                     "free": {f"{w[:3]}_{k}{'_' + q if q else ''}": val(f, w, k, q) for w, k, q in TARGETS},
                     "push_share": out["push_share"]})
    rows.sort(key=lambda r: r["loss"])
    with open(a.out, "a") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    print("live", {f"{w[:3]}_{k}{'_' + q if q else ''}": val(live, w, k, q) for w, k, q in TARGETS})
    for r in rows[:8]:
        print(r["loss"], r["over"], r["free"], "del32", r["delivered32"])
    if a.json:
        v2 = json.load(open(base))
        out = json.loads(json.dumps(v2))
        for prof in ("nominal", "stress"):
            if prof in out:
                out[prof].update(rows[0]["over"])
        out["v5"] = {"fit": rows[0], "live": a.live, "note": "v2 + per-can bias / outliers split target vs foreign (HexaPush bbb0116), fit with ppo_b, phase free"}
        Path(a.json).write_text(json.dumps(out, indent=1))
        print("wrote", a.json)


if __name__ == "__main__":
    main()
