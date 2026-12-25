# How the records work

How the records are read: places, archive references, residences and
corrections. The gazetteer's files: [gazetteer/README.md](../gazetteer/README.md).

## Parishes, congregations and towns

The gazetteer's parish is the congregation that kept the books, keyed by
name; it folds Gränna's lands- and stadsförsamling into one parish. The
design that separates them: [design/congregations.md](design/congregations.md).

## Reading place strings

MyHeritage stays the master for people and events. Its place strings are
never edited; they are *resolved* to gazetteer entries on every run, so a
fresh export gives the same output and anything new shows up as a to-do.

**Evidence, strongest first** (`places.py`): a Riksarkivet citation's
reference code (SE/VALA/00472, on the församling's Wikidata item, so the
match is exact); a vendor's volume label ("Bok: Lane-Ryr AI7, 1861 -
1867", or "Book: …" from MyHeritage's English site: the parish and
volume, by name only); a free-text place, which only
gives candidates (four parishes are called "…-Ryr"), chosen by date and
the family's known residences.

**Before matching** (`textfix.py`): vendor exports damage Swedish letters
four ways, and an undamaged and a damaged "Gränna" would split one parish
in two: decomposed letters (NFC fixes them), spacing marks turned into
characters ("Ka¨lleryd", re-attached), mojibake ("SkÃ¶vde", re-decoded
exactly as UTF-8) and HTML entities, sometimes encoded twice. The repair is
narrow: ¨ joins only a, o, u, since it also serves as a quote mark.

**A whole place string** ("Torpet Ödelyckan, Adelöf, Adelöv, Jönköpings
län, Sverige") is split into parts (`plac_parts`; "till X" read as its
destination X) and resolved by `Gazetteer.explain_plac`, which the store,
the map and `places_rules.py` share, so the rule a page names is the rule
that fired. The order:

1. the private `plac_map.toml` overrides;
2. a string outside Sweden stops here, unresolved, for the store to
   geocode (below);
3. the first part that is a known parish, with the parts before it tried
   as a place (neighbouring parts joined first, "Finnanäs, Norrgård" →
   Finnanäs Norrgård, then each part, most specific first);
4. a village name unique to one parish, only when nothing but a county,
   province, country, kommun, another place of that parish or the parish's
   own name misspelt follows it: in "Storegården, Fuxerna, Älvsborgs" the
   unknown "Fuxerna" may be the parish, so a Storgården elsewhere is no
   answer;
5. the full parish list (`parish_names.py`, every socken and församling on
   Wikidata) when no part is a gazetteer parish;
6. last resorts: regions written short ("Älvsb. l.", "Jnkpng", "AB-län"),
   county letters as a written county, parish kinds abbreviated (sn, fs,
   Stadsf.), "St." as Stora or Sankt, names in brackets, and, only after
   the farms and on a unique hit, a lone parish name, old spelling (Jerfsö,
   Adelöf), lost å/ä/ö and short forms, dotted or before the parish's kind
   (Sexdr., "Masth Fs"). A lone kommun's name is its town, left to
   geocoding, as is an institution in a town ("Lunds Lasarett").
   Two letters with a dot name a county when only one county or province
   begins with them ("Fuxerna Äl."; "St." names none).

Swedish postcodes are dropped, splitting a street from its post town
("Eriksfältsg 71B 214 55 Malmö" → Eriksfältsg 71B, Malmö), and a street is
written out in labels where there is no doubt (`gazetteer.street`:
Eriksfältsgatan 71 B; a name ending in a street's kind, or cut to g or v
with a house number after it; "Berg 12" may be a farm and is left alone).

The parish among the parts (`volumes.parish_at`): a part written as a
parish ("Västerlanda förs.") wins; otherwise the rightmost parish once
county, province and country are dropped, since a farm to its left can
share a parish's name ("Åryd, Ödeshög"). Two places run together are read
up to the first country. A modern kommun named like a parish, right after a
parish ("Båraryd, Gislaved"), gives way to it; a town's name alone
("Ystad") names no parish.

