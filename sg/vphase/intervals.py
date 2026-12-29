"""Interval arithmetic on segment ends (numpy, elementwise), and genetic
maps: bp -> cM per chromosome.

    gm = GeneticMap.read("maps/hapmap2_grch37/autosomes")   # file or folder
    gm.cm("1", [1e6, 2e6]); GeneticMap.flat()                # 1 cM per Mb

HapMap II on GRCh37 (genetic_map_HapMapII_GRCh37.tar.gz, NCBI's HapMap FTP,
hapmap/recombination/2011-01_phaseII_B37; the map MyHeritage's cM follow)
is read and used on one family; the other layouts are from documentation.
"""
from __future__ import annotations

import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Self, TypeAlias

import numpy as np
import pandas as pd
from numpy.typing import ArrayLike, NDArray

Floats: TypeAlias = NDArray[np.float64]
# {chrom: (bp, cM)}, both increasing
MapPoints: TypeAlias = dict[str, tuple[Floats, Floats]]


def overlap(a0: ArrayLike, a1: ArrayLike, b0: ArrayLike, b1: ArrayLike) -> Floats:
    """Length shared by [a0, a1] and [b0, b1], elementwise, >= 0."""
    return np.clip(np.minimum(a1, b1) - np.maximum(a0, b0), 0, None)


def jaccard(a0: ArrayLike, a1: ArrayLike, b0: ArrayLike, b1: ArrayLike) -> Floats:
    """Shared length / joint length (0 when disjoint)."""
    inter = overlap(a0, a1, b0, b1)
    joint = np.maximum(a1, b1) - np.minimum(a0, b0)
    return np.where(joint > 0, inter / np.where(joint > 0, joint, 1), 0.0)


def runs_of(values: ArrayLike) -> list[tuple[int, int]]:
    """(first, last) index of each run of equal neighbouring values."""
    v = np.asarray(values)
    starts = np.flatnonzero(np.r_[True, v[1:] != v[:-1]]) if len(v) else np.zeros(0, int)
    return list(zip(starts.tolist(), (np.r_[starts[1:], len(v)] - 1).tolist()))


class GeneticMap:
    """bp -> cM per chromosome, by linear interpolation between map points.

    `sex` is a label only ("average", "female", "male"): one map object is
    one map; load the sex-specific ones as separate objects."""

    def __init__(self, points: Mapping[str, tuple[ArrayLike, ArrayLike]], name: str = "",
                 sex: str = "average", flat_rate: float | None = None) -> None:
        # points: {chrom: (bp array, cM array)}, both increasing
        self.points: MapPoints = {str(c): (np.asarray(bp, float), np.asarray(cm, float))
                       for c, (bp, cm) in points.items()}
        self.name, self.sex, self.flat_rate = name, sex, flat_rate

    def __repr__(self) -> str:
        return f"GeneticMap({self.name or 'unnamed'}, {self.sex}, {len(self.points)} chromosomes)"

    @property
    def is_flat(self) -> bool:
        return self.flat_rate is not None

    @classmethod
    def flat(cls, rate: float = 1.0) -> Self:
        """`rate` cM per Mb everywhere: the stand-in when no map is given."""
        return cls({}, name=f"flat {rate} cM/Mb", flat_rate=rate)

    def cm(self, chrom: str | int, bp: ArrayLike) -> Floats:
        bp = np.asarray(bp, float)
        if self.flat_rate is not None:
            return bp / 1e6 * self.flat_rate
        x, y = self.points[str(chrom)]
        return np.interp(bp, x, y)

    def bp(self, chrom: str | int, cm: ArrayLike) -> Floats:
        """The inverse: cM -> bp (where the map is flat, the first bp)."""
        cm = np.asarray(cm, float)
        if self.flat_rate is not None:
            return cm / self.flat_rate * 1e6
        x, y = self.points[str(chrom)]
        return np.interp(cm, y, x)

    def length(self, chrom: str | int, start: ArrayLike, end: ArrayLike) -> Floats:
        return self.cm(chrom, end) - self.cm(chrom, start)

    def has(self, chrom: str | int) -> bool:
        return self.is_flat or str(chrom) in self.points

    # --------------------------------------------------------------- files
    @classmethod
    def read(cls, path: str | os.PathLike[str], sex: str = "average", name: str | None = None
             ) -> Self:
        """Read a map from a file or a folder of per-chromosome files.

        Recognised layouts (whitespace or comma separated, header optional):
          * 4 columns  chrom, bp, rate (cM/Mb), cM   (HapMap II, Bherer et al. 2017)
          * 3 columns  bp, rate, cM                  (one file per chromosome;
                                                      chromosome from the file name)
          * PLINK .map chrom, id, cM, bp
        Chromosome names may carry a "chr" prefix."""
        path = Path(path)
        files = sorted(path.glob("*")) if path.is_dir() else [path]
        pts: MapPoints = {}
        for f in files:
            if not f.is_file() or f.name.startswith("."):
                continue
            pts.update(_read_map_file(f))
        if not pts:
            raise ValueError(f"no map points read from {path}")
        return cls(pts, name=name or path.name, sex=sex)


