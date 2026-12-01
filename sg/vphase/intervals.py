"""Interval arithmetic on segment ends (numpy, elementwise), and genetic
maps: bp -> cM per chromosome.

    gm = GeneticMap.read("maps/hapmap2_grch37/autosomes")   # file or folder
    gm.cm("1", [1e6, 2e6]); GeneticMap.flat()                # 1 cM per Mb

HapMap II on GRCh37 (genetic_map_HapMapII_GRCh37.tar.gz, NCBI's HapMap FTP,
hapmap/recombination/2011-01_phaseII_B37; the map MyHeritage's cM follow)
is read and used on one family; the other layouts are from documentation.
"""
import re
from pathlib import Path

import numpy as np


def overlap(a0, a1, b0, b1):
    """Length shared by [a0, a1] and [b0, b1], elementwise, >= 0."""
    return np.clip(np.minimum(a1, b1) - np.maximum(a0, b0), 0, None)


def jaccard(a0, a1, b0, b1):
    """Shared length / joint length (0 when disjoint)."""
    inter = overlap(a0, a1, b0, b1)
    joint = np.maximum(a1, b1) - np.minimum(a0, b0)
    return np.where(joint > 0, inter / np.where(joint > 0, joint, 1), 0.0)


class GeneticMap:
    """bp -> cM per chromosome, by linear interpolation between map points.

    `sex` is a label only ("average", "female", "male"): one map object is
    one map; load the sex-specific ones as separate objects."""

    def __init__(self, points, name="", sex="average", flat_rate=None):
        # points: {chrom: (bp array, cM array)}, both increasing
        self.points = {str(c): (np.asarray(bp, float), np.asarray(cm, float))
                       for c, (bp, cm) in points.items()}
        self.name, self.sex, self.flat_rate = name, sex, flat_rate

    def __repr__(self):
        return f"GeneticMap({self.name or 'unnamed'}, {self.sex}, {len(self.points)} chromosomes)"

    @property
    def is_flat(self):
        return self.flat_rate is not None

    @classmethod
    def flat(cls, rate=1.0):
        """`rate` cM per Mb everywhere: the stand-in when no map is given."""
        return cls({}, name=f"flat {rate} cM/Mb", flat_rate=rate)

    def cm(self, chrom, bp):
        bp = np.asarray(bp, float)
        if self.is_flat:
            return bp / 1e6 * self.flat_rate
        x, y = self.points[str(chrom)]
        return np.interp(bp, x, y)

    def bp(self, chrom, cm):
        """The inverse: cM -> bp (where the map is flat, the first bp)."""
        cm = np.asarray(cm, float)
        if self.is_flat:
            return cm / self.flat_rate * 1e6
        x, y = self.points[str(chrom)]
        return np.interp(cm, y, x)

    def length(self, chrom, start, end):
        return self.cm(chrom, end) - self.cm(chrom, start)

    def has(self, chrom):
        return self.is_flat or str(chrom) in self.points

    # --------------------------------------------------------------- files
    @classmethod
    def read(cls, path, sex="average", name=None):
        """Read a map from a file or a folder of per-chromosome files.

        Recognised layouts (whitespace or comma separated, header optional):
          * 4 columns  chrom, bp, rate (cM/Mb), cM   (HapMap II, Bherer et al. 2017)
          * 3 columns  bp, rate, cM                  (one file per chromosome;
                                                      chromosome from the file name)
          * PLINK .map chrom, id, cM, bp
        Chromosome names may carry a "chr" prefix."""
        path = Path(path)
        files = sorted(path.glob("*")) if path.is_dir() else [path]
        pts = {}
        for f in files:
            if not f.is_file() or f.name.startswith("."):
                continue
            pts.update(_read_map_file(f))
        if not pts:
            raise ValueError(f"no map points read from {path}")
        return cls(pts, name=name or path.name, sex=sex)



def _read_map_tab4(f):
    """Fast path for tab-separated 4-column files with a header (HapMap II):
    the same points as the line reader, parsed by pandas' C reader."""
    import pandas as pd
    try:
        d = pd.read_csv(f, sep="\t", header=0, dtype={0: str})
    except Exception:
        return None
    if d.shape[1] != 4:
        return None
    bp = pd.to_numeric(d.iloc[:, 1], errors="coerce").to_numpy(float)
    cm = pd.to_numeric(d.iloc[:, 3], errors="coerce").to_numpy(float)
    if np.isnan(bp).any() or np.isnan(cm).any():
        return None
    chrom = d.iloc[:, 0].astype(str).str.replace(r"^chr", "", regex=True, case=False).to_numpy()
    out = {}
    for c in dict.fromkeys(chrom):
        m = chrom == c
        o = np.lexsort((cm[m], bp[m]))                 # as sorted((bp, cm)) tuples
        out[c] = (bp[m][o], np.maximum.accumulate(cm[m][o]))
    return out


def _read_map_file(f):
    if f.suffix != ".map":
        fast = _read_map_tab4(f)
        if fast is not None:
            return fast
    from_name = re.search(r"chr(?:omosome)?[_-]?(\d{1,2}|X)\b", f.name, re.I)
    rows = {}
    with open(f, encoding="utf-8", errors="replace") as h:
        for line in h:
            t = line.replace(",", " ").split()
            if not t or t[0].startswith("#"):
                continue
            try:
                if f.suffix == ".map" and len(t) == 4:              # PLINK
                    c, cm, bp = t[0], float(t[2]), float(t[3])
                elif len(t) >= 4:
                    c, bp, cm = t[0], float(t[1]), float(t[3])
                elif len(t) == 3 and from_name:
                    c, bp, cm = from_name.group(1), float(t[0]), float(t[2])
                else:
                    continue
            except ValueError:                                    # header line
                continue
            c = re.sub(r"^chr", "", c, flags=re.I)
            rows.setdefault(c, []).append((bp, cm))
    out = {}
    for c, r in rows.items():
        a = np.array(sorted(r))
        out[c] = (a[:, 0], np.maximum.accumulate(a[:, 1]))
    return out
