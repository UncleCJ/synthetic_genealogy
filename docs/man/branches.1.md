# branches(1)

## NAME

sg branches — every branch and worktree: what is pushed, landed or open,
and what is not committed

## SYNOPSIS

    sg branches [--fetch]

## DESCRIPTION

Read-only: it deletes, lands and pushes nothing. The first line compares
main with `origin/main`. "Landed" is judged against `origin/main`, or
against the local main when that has commits to push. Then:

- **Open**: branches with a change main lacks;
- **Nothing to land**: landed, or no commits yet;
- **Unrelated history**: branches that share no commit with main;
- **Before landing**: `fixup!` and `squash!` commits to fold, open
  branches that include another, and the files where an open branch
  conflicts with main or with another (tried with `git merge-tree`, which
  touches no worktree);
- **Worktrees on no branch**: such as those the desktop app keeps to reuse;
- **On the remote, landed**: remote branches main already holds.

| Column | Counts |
| --- | --- |
| to land | commits whose change main lacks; a rebased or cherry-picked commit counts as landed, one squashed or edited on the way does not |
| only here | commits on no remote: lost with this machine |
| behind | main's commits the branch lacks |
| uncommitted | the file, or how many, in the branch's worktree; ignored files are not counted |

## OPTIONS

`--fetch` — fetch `origin` first. Without it the answer is as of the last
fetch, whose time the first line gives.

## SEE ALSO

commits(1), docs/working.md (section 3), `git help cherry`.
