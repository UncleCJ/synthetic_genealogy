"""
One self-contained HTML page of a phasing: summary, per chromosome the
siblings' grandparent painting (upper lane father's side, lower mother's)
and the classic visual-phasing bars (fully, half and not identical per
sibling pair), the claims that dissent, and the sorted matches. Inline
SVG; no scripts, no network requests.
"""
from __future__ import annotations

import html
from collections.abc import Iterable, Sequence

import pandas as pd

from .intervals import runs_of
from .lineage import GRANDPARENTS
from .model import ChromResult, Results
from .plot import COLORS

PAIR_COLORS = {"FIR": "#2f6f4f", "HIR": "#9cc5a1", "NIR": "#d9d9d9"}
NAMES = {"FF": "paternal grandfather", "FM": "paternal grandmother",
         "MF": "maternal grandfather", "MM": "maternal grandmother"}
WIDTH, LABEL, LONGEST = 1000, 110, 250e6     # px, px, bp (chromosome 1)
CSS = """
:root { --bg: #fff; --fg: #1d1d1f; --muted: #6e6e73; --line: #e5e5ea; }
@media (prefers-color-scheme: dark) {
  :root { --bg: #161617; --fg: #f5f5f7; --muted: #a1a1a6; --line: #333336; } }
body { background: var(--bg); color: var(--fg); font: 14px/1.45 system-ui, sans-serif;
       margin: 0 auto; padding: 16px; max-width: 1040px; }
h1 { font-size: 22px; margin: 8px 0 4px; } h2 { font-size: 17px; margin: 28px 0 8px; }
h3 { font-size: 13px; margin: 14px 0 2px; color: var(--muted); font-weight: 600; }
.muted, svg text { color: var(--muted); fill: var(--muted); font-size: 11px; }
ul.summary { padding-left: 18px; } .legend span { margin-right: 14px; white-space: nowrap; }
.sw { display: inline-block; width: 12px; height: 12px; border-radius: 2px; vertical-align: -1px;
      margin-right: 4px; }
svg { width: 100%; height: auto; display: block; }
table { border-collapse: collapse; width: 100%; font-size: 13px; }
th, td { text-align: left; padding: 3px 8px; border-bottom: 1px solid var(--line); }
td.n { text-align: right; font-variant-numeric: tabular-nums; }
.wrap { overflow-x: auto; }
"""


def page(results: Results, sibs: Sequence[str], segs: pd.DataFrame, verdicts: pd.DataFrame | None,
         matches: pd.DataFrame | None = None, notes: Iterable[str] = (),
         title: str = "Three-sibling phasing") -> str:
    """results: model.run(); segs: labels.to_segments(); verdicts:
    labels.label()'s; matches: place.matches() or None; notes: lines for the
    summary (the input check, counts)."""
    parts = [f"<h1>{_e(title)}</h1>",
             "<ul class=summary>" + "".join(f"<li>{_e(n)}</li>" for n in notes) + "</ul>",
             _legend(), "<h2>Chromosomes</h2>"]
    parts += [_chromosome(c, results[c], sibs, segs) for c in sorted(results, key=_ckey)]
    parts.append(_dissents(verdicts))
    if matches is not None and len(matches):
        parts.append(_matches(matches))
    return ("<!doctype html><html lang=en><head><meta charset=utf-8>"
            "<meta name=viewport content='width=device-width, initial-scale=1'>"
            f"<title>{_e(title)}</title><style>{CSS}</style></head><body>"
            + "\n".join(parts) + "</body></html>")


def _legend() -> str:
    items = [(COLORS[g], f"{g} {NAMES[g]}") for g in GRANDPARENTS] + [(COLORS["?"], "not named")]
    items += [(c, k + (" fully" if k == "FIR" else " half" if k == "HIR" else " not") + " identical")
              for k, c in PAIR_COLORS.items()]
    return "<p class=legend>" + "".join(
        f"<span><i class=sw style='background:{c}'></i>{_e(t)}</span>" for c, t in items) + "</p>"


