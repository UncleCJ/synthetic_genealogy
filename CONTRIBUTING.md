# Contributing, forking and learning from this project

This is one person's research project, published so that others can read it,
run it and build on it. For now that shapes what kinds of help work:

- **Issues are welcome**: bugs, questions, ideas, and reports from running it
  on your own family. The [issue forms](https://github.com/UncleCJ/synthetic_genealogy/issues/new/choose)
  ask for what helps. Open questions about the design are kept as issues too,
  so reading and commenting on [the open ones](https://github.com/UncleCJ/synthetic_genealogy/issues)
  is a good way in.
- **Pull requests are not accepted for now.** Reviewing and maintaining
  outside code is more than the project can take on. If you have changed
  something, open an issue that describes it and links your branch; an idea
  may be taken up, written again here in the project's own style.
- **Forks and clones are welcome.** The licence is MIT. Credit and a link back
  are appreciated.

## Your own copy

The repository holds generic code only. Everything about a family is read
from `family.toml` and the family's data folder, so a copy run on another
family needs no change to the code. The project keeps each family's files in a
folder beside the repository, never in it
([docs/privacy-workflow.md](docs/privacy-workflow.md)); a `family.toml` and
`data/` inside the checkout, the quick start below, are git-ignored too.

**A fork of a public repository is public.** GitHub's Fork button makes one,
and it cannot be made private. If you will keep real DNA or family data in
your copy, clone instead, and keep it local or push it to a private
repository of your own:

```bash
git clone https://github.com/UncleCJ/synthetic_genealogy.git
cd synthetic_genealogy
git remote rename origin upstream               # this repository, for updates
git config core.hooksPath hooks                 # refuse to push private commits
cp examples/family.example.toml family.toml     # then describe your own kits, exports and tree
```

Use a public fork when you want to publish code changes, and keep the family's
files out of it all the same. Either way, `hooks/pre-push` refuses to push a
commit that holds `data/`, `family.toml` or a `PRIVATE:` subject. jj does not
run git hooks; see [docs/privacy-workflow.md](docs/privacy-workflow.md) for
its own guard.

To take in later changes, rebase your own commits on top:

```bash
git pull --rebase upstream main
```

## Reading the docs in a copy

The docs describe this repository. Where they say "the maintainer", "my
family" or "CJ", that is the upstream author; figures such as "271 of 290
segments" come from the author's own data. [docs/roadmap.md](docs/roadmap.md)
is the upstream plan, not a promise to anyone. `CLAUDE.md` holds the
project's rules for coding agents, and they apply in a copy as well.
