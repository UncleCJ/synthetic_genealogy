"""
Automated visual phasing for three full siblings: a conceptual sketch.

Decodes, per chromosome, which parental copy each sibling carries (the
"inheritance vector", 16 states relative to sibling 1) with a Lander-Green
HMM and a Viterbi decoder, from the siblings' raw genotypes, optionally with
a parent's kit and known IBD. `run()` returns the sides A/B and per-sibling
copy labels; the sides are anonymous until labels.py names them.

How it works: README.md, "How it works".
"""
from __future__ import annotations

import gzip
import itertools
import os
from collections.abc import Iterable, Mapping, Sequence
from typing import Literal, Protocol, TypeAlias, TypedDict

import numpy as np
import pandas as pd
from numpy.typing import ArrayLike, NDArray

Side: TypeAlias = Literal["A", "B"]     # the two anonymous parental sides
Ints: TypeAlias = NDArray[np.int_]
Floats: TypeAlias = NDArray[np.float64]
# a sibling's raw genotype file, or the load_raw() frame of one
RawKit: TypeAlias = "pd.DataFrame | str | os.PathLike[str]"
# evidence that sibs i and j carry the same copy of `side` over [start, end]
IbdInterval: TypeAlias = tuple[int, int, Side, float, float]


class CmMap(Protocol):
    """A genetic map as run() uses it (intervals.GeneticMap is one)."""
    def cm(self, chrom: str, bp: ArrayLike) -> Floats: ...


class ChromResult(TypedDict):
    """run()'s result for one chromosome, one entry per informative SNP."""
    sibs: list[str]             # the sibling keys, in order: sibling 1 is the reference
    pos: Ints                   # bp
    path: Ints                  # decoded state (index into STATES)
    geno: Ints                  # (N, 3) alt-allele counts
    rsid: NDArray[np.object_]
    ref: NDArray[np.object_]    # the allele counted as 0
    pairwise: pd.DataFrame      # FIR/HIR/NIR per sibling pair
    crossovers: pd.DataFrame
    painting: pd.DataFrame      # 0/1 grandparent per (sibling, side)
    haplotypes: Floats          # (N, 4) alleles A0 A1 B0 B1, NaN where ambiguous


Results: TypeAlias = dict[str, ChromResult]     # run(): by chromosome

EPS = 0.005   # per-genotype error rate
# Emissions are raised to this power. Neighbouring SNPs are in linkage
# disequilibrium and q = 0.5 overstates how informative each SNP is, so
# untempered evidence is overcounted: on three FTDNA sibling kits (596k
# shared SNPs) TEMPER = 1 gave 321 crossovers with ~60 spurious <2 Mb double
# flips; 0.3 gave 183 (expected ~205 for three children) and 2.
TEMPER = 0.3

# --------------------------------------------------------------------------
# 1. Load and harmonise raw data
# --------------------------------------------------------------------------
def load_raw(path: str | os.PathLike[str], name: str) -> pd.DataFrame:
    """Raw genotype files, plain or gzipped, format detected from the header.
    Validated: FTDNA Family Finder ("Autosomal_o37", build 37): unquoted
    RSID,CHROMOSOME,POSITION,RESULT, including legacy Y markers at
    chromosome 0 position 0 and no-calls '--'. From documentation only:
    MyHeritage (same columns, quoted, '#' comment lines first), 23andMe
    ('# rsid<TAB>chromosome<TAB>position<TAB>genotype'), AncestryDNA
    (rsid, chromosome, position, allele1, allele2)."""
    skip, sep = _header(path)
    df = pd.read_csv(path, sep=sep, skiprows=skip, dtype=str, encoding="utf-8-sig")
    df.columns = [c.strip().strip('"').lstrip("# ").lower() for c in df.columns]
    for col in ("result", "genotype"):               # FTDNA, MyHeritage; 23andMe
        if col in df:
            g = df[col].str.strip()
            df["a1"], df["a2"] = g.str[0], g.str[1]
            break
    df = df.rename(columns={"allele1": "a1", "allele2": "a2", "position": "pos",
                            "chromosome": "chrom"})
    df["chrom"] = df["chrom"].str.strip().replace({"23": "X", "25": "X"})
    autosomal_or_x = df["chrom"].isin([str(c) for c in range(1, 23)] + ["X"])
    called = df.a1.isin(list("ACGT")) & df.a2.isin(list("ACGT"))   # drops '--', indels
    keep = autosomal_or_x & called
    print(f"{name}: {len(df)} rows, {(~autosomal_or_x).sum()} off-autosome "
          f"(e.g. legacy Y markers at chromosome 0), "
          f"{(autosomal_or_x & ~called).sum()} no-calls, {keep.sum()} kept")
    df = df[keep].assign(pos=lambda d: pd.to_numeric(d["pos"]))
    return df.set_index("rsid")[["chrom", "pos", "a1", "a2"]].add_suffix(f"_{name}")

