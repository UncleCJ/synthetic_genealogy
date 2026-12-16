# Changelog

What the project gained, newest first: by ISO week from 2026-W52, one line
per topic from the commits' `Changelog:` trailers, written at the Wednesday
close (docs/working.md); by the day each part came in before that, with
later changes to a part noted under it (as `MM-DD:`).
The commit log has the detail, the numbers and the why (`git log -i --grep
NAME`); what comes next is in [docs/roadmap.md](docs/roadmap.md).

## 2026-12-16

- **Commit messages checked, and the changelog read from them**
  (`sg commits`, commits(1)): `check` holds messages to the project's
  form (subject of 72 characters without a period, body wrapped at 72,
  one `Work:` trailer naming the kind of work, at most one `Changelog:`
  line, no tainted word), and `hooks/commit-msg` runs it on each new
  commit. `changelog` prints the `Changelog:` trailers by ISO week, for
  the Wednesday close. The history was rewritten to that form the same
  day: every commit carries `Work:`, and 192 a `Changelog:` line.
- **A branch can be declared endogamous:** an `[[endogamy]]` entry in
  assertions.toml names a lineage code whose families marry each other
  across generations, so a match there is related by the path the tree
  holds and by others it does not. The cM test then stops rejecting a
  name join for sharing too much through that branch — and nothing
  else: the floor still applies, since unknown paths only ever add DNA,
  so a join sharing too little is still caught. Spared joins stay in
  `assertions_rejected.csv` with `kept_because` saying why
  (`relationship_check.suspect_endogamy`, glossary, decisions.md).
  Declared on one family's maternal side it spares 6 of 7 rejects,
  leaving only a true impostor at 14x its band, and lifts sides from 260
  segments to 440 and tree assertions from 85 to 216.
  **It also spends accuracy where it buys coverage:** dissents go from 2
  to 31, and all 31 are on the declared branch (16 MF, 15 MM, none on F).
  The cause is the one the flag suppresses — a match related by several
  paths has no single `via` code, so the tree's shortest path names the
  wrong ancestor. Suppressing the cM test does not fix the code, it stops
  us noticing.
  Same day, the answer to that: a join through a declared branch is
  **weighed down by a measured factor**, not a chosen one
  (`relationship_check.share_through`) — the simulated median for the
  path over the observed total, which is the share of the DNA that path
  can account for. A match 3x over its band counts about a third. The
  discount applies to a confirmed `[[identity]]` too, since endogamy
  undermines the code and not the person. Dissents fall 31 -> 16 and
  weights spread from 0.30 to 3.00. Agrees fall with them, 45 -> 22, and
  unclear rises 129 -> 167: on a branch relatedness arrives several ways,
  "unclear" is usually the true answer, and the flag's real yield is the
  placement it unlocks (440 sided segments against 260) rather than
  confident verdicts.
- **The band's floor is the simulated minimum, not a percentile:** its
  two ends are not the same kind of thing. Sharing far more than a path
  allows is the signature the test hunts, so the ceiling stays the 99th
  percentile; sharing less is ordinary luck, and how much less is
  meaningful varies by path (first cousins never fell below 408 cM
  against a median of 839; second cousins once removed reached 7 against
  117). A minimum is strict where the distribution is tight and
  permissive where it is not, and is nobody's invented number. Two true
  near-misses stop being dropped.

## 2026-12-15

- **A match the tree places names the side of its own segments:**
  placement took a side from a mother's list, phased siblings, or a
  relative whose own export shares the same match; a tree-placed match
  was read only by the copy model, which wants a grandparent and so
  dropped the codes that are all side (`match_placement.sides_from_tree`,
  fed by `documented_anchors.tree_sides`). It needs no export of the
  relative's. On a family of two sisters with no parent kit, where all
  20,800 segments were unsided: 260 segments and 8,313 cM sided, 106 with
  a grandparent, the largest contributor a paternal half-sister at "F".
- **A name join weighed against the cM it implies:** `relationship_check`
  reads the closest tree path as (up, up, half) and asks whether the
  observed total falls inside the band the simulator gives that path — a
  band, since the spread swamps the mean and a point test throws away
  true relatives. Its ends differ in kind: the ceiling is the 99th
  percentile, the floor the simulated minimum, since sharing too much is
  the signature being hunted while sharing too little is ordinary luck
  (decisions.md). A contradicted join is dropped and kept in
  `assertions_rejected.csv`; a confirmed `[[identity]]` is reported and
  kept (decisions.md). The band is asked about the donor who shares most,
  never the family's sum: a path predicts what one person shares, and
  summing two sisters put a true half-sibling far above her own band.
  Blunt by choice: on one family 7 joins of 19 — one a true impostor at
  14× its band, the rest 1.1× to 2.8× over and all in one endogamous
  region, where the tree is likelier to be missing paths than the join to
  be wrong.
