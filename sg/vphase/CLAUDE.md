# vphase

Automated visual phasing of three full siblings (README.md). Commands and
files: docs/man/vphase.1.md, docs/man/vphase-files.5.md.

## Rules
- The repository is public. Committed files use synthetic or made-up
  examples only: no names of living people, kit IDs, segment data, raw
  genotypes or credentials. Real files stay outside the repository (or in
  git-ignored `data/`); hooks/pre-push refuses them
  (`git config core.hooksPath hooks`).
- Tests run on synthetic families only (`synth.py`), never on real files.
- The package imports only the standard library, numpy, pandas, matplotlib
  and itself (relatively); tests/test_vphase.py checks it.
- A long function reads as an outline: a short body calling named steps.
  `ruff check .` before committing; the limits in ruff.toml only go down.
- Code may be a readable sketch; say in its docstring what is validated
  and on what, and what is not.
- Type hints say what a function takes and gives: parameters what the
  body needs (`Iterable`, `Sequence`, `Mapping`), returns exactly what
  comes back; a recurring shape gets a name (TypeAlias, TypedDict,
  `Literal`). Python 3.11 spelling; `ty check .` is clean.
- The showcase (docs/img/, docs/demo/) is made by docs/showcase.py from
  the synthetic family only; rerun it when the model, plot or report
  changes. docs/ is kept ready to serve as GitHub Pages (relative links).
- Docs describe what exists. A command's man page changes with its flags
  and files; the README's words section with a new term.
- Before adding a module, flag or file, ask whether an existing one can do
  the job.
- This repository is split out of synthetic_genealogy (`sg/vphase` there,
  `git subtree split`); changes are made there first.
