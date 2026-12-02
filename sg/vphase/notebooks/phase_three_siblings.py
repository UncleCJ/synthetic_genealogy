# ---
# jupyter:
#   jupytext:
#     formats: py:percent
#     text_representation:
#       extension: .py
#       format_name: percent
# ---

# %% [markdown]
# # Phasing three siblings
#
# A jupytext notebook: open it in Jupyter (`pip install .[notebook]`), or
# run it as a script. Outputs are never saved in the file, so nothing of
# anyone's DNA ends up in git.
#
# By default it makes up a family. To use real files, set `VPHASE_DATA` to a
# folder holding `anna.csv.gz`, `bo.csv.gz`, `cia.csv.gz` (or other names:
# `SIBS` below), and optionally `mum.csv.gz` (the mother), `segments.csv` and
# `relatives.csv` (vphase-files(5)). `VPHASE_NO_MOTHER=1` phases without her.

# %%
import os
import sys
import tempfile
from pathlib import Path

import pandas as pd

try:
    from vphase import anchors, check, labels, model, place, plot, synth
except ImportError:              # inside synthetic_genealogy: sg/ holds the package
    sys.path.insert(0, str(Path.cwd().resolve().parents[1]))
    from vphase import anchors, check, labels, model, place, plot, synth

DATA = os.environ.get("VPHASE_DATA")
QUICK = os.environ.get("VPHASE_QUICK")          # tests: three chromosomes only
SIBS = ["anna", "bo", "cia"]

# %% [markdown]
# ## The files
#
# Synthetic unless `VPHASE_DATA` is set. The synthetic family keeps the truth,
# so the end of the notebook can say how well the phasing did.

# %%
if DATA:
    folder = Path(DATA)
    fam = None
else:
    folder = Path(tempfile.mkdtemp()) / "family"
    fam = synth.family(seed=1, chroms=synth.CHROMS[:3] if QUICK else synth.CHROMS)
    synth.write(fam, folder)
kits = {s: folder / f"{s}.csv.gz" for s in SIBS}
mum_file = folder / "mum.csv.gz"
if not mum_file.exists() or os.environ.get("VPHASE_NO_MOTHER"):   # three siblings alone
    mum_file = None
print(folder)

# %% [markdown]
# ## Are these three full siblings (and their mother)?
#
# Kinship from genotypes alone. On a few chromosomes it is too noisy to trust.

# %%
problems, notes = check.check(kits, mum_file, min_shared=1000)
print("\n".join(notes))
print("problems:", problems or "none")

# %% [markdown]
# ## Decode
#
# Per chromosome: which copy each sibling carries, relative to the first,
# and where it switches.

# %%
results = model.run(kits, parent=mum_file)
crossovers = pd.concat([r["crossovers"].assign(chrom=c) for c, r in results.items()])
crossovers.groupby(["sibling", "side"]).size().unstack()

# %%
# the classic visual phasing view of one chromosome: FIR/HIR/NIR per pair
first = next(iter(results))
pairs = results[first]["pairwise"]
pairs.assign(pos_mb=results[first]["pos"] / 1e6).iloc[::200].head(10)

# %% [markdown]
# ## Name the grandparents
#
# Relatives of known lineage say which copy is which grandparent; the
# mother's kit, if there is one, says which side is hers (without it, the
# relatives choose that too).

# %%
mum = model.load_raw(mum_file, "mum") if mum_file else None
segs = (pd.read_csv(folder / "segments.csv", dtype={"chrom": str})
        if (folder / "segments.csv").exists() else None)
rel = pd.read_csv(folder / "relatives.csv") if (folder / "relatives.csv").exists() else None
claims = (anchors.from_relatives(segs, rel, SIBS, parent="mum") if segs is not None and rel is not None
          else pd.DataFrame(columns=["assertion_id", "kind", "subject", "chrom", "start", "end",
                                     "match", "lineage"]))
paint, verdicts, stats = labels.label(results, SIBS, mum, claims)
painted = labels.to_segments(paint)
verdicts.verdict.value_counts()

# %%
out = Path(tempfile.mkdtemp())
plot.plot(painted, SIBS, out / "painting.png")
print(out / "painting.png")

# %% [markdown]
# ## Sort the matches

# %%
if segs is not None:
    placed = place.segments(segs, painted, SIBS)
    print(place.matches(placed).head(20).to_string())

# %% [markdown]
# ## Against the truth (synthetic families only)

# %%
if fam is not None:
    truth = synth.truth(fam)
    print(f"sorted segments on the true grandparent: {place.accuracy(placed, truth):.1%}")
    n_true = len(truth) - truth.groupby(["chrom", "sibling", "parent"]).ngroups
    print(f"crossovers found: {len(crossovers)} (true: {n_true})")