**The parish list** indexes every form a parish is written in, folded: the
label without its kind and genitive ("Barkeryds socken" → Barkeryd; also
stads-, lands-, domkyrkoförsamling), the aliases, a town's congregation
without its town ("Norrköpings Östra Eneby" → Östra Eneby, the town kept so
a string naming it can prefer it), abbreviations ("Ö. Eneby", "St. Malm").
A name gives candidate *parish groups*: a socken and the församlingar it
became, since "X socken" and a volume of "X församling" are one parish to
the records. A county written in the same string narrows them, mapped from
historical to today's counties; Wikidata's P131 has no dates, so a parish
that moved county is narrowed wrongly. The genitive rule also indexes
"Fors" as "For". Two groups carrying the same label are one parish for
our purposes, Wikidata having no succession between them: the label is
what a row keeps, so either answers, as long as the list places them in
a county (a candidate with no county survives the narrowing, and would
take a namesake over the parish written beside it). What stays
unresolved is mostly abroad, towns alone or a county only.

**Places abroad** (`gazetteer.country`, one country list): a string
whose last part is a country, a US state, a Norwegian fylke, or Danish or
Norwegian words or letters, skips the Swedish rules; the store geocodes it,
at the country itself when nothing finer is found, and labels keep it as
written (the hierarchy adds the country when only a state or such words
say it).

**The gazetteer's entries** (`sg gazetteer build`) come only from places of
record: household-examination citations and parts of place strings before
1950 without digits or street words, so modern addresses stay out of the
public file. Variants match after `fold()` (case, w/v, q/k, ph/f, th/t,
dt/t, gd = gård, doubled letters); anything looser (Kjellerö ~ Källerö) is
offered for a person to accept. A written name is reduced to one: of "A
eller B" the last; a parish in front dropped; a known village or rote in
front of a farm becomes `within` ("Roten Ingarp Rote Swenshult" → the farm
Svenshult within Ingarps rote). Each entry is named in its least
redundant, modern spelling, every written form kept as a variant. Each
build re-applies the rules to unchecked entries, so a new rule cleans up
what earlier runs added. Ids are "Parish/Name"; rename by adding the old
name as a variant.

**Whole hierarchies** (`place_hierarchy.py`). A tree writes one place many
ways ("Dädesjö, Uppvidinge"; "Uppvidinge, Kronobergs län"; "Adelöv (F),
Småland"). Each string is read into levels (detail, parish, town or
kommun, landskap, län, country), and missing levels are filled from the
tree's other strings: each string naming a level votes for the broader
levels beside it, filled at two thirds agreement; a county letter names
its län; the parish list gives a unique parish's län; a län within one
landskap gives it. What is written is never replaced. Views show places
through the hierarchy, the län before the landskap as MyHeritage writes
them, and leave Sweden out (every tree here is Swedish; not configurable
yet).
Known limit: a misreading repeated often enough wins.

**Coordinates** (`geocode.py`) carry their level and source: farm (TORA,
OpenStreetMap; ~0.3 km), village (~1 km), parent (a croft without its own
point, ~2 km), parish (Wikidata, ~6 km), town (~5 km), region. A candidate
must lie near its parish, since same-named farms are common. Nominatim is
asked once a second, identified, cached, inside a box around the parish;
street names and numbers are never sent.


## References and volumes

Household-examination books are ordered by village and farm, so a farm
occupies a page range in each volume. Seen per volume, the cited pages show
where the family's farms sit in the book, which neighbouring pages hold
relatives, and which are cited only for in-laws or people not linked to us.

**One reference reader** (`references.py`) reads a volume reference however
it was written: Riksarkivet's citation (with the archive's name, or led by
the code), Arkiv Digital's ("Byn (F) AI:9 (1836-1840) Bild 56 / sid 112"),
a MyHeritage household-examination label (double-letter series, one-year
volumes), or a Riksarkivet image alone. Series are written as Riksarkivet
writes them ("AIIa" → "A II a"). A span is read once: a Riksarkivet
citation wins over an Arkiv Digital reading of it, and an image link right
after a volume reference joins it. Arkiv Digital's "Bild" is its own image
number, never Riksarkivet's. References are read in source citations and
in notes, addresses and event values; a reference in an address is not
read as a place.

