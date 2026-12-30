# Changelog

What landed, by ISO week, newest first: one line per topic, generated from
the commits' `Changelog:` trailers (`sg commits changelog`) and appended at
each Wednesday close. Never amended: the detail, the numbers and the why are
in `git log`; what comes next is in [docs/roadmap.md](docs/roadmap.md).

## 2026-W53

- `sg start` asks for Swedish or English, asks about each person once, and suggests whose a file is
- `sg start` reads AutoCluster zips and raw DNA kits; with three siblings' kits the phasing runs
- `sg start` opens the pages first, shows its progress, says which pages lack files, and has a menu once a family is built
- `sg pipeline --clean` deletes what the steps made
- The views are in Swedish or English, with a switch in the menu
- `sg deaths` lists who may have died, with the sources to search and a record of every look
- Death searches handle married names, missing surnames, exact birth dates and shared graves
- Two sources that take the birth date can settle a hit neither could alone
- The report to email is written at each build, linked from the first page, and says why steps were skipped
- A downloaded copy knows which commit it was built from
- More parishes are recognised, and their events reach the map; the work list tells towns from parishes
- The places step shows its progress, and a stopped build keeps what it has looked up
- The Archives page opens on the most cited volumes, also when no farm is known
- The work list's age checks and the Archives page name people instead of GEDCOM ids
- MyHeritage match lists with a quote inside a field are read
- The list of close matches outside the tree works for families set up by `sg start`
- A segment export filtered on one match counts as shared matches, and the step says when a line is too endogamous to cluster
- The match list joins shorter vendor names to the tree, and says which joins are weak
- `deep_labels --rank` names the ancestor a match points at
- Primers explain the phasing HMM and the copy model end to end
- vphase phases faster, with the same results
- `sg match_view` writes its reports again, listing the research entries that name the match
- The copy model's verdicts take half the time

## 2026-W52

- `sg start` asks, in Swedish or English, what it needs to know about a family's files, builds the pages and opens them
- Start by double-click: `Start.command` (Mac) and `Start.cmd` (Windows) fetch uv and Python themselves
- A first run on a small family works, and steps without enough data say so
- `sg intake` says what each received file is, drafts the accession register and family.toml, and describes files it doesn't recognise with values masked
- `sg intake` drafts FTDNA chromosome-browser downloads as panels, their pages together
- `sg check` says which views and steps a family's files unlock, and the next file worth getting
- `sg report` writes what went wrong as a text to email, without names or values
- New header spellings can be added in a rule pack, without a code change
- MyHeritage match lists in the Swedish site's later spelling are read
- FTDNA files with a comma in a match's name are read instead of refused
- What each DNA vendor lets out, and what is left where none does
- `sg doclint` checks the docs for status words, stray dates, line budgets and broken links
- Web caches are shared by every worktree and family
- `sg branches` shows every branch and worktree: pushed, landed, open or uncommitted

## 2026-W51

- The work list can be ordered by generation, each ancestor's tasks under a heading, research-log entries included
- The geography view shows the old maps of a farm in its popup, linked to the scan and to Riksarkivet
- Several families can share one archive shelf and reference files, named by [shared] in family.toml
- sg site builds the views for an audience: a contributor's is what a snapshot zips, the public one (home, family, geography, archives under the 110-year rule) is on GitHub Pages
- A home page searches people and parishes and opens them in the views
- The DNA Painter export fills the mother's own paternal lane, each donor's segments in their own frame
- Received files are listed in notes/accessions.toml, apart from the settings in family.toml
- sg backup no longer copies the public docs to the mailbox folder
- sg taint finds the families' names and kits in what is about to be pushed
- Old maps can be matched to today's roads and boundaries (maplayers --candidates, --check); five farm maps placed as layers
- sg gazetteer creators names each parish's härad, court and tax archives, and lists their imaged series
- sg traits tells which grandparent passed down each allele at SNPs for visible traits
- The geography view can hide its panels or show the map alone; the layer menu dims layers outside the view
- Archives link the images the citation check found, and citations and places naming a county or town find the right namesake parish
- sg shelf: fetch --only one volume, prune images no longer needed, and say why each image was fetched
- Places read the same in every view: län before landskap, without ", Sweden"
- Confirmed identities now yield tree-link assertions even when the vendor's name differs from the tree's
- A tree join whose cM falls outside its path's simulated band (minimum to 99th percentile, read from the largest single donor) is dropped and listed in assertions_rejected.csv
- Matches the tree already places give their own segments a side, even in a family without a parent kit
- An [[endogamy]] entry declares a branch whose joins may share more cM than one path predicts; claims through it are weighted by the share its path explains
- sg commits checks commit messages and prints the week's changelog from their Changelog: trailers
- The pipeline says per step ok, warned, skipped or failed, and what each step asked of each web service, in BUILD.json
- Each view links the code that made it, at its version; sg gives the man page's URL after --help or an error
- Every web request names the project and its version and is paced per service, with one retry policy

## 2026-W50

