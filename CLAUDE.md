# synthetic_genealogy

Always loaded: principles and core terms (@docs/concepts.md). Read the rest
when the task needs it, a section at a time (`grep -n '^#' FILE`):

- docs/glossary.md: every term in full, and the retired ones. Read an
  entry when a term is unclear, and before adding or renaming a term.
- docs/decisions.md: what was chosen and why. Read an area's entries
  before changing it or going against an earlier choice.

- docs/architecture.md: the modules by layer, one section per package
  (`sg/common`, `sg/readers`, `sg/genetics`, `sg/vphase`, `sg/records`,
  `sg/store`, `sg/views`). Read the package's section before changing or
  adding code there.

- docs/genetics.md, docs/records.md: how the genetics and the records work.
- docs/archive-sources.md: record series beyond the parish books (tax,
  courts, property, soldiers) and how to reach them.
- docs/lenses.md: focus, lens, page, overlay; lens designs on paper.
- docs/roadmap.md: what comes next, and the open items per area. Read it
  before proposing new work or a roadmap delta.
- CHANGELOG.md: what came in, by day; `git log` has the detail.
- docs/privacy-workflow.md: where private data lives (git and jj),
  parallel sessions, backups. Read it before any commit, rebase or push.
- docs/pipeline.md, docs/data.md: run order, the data folder's layers.
- docs/man/: man pages for the tools run by hand (index: intro.1.md).
  Read tree-edits.7.md before making tree edits or errata, and a tool's
  page before running it; update the page with its flags or files.
- README.md: the public face (for people, not for working on the code).

## Rules
- This repo is public. Committed files use generic examples only (Anna
  Example, kit X12345): no names of living people, kit IDs, segment data or
  credentials, not even in a docstring's example. A name met in the
  family's data is tainted: never copy it into code, docs or a commit
  message. `uv run sg taint` checks what is not yet pushed (taint(1)).
- Family data lives outside the repository, in the family's data folder
  (`../Data/<family>/`, found through `family.toml`, a git-ignored link;
  docs/privacy-workflow.md). Nothing private is committed.
- Load segment exports through `ftdna_io.py` / `myheritage_io.py` (via
  `kits.py` and `family.toml`); keep vendor quirks there.
- Before committing: `uv run sg taint`, `uv run ruff check .`, `uv run
  vulture`, `uv run ty check sg/common` and `uv run ty check sg/vphase
  --extra-search-path sg`; before landing, `uv run sg commits check`
  (commits(1); the commit-msg hook checks each message as it is made).
  Types are spelled for Python 3.11 while CI tests it; the other packages
  get hints when next touched. `homes.homes` is the
  model of a long function read as an outline.
- The store (`tree.sqlite`) is used only where joins need it, always with
  a CSV view beside it.
- Run the tools as `uv run sg TOOL …` (`sg` lists them, sg/cli.py), other
  Python with `uv run python3 …`; plain `python3` outside `.venv` lacks
  networkx.
- Tests run on synthetic data only, with no private files (CI depends on it).
- The roadmap keeps what is open; what was done goes to CHANGELOG.md (a
  new item under today's date, or a dated note on the part's item). After
  substantial work, add that entry and propose a short delta for
  docs/roadmap.md (closing what was done), and docs/glossary.md or
  docs/decisions.md for a new term or decision (a core term also gets its
  line in docs/concepts.md).
