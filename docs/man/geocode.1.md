# GEOCODE(1)

## NAME

sg geocode — coordinates for the gazetteer's places, each with its level and source

## SYNOPSIS

    sg geocode [places] [--offline]
    sg geocode show <regex>

## DESCRIPTION

**places** (the default) gives each gazetteer place a point, at the best
precision the sources allow, and records `lat`, `lon`, `geo_level` and
`geo_source` in `gazetteer/places.toml`:

| Level | Source | Uncertainty |
|---|---|---|
| farm | TORA, OpenStreetMap dwelling/farm/hamlet | ~0.3 km |
| village | TORA / OpenStreetMap village | ~1 km |
| parent | the place it lies `within` | ~2 km |
| parish | the parish's Wikidata point | ~6 km |
| town, region | OpenStreetMap town; county, state, country | 5 km to 300 km |

Per place: TORA by exact label, then OpenStreetMap inside a box around the
parish, then the place it lies within. A candidate must lie within 12 km
of the parish's point (same-named farms are common). Spelling variants and
abbreviated prefixes ("St." for Stora) are tried; a name that is only a
part of the written one gives village level at best. Generic names
("Sörgården") get no point of their own; the parish's is used at display
time. A place marked `checked`, or with `geo_source = "manual"`, is never
overwritten. Prints how many places have coordinates and old maps, and
the sources used.

A place whose point is TORA's also gets `maps`, checked places too: the
maps TORA read the point from (its coordinate sources), one line per
image, oldest first. "1639 D10a:114-115 R0000166_00065" is year, shelf
mark and Riksarkivet image id: the image opens at
`https://sok.riksarkivet.se/bildvisning/R0000166_00065`. The geometric
maps of the 1630s–1650s and 1680s–1690s carry all three; later
Lantmäteriet maps (`HK …`, `LMS …`, `LMM …`) only a shelf mark.

**show** *regex* prints id, coordinates, level, source and maps of the
places whose id matches.

The module also holds `locality()`, used by the life-path views for place
strings outside the gazetteer: town level at best, parts with digits or
street words dropped before anything is sent; `place_store.py` passes it
the private cache `data/geocode_private.json`. A hit counts by any of its
names (Inkoo is Ingå; Nominatim's `namedetails`, kept in the cache); a
string with the country first ("Finland, Kuusamo, Alakitka") is read from
its last part. A Finnish parish comes from `gazetteer/parish_names_fi.tsv`
(level parish, id `wikidata:Q…`). A finer part not found alone is looked
up in a 30 km box around the parish or town found (in a Finnish parish,
then out to 120 km when the dump has one village of the name there), as a village, house
(farm), or the hill or lake a village is named after (`nearby()`): first
in a GeoNames country dump where one is in `geonames/` among the web caches
(`geonames.py`; per country `CC`: `curl -o ../Data/Shared/cache/geonames/CC.zip
https://download.geonames.org/export/dump/CC.zip`, CC BY 4.0; FI 14 MB, SE 2.6 MB, DK 0.5 MB), then
OpenStreetMap; a string left at
its country is looked up the same way near the tree's three most used
towns in that country, and one left at a region in the GeoNames dump only
(`near_anchor()`); taken only when the towns agree on one place, a
village before a house before a hill or lake. A name searched across
Finland, or across Sweden (not a kommun's name), is looked up the same
way, near the tree's three most used parishes in Sweden. A misspelt
Finnish parish (one letter dropped or two swapped: "Utsijoki") is read as
the parish unless a village bears the name. A Swedish county or province
alone finds only a county ("Älvsborg" no village of that name). A name
written bare that the tree also writes with its parish ("Linneryd,
Jönköpings län" beside "Linneryd, Hultsjö, Jönköpings län") goes where the
parish strings went, when they name one parish and no other county,
unless what it found lies within 10 km of that parish (`place_store`).
A string abroad still at its country or a region, or a Finnish village
farther than 50 km from every other place of the people who wrote it (not
a kunta's name), is looked up last in the GeoNames dump within 50 km of
those places (a family's events count for husband and wife), a one-letter
slip allowed ("Tuohinkylä" for Tuohikylä), and taken when they agree.
A Finnish name not found so is looked for across the border near the same
places, in Cyrillic as Russian maps write Finnish names (Sotkajärvi as
Соткаярви: the ceded parishes, `near_ceded()`).
Abroad, a string placed at its parish lends each part it names to the
same name written bare at its country ("Kemikylä" alone goes where
"Nousu, Kemikylä, Sodankylä" went).
A historical region now in another country gives that country and is not
searched for ("Finland, Lempaala, Inkeri" is Lempaala in Ingria, Russia;
`gazetteer.HISTORIC_REGIONS`).
A Russian name written in Latin letters that finds nothing is searched
again in Cyrillic, transliterated back ("Kuoloyarvi" as Куолоярви), and
taken when one of the hit's names is that spelling.
A Finnish village or town found with no parish takes the kunta it lies in
from the GeoNames dump (admin3; an OpenStreetMap point that of the nearest
dump place within 5 km), after the retries near the family, for its label
("Salmivaara, Salla, Finland").

## OPTIONS

`--offline` — use cached answers only; no requests.

## FILES

Reads and writes `gazetteer/places.toml`; reads `gazetteer/parishes.toml`.
Cache: `geocode.json` among the web caches (data.md), public like the gazetteer (place
names and coordinates only).

## NETWORK

TORA by SPARQL, 40 names a query, one second apart. Nominatim at most
one request a second, results cached and saved every 25 answers, so a
stopped run loses few. Requests go through the one web
client (`sg/common/web.py`: User-Agent, pacing per host, retries with
growing pauses).

## ENVIRONMENT

None; the gazetteer is shared by all families.

## EXAMPLES

    sg geocode places
    sg geocode places --offline
    sg geocode show "Exempelby/"

## BUGS

`show` with no regex lists every place.

## SEE ALSO

gazetteer(1), places(1), `docs/records.md`, `docs/pipeline.md`
