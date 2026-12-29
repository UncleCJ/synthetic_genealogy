"""
Automated visual phasing of three full siblings: which grandparent each
sibling inherited, where, from their raw DNA files.

    from vphase import model, labels, plot
    results = model.run({"anna": "anna.csv.gz", "bo": ..., "cia": ...},
                        parent="mum.csv.gz")
    paint, verdicts, stats = labels.label(results, ["anna", "bo", "cia"], mum, claims)

model: the inheritance-vector HMM (sides A/B, anonymous copy labels).
anchors: segments.csv + relatives.csv -> lineage claims.
dnapainter: DNA Painter backups -> lineage claims.
labels: names sides and grandparents from lineage claims (and a parent's kit).
plot: the grandparent painting.
lineage, intervals: lineage codes and segment overlap (synthetic_genealogy,
where this package is sg.vphase, imports them from here).

Files: docs/man/vphase-files.5.md.

Self-contained: imports numpy, pandas, matplotlib and its own modules only
(tests/test_vphase.py checks), so it can be split out as its own package.
"""
