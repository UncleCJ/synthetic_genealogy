# Design: one output per branch, one server

Agreed 2026-12-15 with the ways of working ([working.md](../working.md));
not built. Its roadmap item is in section 1, "Ways of working".

## The rule

| What | Where | Copies | Written by |
| --- | --- | --- | --- |
| caches (`cache/`, the shared store) | data folder; shared store | one, shared | any code; writes are atomic (temp file, then rename) |
| rebuilt (`output/`, `tree.sqlite`) | `output/<branch>/` | one per branch, main's at `output/main/` | that branch's code only |

**A branch's output** carries a `BUILD.json`:
- branch, commit, and whether the code had uncommitted changes;
- time and kind of work;
- one line on what to look at ("Geography: the layer menu dims layers
  outside the view").

**One server for everything.** `sg serve` runs once and stays up. It lists
the branch outputs (newest first, each with its line) and serves them side
by side. `/` opens main. Having something new to show means writing a
fresh branch output; nothing overrides anything, and main and a branch can
be compared in two tabs. serve.py's review page writes
`notes/reviews.tsv`, so it runs only on main's output.

Never write another branch's output, or `notes/` and `input/` outside
research work. Results of another session's branch are read from
`output/<topic>/`.

## To build

- the output folder per branch (config.py routes `output` by branch);
- `BUILD.json`;
- serve's index of branch outputs;
- atomic cache writes;
- dropping the one-pipeline lock, if nothing else needs it;
- `.envrc` per worktree setting `FAMILY_CONFIG`.

## The three answers

Is there already a way? Partly: worktrees and the pipeline lock
(privacy-workflow.md, "Parallel sessions"), which this replaces. Waypoint:
1, one coherent codebase, and how it is worked on. Kill test: after four
weeks, no session has shown another's output by mistake, and CJ uses one
server.