- **Confirmed identities reach the tree-link assertions:**
  `documented_anchors` passed the `[[identity]]` links to the 20 cM
  waiver but not to the name join itself, so a confirmed link whose
  vendor name differs from the tree's — a compound surname where the
  vendor shows one word, a married name — produced no assertion at all,
  the one thing identities are for. Every other caller passed them. On a
  third family's data: 233 tree assertions → 255, verdicts 222 → 244,
  agrees 37 → 46, dissents unchanged, the new ones on a paternal
  great-grandparent line that had almost nothing speaking for it.
- **Places without Sweden, län first:** every view shows places through
  the place hierarchy (the family view's life events and the archives
  view's event places too), with the län before the landskap as
  MyHeritage writes them and ", Sweden"/", Sverige" left out (every tree
  is Swedish; not configurable yet). "From X to Y" reads as a move, and
  brackets holding commas as parts.
- **Shelf images from the citation check:** a citation with a page no
  label or written number places gets the image the check read the
  person's row or farm on, with `shelf_how` saying so ("row found",
  "farm read"; else "page"), shown as "bild N (read)": 68 more links on
  the maintainer's tree. A lone page label on a volume's last images
  that jumps far past the run ("Sida 1004" after 503) no longer counts as
  its last page, so a page MyHeritage counted by sides is halved there
  too. The archives page says "no page labels at Riksarkivet" or "page
  past the volume's last label" instead of "outside the known pages".
  `sg shelf fetch --only TEXT` limits a fetch to the volumes named (by
  image-series id or the family's volume name), so the images such a
  change brings for one volume come without the rest.
- **The shelf knows why it holds each image:** fetch, rush and sweep note
  every image they take in the volume's `fetched.tsv` (a citation's image
  or page, a guess or second look for a page, the image after one, index,
  scout, sweep's tag); `sg shelf why --backfill` gives the images taken
  before a why from today's rules, marked backfilled, and counts them all.
  On the shared shelf 384 images (0.6 GB) stay unknown: hand runs no rule
  explains. The shelf's README lists each volume's commonest whys.
- **Named volumes matched through the parish list:** a citation naming
  parish, series and volume whose archive neither the tree nor
  Riksarkivet's search gave now gets it from the parish list: a town's
  congregation ("Halmstad"), the name without its town ("Göteborgs Haga"),
  namesakes told apart by the citation's county letter or the person's
  other parishes, and the volume's years checked against the citation's.
  Hand decisions in `gazetteer/parishes.toml` win. Each family's
  `archive_resolution.tsv` lists the archives found and the names left
  open; on three families 364 of 709 open named volumes found.
- **Shelf prune:** `sg shelf prune` trashes the guesses and following
  images fetched for a cited page once the citation check has found its
  row or farm, in every family on the shelf, and the filming cards,
  keeping their read text and a line each in the volume's `pruned.tsv`
  (what it was fetched for, the verdicts, size, sha256); fetch does not
  take them again. A dry run unless `--apply`; on the shared shelf about
  2,350 images, 3.8 GB of 19.
- **Parish namesakes kept apart by county and town:** a gazetteer parish
  is taken for a place string only when a county or town written beside
  it fits; otherwise the parish list's namesake is ("Göteborgs Haga" and
  "Haga, Göteborg" no longer land on Haga in Uppland; likewise Bromma in
  Skåne, Fors in Jämtland). The gazetteer's Sunne, filled by name with
  the Jämtland parish, is the Värmland one its farm lies in.

## 2026-12-14

- **Geography view, room for the map:** buttons under the zoom hide the
  side panel and the table (remembered), give the map the whole window
  (Esc returns) or the whole screen. The side panel is wider (360 px), so
  a person's name and count stay on one line. The layer menu follows the
  view: layers outside it are dimmed and listed last, with "n of m in
  view".