def _chromosome(chrom: str, r: ChromResult, sibs: Sequence[str], segs: pd.DataFrame) -> str:
    def x(bp: float) -> float:
        return LABEL + bp / LONGEST * (WIDTH - LABEL - 10)

    out, y = [], 4
    for s in sibs:
        out.append(_text(4, y + 12, s))
        for k, par in enumerate("FM"):
            d = segs[(segs.chrom.astype(str) == str(chrom)) & (segs.subject == s) & (segs.parent == par)]
            out += [_rect(x(t["start"]), y + 9 * k, x(t["end"]) - x(t["start"]), 8,
                          COLORS.get(t["lineage"], COLORS["?"]),
                          f"{s}, {t['lineage']}: {t['start'] / 1e6:.1f}-{t['end'] / 1e6:.1f} Mb")
                    for t in d.to_dict("records")]
        y += 22
    pos = r["pos"]
    for pair in r["pairwise"].columns:
        out.append(_text(4, y + 6, pair.replace("-", " – ")))
        vals = r["pairwise"][pair].to_numpy()
        for a, b in runs_of(vals):
            out.append(_rect(x(pos[a]), y, x(pos[b]) - x(pos[a]), 6, PAIR_COLORS[vals[a]],
                             f"{pair} {vals[a]}: {pos[a] / 1e6:.1f}-{pos[b] / 1e6:.1f} Mb"))
        y += 9
    return (f"<h3>Chromosome {_e(chrom)}</h3><svg viewBox='0 0 {WIDTH} {y + 2}' role=img "
            f"aria-label='chromosome {_e(chrom)}'>" + "".join(out) + "</svg>")


def _dissents(verdicts: pd.DataFrame | None) -> str:
    if verdicts is None or not len(verdicts):
        return "<h2>Claims</h2><p class=muted>No relatives given: the grandparents are not named.</p>"
    counts = verdicts.verdict.value_counts()
    head = ", ".join(f"{n} {_e(k)}" for k, n in counts.items())
    d = verdicts[verdicts.verdict == "dissents"]
    if not len(d):
        return f"<h2>Claims</h2><p>{head}. None dissents.</p>"
    rows = "".join(f"<tr><td>{_e(r['match'])}</td><td>{_e(r['subject'])}</td><td>{_e(r['chrom'])}</td>"
                   f"<td class=n>{r['start'] / 1e6:.1f}-{r['end'] / 1e6:.1f}</td><td>{_e(r['lineage'])}</td>"
                   f"<td>{_e(r['phasing_says'])}</td></tr>" for r in d.head(100).to_dict("records"))
    return (f"<h2>Claims</h2><p>{head}. These dissent (the other claims say otherwise):</p>"
            "<div class=wrap><table><tr><th>match</th><th>sibling</th><th>chr</th><th>Mb</th>"
            f"<th>claims</th><th>phasing says</th></tr>{rows}</table></div>")


def _matches(m: pd.DataFrame) -> str:
    rows = "".join(
        f"<tr><td>{_e(r['match'])}</td><td class=n>{r['cM']:.0f}</td>"
        + "".join(f"<td class=n>{r[g]:.0f}</td>" for g in GRANDPARENTS)
        + f"<td class=n>{r['unsorted']:.0f}</td><td><b>{_e(r['grandparent'])}</b></td>"
        f"<td>{_e(r['siblings'])}</td></tr>" for r in m.head(200).to_dict("records"))
    return ("<h2>Matches by grandparent</h2><p class=muted>cM over the siblings' segments, sorted "
            "to the grandparent whose painted copy they lie on.</p><div class=wrap><table><tr>"
            "<th>match</th><th>cM</th>" + "".join(f"<th>{g}</th>" for g in GRANDPARENTS)
            + f"<th>open</th><th>through</th><th>siblings</th></tr>{rows}</table></div>")


def _rect(x: float, y: float, w: float, h: float, color: str, tip: str) -> str:
    return (f"<rect x='{x:.1f}' y='{y}' width='{max(w, 0.5):.1f}' height='{h}' fill='{color}'>"
            f"<title>{_e(tip)}</title></rect>")


def _text(x: float, y: float, t: str) -> str:
    return f"<text x='{x}' y='{y}'>{_e(t)}</text>"


def _ckey(c: str) -> tuple[int, int] | tuple[int, str]:
    return (0, int(c)) if str(c).isdigit() else (1, str(c))


def _e(t: object) -> str:
    return html.escape(str(t))
