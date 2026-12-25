<div align="center">

# Synthetic Genealogy

Family history where each kind of evidence checks the others: DNA, the family tree, church records and the places they name.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/) [![Tests](https://github.com/UncleCJ/synthetic_genealogy/actions/workflows/tests.yml/badge.svg)](https://github.com/UncleCJ/synthetic_genealogy/actions/workflows/tests.yml)

</div>

<div align="center">

### Släktforskare? Läs det här först

Det här är mitt hobbyprojekt för att låta släktträdet, kyrkböckerna, orterna och DNA-tester pröva och stödja varandra. Du behöver inte kunna något om DNA, och du behöver ingen AI. Allt är vanliga program som körs på din egen dator, och din data stannar hos dig. Vill du prova? Hör av dig, så sätter vi oss tillsammans.

</div>

<details>
<summary>Läs mer på svenska</summary>

- Från arkivsidan: programmen läser en vanlig GEDCOM-export, till exempel från MyHeritage. Varje ortnamn knyts till sin socken (med Riksarkivets referenskod) och, där det går, till gården. Varje källhänvisning blir volym och sida i husförhörslängden. Du får se vilka år som saknar källa, och vilken volym som skulle täcka luckan, plus en karta över varje anfaders liv.
- Arkivsidorna: de citerade sidorna sparas på din dator och läses där (Apple Vision och Riksarkivets öppna handskriftsmodell), så att sidnumret på bilden kan jämföras med arkivets och källhänvisningens.
- Från DNA-sidan: har några syskon testat sig, gärna med en förälder, kan programmen räkna ut vilken farfar, farmor, morfar eller mormor varje bit DNA kommer ifrån. Då hamnar varje DNA-matchning på en gren i trädet, och trädet och DNA:t kontrollerar varandra.
- Om AI: jag har skrivit mycket av koden med hjälp av AI. Det är bekvämt, men inget du behöver för att använda verktygen.
- Om integritet: inget laddas upp någonstans. DNA-uppgifter är känsliga enligt GDPR, så allt personligt stannar i en privat mapp.
- Delar du dina MyHeritage-matchningar med mig: [så laddar du ned segmenten](docs/myheritage-download.sv.md).
- Vill du prova på egen hand: ladda ner [zip-filen](https://github.com/UncleCJ/synthetic_genealogy/archive/refs/heads/main.zip), packa upp allt och dubbelklicka på `Start.command` (Mac) eller `Start.cmd` (Windows). Sedan får du frågor på svenska, och sidorna byggs och öppnas. Första gången varnar datorn för ett okänt program (Mac: *Systeminställningar → Integritet och säkerhet → Öppna ändå*; Windows: *Mer information → Kör ändå*), och uv hämtas, ett litet program som i sin tur hämtar Python och resten, ungefär 300 MB. Allt hamnar i programmets mapp. Går något fel erbjuds du en rapport utan namn och DNA som du kan mejla mig; inget skickas av sig självt.
- Det här är ett pågående projekt, inte en färdig tjänst. Resten av sidan är på engelska och mer teknisk.

</details>

## Contents

- [What it is](#what-it-is)
- [Who it's for](#who-its-for)
- [Keeping your research private](#keeping-your-research-private)
- [Trying it](#trying-it)
- [Your own copy, issues and contributions](#your-own-copy-issues-and-contributions)
- [Showcase](#showcase)
- [Documentation](#documentation)
- [Background](#background)
- [Related tools](#related-tools)
- [License](#license)

## What it is

Genealogy's evidence is scattered: DNA results with one vendor, the family tree with another, church records in archives and their indexes, places on maps. Each piece is partial, and together they can check one another. This project connects them, working from ordinary exports: a GEDCOM file, vendor segment and match lists, and raw DNA files where relatives lend them.

- **Records.** Every place in the tree goes to its parish (with Riksarkivet's reference code) and, where it can, to a farm or village; every citation becomes a volume and page. Residences become stays, the years no volume covers are listed with the volumes that would cover them, and each ancestor's life becomes a map.
- **Archives.** The cited pages are kept offline as a browsable shelf and read on your own machine (Apple Vision, and Riksarkivet's open handwriting model), so the page number written on each image can be checked against the archive's label and the tree's citation; matching the cited person on the page comes next.
- **DNA.** Siblings' raw data, ideally with a donor parent, are painted onto the four grandparents' copies of each chromosome, and every match segment is placed on one grandparent. The tree and the DNA then check each other: for one sibling, 271 of 290 segments from tree-linked matches land on the grandparent their tree path predicts, and all but one of the rest come from matches linked to the tree only by a common name. The phasing is also a small tool of its own, [vphase](https://github.com/UncleCJ/vphase), for anyone with three siblings' and a parent's raw data.

It aims to be the integrating layer: phase-aware, copy-specific inference is the gap no current tool fills. Nothing edits the master tree; corrections are kept beside it with sources, so every view can be rebuilt and every disagreement stays visible. The code is meant to be read; trust a result only where a check says so.

**Geography: one couple's lives on a map.** A husband chosen in the geography view, his wife added with one click: each one's dated events numbered in order and joined into a path, beside their household examinations. The table below the map gives the date, the farm or village, how precisely it is placed, and whether it comes from a cited record or only from the tree.

![Pair map: a couple's events and records on one map](docs/img/geography_pair.png)

(People are pseudonymised; more views under [Showcase](#showcase).)

## Who it's for

My own family's research comes first. After that, a few pilots, who talk to me before they try it, and anyone who wants to read the code, learn from it or run their own copy. It is not a public service.

## Keeping your research private

The code is public; the family's DNA and research are not. The project treats that as a feature, not an afterthought:

- **A data folder in layers** by what a file is: `input/` (downloads as received, never edited), `notes/` and `store/` (kept by hand), `cache/` and `output/` (rebuilt) ([docs/data.md](docs/data.md)).
- **Private data outside the repository:** each family's data folder lives beside the code (`Data/<family>/`), found through its `family.toml`; nothing private is committed, and a git pre-push hook refuses a private commit or a tainted line all the same ([docs/privacy-workflow.md](docs/privacy-workflow.md)).
- **Backups outside git:** `sg backup status` lists hand-kept files that changed since the last backup to a private cloud folder, and `sg backup mark` records them; everything else is rebuilt by `sg pipeline`.
- **Data exports:** `sg backup snapshot` writes the outputs and notes as one dated zip that its own copy of `serve.py` can browse on another computer.
- **A research log:** questions, hypotheses and findings as dated entries that cite the computed output ([schema](research/README.md); the entries stay private).
- **A pseudonymised showcase:** `sg showcase` makes the public screenshots on this page, with a check for names and ids.

## Trying it

The easiest way is together with me: get in touch. On your own:

1. **Download** the [zip file](https://github.com/UncleCJ/synthetic_genealogy/archive/refs/heads/main.zip) and unpack all of it.
2. **Double-click** `Start.command` on a Mac, `Start.cmd` on Windows.
3. **Answer the questions**, in Swedish or English: where to keep your files, what they are, whose DNA it is and whom the tree should start from. Then the pages are built and opened. A GEDCOM export of your tree is enough to begin with; add the DNA segment and match lists you have downloaded, zipped or not. Your files are never changed.

Do the same again to look at the pages, or when you have new files.

The computer will warn you the first time, since the program isn't signed by a company it knows. On a Mac: close the warning, open *System Settings → Privacy & Security*, scroll down and choose *Open Anyway*. On Windows: *More info → Run anyway*. It is in daily use on a Mac; Windows is new, so tell me how it goes.

**What it needs.** One thing: [uv](https://docs.astral.sh/uv/), a small free program that fetches the right Python and the packages listed in `pyproject.toml` (pandas, NumPy, Matplotlib, NetworkX, tabulate), in the exact versions of `uv.lock`. You don't need Python beforehand. If uv isn't on your computer, the start asks and then fetches it from its makers, astral.sh. It takes an internet connection and about 300 MB, the first time only. All of it goes into `.uv/` and `.venv/` in the program's folder: throw the folder away and nothing is left. If you have uv already, that one is used, with its own folders.

**In a terminal** (and on Linux), with [uv installed](https://docs.astral.sh/uv/getting-started/installation/):

```bash
git clone https://github.com/UncleCJ/synthetic_genealogy.git
cd synthetic_genealogy
uv run sg start
```

**By hand instead:** `uv run sg intake ../my-family --write` drafts the settings (`family.toml`, `notes/accessions.toml`) with `TODO` where you decide. Then, with `FAMILY_CONFIG=../my-family/family.toml` in the environment, `sg check` says what your files let you see and which one would add the most, `sg pipeline --keep-going` builds, and `sg serve` shows the pages.

**If something goes wrong,** or a file isn't recognised, there is a report for me, linked from the first page (`output/report.txt`, written at each build; `uv run sg report` writes it anew), a text you can email me, with names, kits and values left out. It sends nothing by itself.

**What leaves your computer.** The pipeline asks Riksarkivet about the archive references your tree cites, by their codes, and OpenStreetMap about places in your tree that the program doesn't know, by name, without parts that hold a street or a number. The map pages fetch their maps from OpenStreetMap when you open them. Some tools you run by hand look up more: places at Wikidata and Riksarkivet's TORA, and with `sg other_trees --wikitree` your ancestors born over a century ago, by name and birth year. DNA is never sent.

`sg` alone lists every tool, each with a man page ([docs/man/intro.1.md](docs/man/intro.1.md)); [docs/pipeline.md](docs/pipeline.md) walks through the steps, and `examples/family.example.toml` shows all that `family.toml` can say. For several families, keep one folder each and point `FAMILY_CONFIG` at the one you want.

## Your own copy, issues and contributions

Clone it, fork it, take what is useful: the licence is MIT. If you keep real DNA or family data in your copy, clone it rather than forking on GitHub (a fork of a public repository is public), and set up the guard that refuses to push private commits. [CONTRIBUTING.md](CONTRIBUTING.md) has the steps, and how to take in later changes.

Questions, bugs, ideas and reports from running it on other families go in the [issues](https://github.com/UncleCJ/synthetic_genealogy/issues), where the open design questions are kept too. Pull requests are not accepted for now. In a copy, "I" and "my family" in these docs are still the upstream author, and the figures come from the author's data.

## Showcase

The screenshots below come from one family's own data, as of December 2026. Places, parishes, volumes and pages are left as they are; people are pseudonymised ([showcase.py](sg/views/showcase.py)). Only ancestors from the great-grandparents back are shown, each named by Ahnentafel number and lineage code: No. 12 · MFF is the mother's father's father. Their children and spouses born before 1900 are named after them ("Son 3 of No. 38"). Colours are the four grandparent branches (FF, FM, MF, MM).

**Family: one person in focus.** A great-grandfather, No. 12 · MFF: four generations up, his parents' household and his own, each person with a lifeline on one time scale (the tick is the marriage; a life with no recorded end fades). Two sons born the same day are twins. Over each household, how its parent links are supported: read in a record, found on one page by the citation check, or the tree alone. Below are his life events in date order: residences, occupations, his moves and his parents' (who moved along, who was there already, how far), and what happened around him (children born, the last grandparent's death), linked to the people involved. Further down (not shown), his references, volume by volume and page by page. A line on top says how the focus is related to No. 1, with the people along the path as links. Clicking anyone moves the focus.

![The family page on a great-grandfather: pedigree, households with lifelines, life events](docs/img/family.png)

**Family: walking sideways.** The focus can leave the direct line. Here it is a 3× great-uncle, one of twelve children: the lifelines show at a glance who reached old age and whose end the records don't give. The pedigree and the colours still say where he sits: his parents' colour is the FF branch's, and his sister No. 19, the direct ancestor, has 3 tree-linked matches.

![The family page on a 3× great-uncle in a household of twelve](docs/img/family_household.png)

**DNA: one sibling's chromosomes painted by grandparent.** For each chromosome, the paternal lane sits above the maternal one. Pale blocks are the grandparent copies decoded from the siblings' and the mother's raw data. Placed match segments of 12 cM or more lie on top, with tree-linked ones darker. Each block is labelled with its support: the number of match segments placed on it, ✓ tree-linked segments that agree with its grandparent, and ✗ those that don't. The ✗ are the cases worth opening first.

![A sibling's grandparent painting with placed match segments and per-block support](docs/img/painting.png)

**Archives: the references.** Each parish carries its Riksarkivet archive code and Wikidata item, with a bar showing how its citations are sourced; the densest farms are listed with every volume and page cited for them. A chosen parish shows its volumes by series, page by page, and its farms and villages on the map; one volume's farms can be coloured by page, to see the order the book walks through the parish.

![Archives: parishes with archive codes, farms with every cited volume and page](docs/img/archives.png)

**Geography: every located event, filterable like a tag browser.** Facets by time, layer, event type, branch, precision of place and date, and parish. Clusters show the colour mix of their points as a ring. The address bar keeps the filter, so any view can be linked.

![All located events of the ancestors, coloured by grandparent branch](docs/img/geography_branches.png)

**Geography, one branch at a time.** The same view and map frame, filtered to each grandparent branch in turn (FF, FM above; MF, MM below). The time facet re-ranges to the filter, so each panel also shows how far back that branch's places reach: from the 1570s on the father's father's side, the 1760s on the mother's mother's.

![The geography view filtered to each grandparent branch in turn, two by two](docs/img/geography_by_branch.png)

## Documentation

| Document | What it covers |
| --- | --- |
| [docs/concepts.md](docs/concepts.md) | Principles and core terms, in brief |
| [docs/glossary.md](docs/glossary.md) | Every term in full, and the retired ones |
| [docs/decisions.md](docs/decisions.md) | The decisions taken along the way |
| [docs/genetics.md](docs/genetics.md) | How the genetics work: phasing, placement, the copy model, recursive deduction |
| [docs/records.md](docs/records.md) | How the records work: place strings, volumes, residences, the store |
| [docs/views.md](docs/views.md) | The view model (focus, lens, page, overlay) and what each page shows |
| [docs/archive-sources.md](docs/archive-sources.md) | Record series beyond the parish books, and how to reach them |
| [docs/architecture.md](docs/architecture.md) | How the modules fit together, by layer |
| [docs/pipeline.md](docs/pipeline.md) | Each step in run order, with an anonymised run |
| [docs/man/intro.1.md](docs/man/intro.1.md) | The man pages: every tool run by hand and every file format |
| [docs/data.md](docs/data.md) | The data folder's layers and viewing the results |
| [docs/myheritage-download.md](docs/myheritage-download.md) | Downloading MyHeritage segments, for donors sharing theirs ([svenska](docs/myheritage-download.sv.md)) |
| [docs/privacy-workflow.md](docs/privacy-workflow.md) | Where private data lives, the guards, backups |
| [docs/source-terms.md](docs/source-terms.md) | What we fetch, keep and publish from whom; how tools treat providers |
| [docs/working.md](docs/working.md) | How we work: kinds of work, branches, commit messages |
| [docs/roadmap.md](docs/roadmap.md) | What comes next, by waypoint |
| [docs/design/](docs/design/) | Designs for unbuilt work, each linked from its roadmap item |
| [CHANGELOG.md](CHANGELOG.md) | What landed, by week |
| [gazetteer/README.md](gazetteer/README.md) | The public gazetteer of parishes and farms |
| [research/README.md](research/README.md) | The research log's entry format |

## Background

The project started as an enumeration of what a "synthetic genealogy" could combine, written in October 2020 ([Synthetic Genealogy.md](https://gist.github.com/UncleCJ/6f9b36f55214e1d9ca5d128a9854e9f3)). Its 2026 revision, which marked each facet by where it stood and surveyed the tool landscape, is kept as the [README at commit ec4b7e0](https://github.com/UncleCJ/synthetic_genealogy/blob/ec4b7e066de1b1f5631f5c68095a069da517ecaf/README.md).

## Related tools

This project reads several of these tools' outputs and leans on public
archives; it does not replace them.

| Tool | What it does | Here |
| --- | --- | --- |
| [Genetic Affairs](https://dna-explained.com/2022/02/21/autokinship-at-gedmatch-by-genetic-affairs) | AutoCluster, AutoSegment, AutoTree, AutoKinship | AutoCluster runs are read |
| [DNA Painter](https://dnapainter.com) | Manual chromosome mapping, WATO | backups are read, and the painting is written back |
| [GEDmatch](https://www.gedmatch.com) | One-to-one and one-to-many comparisons | one-to-one pages validate the phasing |
| [Borland Genetics](https://borlandgenetics.blogspot.com/2024/09/explore-advanced-chromosome-mapping.html) | Ancestor DNA reconstruction from relatives' raw data | a different route to grandparent copies |
| [BanyanDNA](https://www.yourdnaguide.com/ydgblog/wato-plus-vs-banyandna) / WATO | Ranks pedigree hypotheses from shared cM | relationship hypotheses without segment positions |
| [Gramps](https://gramps-project.org) | Open-source genealogy program | opens the store's GEDCOM export |
| [Underlay](https://underlay.mit.edu) | A distributed graph of assertions with provenance | the model for how assertions are stored |

Archives and open data: [Riksarkivet](https://riksarkivet.se), [Wikidata](https://www.wikidata.org), [OpenStreetMap](https://www.openstreetmap.org).

How assertions are stored follows the core idea of the [Underlay](https://underlay.mit.edu) from
MIT's Knowledge Futures Group: contested or contradictory statements are
stored together with their context and chains of provenance, and
evaluation is left to separate layers. Their own
[short intro](https://notes.knowledgefutures.org/pub/underlay-short-intro)
uses a genealogical example. Wikibase offers the same shape in practice
(statements with qualifiers, references and ranks), and could link private
families to public anchors on Wikidata.

## License

Code: [MIT](LICENSE). The gazetteer's data draws on Wikidata, Riksarkivet and OpenStreetMap, whose own terms apply to it ([gazetteer/README.md](gazetteer/README.md)).
