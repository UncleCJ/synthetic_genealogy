"""Research sketch (2026-12-29), unvalidated beyond the simulator: does the
7 cM rule (decisions.md) earn its keep? Segments shorter than that are used
as evidence and placed today; this asks what cutting them would change.

Vendors list from about 6 cM, so segments are detected from 6 and the cut
is applied in two places, separately: to the claims the copy model is
fitted on, and to the segments placed through it. Simulated families where
the truth is known (`simulate.ancestry`, six generations, so short segments
are plentiful): half the donor relatives anchor the model, the other half's
segments are held out and placed.

A false segment belongs to no grandparent, so every call on one is wrong.
That is what a length rule is meant to catch, and the simulator's false
rate (`--false-per-pair`) is the judgement call the answer turns on, so
sweep it.

  reach       of the real held-out segments, the share given a grandparent
  accuracy    of the calls on real segments, the share that are right
  precision   of all calls, the share right (calls on false segments counted)

Run from the repo root:
  uv run python3 experiments/short_segments.py --families 8
  uv run python3 experiments/short_segments.py --false-per-pair 5 --out runs.csv
"""
import argparse
import sys
import time

import numpy as np
import pandas as pd

from sg.genetics import copy_model as cm
from sg.genetics import simulate as sm

CUT = 7.0            # the decision's floor
LISTED = 6.0         # what a vendor lists from


def family(seed, siblings=3, depth=6, false_per_pair=2.0):
    """A simulation, its vendor-style segments, the siblings, and the
    relatives whose segments become claims (half of them)."""
    ped, via = sm.ancestry(depth=depth, siblings=siblings, relatives_per_couple=2)
    sim = sm.simulate(ped, seed=seed)
    sibs = [f"sib{i}" for i in range(1, siblings + 1)]
    segs = sm.detect(sim, sibs, seed=seed, matches=list(via), min_cm=LISTED,
                     false_cm=(LISTED, 10.0), false_per_pair=false_per_pair)
    known = {m: c for m, c in via.items() if m.endswith("_1")}
    return sim, segs, sibs, known


def models_for(segs, sim, sibs, known, seed, cut_claims):
    """One sibling copy model per sibling, fitted on the claims, with or
    without the segments under CUT among them."""
    claims = cm.claims_from_segments(segs[segs.cM >= CUT] if cut_claims else segs, known)
    joint = cm.SiblingCopyModel(sm.copy_labels(sim, sibs, seed=seed), depth=3).fit(
        claims, lengths_cm=sm.CHROM_CM)
    return {s: joint.for_sibling(s) for s in sibs}


def score(placed, sim):
    """Real segments: how many are called, and how many of those are right.
    False segments: how many are called at all."""
    p = placed[placed.parent.isin(["F", "M"])]
    real, false = p[p.real], p[~p.real]
    truth = [sim.lineage(r.subject, r.chrom, (r.start + r.end) / 2)["FM".index(r.parent)][:2]
             for r in real.itertuples()]
    called = real.cm_grandparent != ""
    right = called & (real.cm_grandparent == pd.Series(truth, index=real.index))
    return dict(segments=len(real), called=int(called.sum()), right=int(right.sum()),
                false_segments=len(false), false_called=int((false.cm_grandparent != "").sum()))


def run(seed, false_per_pair):
    """One family, every combination of the cut, scored on the same
    held-out segments: all of them, those at CUT and over, and the band
    below it alone."""
    sim, segs, sibs, known = family(seed, false_per_pair=false_per_pair)
    held = segs[~segs.match.isin(known)].copy()
    # a false segment sits on neither copy: give it the side it would be
    # read on, so placement is asked about it as it is about a real one
    rng = np.random.default_rng(seed)
    held["parent"] = np.where(held.real, held.true_copy, rng.choice(["F", "M"], len(held)))
    out = []
    for cut_claims in (False, True):
        models = models_for(segs, sim, sibs, known, seed, cut_claims)
        placed = cm.place(held, models)
        for cut_placed in (False, True):
            p = placed[placed.cM >= CUT] if cut_placed else placed
            for scored in ("all", "long", "band"):
                q = (p[p.cM >= CUT] if scored == "long" else
                     p[p.cM < CUT] if scored == "band" else p)
                out.append(dict(seed=seed, false_per_pair=false_per_pair,
                                claims=f">={CUT:g}" if cut_claims else f">={LISTED:g}",
                                placed=f">={CUT:g}" if cut_placed else f">={LISTED:g}",
                                scored=scored, **score(q, sim)))
    return pd.DataFrame(out)


def summary(d):
    """The runs pooled over families, as the three shares."""
    g = (d.groupby(["false_per_pair", "claims", "placed", "scored"], as_index=False)
         [["segments", "called", "right", "false_segments", "false_called"]].sum())
    g["reach"] = (g.called / g.segments).round(3)
    g["accuracy"] = (g.right / g.called).round(3)
    g["precision"] = (g.right / (g.called + g.false_called)).round(3)
    return g


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--families", type=int, default=4, help="how many to simulate")
    ap.add_argument("--first-seed", type=int, default=1, help="to run batches side by side")
    ap.add_argument("--false-per-pair", type=float, default=2.0,
                    help="false segments the vendor lists per pair (simulate.detect)")
    ap.add_argument("--out", help="write the per-family rows there as CSV")
    a = ap.parse_args(argv)
    t0 = time.time()
    d = pd.concat([run(s, a.false_per_pair)
                   for s in range(a.first_seed, a.first_seed + a.families)], ignore_index=True)
    if a.out:
        d.to_csv(a.out, index=False)
    print(summary(d).to_string(index=False))
    print(f"{a.families} families, {time.time() - t0:.0f} s", file=sys.stderr)


if __name__ == "__main__":
    main()