- Every hand-run tool is `sg TOOL`, from any folder; `sg` alone lists them
- Cited pages found by the page number written on them, where Riksarkivet's labels count images
- Trees without MyHeritage ids work in the family, geography and archives views, errata and the citation check
- A GEDCOM date with an impossible day no longer stops the geography step
- Finnish trees placed: country-first strings, parishes from Wikidata, villages from GeoNames, ceded and Russian places
- More Arkiv Digital citation styles read, and sources that carry their reference in ABBR only
- An FTDNA chromosome-browser export saved as xlsx can be named as is
- A family with one donor runs the pipeline without --keep-going; steps that need [raw_kits] say why they skip
- Genome view: unplaced segments coloured by their match's tree path
- A snapshot opens with view.cmd (Windows) or view.sh, without the repository
- gedcom_audit reviews any vendor's tree: scored duplicate candidates, incoherent dates, --report checklist
- Archives says why a citation has no image, and marks pages behind the login or not fetched
- Town parishes with a double archive name ("X eller Y") get their volumes
- backup snapshot --archive [--cited] carries the family's shelf; pages within 110 years stay out, text included
- shelf fetch shows k/N and an estimated end, fetching every volume's cited images first
- Placement says why a segment has no side in a family without a donor parent
- family.toml's display gives a donor's preferred name everywhere; double surnames kept whole
- Starting serve twice opens the running one; another program's port is skipped

## 2026-W49

- A full pipeline run takes about 8 minutes instead of 36, skipping steps whose inputs are unchanged (--all, --only)
- vphase: three-sibling phasing as its own command and repository (github.com/UncleCJ/vphase), with a demo, a report and held-out validation, with or without the mother's kit
- The shelf refresh after an export runs faster, and shelf.py htr runs the handwriting pass itself
- Set up with uv (uv sync, uv run) instead of requirements.txt
- A family without DNA Painter backups no longer fails the pipeline's painter step

## 2026-W48

- Geography picks people by rule (sel=, mark=) and draws life paths, with loose ends showing their lead
- rows.py reads the cited people's rows on the shelf; the Family view shows remarks beside the moves
- The Family view labels moves, shows relatives' moves, marriages and deaths, the grandparents alive at a birth, and the household read from the register
- Fewer false back-and-forth moves where household volumes overlap
- A work list page: loose ends, errata, empty parent slots, stay gaps, age checks and unresolved places as tasks; moving between views keeps the focus
- GEDCOM export keeps to 5.5.1 line rules and re-imports long values whole
- A second family can use the same archive shelf; htr.py --cited reads only that family's images
- Citations from MyHeritage's English site are read as records
- Duplicate citations fold into one in the Family view; the work list asks to merge them upstream
- Prospects and the shared-match graph work without an AutoCluster run and use one-to-many lists
- Other trees: the family page lists the MyHeritage and WikiTree trees holding a person, and who keeps them
- Geography's "find on map" finds any place through OpenStreetMap
- The citation check finds more rows, and the Family view says under each reference whether the page shows the person
- Each parent link shows how well it is evidenced, in the pedigree and as work-list tasks
- table.py reads printed register pages as tables, with births and birth parishes parsed
- A review page in sg serve lets you judge a tool's claims against the archive image, one key per item

## 2026-W47

- The shelf scouts front matter small and classifies it offline; the viewer shows the scouted copies
- textfix can be run from the command line, including on the clipboard (-c)
- The family view shows each person's notes, errata and added citations, each cited page once, and the shelf's hints (page numbers, moves read)
- Geography draws names as the family view does, and labels every cluster
- volumes home suggests the volume and page where a person should appear at birth
- Life-path links open Geography showing tree events only
- People deleted and re-entered upstream keep their errata, store edits and identities (gedcom_audit successors)
- Geography can show old maps and aerial photos under the events, with an opacity slider
- The shelf fetches less by default, fetches citations that give only a page number, and `shelf rush` reads one viewer URL at once
- sweep finds a place's pages in a whole volume and reads them locally
- The shelf records the page number written on each image, beside Riksarkivet's label

## 2026-W46