- **Matching old maps** (`sg maplayers --candidates`, `--check`;
  `mapmatch.py`): a matched point's spot today can be named (`tora:`,
  `osm:node/`, `osm:way/`, `cross:way/…,way/…`) and resolves from
  OpenStreetMap data cached in the shared store. `--candidates` lists
  today's spots worth matching around a farm; `--check` prints each
  point's miss, the map's scale and turn, and draws today's roads, streams
  and boundaries onto the scan. Porsarp's 1688 map is the first placed:
  four points, misses 6–24 m. The 1639 fair copy (Narbäck and Påsarp)
  follows, misses 15–38 m. A map without enough spots can give its drawn
  scale and turn (`scale`, `turn`) and be shifted into place by one or two
  points: Ljungstorp 1638 in Rinna, north up at its scale bar, misses 35 m.
  12-15: Stava 1639 (Ödeshög) at its scale bar, and Toretorp 1639 (Stora
  Åby) at the same book's scale, both turned as its Porsarp map was fitted
  and shifted by one point; today's roads follow their drawn field lines.
  Berga 1634 (Julita) at its scale bar, north up, one point; its drawn
  water matches nothing mapped today.
- **Imaged series of the creators:** `sg gazetteer creators --volumes`
  lists, per härad, the court and tax archives' series that have images
  (series title, imaged of all volumes, years), with series titles now
  cached from the inventories. Over 100 härader, 95 of 119 court
  archives have imaged series (estate inventories in about 86, court
  books in about 55); 1 of 122 tax archives has any.
- **Census returns at RA:** SCB's imaged returns, 1860–1940, mapped by
  series in docs/archive-sources.md, with how to find a parish in a
  county volume from its page headings.
- **A parish's record creators:** `sg gazetteer creators` fills each
  parish's `harad` from Wikidata (its own or its socken's) and, from
  Riksarkivet's search by archive name, `court` and `tax`: reference codes
  of the häradsrätt and fögderi archives (häradsskrivare, kronofogde)
  named after that härad. 208 of 310 parishes have a härad, 195 a court,
  125 tax archives; towns and parishes without a härad on Wikidata wait.
- **Archives beyond Riksarkivet:** docs/archive-sources.md lists the
  providers outside the parish books and outside RA (city archives, KB,
  Lantmäteriet, Finnish and Nordic archives), split into image and index
  providers, with each address checked by curl and a wiring order. Finna's
  API answers scripts with a Cloudflare challenge.
- **Trait painting:** `sg traits` reads the siblings' and the mother's
  raw kits at 14 trait SNPs (eye, hair and skin colour, red hair, lactase,
  earwax, alcohol flush, bitter taste, ACTN3; `sg/genetics/traits.tsv`,
  visible traits only; alleles checked in Ensembl's GRCh37 data, the
  direction for seven) and, with the phasing's grandparent segments, the
  letter each grandparent passed down. Output in plain words for the
  family: `traits.csv` and `traits.md`. Three of the SNPs are missing from
  the FTDNA chip. HIrisPlex-S is not in: its coefficients are unpublished.
