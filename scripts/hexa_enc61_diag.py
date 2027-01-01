"""After the final evaluation of step 6.1 (no forecast): where do the new nets take green for another colour, are the
far-off yellow reports the same mistake, and how sure is the gain over v18c@1 (bootstrap over runs)?

    python scripts/hexa_enc61_diag.py --out results/hexa_enc61_diag.json
"""
import argparse, json
from pathlib import Path
import numpy as np
import torch
import hexa_enc61_judge as J
from hexa_enc61_judge import EB, N, S


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nets", nargs="+", default=["v18c@1", "e61G@0", "e61G@1", "e61G@2", "e61F@0", "e61F@1", "e61F@2"])
    ap.add_argument("--procs", type=int, default=2)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    torch.set_num_threads(3)
    D, _ = J.load("test", a.procs)
    r, ok, d, _ = N.classes(D["pos"], D["head"], D["know"], D["cip"])
    near, both = ok & (r >= .13) & (r < .27), ok & (r >= .13) & (r < .60)
    runs, rng, out, keep = np.unique(D["run"]), np.random.default_rng(0), {}, {}
    draws = rng.integers(0, len(runs), (5000, len(runs)))
    for n in a.nets:
        P = S.net(n, D)
        hit, pos = P["p"][:, :4] > 0, P["pos"][:, :4]
        q = (np.linalg.norm(pos[:, None] - D["pos"][:, :4, None], axis=-1) < .12) & hit[:, None] & (d > .25)     # [n, true can, reported colour]
        right = hit & ~q.any(-1)
        g = q[:, 1] & both[:, 1:2]
        per = {str(u): [int(g[D["run"] == u].any(-1).sum()), int(both[D["run"] == u, 1].sum())] for u in runs if g[D["run"] == u].any()}
        far = hit[:, 3] & D["know"][:, 3] & (np.linalg.norm(pos[:, 3] - D["pos"][:, 3], axis=-1) > .25)
        on = {c: int((far & (np.linalg.norm(pos[:, 3] - D["pos"][:, k], axis=-1) < .12) & D["know"][:, k]).sum()) for k, c in enumerate(N.COL[:3])}
        cnt = lambda m: np.array([[[(right & m)[D["run"] == u, k].sum(), m[D["run"] == u, k].sum()] for k in range(4)] for u in runs])
        keep[n] = {z: cnt(m)[draws].sum(1) for z, m in (("near", near), ("near+middle", both))}
        out[n] = {"green taken for": {c: int(g[:, k].sum()) for k, c in enumerate(N.COL)}, "per run [wrong, green seen]": per,
                  "yellow far off": int(far.sum()), "of them at the place of": on}
        if n != J.REF:
            out[n]["gain over v18c@1, mean of colours, points [2.5, 50, 97.5 %]"] = {
                z: [round(float(x), 1) for x in np.nanquantile(np.nanmean(100 * (keep[n][z][..., 0] / keep[n][z][..., 1] - keep[J.REF][z][..., 0] / keep[J.REF][z][..., 1]), -1), (.025, .5, .975))]
                for z in keep[n]}
        print(n, json.dumps(out[n]), flush=True)
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