**The archive schema.** Swedish parish archives share one layout, the
general archive schema (*allmänna arkivschemat*): the series letter says
what a volume holds, the same in every parish. A household examinations
and parish registers, B moving in and out, C births and baptisms, D
confirmations, E banns and marriages, F deaths and burials, then the
accounts and the rest. A reference code (`A II a/3`) is series, roman
subseries, letter subseries and volume; its order is numeric, not
alphabetical (IX after V, `a/10` after `a/9`). `references.series` reads
roman numerals up to IV.

**What a citation supports.** MyHeritage attaches its record matches,
household-examination citations and other trees' citations to the person
as a whole; only a few dozen citations hang on one event (a residence, a
birth). So a reference supports the person, rarely a claim, and which
claim it bears on is left to the reader (the volume's span against the
person's events).

**The parental household at birth** (`sg volumes home`). A
child is found at home through the farm: the birth entry (series C) names
the parents and where they lived, and the farm's page in the household
book (A I) of that year holds the family. A birth counts as placed when
the person or a parent has a household row of the birth parish covering
the year. For the rest, the archive's inventory gives the C and A I
volumes of the year (before the first A I book, the first within 15
years, while the child is still at home), and the farm's page comes from
others cited on that farm in that volume, or else, as a hint, from its
page in a neighbouring volume: books were often copied in farm order. The
farms are the birth place's, the household books' own birth column, and
the parents' nearest household rows. That column (MyHeritage's "Födelse:
date - place", kept as `born`) is noisy: a farm ("Källerö") or a short
form ("Adel.") is read within the record's own parish, and a lone name
from the full parish list only when longer than five letters. It stands
in for a missing birth parish, and where it names another parish than
the tree, that is reported. Checked on one family only.

**Tidiness tiers** (`volumes.py`): ra-full (a Riksarkivet citation, or an
Arkiv Digital one naming the volume as fully), ra-link (an image link
alone, its volume found through other citations of the same image series,
or through a volume of the event's parish and series listing that series
at Riksarkivet), mh-record (a MyHeritage
household-examination match), mh-index (other collections: a record but no
volume), tree, plac-only. Volumes are keyed (parish, series, volume):
"AIIa2" and "A II a/2" are one book. MyHeritage's page and row are its
indexers' reading; Riksarkivet's "sida" is the book's page, not the image.
Each cited person is classed against the proband: ancestor, relative by
branch, spouse of a relative, unlinked. A relative's branch is the
proband's ancestor all their paths pass, at grandparent level or above: a
first cousin through a grandparent couple is F, a half cousin through the
grandfather FF.

**Riksarkivet's facts** (`riksarkivet.py`, open OAI-PMH, no key). A
reference code is the archive (SE/VALA/00472) plus series and volume; its
record gives the year range, a content note (often the part of the parish
or the page span, "I. 1 - 250. Södra delen."), the image series (so a
citation's bildid prefix should equal it, else citation and volume
disagree), the catalogue (NAD) page and a IIIF manifest counting the
images. An archive's own record is its whole inventory, so one request
serves every volume, and codes damaged in copying (spaces lost, l for 1)
are matched against it. Series starting with C have no open manifest. Citations link the cited image, else
a guessed image for the page (≈), else the volume, in place of paywalled
links. Wikidata's catalogue link works only in a browser (scripts get a
captcha): a link for people, never a lookup.

**A named volume's archive** (`attach_volumes`, `archive_match.py`).
A citation naming parish, series and volume needs the parish archive's
code. In order: the tree's own citations of that parish; Riksarkivet's
search, when one archive's name fits; Wikidata, when one parish does;
then the gazetteer's archive decided by hand (`parishes.toml`,
`archive_from = "by hand: ..."`); then the parish list (`parish_names.tsv`):
by name, a town's congregation ("Halmstad"), the name without its town
("Göteborgs Haga"), an old spelling. Namesakes (Ekeby, Åker, Ask) are told
apart by county, never guessed: the citation's county letter ("Halmstad
(N)") first, then the counties of the same person's other parish
archives; an archive Wikidata gives no county is taken only when it is
the one left. The volume found must agree with the years the citation
gives, or the match is dropped ("years differ"). `code_from` says which
way; `ra_status` says why a row stayed open ("no archive: between ...",
"not in the parish list"), and `output/archive_resolution.tsv` counts
both per parish name, for review. Volumes left open are mostly archives
that are no parish (a census, a town court), namesakes no county tells apart, and names the
list lacks. A hand decision goes into `parishes.toml`.