def _header(path: str | os.PathLike[str]) -> tuple[int, str]:
    """The header line's number (the first that starts with rsid) and the
    separator it uses."""
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8-sig") as f:
        for i, line in enumerate(f):
            if line.lstrip("#\" ").lower().startswith("rsid"):
                return i, "\t" if "\t" in line else ","
    raise ValueError(f"{path}: no header line starting with rsid")


def as_frame(kit: RawKit, name: str) -> pd.DataFrame:
    """A load_raw() frame for `name`: `kit` is one already, or a path."""
    return kit if isinstance(kit, pd.DataFrame) else load_raw(kit, name)

def merge_sibs(frames: Mapping[str, pd.DataFrame]) -> pd.DataFrame:
    """frames: {sibling key: load_raw() frame}, in sibling order."""
    sibs, dfs = list(frames), list(frames.values())
    others: list[pd.DataFrame | pd.Series] = [*dfs[1:]]
    m = dfs[0].join(others, how="inner")          # only SNPs all chips share
    # Kits from different vendors or chip versions overlap only partly
    # (an older FTDNA chip vs MyHeritage's newer one may share a minority).
    print(f"shared by all {len(dfs)}: {len(m)} of "
          + ", ".join(f"{n}={len(d)}" for n, d in zip(sibs, dfs)))
    m["chrom"], m["pos"] = m[f"chrom_{sibs[0]}"], m[f"pos_{sibs[0]}"]
    return m.sort_values(["chrom", "pos"])

def encode(m: pd.DataFrame, sibs: Sequence[str]) -> tuple[pd.DataFrame, Ints]:
    """Return (N, 3) alt-allele counts, keeping only biallelic,
    polymorphic SNPs (monomorphic ones carry no information)."""
    cols = [f"{a}_{s}" for s in sibs for a in ("a1", "a2")]
    alleles = m[cols].to_numpy()
    differs = alleles != alleles[:, [0]]            # from the reference, the row's first allele
    alt = alleles[np.arange(len(alleles)), differs.argmax(1)]
    keep = differs.any(1) & (~differs | (alleles == alt[:, None])).all(1)    # two alleles, no third
    geno = differs.reshape(-1, 3, 2).sum(-1)
    return m[keep], geno[keep]

# --------------------------------------------------------------------------
# 2. Model: states, allele configurations, predicted genotypes
# --------------------------------------------------------------------------
STATES = list(itertools.product([0, 1], repeat=4))    # (dA2, dA3, dB2, dB3)
# Alleles (0/1) on the four parental copies (A0, A1, B0, B1),
# where A0/B0 are the copies sibling 1 received.
CONFIGS = np.array(list(itertools.product([0, 1], repeat=4)))

def build_predictions() -> Ints:
    pred = np.zeros((16, 16, 3), dtype=int)
    for s, (a2, a3, b2, b3) in enumerate(STATES):
        a_copy, b_copy = (0, a2, a3), (0, b2, b3)
        for c, (A0, A1, B0, B1) in enumerate(CONFIGS):
            A, B = (A0, A1), (B0, B1)
            pred[s, c] = [A[a_copy[k]] + B[b_copy[k]] for k in range(3)]
    return pred

PRED = build_predictions()    # PRED[state, config] -> genotypes of 3 sibs

