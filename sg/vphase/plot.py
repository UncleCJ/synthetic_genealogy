"""Figures of a phasing: the grandparent painting."""
from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING

if TYPE_CHECKING:                       # matplotlib is imported when plot() runs
    import pandas as pd

# Grandparent colours (FF FM MF MM, "?" unanchored); pass your own to plot().
COLORS: dict[str, str] = {"FF": "#2e69c0", "FM": "#469b44", "MF": "#9f438b", "MM": "#d17317", "?": "#e2e8f0"}


def plot(segs: pd.DataFrame, sibs: Sequence[str], path: str | os.PathLike[str],
         names: Mapping[str, str] | None = None, colors: Mapping[str, str] | None = None) -> None:
    """segs: labels.to_segments() output; names: {sibling key: display
    name}; colors: {lineage code: colour}, default COLORS."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    names = names or {}
    colors = {**COLORS, **(colors or {})}
    chroms = sorted(segs.chrom.unique(), key=int)
    fig, ax = plt.subplots(figsize=(14, 0.62 * len(chroms) * len(sibs) / 1.6 + 2))
    y, ticks = 0, []
    for chrom in chroms:
        for s in sibs:
            for k, par in enumerate("FM"):
                d = segs[(segs.chrom == chrom) & (segs.subject == s) & (segs.parent == par)]
                for t in d.to_dict("records"):
                    ax.barh(y + k * 0.42, (t["end"] - t["start"]) / 1e6, left=t["start"] / 1e6,
                            height=0.4, color=colors.get(t["lineage"], colors["?"]), lw=0)
            ticks.append((y + 0.2, f"{chrom}  {names.get(s, s)}"))
            y += 1
        y += 0.6
    ax.set_yticks([t for t, _ in ticks], [l for _, l in ticks], fontsize=6)
    ax.invert_yaxis()
    ax.set_xlabel("Mb (GRCh37)")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.legend(handles=[Patch(color=c, label=l) for l, c in
                       [("FF paternal grandfather", colors["FF"]),
                        ("FM paternal grandmother", colors["FM"]),
                        ("MF maternal grandfather", colors["MF"]),
                        ("MM maternal grandmother", colors["MM"]),
                        ("unanchored", colors["?"])]],
              loc="lower right", fontsize=8, frameon=False)
    ax.set_title("Grandparent painting from visual phasing (upper bar paternal, lower maternal)")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