**The archive shelf: pages kept offline, read and checked** (`shelf(1)`). The cited volumes' images are kept locally as a readable
shelf, one folder per archive and volume, each with Riksarkivet's
manifest (page labels, and its structure: parish, record type, years →
image ranges) and a `volume.md` saying which images are cited and why: by
image number, or by a page number (MyHeritage's) through the image
Riksarkivet labels with that page. Kept full size: cited pages and the
page after, index pages (mostly farm registers). Kept small: covers and
spines, as illustration, and 200 px stand-ins for the pages between, so a
volume can be paged through. Breadth first, about a request a second,
with a login cookie for volumes younger than about 110 years.
Riksarkivet's terms (API terms, 2022; search service terms): the scans
are mostly Public Domain Mark, the metadata CC0, so kept pages, derived
structure and transcriptions of open volumes may be kept and published.
The open APIs serve material older than 110 years; younger material
needs a personal login, which must not be shared, and what is fetched
with it stays private (living people). RA may rate-limit or block a
client that burdens the service, and logs calls with IP; a service whose
users' browsers call IIIF directly must say so (RA suggests a proxy).
One paced fetcher with a disk cache, reduced sizes except for cited and
index pages, is the shape they ask for.

The pages are read on the machine, with no cloud service: Apple Vision
for line boxes and printed or typed text, Riksarkivet's own handwriting
model (TrOCR, run locally) for handwriting on Vision's boxes, about 25 s
a page (shelf(1)). Untuned: Vision's boxes cut across table columns, so the text sorts
pages rather than proves them. From it:

- front matter classed by text alone (filming cards, title pages, printed
  forms, farm registers), so only covers and indexes are kept;
- the page number written on each image (`pages.tsv`), from the numbers
  in the outer top corners, fitted per volume so one misreading is
  outvoted, beside Riksarkivet's label. Where they disagree there is no
  readable number, or a steady offset in a few volumes (a mislabelled run,
  or a second numbering);
- the viewer (`serve(1)`, `/archive/`) shows a page with its lines as
  boxes and text, and the Family and Archives views link held images (⌂).

Migration is the clearest thing to read. Many pages (församlingsböcker from 1895, printed household-examination forms
from about the 1860s) carry printed "Inflyttad" and "Utflyttad" headers,
at the same place on every page of a volume; under them TrOCR often
reads year, date and parish ("Bredaryd 33 2/12"). Whether a person's
cell is filled is surer than its wording. Older handwritten forms have
no printed headers, and "från X" there mostly names a farm. The
abbreviations to expect (FamilySearch's list of Swedish abbreviations,
plus usage): infl./utfl. moved in/out, fl. moves, ank./avg. arriving,
leaving, fr. från, t. till, obef. not found (obefintlig), frånv. absent,
n.b. next book (nya or nästa bok), f.b./g.b. the previous book, p./pag.
page, fol. folio (a page in the församlingsbok, a move within the
book), bet./betyg and attest the moving certificate, s./sn. socken,
fg/fs församling, d.å./s.å. this or the same year. Several are
ambiguous (s. is son, socken or Sunday; d. död or dotter): read them by
column.


**The volume rows** (`volume_refs.csv`): one row per citation, volume
reference in a note or address, or uncited event with a place; the fields
are in volume_refs(5).

## Other trees

A citation of another tree (tier tree) is weak evidence but a live pointer:
someone keeps that tree, and the people it holds say who. `other_trees.py`
lists one row per tree in `other_trees.csv`:

- **MyHeritage sites** (Smart Matches). The title ("<Name> Web Site") is not
  the tree: MyHeritage often writes our site's name or the matching site's
  name. The tree is the site token in the URL,
  `/person-<n>_<SITE>_<TREE>/<slug>`; the slug is the person as that tree
  names them (a slug naming someone else marks a wrong match). People enter
  their own children and grandchildren, so the youngest people a tree
  holds, and how many may be living, place its keeper; a tree of ancestors
  only is a distant researcher's. A DNA match whose match-list tree link
  (`pedigree-tree-<SITE>-…`) names the same site keeps that tree and has
  tested (column dna_match, the match with the most cM).
- **WikiTree**. Profiles are linked to ours by walking parents from the
  proband's own profile (`[wikitree] profile` in family.toml), then by
  searching WikiTree for each direct ancestor still unlinked (born over 100
  years ago or dead; given name and birth date must agree, or the birth
  year and a parish or county when ours has only a year; one hit only)
  and walking up from each hit. A parent that disagrees in name or birth
  year is noted as a conflict, not linked. The tree is a profile's
  manager. Links per person in `wikitree_links.csv`.
- **Shared trees** (Geni, FamilySearch): everyone edits them, so they point
  to no one; one row each, counted.

The family page lists the trees holding the person in focus, with each
tree's size, youngest person held and DNA keeper, and the person's
WikiTree profile.

Known limit: the keeper guess is a hint, and whether a tree is still kept
is unknown (few of these citations are dated).

## Residences and stays

MyHeritage records presence per volume, not when a person moved: every
household-examination match becomes "Residence: <farm>, BET <first year of
the volume> AND <last>". **Stays** (`stays.py`, a derived view) aggregate
them: entries at one place whose years overlap or touch become one stay;
day-dated entries (collated by hand) keep their dates and absorb year-only
ones; stays at different places with exactly one volume's span form a
period group (moved within the period, or served in another household); a
stay known only as a rote, parish or town folds into overlapping farm
stays in the same parish that cover at least half its years. "Same place"
is the gazetteer place, else the text as written. Moves inside a volume
period are not ordered; the records do not say.

**Residence histories** (`residences.py`) set the volume citations, as
record stays merged across consecutive volumes, against the tree's own
residence events, and report per person the gap years with no volume cited
(with the next volume to open, looked up at Riksarkivet), moves between
parishes bracketed by volume years, and record stays left uncollated. A
stay's years are its volume's years, so moves are only bracketed.


## Errata

Corrections and notes live beside the master export, never in it
(principle 1 in concepts.md). Each entry is keyed by something that
survives re-exports (a MyHeritage record, a Riksarkivet image, a volume, a
person, a gazetteer place, a raw place string), records what the export
said (`was`) and what it should say (`now`), and is checked every run:
applied, retired (fixed upstream, so the entry can go), conflict, orphan.
So corrections can be made in MyHeritage at leisure, and the side file
shrinks as they land. The format is in `errata.py`; person facts are keyed
but not applied yet.


## The tree store

`tree_store.py` keeps the tree and the genetics with equal standing in one SQLite file:
the tree (people, families with pedigree type, events, sources, citations;
everything else kept verbatim as GEDCOM subtrees and written back) and the
genetics (kits as tree persons, matches optionally linked to a tree person
with who confirmed it, totals, segments, the painting). It is not an
assertion log: one current value per thing, editable in place, every row
with an `origin` (import or edit) and every edit or re-import clash written
as a readable note. Re-importing a newer export updates imported rows and
keeps edited ones; when both changed the edit wins and the clash is noted.
The database is rebuilt from the GEDCOM, the pipeline's outputs and
`tree_edits.json`, which holds every edit. A round trip changes no
person, name, date or parent link.

Places enter as their own import (`place_store.py`): the gazetteer's
parishes and places become rows with readable ids (most farms have no
Wikidata item; the QID and archive code sit in columns), parishes outside
the gazetteer come from the parish list, and every event with a place (or a
MyHeritage residence address) is linked through `explain_plac`, else to a
town or region looked up online and cached privately. `event.place` is
never changed. Places carry no validity dates, nor county or härad at an
event's date.

`gedcom_io.py` follows only biological links for genetics; adoptive and
foster links are kept and flagged. People with no family link to the
proband (islands where MyHeritage users build hypotheses) have no lineage
code and their names would only collide with matches', so they are dropped
unless `[gedcom] keep_unlinked`.


## Views

The pages that show the records (Family, Geography, Archives, the work
list): [views.md](views.md).
