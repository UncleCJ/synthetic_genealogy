# Distribution: others run it on their own computers

Drafted 2026-12-16 by CJ and Claude. It serves waypoints 3 (a second family
runs it unchanged) and 4 (a genealogist who isn't us follows one documented
route), and takes them from one or two families to 10–100. What is built
and what is open: roadmap.md, waypoint 4.

The constraint that shapes everything: **CJ's attention is the scarce resource.** Each
report a user sends should improve the system for every user, and the system should
fix each problem once, not once per family.

## 1. What we offer, and what we don't

- **Offered:** a zip per release. The user unpacks it (the start fetches uv), puts their files in
  a data folder and runs one launcher. Everything runs on their computer.
- **Not offered:** hosting of anyone's data, computing on our side, accounts, uptime,
  or support beyond "best effort, releases about monthly".
- **GitHub Pages** hosts the overview with downloads, a live demo on synthetic data,
  and public builds that pass the public rule (section 12). Never a user's private
  data, and nothing computed for them.
- A browser-only version (Pyodide, files read through the File API) is parked. It
  would rule out OCR, local caches and most of the pipeline, for little gain over the
  zip.

## 2. Two folders: code and data

The code folder is replaced whole on every upgrade. The data folder is the user's
and survives upgrades. `FAMILY_CONFIG` already separates them. The launcher makes
the split the default and finds the data folder next to itself, or asks once.

| Folder | Holds | Written by |
| --- | --- | --- |
| `sg-<release>/` | the code, the launcher, the release's rule packs | the release zip only |
| `<data>/input/` | what they received: GEDCOMs, segment and match exports | the user, by hand |
| `<data>/rules/` | rule packs CJ sends (section 6), and the user's own | the user, copying in a file |
| `<data>/family.toml` | the family's config | drafted by `check`, edited by the user |
| `<data>/cache/`, `<data>/output/` | fetched pages, OCR text, the build | code |

Rule packs do **not** go in `input/`: input is "received, by hand, never code"
(working.md section 4). `rules/` is a new folder, and its three answers are in
section 10.

Upgrading means unpacking the new release beside the old one. Rolling back means
running the old one again.

## 3. The launcher: four verbs

Built as start(1), questions the first time and a menu after, with `Start.command` and `Start.cmd`
around it. Left of this section: which optional capabilities and networks are allowed.

`sg.cmd` (Windows) and `sg.sh` (macOS, Linux) offer a numbered menu that wraps the
`sg` commands:

