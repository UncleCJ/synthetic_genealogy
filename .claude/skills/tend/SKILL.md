---
name: tend
description: The gnome for synthetic_genealogy. Use when CJ asks to tend, optionally naming an area: one area per run, through four lenses (tidiness, simplification, performance, alignment), behaviour unchanged, in its own worktree.
---

# Tend (the gnome)

What it may and may not change, how it proves safety and what it reports:
docs/working.md, section 5. Read that section first; this is the run.

1. **Area:** the one CJ named, else the next on working.md's list in
   section 5 after the last tend run (`git log --grep 'Work: tend'`).
2. **Worktree:** a new worktree and branch for the run (working.md,
   section 3); never the main checkout. Note the files other open
   branches change (`git diff main...topic --stat`) and keep off them.
   Size the run (area, plan, rough time) in one line, then go on.
3. **Before:** `uv run sg baseline freeze` on synthetic data; tests, ruff,
   vulture and ty pass.
4. **Change** what the lenses find in the area, behaviour unchanged: fix
   it, write it up, or hand a self-contained piece to a subagent or a
   session. Behaviour, flags, formats, dependencies, removals and
   decisions become proposals; data folders are never touched. Small
   commits, one concern each; time numbers for performance changes.
5. **After:** `uv run sg baseline compare` shows rebuilt outputs
   unchanged; tests, ruff, vulture, ty and `sg doclint` pass; commits with
   `Work: tend`, checked by `sg commits check`.
6. **Report:** area, what changed, what it found but left (as roadmap
   proposals), what it would do next. It lands only at a Wednesday close.