def emissions(geno: Ints, q: Floats) -> Floats:
    """P(observed genotypes | state), summing over unknown parental alleles.
    q = alt allele frequency per SNP (from a reference panel such as
    1000 Genomes; 0.5 everywhere is a crude fallback)."""
    match = geno[:, None, None, :] == PRED[None]                # N,16,16,3
    lik = np.where(match, 1 - EPS, EPS / 2).prod(-1)            # N,16,16
    qq = q[:, None, None]
    prior = np.where(CONFIGS[None] == 1, qq, 1 - qq).prod(-1)   # N,16
    return ((lik * prior[:, None, :]).sum(-1)) ** TEMPER        # N,16

def parent_factor(mg: Floats) -> Floats:
    """Optional donor parent (taken as side B): P(her genotype | config),
    (N, 16). mg = her alt-allele count per SNP, NaN where missing or not
    one of the siblings' two alleles."""
    pred = CONFIGS[:, 2] + CONFIGS[:, 3]                         # B0 + B1
    f = np.where(mg[:, None] == pred[None], 1 - EPS, EPS / 2)
    return np.where(np.isnan(mg)[:, None], 1.0, f)


def emissions_with_parent(geno: Ints, q: Floats, mg: Floats) -> Floats:
    match = geno[:, None, None, :] == PRED[None]
    lik = np.where(match, 1 - EPS, EPS / 2).prod(-1) * parent_factor(mg)[:, None, :]
    qq = q[:, None, None]
    prior = np.where(CONFIGS[None] == 1, qq, 1 - qq).prod(-1)
    return ((lik * prior[:, None, :]).sum(-1)) ** TEMPER


# Optional evidence that two siblings carry the SAME copy of one side over
# an interval (a segment both share end to end with one match). Each merged
# interval adds log(IBD_LAMBDA) in total, spread over its SNPs, against the
# states where the two differ on that side. Soft: a false shared segment
# (pile-up) costs no more than this.
IBD_LAMBDA = 20.0


def _differs(i: int, j: int, side: Side) -> NDArray[np.bool_]:
    """(16,) bool: states where sibs i and j carry different copies of side."""
    out = np.zeros(16, bool)
    for s, (a2, a3, b2, b3) in enumerate(STATES):
        c = (0, a2, a3) if side == "A" else (0, b2, b3)
        out[s] = c[i] != c[j]
    return out


def apply_ibd(E: Floats, pos: Ints, intervals: Iterable[IbdInterval]) -> Floats:
    """intervals: iterable of (i, j, side, start, end) for this chromosome."""
    logE = np.log(E + 1e-300)
    for i, j, side, start, end in intervals:
        inside = (pos >= start) & (pos <= end)
        n = inside.sum()
        if n == 0:
            continue
        logE[np.ix_(inside, _differs(i, j, side))] -= np.log(IBD_LAMBDA) / n
    return np.exp(logE)


def side_transition(r: Floats) -> Floats:
    """(N, 4, 4) transitions for one side's (d2, d3) bits, one per r. Each of the three
    meioses flips with prob r. A flip in sib 1 flips BOTH relative bits,
    a flip in sib 2 or 3 flips only its own: the visual phasing rule."""
    T = np.zeros((len(r), 4, 4))
    for f1, f2, f3 in itertools.product([0, 1], repeat=3):
        p = np.prod([r if f else 1 - r for f in (f1, f2, f3)], axis=0)
        for a in range(4):
            d2, d3 = a >> 1, a & 1
            T[:, a, ((d2 ^ f1 ^ f2) << 1) | (d3 ^ f1 ^ f3)] += p
    return T

def haldane(d_cm: ArrayLike) -> Floats:
    return 0.5 * (1 - np.exp(-2 * np.clip(d_cm, 1e-8, None) / 100))

# --------------------------------------------------------------------------
# 3. Decode the most likely inheritance path along a chromosome
# --------------------------------------------------------------------------
def viterbi(E: Floats, cm: Floats) -> Ints:
    N = len(E)
    logE = np.log(E + 1e-300)
    sides = side_transition(haldane(np.diff(cm)))
    V = np.log(np.full(16, 1 / 16)) + logE[0]
    back = np.zeros((N, 16), dtype=int)
    for i in range(1, N):
        T = sides[i - 1]
        both = (T[:, None, :, None] * T[None, :, None, :]).reshape(16, 16)   # sides independent
        scores = V[:, None] + np.log(both)
        back[i] = scores.argmax(0)
        V = scores.max(0) + logE[i]
    path = np.empty(N, dtype=int)
    path[-1] = V.argmax()
    for i in range(N - 1, 0, -1):
        path[i - 1] = back[i, path[i]]
    return path

