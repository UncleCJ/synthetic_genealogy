---
name: close-week
description: The Wednesday close for synthetic_genealogy. Use when CJ asks for the week's close, in the main checkout: draft what lands, the week's changelog, the additions review and the open branches; carry out what CJ decides.
---

# The Wednesday close

How and why: docs/working.md, section 3. This is the checklist; it does
not repeat the reasons.

Work in the main checkout. List the topic worktrees and branches first
(`git worktree list`, `git branch -vv`), then draft, in the conversation:

1. **Ready to land:** each finished branch, its squash plan (`git rebase
   -i --autosquash main`) and resulting messages; `uv run sg commits check
   main..BRANCH` clean.
2. **The week's changelog:** `uv run sg commits changelog main..BRANCH`
   per branch, one line per topic.
3. **The week's additions:** new `sg` commands, modules, files, glossary
   terms and decisions, each with its three answers (is there already a
   way? which waypoint? its kill test).
4. **Open branches:** land, keep another week, or drop; a branch open
   three weeks needs a reason.
5. **One number:** lines of docs, `sg` commands and modules, against last
   week.
6. **Cleanup:** branch outputs of landed or dropped branches.

CJ decides each item. Then, for what CJ approved:

- land each branch: rebase on main, `git merge --ff-only`, push;
- append the week to CHANGELOG.md from the trailers (`sg commits
  changelog --week YYYY-Www`), newest week first, never amending older
  weeks; commit it with the additions review and the branches' fate in
  the message (`Work: tend`);
- tag main `week/YYYY-Www` and push the tag;
- `uv run sg doclint`; rerun the pipelines (CJ's and the second family's)
  if code landed.

Nothing lands without CJ's word in the conversation.
