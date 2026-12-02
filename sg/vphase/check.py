"""
Check the inputs before phasing: are these three full siblings, and is the
parent their parent? Wrong inputs (a half-sibling, a swapped or duplicated
file) give a confident but wrong phasing, not an error, so the run checks
first.

Relationships come from the genotypes alone, with the KING-robust kinship
estimator (Manichaikul et al. 2010): phi = (both heterozygous - 2 x opposite
homozygotes) / (heterozygous in either), about 0.5 for the same person or
identical twins, 0.25 for first degree, 0.125 for second degree. Parent and
child share an allele at every SNP, so opposite homozygotes (IBS0) are
almost absent; full siblings have some.

Thresholds are KING's. The IBS0 cut-off between parent-child and siblings
is checked on one real family only (FTDNA kits, ~595k SNPs: siblings
0.0065-0.0095, mother and child at most 0.0001).
"""
from __future__ import annotations

import itertools
from collections.abc import Mapping

import numpy as np
import pandas as pd

from .model import Ints, RawKit, as_frame

DEGREE = ((0.354, "same person or identical twins"), (0.177, "first degree"),
          (0.0884, "second degree"), (0.0442, "third degree"), (-1, "unrelated or distant"))
PARENT_IBS0 = 0.002      # below this share of SNPs, first degree is parent-child
MIN_SHARED = 100_000     # fewer SNPs shared by all kits: warn (different chips)


def dosages(kits: Mapping[str, pd.DataFrame]) -> tuple[Ints, list[str]]:
    """kits: {key: load_raw() frame}. Alt-allele counts (SNPs x kits) on the
    SNPs all kits share, the first kit's first allele counted as reference;
    SNPs with more than two alleles among the kits are dropped."""
    keys = list(kits)
    frames = [kits[k].set_axis(["chrom", "pos", "a1", "a2"], axis=1).add_suffix(f"_{i}")
              for i, k in enumerate(keys)]           # by position: any name the frame was loaded as
    others: list[pd.DataFrame | pd.Series] = [*frames[1:]]
    m = frames[0].join(others, how="inner")
    alleles = np.stack([m[[f"a1_{i}", f"a2_{i}"]].to_numpy() for i in range(len(keys))], 1)
    ref = alleles[:, 0, 0]
    flat = alleles.reshape(len(m), -1)
    biallelic = np.array([len(set(r)) <= 2 for r in flat])
    return (alleles != ref[:, None, None]).sum(-1)[biallelic], keys


def kinship(d: Ints, i: int, j: int) -> tuple[float, float]:
    """KING-robust phi and the IBS0 share between columns i and j of d."""
    a, b = d[:, i], d[:, j]
    het_a, het_b = a == 1, b == 1
    opposite = ((a == 0) & (b == 2)) | ((a == 2) & (b == 0))
    phi = ((het_a & het_b).sum() - 2 * opposite.sum()) / max(1, het_a.sum() + het_b.sum())
    return float(phi), float(opposite.mean())


def relation(phi: float, ibs0: float) -> str:
    name = next(n for t, n in DEGREE if phi > t)
    if name == "first degree":
        name = "parent and child" if ibs0 < PARENT_IBS0 else "full siblings"
    return name


def check(sibs: Mapping[str, RawKit], parent: RawKit | None = None, min_shared: int = MIN_SHARED
          ) -> tuple[list[str], list[str]]:
    """sibs: {key: kit frame or path} for three siblings; parent: frame or
    path. Returns (problems, notes): problems stop a run (half-siblings,
    duplicates, a parent who is not one), notes are said and the run goes
    on (few shared SNPs)."""
    kits = {k: as_frame(v, k) for k, v in sibs.items()}
    if parent is not None:
        kits["parent"] = as_frame(parent, "parent")
    d, keys = dosages(kits)
    problems: list[str] = []
    notes = [f"{len(d)} SNPs shared by all {len(keys)} kits"]
    if len(d) < min_shared:
        notes.append(f"only {len(d)} SNPs shared (under {min_shared}): kits from different "
                     "chips or vendors overlap thinly, and the phasing is coarser")
    for i, j in itertools.combinations(range(len(keys)), 2):
        phi, ibs0 = kinship(d, i, j)
        rel = relation(phi, ibs0)
        a, b = keys[i], keys[j]
        notes.append(f"{a} - {b}: {rel} (kinship {phi:.3f}, IBS0 {ibs0:.4f})")
        want = "parent and child" if "parent" in (a, b) else "full siblings"
        if rel != want:
            problems.append(f"{a} and {b} look like {rel}, not {want}")
    return problems, notes