- **Old maps of a farm:** `sg geocode` now keeps the maps TORA read
  each of its points from: the geometric survey maps of the 1630s–1690s
  as year, shelf mark and Riksarkivet image id ("1639 D10a:114-115
  R0000166_00065"), later Lantmäteriet maps by shelf mark. 157
  gazetteer places have them, in `maps` in places.toml.
- **Old maps in the geography view:** the 160 map scans TORA names for our
  farms are on the archive shelf (`sg shelf rush`), and `sg maplayers`
  turns them into thumbnails in each place's popup, linked to the scan and
  to Riksarkivet. A map with three or more matched points in
  `gazetteer/oldmaps.toml` becomes a layer under the events, placed by a
  least-squares affine fit that reports how far each point misses. No map
  has matched points yet.
- **Data by kind, audiences, the commons** (decisions.md): reference and
  licensed data in a **shared store** outside any family (`[shared] dir`
  in family.toml; data.md, "Audiences and the shared store"): the
  archive shelf (`archive/`, one for every family, `config.shelf`) and
  reference files (`reference/`, `config.reference`; the genetic map
  moved there from a family's downloads). A second family's copy of the
  shelf merged into it.
- **Builds for an audience** (`sg site`, site(1)): the views for a
  contributor as a folder, the licence rule (110 years) declared in
  `sg/site.py` with the living and DNA rules beside it; `sg backup
  snapshot` zips that build. An undeclared table of read text stops it;
  there is no public build yet.
- **Home page** (`index.html`, `sg home`, a pipeline step): search the
  tree's people and the cited parishes and open each in the views that
  can show it; the views with a line on each. serve.py's list of every
  output moved to `outputs.html`.
- **The project folder:** the repository holds nothing private. Beside
  it, `Data/<family>/` (each family's data folder with its
  `family.toml`, found through `FAMILY_CONFIG` or a git-ignored link)
  and `Data/Shared/` (the shared store); the `PRIVATE:` commit is retired
  (privacy-workflow.md).
- **Frames** (decisions.md): lineage codes belong to a root person's
  frame, the proband being a family's default; `lineage.translate` moves
  a code between frames through a shared ancestor. The DNA Painter export
  writes each donor's codes in her own frame: the mother's painting now
  has her father's side in the upper lane, which before held nothing.
- **The accession register:** the files received (`segment_exports`,
  `icw`, `gedmatch_pair`) move out of family.toml into the family's
  `notes/accessions.toml`, which `config.load` merges like
  `assertions.toml`; family.toml keeps the settings
  (`examples/accessions.example.toml`).
- **Public build, first pages** (`sg site --for public`, site(1)): the
  home and family pages with nothing dated within 110 years; people born
  before it are shown, their later siblings and the proband's line down
  from them as unnamed placeholders ("A sister", "Father"); no DNA, other
  trees or edit notes; refused if a later year or a tainted word is left.
  On the maintainer's tree: 1,997 people shown, 119 placeholders.
  Then Geography (the shown people's points, the string tables rebuilt
  from them, no work list) and Archives (their citations mentioning no
  later year, no shelf paths or notes), with the map layers and old-map
  thumbnails up to the cutoff, each scan linked at Riksarkivet: 1,852
  people and 7,770 points on the map, 4,982 of 15,966 citations.
  Published on GitHub Pages from a `gh-pages` branch, one commit per
  build: https://unclecj.github.io/synthetic_genealogy/.
  12-15: Archives dates a citation by its event and its volume's span
  only: a later year in a source's name or link ("… kyrkoarkiv
  (1643-1999)") blanks it, a later death in the label reads "† after
  1916"; it dropped half the open people's citations before. Each
  archives field now declares its public kind (archivesview.FIELDS), and
  an undeclared one stops the build: the shelf image (an image number at
  Riksarkivet, taken for a local path and blanked) is public again,
  which gives some 1,900 public citations back their image link.
- **Taint check** (`sg taint`, taint(1)): the families' names and kits
  (family.toml, `notes/taint.txt`) are tainted words; lines not yet
  pushed that carry one stop the commit checks and the pre-push hook. A
  donor's name in a docstring example, pushed the day before, was found
  and replaced.
- **Backup without doc copies:** `sg backup` no longer copies the public
  docs to the mailbox folder for chats; they are read on GitHub.
- **Work list by generation:** a second order groups every task under
  the ancestor it belongs to, generation by generation (F before M), the
  ancestor first, then siblings and other relatives, newest first, with a
  heading per ancestor. The research log's entries join the list as
  `research` tasks, on the ancestor of their lineage.

## 2026-12-13

- **A donor's preferred name:** `display` in a `[people]` entry of
  family.toml ("Anna /Ek/") is the name the donor goes by everywhere,
  put before the tree's own (which is kept), whatever each tree or
  platform calls her. The family page's call names respect a double
  surname.
- **Shelf fetch, breadth first with totals:** phase 3 runs as three passes
  over every volume (cited images, then guesses for unlabelled pages,
  then the next image), each counting what is missing and printing k/N
  with an estimated end.
- **A tree without MyHeritage ids:** `volume_refs`' person key falls back
  to the GEDCOM xref, so such a tree's family pages list their references
  and Archives filters by person; a chosen person's citations fill the
  main panel.
- **Tree review for any vendor's tree:** `gedcom_audit audit` scores and
  ranks possible duplicate people (Swedish and Finnish name forms as one,
  patronymics by the father's name, maiden and married names, dates, birth
  parish, relatives the same or named alike; namesake siblings left out),
  flags dates that cannot all be right (death before birth, events after
  death, impossible days, marriages before 15), stays quiet about
  MyHeritage ids in a tree that has none, and with `--report` writes the
  lot as a Markdown checklist for the tree's owner.

## 2026-12-12

- **A contributor's data, run as a third family:** a tree exported from
  another program (Genney, not MyHeritage), two sisters' kits and many
  Finnish relatives showed where the code assumed MyHeritage and Sweden.
  Fixed along the way:
  - *Trees without MyHeritage ids:* the family and geography views find
    people by the GEDCOM xref, as the store keys them.
  - *Country first:* "Finland, Salla" is read as Finland; "Lappland" says
    Sweden only when no other country is named. Finnish places had matched
    Swedish lookalikes (a farm of the same name, Espoo as Äspö).
  - *References in ABBR:* sources with a reference but no title (one source
    a cited page) get their title from it, and the archives read volume and
    page from it; Arkiv Digital's "Bild: 46 Sida: 85" is read too. Arkiv
    Digital numbers sides as MyHeritage does (MyHeritage's Swedish church
    images come from it).
  - An impossible day in a date ("185 DEC 1837") keeps the month; FTDNA
    chromosome-browser exports saved as xlsx are read; the copy model runs
    with one donor and nothing placed.
  - *Genome view:* a segment with no placed side takes its match's tree-path
    colour (still in the no-side lane); grey only for neither.
  - *Finnish places:* a Finnish place string finds its parish in a Wikidata
    list of Finland's municipalities, current and former, by any of their
    names (Kuolajärvi is Salla), and its village or house near that parish:
    from the GeoNames dump for Finland (fetched by hand), then
    OpenStreetMap, even where the map has only the hill or lake the village
    is named after. Country-first strings ("Finland, Kuusamo, Alakitka")
    are read finest part first; map hits count by any of their names (Inkoo
    is Ingå). Events left at the Finland centroid fell from 226 to 36.
    12-13: a lone name searched across Finland or Sweden is looked up again
    near the family's own towns or parishes, taken when they agree (a
    village named Salmela 800 km off moved beside the family); a misspelt
    Finnish parish is read ("Utsijoki"); a Swedish county alone finds no
    village of its name. Labels abroad read finest first, with the parish
    found ("Kuolajärvi, Salla, Finland", not "Finland, Kuolajärvi").
    A name written bare goes with the same name written with its parish
    (a farm's namesake 30 km away moved to its parish); GeoNames dumps for
    Sweden and Denmark beside Finland's.
    A village name left at a region abroad is looked up near the other
    places of the people who wrote it ("Niemelä", one near each of the
    tree's towns, is the one by the family's own village).
    Ingria written as a region ("Finland, Lempaala, Inkeri") is Russia:
    Lempaala found there, not Lempäälä 400 km west in Finland.
    A Finnish village found without its parish is labelled with the kunta
    it lies in ("Salmivaara, Salla, Finland", not "Salmivaara, Finland").
    A Finnish village found far from everywhere its people lived is looked
    up again near their places, one letter off allowed ("Tuohinkylä" is
    Tuohikylä in Salla); a name the tree writes inside a parish string
    abroad goes to that parish when written alone ("Kemikylä", Sodankylä).
    plac_map.toml may send a string to a Finnish kunta (`wikidata:Q…`).
    A map place named in another script is shown in Latin letters
    (Лемболово as Lempaala, Россия as Russia).
    A Russian name written transliterated is searched in Cyrillic when the
    Latin finds nothing ("Kuoloyarvi" is Куолоярви, old Salla).
    A Finnish village found nowhere in Finland near its people is looked
    for across the border in Cyrillic, the ceded parishes (Sotkajärvi, a
    lake in old Salla, not its namesake 114 km off in Rovaniemi).
    A village in a large Finnish parish is found up to 120 km from the
    parish's point when it is the only one of its name ("Nousu, Kemikylä,
    Sodankylä": Nousu, now in Savukoski), whichever end the parish is
    written at.
  - 12-13: errata and the citation check key people by xref too (the
    check had read none of the contributor's citations); Arkiv Digital
    parishes ending in "stadsförsamling" or "socken" are read; the
    shared-match graph runs with nothing placed. Steps that need three
    siblings' raw kits (phasing, consistency, placement2, gedmatch) are
    skipped without `[raw_kits]`, not failed. A snapshot carries
    `view.cmd` and `view.sh`, which serve it and open the browser with
    only uv (or Python) installed.

  Open: placement for a single donor without a parent or third sibling
  (one kit places nothing; a full aunt or cousin gives only the side,
  which the copy model does not take yet). Finnish villages GeoNames
  lacks (Kellokumpu) and strings naming only a village stay at the
  country.
- **Cited pages found by their written number:** `shelf pages` also reads
  a page number standing alone at the foot of a page, and a MyHeritage
  page no Riksarkivet label names is looked up by the number written on
  the page (or guessed from written numbers within 12 pages). Books whose
  images Riksarkivet labels by count while the pages number each side now
  resolve; e.g. a cited p. 449 that was guessed three images off. The
  page→image map gives page-only citations a `shelf_image`
  (volume_refs.csv), linked with ⌂ in the archives and family views.

## 2026-12-11

- **concepts.md, light enough to load always:** principles in brief and one
  line per core term (133 lines, was 499). Every term in full and the
  retired ones moved to `docs/glossary.md`, the decisions to
  `docs/decisions.md`, Related tools to the README. "How we work" went to
  the general ground rules (dotfiles), its repo-specific part to
  CLAUDE.md. The backup copies the two new files to the mailbox.

## 2026-12-09

- **The `sg` command** (`sg/cli.py`): every tool run by hand as `sg TOOL`,
  one name per man page (`sg` alone lists them). The runners (`pipeline`,
  `serve`, `backup`, `baseline`, `research_log`) moved into `sg/`, and the
  22 launchers left the top level; `uv sync` installs the package editable,
  so the command works from any folder.
- **This changelog**: what was done moved here out of the roadmap, which
  now keeps what is open.

## 2026-12-02

- **A uv project**: `pyproject.toml`, `uv.lock` and a direnv `.envrc`
  instead of requirements files. Checks in CI beside the tests: ruff
  (from 11-23), vulture for dead code, ty on the typed packages
  (`sg/common`, `sg/vphase`).
- **Fork-friendly**: CONTRIBUTING.md, issue forms, no pull requests for
  now.

## 2026-12-01

- **vphase** (`sg/vphase`): three-sibling phasing as a self-contained
  package with its own command, vphase(1) (`demo`, `synth`, `check`,
  `segments`, `relatives`, `run`): anchors from two file contracts
  (vphase-files(5)) and DNA Painter backups as claims, synthetic families
  with the truth, a relationship check from genotypes, match sorting, a
  self-contained report, slim vendor readers, GEDCOM to `relatives.csv`,
  held-out validation. Published the same day as
  [UncleCJ/vphase](https://github.com/UncleCJ/vphase) by `git subtree
  split`; `run --map` takes a genetic map. 12-02: stands as its own project
  (a README for people, a showcase, type hints); the mother is optional,
  the claims choosing each chromosome's side (on the maintainer's family
  89% like the painting made with her).

## 2026-11-29

- **Relation evidence** (`relations.py`): each parent link has a level
  (seen or conflict by hand, machine, cited, tree); the pedigree's parent
  lines fade with it, and the work list's `link` tasks cover the direct
  line.
- **Page tables**, table(1): printed register pages (A II a) on the shelf
  as tables, a row per name line, columns placed per volume. The same day:
  births parsed from the birth column, and birthplaces read as parishes
  (`Gazetteer.written_parish`).
- **Review page** (`sg serve`, `/review/`): tools write review queues,
  judged right, wrong or unsure by hand into `notes/reviews.tsv`; the first
  queue is the citation check's name lines.

## 2026-11-28

- **Citation check**, rows(1): does the shelf's page agree with the
  citation? One verdict a citation in `citations_read.tsv` (the person's
  line read, the farm only, unsure, not read), shown under each reference
  in the Family view; guessed images for pages no label names, pages
  counted by sides in volumes labelled one page an image. 11-29: a second
  look around half a labelled page; name matching blind to spelling, with
  name forms, abbreviations and patronymics.

## 2026-11-26

- **Other trees**, other_trees(1): one row per other tree holding our
  people (MyHeritage sites, WikiTree managers, the DNA match keeping a
  site), and on the family page the trees holding the person in focus.

## 2026-11-23

- **Package layout**: the library in `sg/`, a subpackage per layer
  (common, readers, genetics, records, store, views), with launchers at
  the top level for the tools run by hand (replaced 12-09 by `sg`). The
  view pages' HTML and JS moved out of Python strings into
  `sg/views/pages/`, their shared parts into `viewkit.py`; `volumes.py`
  split (`lineage.kinship`, `archivesview.py`, `homes.py`); long functions
  read as outlines, held there by ruff's size limits.
- **Focus selection** in Geography: people by rule, `sel=` (only them) and
  `mark=` (them in colour, the rest faded), from `pages/shared/rules.js`:
  born, died, married, lived or any event at a place or in a year span,
  lineage code, relationship, surname, name; `!` negates, `a|b` either.
- **Life path, steps and loose ends** (`lifepath.py`): the dated points of
  a life in order, steps between them with distance and years, and loose
  ends where a path stops without a death, ranked by a later household
  volume citing the person or their household. Step labels say where the
  family was (back, born, parents, ageing parent, kin, near, together,
  following).
- **Context of a life** on the family page: the moves from the life path,
  relatives' moves and weddings, grandparents living at the birth and left
  at each death, remarks and household roles read from the rows.
- **Rows**, rows(1): the cited people's rows on the shelf, read from the
  line files without images: moves, remarks (lyte, frejd, flagged words)
  and the clerk's titles (son, piga, undantag …).
- **The nav bar carries the focus** (`pages/shared/links.js`): a person on
  Family opens Geography on their path, Archives on their references,
  Genome on their code.
- **Work list** (`worklist.html`): loose ends, errata by their state
  against the current export, age checks, unresolved places, empty parent
  slots and stay gaps, person by person.
- **One archive shelf for two families**: the shelf tools take the family
  from `FAMILY_CONFIG`.

## 2026-11-18

- **`shelf rush`**: one image now from a viewer URL (manifest, full image,
  Vision), stored as the regular passes store them.

## 2026-11-17

- **Map layers**, maplayers(1): dated old maps and aerial photos under
  Geography's events.
- **Sweep**, sweep(1): a place's pages in whole volumes, found from farm
  registers and page heads and read locally.
- **Ruled forms** (`register_ocr/cells.py`): one reader that cuts a
  register form into cells, columns named by the printed headers.
- **Riksarkivet's terms** (Public Domain Mark, CC0, the 110-year line, rate
  limits) written into records.md and the OCR README.

## 2026-11-16

- **textfix**, textfix(1): repairs damaged å/ä/ö from arguments, stdin or
  the clipboard.
- **Record series beyond the parish books** (docs/archive-sources.md): tax,
  courts, property, soldiers, and how to reach them.
- **`volumes home`**: where to find a person in their parents' household at
  birth.

## 2026-11-15

- **Archive shelf**, shelf(1): cited Riksarkivet volumes kept locally
  (manifests, covers, cited and index pages, thumbnails), read by Apple
  Vision and Riksarkivet's TrOCR handwriting model; `sg serve` pages
  through them, and Archives and Family link ⌂ to held images. 11-16:
  front matter scouted small and classed offline. 11-17: the page number
  written on each image beside Riksarkivet's label; citations by page
  number alone. 12-01: refreshes faster (no retries on client errors,
  greedy TrOCR). 12-02: two passes, Vision for lines and print, TrOCR for
  handwriting. 12-03: one Vision build, cached by source hash.

## 2026-11-14

- **Man pages** for every tool run by hand, in `docs/man/`, indexed by
  intro(1); tree edits from the command line (`tree_store` subcommands,
  tree-edits(7)).
- **Lenses and pages** (docs/lenses.md): focus, lens, page, overlay; the
  genome lens designed on paper.
- **Genome page** (`genome.html`), donor focus: the copy model's blocks per
  copy, faded by certainty, with dissents and counts. 11-15: the donor's
  match list leads, filters in the column heads, match entries, folded
  chromosomes.
- **Register OCR**: a proof of concept on page headers, farm index and
  names (`register_ocr/`, moved out of `experiments/` 12-02).
- **Readers**: FTDNA tables pasted from its web pages read like the
  exports.

## 2026-11-13

- **Family page** (`family.html`): one person in focus, pedigree, close
  family, unions, life events and references, the person's errata applied;
  how the focus is related, household lifelines. 11-14: the pedigree grows
  upward, descendants below, folding like the family rows. 11-16: notes and
  added sources. 11-17: one reference row per volume and page; hints from
  the archive shelf.
- **Lineage colours**: one hue scheme for every view, a sector of the wheel
  per code. 11-14: shares by generation, lightness by depth.
- **Spelling-folded searches** in Family and Archives.
- **Views carry their data gzipped**; plain files work, Geography asks for a
  server.
- **The golden path**: the roadmap's direction and waypoints.

## 2026-11-12

- **Donor** (data donor) replaces tester throughout; accession, panel,
  linked match, crossover and breakpoint in the glossary.
- **docs/genetics.md and docs/records.md**: how the genetics and the
  records work.
- **Interval sets** (`intervals.IntervalSet`) per chromosome; stays and
  volume years as runs on the interval type.
- **Riksarkivet**: archive inventories, page spans, catalogue links, free
  image links. **Places abroad**: one country list, no Swedish rules
  outside Sweden.

## 2026-11-11

- **Archives page** (`archives.html`) beside Geography; the People view
  dropped.
- **One reference reader**: Riksarkivet, Arkiv Digital and MyHeritage
  labels, image links. 11-26: MyHeritage's English labels; copies of one
  citation marked (`same_as`).
- **Parishes from the full list** (Wikidata), with short and old forms of
  parishes and regions.
- **Recursive deduction**: a grandparent's own copies split
  (`grandparent_copies`), on the simulator, then on real data.
- **Deep labels**: great-grandparent coverage, claims and dissents, and a
  deep painting; the name-joined matches worth confirming first.
- **`store_query`**, store_query(1): quick read-only questions to the
  tree store.
- **`edges`**: where things change along a chromosome, as terse text.
- **How we work** in concepts.md.

## 2026-11-10

- **Foundations**: an interval type with a genetic map, a pedigree
  simulator (`simulate.py`), identity and lineage helpers, an output
  baseline (`baseline.py`), a reproducible pipeline.
- **Assertions in one shape**, hand-kept ones in
  `notes/assertions.toml`; tree-link lineage kept at full depth.
- **The store as hub**: the genetics steps pass their tables through
  `tree.sqlite`.
- **Copy model**: a fuzzy belief per stretch of each copy about its
  ancestor, from one donor's lineage claims; segment ends as crossover
  votes, phased siblings, calibration; placement reads it by default, the
  painting is the check. 11-11: distinctive surnames count as confirmed
  joins.
- **Phasing anchored by documented relatives and tree links**, on the
  HapMap II GRCh37 map; DNA Painter paintings become a held-out check.
- **Place recognition rules** as a browsable page (`places_rules.html`).
- **Docs**: a project-page README, `docs/` (concepts, architecture,
  roadmap, pipeline, data, privacy workflow), `examples/`, MIT licence,
  the MyHeritage download cheat sheet.

## 2026-11-09

- **Pipeline**, pipeline(1): the chain in order with a step log, smoke
  tests first. 11-11: `--keep-going`, a tree step. 12-01: a step runs only
  when what it read last time changed (`stepdeps`); a full run 36 → 8 min.
- **Records tools**: places to Wikidata parishes through Riksarkivet's
  archive codes, record volumes, the gazetteer, errata, residence
  histories aggregated into stays.
- **Tree store**, tree_store(1): the family tree and the genetics in one
  SQLite store, GEDCOM in and out, edits with provenance. 11-16: citations
  and edits survive people re-entered upstream.
- **Geography page** (`geography.html`): geocoded places and life paths on a
  map. Refined through 11-15 (person first, facets, branches); 11-27: "find
  on map" through OpenStreetMap.
- **Match report** (match_view(1)) and **locus view** (locus_view(1)).
  11-11: verified paths, relationship odds, kept reports.
- **Placement checks**: shared matches (ICW) against the placement;
  sibling consistency with short outvoted blocks corrected; GEDmatch
  one-to-one validation; DNA Painter export of the computed painting.
- **Prospects**: close matches not in the tree, with side and branch hints.
  11-26: no AutoCluster run needed.
- **Confirmed identities** and expected against observed cM, kinship over
  all paths.
- **GEDCOM audit**: diffs and redundancy between tree exports. 11-14: a
  match's tree against ours; children perhaps under the wrong union.
  11-16: successors for re-entered people.
- **Data folder by kind** (input, notes, output, cache, store); **`serve`**
  to browse outputs; **`backup`** status and snapshots. 11-10: `--lan`,
  backups per `FAMILY_CONFIG`.
- **Showcase**: pseudonymised screenshots of the views for the README.

## 2026-11-08

- **Visual phasing** of three siblings, labelled by a parent's kit and DNA
  Painter assertions.
- **Placement** of FTDNA and MyHeritage matches on grandparents, reading
  one-to-many exports as partial lists. Refined through 11-13: the mother's
  AutoCluster window as a match list, absence counted from 10 cM by
  first-seen date, sides from siblings or relatives at a known path.
- **GEDCOM reader**: lineage codes, descendants, relationships, matches by
  name.
- **Research log**, research_log(1): questions, hypotheses, segments and
  findings as entries.
- **Public and private changesets**: one `PRIVATE:` commit on the public
  history, a pre-push guard, parallel sessions with jj.

## 2021-05-29

- **First experiments**: segment data in pandas, a chromosome-browser
  heatmap, and the Synthetic Genealogy gist as the README.