1. **check:** runs before anything else and changes nothing.
   - Is uv present, and which Python and OS?
   - What intake (section 4) made of `input/`: each file recognized, and as what
     ("2 GEDCOMs, 1 FTDNA segment file, 1 MyHeritage match list, 1 file not
     recognized"), and what that unlocks.
   - Which optional capabilities are available (section 7), and which network sources
     are allowed (section 8)?
   - Without a `family.toml`, it drafts one from what it found (subjects, platforms,
     dates) and says what to fill in by hand. Today writing `family.toml` by hand is
     the steepest step for a newcomer.
2. **build:** runs the pipeline. It prints one status line per stage (ok, warned,
   failed, skipped and why) and writes `BUILD.json` (working.md section 4).
3. **view:** runs `sg serve` and opens the browser, as view.cmd does today.
4. **report:** writes the report (section 5) and shows it before anything is sent.

The verbs map onto existing `sg` commands, so this is mostly a thin layer. The work
underneath is making every stage report its status the same way.

## 4. Intake: from whatever they have to what it unlocks

Users don't know which of their files matter, or what each one makes possible. They
will bring files in every form: exports as the platform gave them, files renamed,
opened and re-saved in Excel, zipped (all or part, sometimes zips in zips), saved
web pages (`.html`, `.mhtml`, "complete" folders), text pasted from a page, PDFs, and
formats we haven't seen. Today's readers assume UTF-8 and known file names (FTDNA's
`<kit>_Chromosome_Browser_Results_*.csv`), and the accession register is written by
hand. Intake turns that around: **the user drops files in; the tools work out what
they are, wire up what works, and say clearly what didn't.**

### The steps

Intake runs as part of `check` and never changes `input/`.

1. **Unpack.** Zips are extracted, nested ones too, into `cache/intake/`, with each
   file's origin kept ("from `export.zip` / `DNA/segments.csv`"). Limits on size,
   depth and paths that escape the folder.
2. **Sniff by content, not by name.**
   - Encoding: UTF-8, UTF-8 with BOM, UTF-16 (Excel's "Unicode text"), cp1252.
   - Delimiter, header row, and sheets in an xlsx.
   - For HTML: title and structural markers. For PDF: is there a text layer
     (poppler), or is it images (an OCR capability)?
3. **Identify** each file by matching it against **format signatures**: a rule pack
   kind (section 6). A signature names a kind and gives its markers, such as the
   header sets of a segment list in each platform's languages. MyHeritage's Swedish
   export ("Gemensamma DNA-matchningssegment") already shows that headers are
   localized. Each identification has a confidence, and the report shows which
   signature matched.
4. **Classify into kinds of data**, each with what it unlocks (below): tree, segment
   list, match list, shared matches (ICW), raw genotype kit, cluster exports, source
   citations, saved archive pages, unknown.
5. **Sort out versions.** Duplicates are found by content hash. The dates come from
   the content or the file name. Older and newer exports of the same kit become
   `earlier`, and one-to-many downloads are marked `partial`, as the accession
   register already allows.
6. **Wire up.** Intake drafts the accession register (`notes/accessions.toml`, the
   existing way, not a new manifest) and `family.toml`. With none there, it writes
   them. With one there, it shows the difference and asks. The user confirms
   subjects ("which kit is whose?"), which is the one thing a file can't say.

### The unlock map

One table, kept as data and shown by `check`, maps kinds of data to what they make
possible:

| You have | You can see |
| --- | --- |
| a GEDCOM | the family page, geography of the tree, the work list |
| + one kit's segment list | the genome page for that person |
| + a parent's match list or a relative's segments | which side (parent) a segment comes from |
| + raw kits of a sibling set and their mother | phasing (HMM) |
| + source citations in the GEDCOM | the archive shelf |
| + network: Riksarkivet | the register pages themselves |
| + an OCR capability | registers read and searched |

`check` reads it both ways:
- **"With what you have, you can see …"**
- **"The next file worth getting:"** the one missing input that unlocks the most,
  with a link to its download guide (as docs/myheritage-download.md already does for
  one platform). This is how a user learns what matters without reading the docs.

### Surprises

When a file matches no signature, or matches poorly:

1. **Salvage what is safe.** Fuzzy matching of headers against the synonyms in the
   column maps ("Start Location", "Start position", "Startposition"…). Pasted or saved
   pages are searched for rows that look like segments (a chromosome, two positions,
   cM), but never asked for: the DNA vendors' terms forbid or limit copying their
   pages (docs/source-terms.md), so the answer points to the vendor's own export.
   Anything salvaged is marked low confidence and shown, never used silently.
2. **Ask the user** in plain words when one answer settles it: "Which column is the
   start position?", showing the headers and two rows of their own data on their own
   screen. The answer is saved as a **local rule pack** in `<data>/rules/`, so the
   next run just works.
3. **Report the shape.** The report carries the unknown file's description: type,
   encoding, delimiter, column headers, row count, and the shapes of a few values
   (section 5). Column headers go with the words the shipped packs don't know masked,
   and in full only when the user asks: cluster exports have people as headers
   (settled 2026-12-22). Values go only as opt-in examples. For HTML, the tag and class skeleton,
   without text.
4. **Or draft it with an assistant of their own.** For an unknown file, `check` can
   also write a ready prompt: the file's shape, the pack schema, the self-test rule
   and two synthetic examples. The user pastes it into an AI assistant of their own
   and saves the answer in `<data>/rules/`. The pack's self-test and `check` decide
   whether it is used, so a wrong draft is refused, not built on. The prompt holds
   shapes only. The user is told that anything they add to it leaves their computer.
5. **Generalize centrally.** A user's local pack, or the shape in their report,
   becomes a signature or column map in the next release. Every user with that file
   gains, and the user's local pack becomes redundant (`check` says so).

The fingerprint of an unknown format is its signature candidate (kind of file and
the set of headers), so the same new export from 20 users groups as one item.

## 5. The report

The report is the main design object: one plain-text file, readable in an email body,
with an optional zip of examples.

- **Build id:** the release tag (`week/YYYY-Www`), commit, OS, Python, locale and
  file-system encoding. Swedish file names on Windows are a likely source of bugs.
- **Stages:** status, duration, and the first error with its type, for each stage.
- **Inputs:** recognized kinds and counts, which signature matched each, and what is
  unlocked and what isn't. No names.
- **Unknown files:** their described shape (section 4, "Surprises"), and any local
  packs the user made by answering questions.
- **Patterns:** for each reader with rules (citations, places, column headers), the
  share matched and the unmatched **shapes**. A shape replaces letters with `a` and
  digits with `9`, so `Gränna (F) AI:12 s. 34` becomes `aaaaaa (a) aa:99 a. 99`.
  Shapes carry no names, and they group well.
- **Fingerprint:** a short hash per problem: stage, error type and shape. The same
  fingerprint from 15 users is one problem.
- **Examples (opt-in, per item):** a few real unmatched strings. The user ticks which
  ones go. Archive references are public. Names of people are not sent by default.

Privacy: reports can carry special-category (DNA) data about third parties. Reports
are kept outside the repo, deleted once the problem is fixed and after 90 days at most, and nothing from
them goes into commits. `sg taint` applies as before. The README says this before
anyone sends anything.

## 6. Configuration out of code: rule packs

The principle: **code holds mechanisms; rule packs hold knowledge about sources.**
Most fixes a user's report calls for are knowledge: a new citation form, a renamed CSV
column, a parish spelling. Those should be data.

Candidates, roughly in order of how often reports will need them:

1. Citation readers: the regexes that read archive references from GEDCOM sources.
2. Format signatures and export readers: how a file is recognized (section 4), and
   column maps with header synonyms per platform and language (FTDNA, MyHeritage,
   other platforms later). The unlock map belongs here too.
3. Place and parish rules: aliases, namesakes and the gazetteer's folds (the Gränna
   case).
4. Thresholds that are part of a rule (7 cM, 0.9, the 110-year cutoff), with the
   defaults in one file.
5. Network sources: endpoints, pacing and terms (section 7).

A rule pack is one TOML file:

```toml
[pack]
id = "citations-se-ai"          # unique; a later pack with the same id replaces it
version = 3
requires = ">= week/2026-W51"   # the oldest release whose loader understands it

[[rule]]
id = "ai-volume-page"
pattern = '…'
yields = { archive = 1, volume = 2, page = 3 }
examples = [                     # synthetic or public; the pack tests itself
  { text = "Exempelby (F) AI:12 s. 34", archive = "Exempelby", volume = "AI:12", page = "34" },
]
```

- **Layers:** the release's packs, then packs in `<data>/rules/`. A later layer
  overrides by `id`, and the report lists which packs and versions were active.
- **Self-testing:** `check` runs each pack's examples. A pack whose examples fail is
  refused with a message, so a bad patch can't break a build silently.
- **Compatibility:** `requires` names the oldest release that can read the pack. A
  pack is a patch between known project states, never against an unknown install.
- **Code fixes are never patches.** They ship as the next release. Otherwise 100
  installs drift apart.
- **One format, one loader.** TOML, as `family.toml` and the examples are. Each pack
  kind has a schema. A config sprawl of its own is the risk to watch (section 10).
- **Made three ways:** shipped in a release, sent by CJ, or written by `check` from
  the user's answers (section 4). All three are the same format, so promoting a
  user's pack into a release is a copy and a review.

## 7. Optional capabilities: OCR and friends

Checked on main 2026-12-16:

- **The code has no dependency on the dotfiles repo.** The only link is
  concepts.md's pointer to the agents' ground rules, which concerns how we work, not
  what runs. Nothing to embed.
- **External programs the code calls today:**
  - Apple Vision (`vision.swift`, built with swiftc into `~/.cache/sg-vision`):
    macOS only.
  - TrOCR (`htr` group: torch, transformers) in a venv of its own: about 25 s a page on
    Apple MPS, much slower on CPU, and several GB to install.
  - Tesseract (the early proof of concept).
  - Poppler (`pdftotext`, `pdfimages`, `pdfinfo`) for map layers.
  - Headless Chrome for the showcase.
  - node, only in tests.

So the core (GEDCOM, segments, placement, views) runs with uv alone. OCR and map
layers are **capabilities**: optional, detected by `check`, and skipped with a reason
when absent. The same mechanism the report's stage lines need.

| Capability | macOS | Windows | Linux | Install |
| --- | --- | --- | --- | --- |
| core pipeline and views | yes | yes | yes | uv |
| print OCR, line finding | Apple Vision | Windows.Media.Ocr (on-device, via the `winrt` packages): to try | Tesseract | built in / `uv sync --extra ocr` |
| handwriting (TrOCR) | yes (MPS) | CPU, slow | CPU, slow | `uv sync --extra htr`, several GB |
| map layers from PDFs | poppler (brew) | poppler (zip) | poppler (apt) | by hand, `check` says how |

- The `htr` group becomes an extra, still opt-in and offered by `check` only when the
  user's settings ask for the archive shelf.
- **Option worth weighing:** OCR text of public archive volumes is derived from
  public images, not from anyone's family. If the terms allow, a shared OCR cache per
  volume (a release asset or a dataset hosted elsewhere) means most users never run
  OCR at all, and CJ's machine reads each volume once. Check Riksarkivet's terms first.
  It also brings the commons closer, without DNA (decision "DNA out of the commons").

## 8. Network: the user decides what is fetched

Today ten modules call web services: Riksarkivet (search and IIIF), Wikidata and
SPARQL, geocoding, parish names, other trees and map matching. For other users:

- **Offline by default, per source opt-in.** In `family.toml`:
  `[network] riksarkivet = true`, `wikidata = true`, and so on. `check` lists what each
  source adds and what a build without it lacks ("Geography: parishes placed from the
  bundled gazetteer only").
- **Bundled public data:** each release carries the gazetteer and a snapshot of
  shared public caches, so an offline build still gets places.
- **Pacing matters more at 100 users.** All fetches go through the one web client
  (`sg/common/web.py`), with a User-Agent that names the project and release. Riksarkivet's
  note on bulk use (ask them first) applies to the sum of all users. Ask them before
  wave 3.
- What is sent: queries about archives, places and parishes, never DNA. The README
  says so.

## 9. The feedback loop, and why it scales

1. The user runs **report** and emails the file to a dedicated address, with the
   subject `sg report <release> <status> <first fingerprint>`.
2. **Triage** groups reports by fingerprint, so CJ sees a ranked list of problems,
   not a pile of emails. A Claude session could do this from a mailbox connector.
3. A fix starts from a **synthetic fixture**: the unmatched shape, written out with
   invented names, goes into `tests/`. Then the rule goes into a pack.
4. The fix reaches the user who reported it as a rule pack the same week, and everyone
   else in the next release.
5. Later, users who can read TOML write packs themselves and send them in. That is the
   inner-source step: the work moves to the edge, and CJ reviews.

**Waves, not a flood:** 3 users → 10 → 30 → the rest. The next wave opens when the
previous wave's top five fingerprints are fixed.

## 10. The three questions

- **Is there already a way?** Partly: the uv + view.cmd package given to the second
  family, `FAMILY_CONFIG`, BUILD.json (planned), and the examples' TOML. This builds
  on those. Rules hard-coded in Python are the second way, and they retire as each
  moves into a pack.
- **Which waypoint?** 3 and 4.
- **Kill test:** by the end of wave 2 (10 users), at least 7 of 10 reach a build they
  can view without writing to CJ, and CJ spends under an hour a week on reports. If
  rule packs are fewer than half of the fixes reports call for, configuration out of
  code was the wrong bet: keep the packs we have, and stop moving rules.
- **Intake:** in wave 2, at least 9 of 10 users' files are identified without CJ's
  help, by a signature or by their own answers. If most unknown files need a code
  change rather than a signature or column map, signatures were the wrong bet.

## 11. Order of work

Each item is a feature session of its own, in this order:

1. **Stage status and BUILD.json:** every stage reports ok, warned, failed or skipped,
   with a reason. Error messages say what to do (the gnome's errors area).
2. **Rule packs:** loader, schema, self-test, layers. Format signatures and column
   maps first (intake needs them), then citations.
3. **Intake:** unpack, sniff, identify, versions, and drafting the accession register
   and `family.toml`, for the formats readers handle today. Synthetic fixtures for
   each: re-saved by Excel, UTF-16, zipped, Swedish headers.
4. **The unlock map and check:** what you can see, and the next file worth getting.
5. **Surprises:** salvage, questions that write local packs, unknown-file shapes,
   and the assistant prompt.
6. **report:** shapes, fingerprints, opt-in examples.
7. **Launcher and release zip:** a GitHub Action builds the zip from a `week/` tag.
   The launcher and README in Swedish and English.
8. **Capabilities:** OCR as extras, Windows OCR tried (an explore session first),
   poppler detected, PDFs with and without a text layer.
9. **Offline mode and bundled caches.**
10. **Source links** (section 13): the helper is a feature, and adopting it where
    links are hard-coded is a gnome area. It comes before 11, so every page carries
    its version.
11. **Pages** (section 12): one home model, the overview with downloads, the demo,
    and the public build moved under its own path.

Waves start after 7. Item 5 can be thin for wave 1 (report the shape, no
questions), since 3 users' surprises can be handled by hand. Items 8–11 can follow
wave 1.

## 12. Pages: three parts, one home model

### How the public data got there

Checked 2026-12-16: `sg site --for public` (site(1)) wrote the home, family,
geography and archives pages under the public rule: nothing dated within 110 years,
no DNA, no other trees, and the build refused on a later year or a tainted word. The
folder was pushed by hand as the `gh-pages` branch, one commit per build. The last
was 2026-12-15 19:04, "Public build: home, family, geography and archives under the
110-year rule". So it is at the site's root, where the overview should be. It went
there by design, but by hand, with no step that ties it to a commit or a release.

### The three parts, and how 2 and 3 differ

| Path | What | Built from | Answers |
| --- | --- | --- | --- |
| `/` | overview, docs, downloads (release zips), the route for newcomers | README, docs, releases | "What is it, and should I try it?" |
| `/demo/` | every view, live, DNA and genome page included | synthetic data | "What does it do?" |
| `/<family>/` (CJ's first) | a family's public build | real records, public rule | "What does it look like on real records?", and a contribution to the commons |

Parts 2 and 3 overlap in "show the views", and differ in what only each can do:
- **Only the demo** can show DNA, the genome page, phasing and the work list, because
  its people don't exist.
- **Only a public build** shows real parishes, volumes and Riksarkivet links with real
  ancestors. It is also something a genealogist publishes for its own sake.

The pseudonymised showcase (`sg showcase`, the README's screenshots) sits between
them. Once the demo covers its views, its screenshots can come from the demo, and
the pseudonymiser retires: one way instead of two. The demo's synthetic people could
live in real parishes, cited to real volumes, which keeps most of what makes the
showcase convincing. This is open question 9.

A public build is a feature for users too. Any user can run `sg site --for public`
and publish to their own Pages, and the overview can list families who opt in.

### One home model, everywhere

The itch: locally, `/` is either homeview's home page or serve's `outputs.html`, a
file listing that stands in when there is no home. The ways-of-working plan also
puts the index of branch outputs at `/`. There are three candidates for one place.

One model for every context (local serve, a branch output, the demo, a public build,
a user's release):
- **The home page** (homeview) is always `/` of a build. It lists the views the build
  has, says what is missing and why (the unlock map, section 4), and shows the build
  id with its source links (section 13).
- **All files** (`outputs.html`) is a link from the home page, never a home itself.
- **Builds** (serve's index of branch outputs) gets a path of its own, such as
  `/_builds/`. Each branch output then has its own home.
- On Pages, `/` is the overview, and each part below it is a build with its own home.

## 13. Source links, by version

Every page and every script can point to the doc, spec and code behind what it
shows, at the version that made it.

- **One helper** in `sg/common`: `source_url(target)` takes a doc and anchor (`docs/man/site.1.md`,
  `site.1.md#rules`) or a code symbol (`sg/public.py:apply`), and gives a
  GitHub URL pinned to the build's commit or release tag.
- **Symbols, not line numbers,** in the code. The line is looked up at build time
  (`ast`), so the link stays right for that version while the code moves on.
- **Where the version comes from:** BUILD.json (commit, tag, dirty or not). Three
  cases:
  - a pushed commit or tag: pinned links;
  - an unpushed or dirty build: links to `main`, marked "may differ", or to `/src/`
    served locally by `sg serve`;
  - a public build: refused unless its commit is on GitHub, so no link 404s. The
    same kind of guard as taint.
- **Where links show:**
  - each view's footer: "made by geoview.py at week/2026-W51 · how it works
    (geography(1))";
  - "how is this computed?" beside a number or a rule (the 110-year cutoff, 7 cM);
  - `sg <tool> --help` and error messages, with the man page URL;
  - the report and `check`, so a user's question already names the version and the
    doc;
  - rule packs, where each rule links to the decision that motivates it.
- **doclint** checks that each target resolves (a doc anchor exists, a symbol is
  found). It already checks relative links.

**Gnome or feature?** Adding links that users see changes behaviour, so the helper
and its first uses are a feature session. Moving a hard-coded GitHub URL onto it is
tend work, "moving code onto the golden path" (working.md, section 5, area 6).

Three questions. Is there already a way? No: links are written out by hand,
unpinned except one. Waypoint: 4, a genealogist who isn't us can find out how a
thing works. Kill test: after two months, reports and questions from users cite a
version and a doc without being asked.

## 14. Parts others could use

Ranked 2026-12-29 by use to others against effort: a judgement from the code and a
brief web search, nobody asked yet. `sg` itself stays an app run from the checkout.

1. **vphase**, for genealogists who phase three siblings by hand: ready but for a
   release on PyPI. No open equivalent found.
2. **The archive citation reader** (`references.py`), for Gramps and WikiTree
   developers: standard library only, no `family.toml`; needs more citations than two
   trees hold.
3. **The Swedish parish table and its name matcher:** the table is usable as it is
   (Wikidata, CC0); the matcher must first come loose from `gazetteer`.
4. **The segment and match list readers** with their rule packs, one format for
   several vendors: upkeep each time a vendor changes its export.
5. **The whole app** through start(1): most use per person, most support.
6. **`gedcom_audit`**, for those who export from MyHeritage again and again: tied to
   `family.toml`.

Order: 1 first; 2 and 3 as one small package if 1 finds users. Left out: the shelf's
reading, since Riksarkivet publishes HTRflow and ra-mcp.

What stands in the way in `sg`: many tools fail on `--help` without a `family.toml`,
and some would start a run with one. The built wheel lacks `rules/`, the gazetteer and
`register_ocr/`, which sit outside the package: bare `sg` crashes, and rule packs and
parishes load empty without a word. Should someone ask for `sg` as a library after all:
loaders that take a path instead of `config.load()`, a small documented API, plotting
as an extra, a release build.

## Open questions for CJ

1. Settled 2026-12-22: reports by email only for now, to the address in report(1).
2. Triaging reports fits none of the five kinds of work. Is it a sixth kind
   ("support"), or research on someone else's data, which then needs a rule of its own?
3. Settled 2026-12-22: reports are kept until the problem is fixed, 90 days at most.
4. Shared OCR cache of public volumes: worth asking Riksarkivet about now?
5. Settled 2026-12-22: Swedish and English from the start, by the computer's language.
6. Does Windows OCR earn an explore session, or is "OCR needs a Mac, or is slow"
   acceptable for the first waves?
7. Which formats to collect synthetic samples of before wave 1? Each platform's
   exports in each language it offers, as received and after an Excel round trip.
8. Paths on Pages: `/demo/` and `/<family>/`? Should the root's public build move
   now, before anyone links to it?
9. Retire the pseudonymised showcase once the demo covers its views? Should the
   demo's synthetic people live in real parishes?
10. The public build is pushed by hand. Should a release step build and push it from
    a tagged commit, so its source links always resolve?