- Places in a GEDCOM resolved to Wikidata parishes through Riksarkivet archive codes
- A newer child export can still use the mother's list for matches it already had
- The computed painting can be opened in DNA Painter
- Shared-match (ICW) evidence is read and checked against the placement
- The painting is checked against the siblings' shared segments, and short outvoted blocks corrected
- Phasing uses the tested parent directly and siblings' shared segments as soft evidence
- A mother's AutoCluster run can stand in for a current match list
- One command runs the pipeline, with a step log; GEDmatch one-to-one pages validate the phasing
- Record views: volumes, a gazetteer, errata beside the tree, and residence histories
- A merged shared-match graph, with support per edge, opens in Gephi
- Prospects: close matches not yet in the tree, with side and branch hints
- Places get coordinates, and each person's life path shows on a map
- Raw MyHeritage GEDCOM exports can be read, and two exports diffed and audited
- Expected cM from the tree checked against what testers share
- A tree store: tree and genetics in one database, GEDCOM in and out, edits with provenance
- A chromosome browser and research report centred on one match
- A view of everyone sharing DNA at one locus, by copy, with a pile-up check
- A geography view: every located event and record on one filterable map, opening on the ancestors
- Residence entries at one place become stays, in the people, life-path and geography views
- Outputs can be browsed from a local server, with an index page
- backup.py tracks the private files and zips the outputs as a snapshot to browse elsewhere; serve.py renders Markdown and CSV
- Segments reaching well beyond the mother's are placed as paternal
- People get their own view beside volumes and geography; notes are served in the index
- A pseudonymised showcase of the record views, with screenshots in the README
- Each painted block shows its support, in the PNG, DNA Painter notes and a CSV
- Grandparent labels no longer need hand-painted DNA Painter clusters: tree links anchor them
- Anchors, identities and twins move from family.toml to notes/assertions.toml (old setups still work)
- A cheat sheet for downloading from MyHeritage, in English and Swedish
- Phasing uses a real genetic map ([genetic_map] in family.toml)
- A copy model names grandparents from lineage claims alone, per tester
- places_rules.html shows every place-name rule with live examples
- serve.py --lan serves on the home network; backups follow FAMILY_CONFIG
- Matches are placed through the copy model by default ([placement] method = "painting" goes back)
- Citations broken over lines in raw GEDCOM exports are read whole; places_rules.py trace
- Tree islands not linked to the proband are left out ([gedcom] keep_unlinked = true keeps them)
- Sides come from the siblings where the mother's list is silent
- store_query.py: find people, show a person, or run SQL on the tree store
- pipeline --keep-going runs every step and lists the failed ones
- Archive references in notes, addresses and events become volume rows too
- Every Swedish parish is known from Wikidata, places show their whole hierarchy (parish, kommun, landskap, län), and many more place strings and old spellings are read
- People and Volumes open on the ancestors; geography shows one family branch at a time
- Families without a tested mother or phased siblings can place matches via [[placement.relatives]]
- A deep painting at great-grandparent level, with the matches to confirm first
- A tree link on a distinctive surname now weighs like a confirmed identity
- The Volumes view is now Archives, with a map; the People view is gone, its couple paths live on in Geography
- The place import geocodes new towns again (GEOCODE_OFFLINE=1 for the cache alone)
- A pipeline step (tree) re-imports the configured GEDCOM into the store
- Match reports: verified paths, relationship odds, kept reports with summaries, an Ahnentafel of ancestors
- Archives and match reports link the cited image, from Riksarkivet's inventories, before paywalled links
- Places abroad are recognised by country and shown as written, without Swedish rules
- family.toml: [[placement.relatives]] takes donor, not tester; outputs say donor
- A match's absence from the mother's list places a segment paternal only from 10 cM, only if the match was seen by then, and not from a selection export
- Family lens: one person in focus, with pedigree, unions, life events and a death notice, references, household lifelines and descendants; Geography and Archives link to it
- Archives can show one person's citations, linked from the family lens
- Searches in the family lens and Archives fold Swedish spelling variants (Oscar finds Oskar)
- One hue scheme for lineage codes in every view and plot, fading with generation
- The second family's events get their farms' coordinates
- Views load their data gzipped (Archives from about 14 MB to under 1 MB); opened as files, they say what needs the server
- Tree edits from the command line (tree_store add-source, add-event, cite, set-event, link-match, drop), with man pages
- The README shows the family lens, from pseudonymised data
- gedcom_audit compares a match's tree with ours, flags children perhaps under the wrong union, and lists the people a new export adds
- Siblings through a union with one partner unrecorded count as full (at least half), and expected cM follows
- Unknown names (okänd, NN, ?) are read as absent and drawn as unknown
- FTDNA tables pasted from the web pages read like the exports
- Every hand-run tool has a man page, indexed in intro(1), and prints usage on bad input
- Genome page: a donor's match list with filters, and the copies painted with the copy model's blocks, faded by certainty, with each assertion's verdict (agrees, dissents, unclear)
- A relative's branch is the ancestor all their paths pass, and a match's where its lines meet (F, M, F+M)
- A place string whose county names another county than the parish's no longer resolves to that parish
- Archives and family pages link ⌂ to offline copies on the shelf; serve.py shows them with OCR lines over the image

## 2026-W45

- Visual phasing of three siblings, sides and grandparents named from a parent's kit and DNA Painter
- Matches from FTDNA and MyHeritage placed on grandparents, with a cross-checked report
- Research log (research_log.py): questions, hypotheses, segments and findings kept as entries
- MyHeritage one-to-many downloads can be read, as partial match lists
- Documented relatives anchor the father's side too; triangulated MyHeritage rows no longer count as a person's segments
- Family members are filtered out by whole name or kit, so matches sharing a first name stay
- A GEDCOM tree can be read: lineage codes, descendants, relationships, matches by name
