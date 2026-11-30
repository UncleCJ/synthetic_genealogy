"""
Automated visual phasing of three full siblings: which grandparent each
sibling inherited, where, from their raw DNA files.

    from sg.vphase import model, labels, plot
    results = model.run({"anna": "anna.csv.gz", "bo": ..., "cia": ...},
                        parent="mum.csv.gz")
    paint, verdicts, stats = labels.label(results, ["anna", "bo", "cia"], mum, claims)

model: the inheritance-vector HMM (sides A/B, anonymous copy labels).
labels: names sides and grandparents from a parent and lineage claims.
plot: the grandparent painting.

Self-contained: imports numpy, pandas, matplotlib and its own modules only
(tests/test_smoke.py checks), so it can be split out as its own package.
"""