# --------------------------------------------------------------------------
# 4. Interpret: pairwise FIR/HIR/NIR, crossover attribution, painting
# --------------------------------------------------------------------------
def copies(path: Ints) -> tuple[Ints, Ints]:
    """Per SNP, which copy of side A and of side B each sibling carries,
    (N, 3) each, relative to sibling 1 (always copy 0)."""
    S = np.array([STATES[s] for s in path])
    zero = np.zeros(len(S), int)
    return np.stack([zero, S[:, 0], S[:, 1]], 1), np.stack([zero, S[:, 2], S[:, 3]], 1)


def pairwise_view(path: Ints, sibs: Sequence[str]) -> pd.DataFrame:
    """The classic visual phasing chart, derived from the decoded states."""
    copies_A, copies_B = copies(path)
    label = {2: "FIR", 1: "HIR", 0: "NIR"}
    out = {}
    for i, j in itertools.combinations(range(3), 2):
        shared = (copies_A[:, i] == copies_A[:, j]).astype(int) + \
                 (copies_B[:, i] == copies_B[:, j])
        out[f"{sibs[i]}-{sibs[j]}"] = [label[x] for x in shared]
    return pd.DataFrame(out)

def crossovers(path: Ints, pos: Ints, sibs: Sequence[str]) -> pd.DataFrame:
    who_by_flip = {(1, 1): sibs[0], (1, 0): sibs[1], (0, 1): sibs[2]}
    events: list[tuple[int, int, str, Side]] = []
    for i in (np.flatnonzero(path[1:] != path[:-1]) + 1).tolist():
        a, b = np.array(STATES[path[i - 1]]), np.array(STATES[path[i]])
        sides: tuple[tuple[Side, slice], ...] = (("A", slice(0, 2)), ("B", slice(2, 4)))
        for side, sl in sides:
            who = who_by_flip.get(tuple(a[sl] ^ b[sl]))
            if who:
                events.append((pos[i - 1], pos[i], who, side))
    return pd.DataFrame(events, columns=["after_bp", "before_bp",
                                         "sibling", "side"])

def paint_grandparents(path: Ints, sibs: Sequence[str]) -> pd.DataFrame:
    """For each sibling and side: 0/1 = which grandparent. Which of the two
    is grandpa vs grandma is arbitrary until anchored by a cousin match."""
    S = np.array([STATES[s] for s in path])
    out = {}
    for side, (c2, c3) in (("A", (0, 1)), ("B", (2, 3))):
        sib1_flip = (np.diff(S[:, c2]) != 0) & (np.diff(S[:, c3]) != 0)
        g = np.concatenate([[0], np.cumsum(sib1_flip) % 2])
        out[(sibs[0], side)] = g
        out[(sibs[1], side)] = g ^ S[:, c2]
        out[(sibs[2], side)] = g ^ S[:, c3]
    return pd.DataFrame(out)

def reconstruct_parental_alleles(geno: Ints, path: Ints) -> Floats:
    """Where the decoded state pins down an allele uniquely, recover it.
    Columns A0, A1, B0, B1 (relative to sib 1); NaN where ambiguous.
    Remap with paint_grandparents() to get per-grandparent haplotypes."""
    ok = (geno[:, None, :] == PRED[path]).all(-1)         # N,16 consistent
    hap = np.full((len(geno), 4), np.nan)
    for j in range(4):
        has0 = (ok & (CONFIGS[None, :, j] == 0)).any(1)
        has1 = (ok & (CONFIGS[None, :, j] == 1)).any(1)
        hap[has0 & ~has1, j], hap[has1 & ~has0, j] = 0, 1
    return hap

