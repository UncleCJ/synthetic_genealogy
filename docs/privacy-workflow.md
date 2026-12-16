# Private data and the public repository

The code and ideas are public; the family's DNA and research notes are not.
They live in separate folders, so the repository holds nothing private
(2026-12-14, decisions.md; before, one `PRIVATE:` commit on top of `main`
carried the data, retired with this layout):

```
Synthetic genealogy/
  Src/            this repository: code, docs, examples (public)
  Data/<family>/  a family's data folder (private): family.toml, input/,
                  notes/, store/, cache/, output/ (data.md)
  Data/Shared/    the shared store: the archive shelf, reference files
```

- A family is found through its `family.toml`: `FAMILY_CONFIG=PATH`, or
  `Src/family.toml`, a git-ignored link to the default family's
  (`ln -s ../Data/<family>/family.toml family.toml`). Paths inside it
  (`data_dir = "."`, `[shared] dir = "../Shared"`) are read from the
  file's own folder, wherever it is linked from.
- Private files that stay in the checkout are git-ignored: the
  `family.toml` link, an agent's local instructions (`CLAUDE.local.md`)
  and its skills (`.claude/skills/`), which name the family's cloud
  folders. `.gitignore` also keeps the old private paths (`data/`,
  `data-*/`), so a copy kept in the checkout the old way cannot be
  committed by accident.
- **Taint:** a private name or kit id must not be copied from the data
  into code, docs, tests or a commit message, even as an example; use
  generic ones (Anna Example, kit X12345). `sg taint` (taint(1)) finds the
  family's names and kits in lines not yet pushed, from every family's
  family.toml and `notes/taint.txt` (add living relatives there). Run it
  before committing; the pre-push hook runs it too. It flagged a donor's
  name in a docstring on 2026-12-14, a day after it was pushed.
- The guard against pushing a private commit stays set up, cheap
  insurance: git `git config core.hooksPath hooks` (`hooks/pre-push`, and
  `hooks/commit-msg` for the message form, commits(1)); jj
  `jj config set --repo git.private-commits 'description(glob:"PRIVATE:*")'`.

## Backing up the private side

The data folder is not versioned. Its hand-kept files, which cannot be
rebuilt, are copied as plain text to a private cloud folder (Google Drive
here), at most daily, laid out like the data folder ([data.md](data.md)):

| Local (`Data/<family>/`) | Cloud | How |
| --- | --- | --- |
| `family.toml` | `<project>/config/` | `backup.py` tracks it |
| `notes/**` (errata, place map, research entries) | `<project>/notes/...` | `backup.py` tracks it |
| `store/tree_edits.json`, `tree_notes.md` | `<project>/store/` | `backup.py` tracks it |
| `PRIVATE_NOTES.md` (beside the maintainer's `family.toml`) | the mailbox folder (`Claude/`) | `backup.py` tracks it |
| small Markdown reports in `output/` | `<project>/reports/` | `backup.py` tracks them, for reading away from this computer |
| `input/*` downloads that did not come from the cloud | the archive folders they belong in | by hand, or through the connector when small |
| `output/`, `cache/`, `store/tree.sqlite` | not backed up | rebuilt by `sg pipeline` |
| the shared store (`Data/Shared/`) | not backed up | the shelf is refetched from Riksarkivet (slowly; pages behind the login need it), reference files from their public sources |

- `sg backup status` lists hand-kept files that are new or changed since
  the last backup; after uploading them, `sg backup mark` records the new
  checksums (in `cache/backup_state.json`).
- A connector carries only small text files; binary or multi-megabyte
  downloads go by hand or through a local sync client.
- Restoring: copy the cloud folder's files back into the same places, then
  `sg pipeline` rebuilds everything else (`sg tree_store rebuild` replays
  the store edits).
- A snapshot (`sg backup snapshot`, site(1)) is a copy for reading
  elsewhere, not a backup.

Notebooks go public with outputs stripped and example names.
`segments.ipynb` (the 2021 heatmap) is retired; its 2021 real-name outputs
survive in its 2021 commits on origin/main (published then, deliberately
kept).

## Parallel sessions

Each task gets its own working copy: a git worktree (`.claude/worktrees/`
for agent sessions) or a jj workspace. A new working copy has no
`family.toml` link, since it is ignored: set `FAMILY_CONFIG` to the
family's `family.toml`, or link it as above. Every working copy then reads
and writes the same data folder, so only one pipeline runs at a time (it
takes a lock).

With jj (colocated, optional), everyone working in one folder shares one
`@`: move only your own paths (`jj squash --from @ --into <change> <your
paths>`, never a bare `jj squash`), and check `jj st` right before each
step. Publish the public line only: `jj git push --remote origin -b main`.
