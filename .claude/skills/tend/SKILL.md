---
name: tend
description: The gnome for synthetic_genealogy. Use when CJ asks to tend, optionally naming an area: one area per run, consistency and simplicity only, behaviour unchanged, in its own worktree.
---

# Tend (the gnome)

What it may and may not change, how it proves safety and what it reports:
docs/working.md, section 5. Read that section first; this is the run.

1. **Area:** the one CJ named, else the next on working.md's list in
   section 5 after the last tend run (`git log --grep 'Work: tend'`).
2. **Worktree:** a new worktree and branch for the run (working.md,
   section 3); never the main checkout.
3. **Before:** `uv run sg baseline freeze` on synthetic data; tests, ruff,
   vulture and ty pass.
4. **Change** only what the area names: no features, flags, formats,
   dependencies or data-folder files; docs only where the change makes
   them wrong.
5. **After:** `uv run sg baseline compare` shows rebuilt outputs
   unchanged; tests, ruff, vulture, ty and `sg doclint` pass; commits with
   `Work: tend`, checked by `sg commits check`.
6. **Report:** area, what changed, what it found but left (as roadmap
   proposals), what it would do next. It lands only at a Wednesday close.
