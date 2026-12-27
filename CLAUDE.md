# synthetic_genealogy

Always loaded: principles and core terms (@docs/concepts.md). Read the rest
when the task needs it, a section at a time (`grep -n '^#' FILE`):

- docs/glossary.md: every term in full, and the retired ones; read before
  adding or renaming a term. docs/decisions.md: what was chosen and why;
  read an area's entries before changing it.
- docs/architecture.md: the modules by layer, a section per package; read
  the package's section before changing code there.
- docs/genetics.md, records.md, views.md: how the genetics, the records
  and the pages work; docs/primers/: the models read end to end;
  docs/archive-sources.md: record series beyond the parish books.
- docs/working.md: how we work, in full. docs/privacy-workflow.md: where
  private data lives; read it before any commit, rebase or push.
- docs/roadmap.md: what is open, by waypoint; read it before proposing
  work. docs/design/: designs for unbuilt work, linked from the roadmap.
- docs/pipeline.md, docs/data.md: run order, the data folder's layers.
- docs/man/ (index intro.1.md): every tool run by hand and file format.
  Read tree-edits.7.md before tree edits or errata, and a tool's page
  before running it; update the page with its flags or files.
- CHANGELOG.md: what landed, by week. README.md: the public face.

## How we work (docs/working.md has the rest)

- Say your kind of work at the start: feature, explore, sources, research
  or tend. It decides where you work, what you may write and when you are
  done (docs/working.md, table). Research runs on main's checkout and
  commits nothing; the others work in their own worktree and branch.
- One way per task. Before adding a tool, module, file, term or guard,
  answer in its commit or decision: is there already a way? which
  waypoint? how will we know it's worth keeping?
- Status lives only in docs/roadmap.md; other docs describe what exists.
  Unbuilt designs go in a design doc (docs/design/NAME.md), linked from
  their roadmap item.
- A commit carries its docs: man page, roadmap item closed, findings and
  numbers in its message, trailers `Work:` and (when a user would notice)
  `Changelog:`. Numbers from runs never go in docs.
- Branches are yours to rewrite (fixup!, squash!); main moves only by
  ff-only at the Wednesday close. Never write notes/ and input/ outside
  research work.

## Rules

- This repo is public. Committed files use generic examples only (Anna
  Example, kit X12345): no names of living people, kit IDs, segment data or
  credentials, not even in a docstring's example. A name met in the
  family's data is tainted: never copy it into code, docs or a commit
  message. `uv run sg taint` checks what is unpushed (taint(1)).
- Family data lives outside the repository, in the family's data folder
  (`../Data/<family>/`, found through `family.toml`, a git-ignored link;
  docs/privacy-workflow.md). Nothing private is committed.
- Load segment exports through `ftdna_io.py` / `myheritage_io.py` (via
  `kits.py`, `family.toml`); quirks there, header spellings in `rules/`.
- Before committing: `uv run sg taint`, `uv run sg doclint`, `uv run ruff
  check .`, `uv run vulture`, `uv run ty check sg/common` and `uv run ty
  check sg/vphase --extra-search-path sg`; before landing, `uv run sg commits check`
  (commits(1); the commit-msg hook checks each message as it is made).
  Types are spelled for Python 3.11 while CI tests it; other packages get
  hints when next touched. `homes.homes` models a long function as outline.
- The store (`tree.sqlite`) is used only where joins need it, always with
  a CSV view beside it.
- Run the tools as `uv run sg TOOL …` (`sg` lists them), other Python with
  `uv run python3 …`; plain `python3` outside `.venv` lacks networkx.
- Tests run on synthetic data only, with no private files (CI depends on it).
- The roadmap keeps what is open; the commit that does the work closes
  its item. What lands reaches CHANGELOG.md at the Wednesday close, one
  line per topic from the `Changelog:` trailers (`sg commits changelog`).
  After substantial work, propose glossary or decisions entries for a new
  term or decision (a core term also gets its line in concepts.md).