# --------------------------------------------------------------------------
# 5. Pipeline
# --------------------------------------------------------------------------
def run(donors: Mapping[str, RawKit], genetic_map: CmMap | None = None,
        parent: RawKit | None = None, ibd: pd.DataFrame | None = None) -> Results:
    """donors: {sibling key: load_raw() frame or raw data path} for exactly
    three full siblings; the keys name them in every output.
    genetic_map: anything with .cm(chrom, positions) -> cM positions, such
    as a HapMap map (None: 1 cM per Mb).
    parent: load_raw() frame (or path) of one parent, used in the model as
    side B (so B is that parent's side). ibd: DataFrame with sib_a, sib_b
    (sibling keys), side ("A"/"B"), chrom, start, end: evidence that two
    siblings carry the same copy there (see apply_ibd).
    Returns {chrom: result}; each result names its siblings ("sibs")."""
    sibs = list(donors)
    m = merge_sibs({k: as_frame(v, k) for k, v in donors.items()})
    if parent is not None:
        pm = as_frame(parent, "parent").reindex(m.index)
        m["pa1"], m["pa2"] = pm.iloc[:, 2].to_numpy(), pm.iloc[:, 3].to_numpy()
    results: Results = {}
    for chrom, chunk in m.groupby("chrom"):
        if chrom in ("X", "Y", "MT"):
            continue                      # X needs its own sex-aware model
        chunk, geno = encode(chunk, sibs)
        pos = chunk["pos"].to_numpy()
        # cM positions from a genetic map (e.g. HapMap II GRCh37); 1 cM per
        # Mb is a rough fallback
        cm = genetic_map.cm(str(chrom), pos) if genetic_map is not None else pos / 1e6
        E = _emissions(chunk, geno, sibs, with_parent=parent is not None)
        if ibd is not None and len(ibd):
            E = apply_ibd(E, pos, _ibd_intervals(ibd, str(chrom), sibs))
        results[str(chrom)] = _result(chunk, geno, viterbi(E, cm), sibs)
    return results


def _emissions(chunk: pd.DataFrame, geno: Ints, sibs: Sequence[str], with_parent: bool) -> Floats:
    q = np.full(len(geno), 0.5)
    if not with_parent:
        return emissions(geno, q)
    return emissions_with_parent(geno, q, _parent_dosage(chunk, sibs))


def _parent_dosage(chunk: pd.DataFrame, sibs: Sequence[str]) -> Floats:
    """The parent's alt-allele count per SNP (columns pa1, pa2), NaN where
    missing or not one of the siblings' two alleles."""
    ref = chunk[f"a1_{sibs[0]}"].to_numpy()
    alleles = chunk[[f"{a}_{s}" for s in sibs for a in ("a1", "a2")]].to_numpy()
    alt = np.where(alleles[:, 0:1] != alleles, alleles, "").max(1)   # the other allele
    pa1, pa2 = chunk["pa1"].to_numpy(), chunk["pa2"].to_numpy()
    ok = np.isin(pa1, ["A", "C", "G", "T"]) & ((pa1 == ref) | (pa1 == alt)) \
        & ((pa2 == ref) | (pa2 == alt))
    return np.where(ok, (pa1 != ref).astype(float) + (pa2 != ref), np.nan)


def _ibd_intervals(ibd: pd.DataFrame, chrom: str, sibs: Sequence[str]) -> list[IbdInterval]:
    idx = {k: n for n, k in enumerate(sibs)}
    iv = ibd[ibd.chrom.astype(str) == chrom]
    return [(idx[a], idx[b], side, start, end) for a, b, side, start, end
            in iv[["sib_a", "sib_b", "side", "start", "end"]].itertuples(index=False)]


def _result(chunk: pd.DataFrame, geno: Ints, path: Ints, sibs: list[str]) -> ChromResult:
    pos = chunk["pos"].to_numpy()
    return ChromResult(
        sibs=sibs, pos=pos, path=path, geno=geno, rsid=chunk.index.to_numpy(),
        ref=chunk[f"a1_{sibs[0]}"].to_numpy(),   # allele counted as 0
        pairwise=pairwise_view(path, sibs),
        crossovers=crossovers(path, pos, sibs),
        painting=paint_grandparents(path, sibs),
        haplotypes=reconstruct_parental_alleles(geno, path),
    )