def _read_map_tab4(f: Path) -> MapPoints | None:
    """Fast path for tab-separated 4-column files with a header (HapMap II):
    the same points as the line reader, parsed by pandas' C reader."""
    try:
        d = pd.read_csv(f, sep="\t", header=0, dtype={0: str})
    except (OSError, ValueError):                  # not such a table: the line reader tries
        return None
    if d.shape[1] != 4:
        return None
    bp = pd.to_numeric(d.iloc[:, 1], errors="coerce").to_numpy(float)
    cm = pd.to_numeric(d.iloc[:, 3], errors="coerce").to_numpy(float)
    if np.isnan(bp).any() or np.isnan(cm).any():
        return None
    chrom = d.iloc[:, 0].astype(str).str.replace(r"^chr", "", regex=True, case=False).to_numpy()
    out: MapPoints = {}
    for c in dict.fromkeys(chrom):
        m = chrom == c
        o = np.lexsort((cm[m], bp[m]))                 # as sorted((bp, cm)) tuples
        out[c] = (bp[m][o], np.maximum.accumulate(cm[m][o]))
    return out


def _read_map_file(f: Path) -> MapPoints:
    if f.suffix != ".map":
        fast = _read_map_tab4(f)
        if fast is not None:
            return fast
    from_name = re.search(r"chr(?:omosome)?[_-]?(\d{1,2}|X)\b", f.name, re.I)
    chrom = from_name.group(1) if from_name else None
    rows: dict[str, list[tuple[float, float]]] = {}
    with open(f, encoding="utf-8", errors="replace") as h:
        for line in h:
            point = _map_point(line.replace(",", " ").split(), f.suffix == ".map", chrom)
            if point:
                c, bp, cm = point
                rows.setdefault(re.sub(r"^chr", "", c, flags=re.I), []).append((bp, cm))
    out: MapPoints = {}
    for c, r in rows.items():
        a = np.array(sorted(r))
        out[c] = (a[:, 0], np.maximum.accumulate(a[:, 1]))
    return out


def _map_point(t: list[str], plink: bool, chrom: str | None) -> tuple[str, float, float] | None:
    """(chrom, bp, cM) from one line's fields; None for comments, headers and
    lines of no known layout. `chrom` is the file name's, for 3-column files."""
    if not t or t[0].startswith("#"):
        return None
    try:
        if plink and len(t) == 4:
            return t[0], float(t[3]), float(t[2])
        if len(t) >= 4:
            return t[0], float(t[1]), float(t[3])
        if len(t) == 3 and chrom:
            return chrom, float(t[0]), float(t[2])
    except ValueError:                                    # header line
        pass
    return None
