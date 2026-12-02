"""Rebuild the showcase in docs/ from the synthetic demo family:

    docs/img/painting.png   three chromosomes of the painting, for the README
    docs/demo/report.html   the demo's whole report, as a run gives it

Made-up DNA only (synth.py), so both may be committed. Run from this
folder (or sg/vphase inside synthetic_genealogy) after a change to the
model, the plot or the report:  python3 docs/showcase.py
"""

import sys
import tempfile
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
try:
    from vphase import cli, plot
except ImportError:              # inside synthetic_genealogy: sg/ holds the package
    sys.path.insert(0, str(HERE.parents[1]))
    from vphase import cli, plot

CHROMS = ["1", "2", "3"]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        cli.main(["demo", "--out", str(out)])
        (HERE / "img").mkdir(exist_ok=True)
        (HERE / "demo").mkdir(exist_ok=True)
        painting(out / "grandparent_segments.csv", HERE / "img" / "painting.png")
        (HERE / "demo" / "report.html").write_text((out / "report.html").read_text())
    print(f"-> {HERE / 'img' / 'painting.png'}, {HERE / 'demo' / 'report.html'}")


def painting(segments_csv, path):
    segs = pd.read_csv(segments_csv, dtype={"chrom": str})
    plot.plot(segs[segs.chrom.isin(CHROMS)], ["anna", "bo", "cia"], path)


if __name__ == "__main__":
    main()
