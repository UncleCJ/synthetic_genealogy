# Parishes, congregations and towns

A design for unbuilt work, linked from its roadmap item (Parked, places). The
decision is in [decisions.md](../decisions.md); what the gazetteer does
today is in [records.md](../records.md).

The bare string `parish` does five jobs: the old territory (socken), the
congregation that kept the books (församling), the archive (kyrkoarkiv),
sometimes the town, and the namespace for place ids. Mostly these
coincide; where they don't, folding them loses information.

Gränna shows it. The socken was split in 1652 into a stadsförsamling and a
landsförsamling, rejoined in 1963 as a new Gränna församling. Both kept
their books in one archive (SE/VALA/00106), which made folding look
harmless, but Riksarkivet's volume notes keep them apart: A I volumes from
about 1851 to 1899 are marked "Landsförsamlingen" or "Stadsförsamlingen",
A II a volumes "Landsbygden" or "Staden"; earlier volumes are combined. A
record's parish column may say just "Gränna" for either.

The parish keys today follow no single rule: bare names, names with a
lands-/stads- suffix, city-prefixed urban parishes, combined pastorates
beside their parts, a key with a date in it, a county qualifier, and town
names that hide whether they mean the town or the congregation. Code folds
too: parish lookup strips lands-/stads- suffixes, archive names are
de-genitived by spelling, and residences and stays compare parish strings
for equality.

**How Wikidata models a parish over time.** A socken (Q1523821) carries
its civil-parish code (P777) and a härad (P131); in 1863 it is "replaced
by" (P1366, qualified by P518) a landskommun and a församling. A
församling (Q615980) carries the archive code (P5324) and parish codes
(P778) with validity dates, changing with the 1952, 1967/71, 1974 and 1998
reforms (the first two digits are the county), and a dissolution date
(P576) when merged. From 2016 a distrikt (Q18333556) is the registration
unit. P14316 also carries TORA farm ids, but on about 50 items only. The
query service is often rate-limited, so `places.py` uses the action API's
`haswbstatement` search.

**What the sources already model.** Wikidata has separate items per era,
and names are not identities (two of Gränna's items share a name). Archive
codes follow the lineage, not the congregation: volumes from the socken era
sit in an archive named after today's parish, so an archive code returns a
list of items (`places.py` expects that). Församling items carry dated
parish codes, inception, dissolution and successions. Skatteverket's
"Sveriges församlingar genom tiderna" gives dated names, splits, mergers
and pastorates per congregation, including the non-territorial ones
(regiments, admiralty, castles, hospitals) where Wikidata is thin.

**The model.** Anchor on what can be identified exactly, derive the rest:

- **Archive** (Riksarkivet reference code): exact from a citation.
- **Volume** (archive + series/volume): exact from a citation; its note can
  say which congregation it covers. An untagged volume covers every
  congregation of that archive alive at its date.
- **Congregation** (the Wikidata item of that era): the gazetteer's parish
  entity, the unit the books were kept by. Derived from archive, date and
  volume tag, or from a written name as a candidate.
- **Socken** (Wikidata item): the territory, for geography and the time
  before 1863.
- **Town** (stad, köping): a place of its own kind with its own point,
  linked to its stadsförsamling.

When nothing decides between congregations, the archive is the honest
answer: "Gränna" with a combined volume stays at the archive, narrowed by
date, then volume tag, then the farm's known congregation (the same
candidates idea as for ambiguous names like "Ryr"). Downstream, an archive
and one of its congregations are compatible, not a move.

**Conventions.** Every congregation carries its Wikidata item. Its key is
the Wikidata label without the generic "församling", keeping what tells two
apart ("Gränna stadsförsamling"); a period only on a name clash ("Gränna
(–1652)"). Old keys become aliases, so place ids, the place map, errata and
the store keep resolving. Farms belong to the congregation they were
registered in; the socken is their geographic parent.

**Caveats.** Wikidata's modelling was read through Swedish Wikipedia's
infoboxes; Gränna landsförsamling's own item is not confirmed. Volume-note
wording varies by archive, so tagging needs a small hand-kept pattern list
and will miss some. Pre-1851 Gränna rows can be narrowed only by farm, and
many will rightly stay at the archive.
