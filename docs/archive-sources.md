# Archive sources beyond the parish books

Where to look when a question goes past the church books (C, A I, B) that
[records.md](records.md) reads. A digest, in our words, of three Riksarkivet
guides; chapter or page numbers point into them. Not validated against the
archives themselves: check present-day names and locations in NAD before
relying on a "kept" column (the administrative handbook predates some
reorganisations).

Sources, from Riksarkivet's public Hugging Face bucket
(`huggingface.co/buckets/Riksarkivet/pdfs`, files listed at
`/api/buckets/Riksarkivet/pdfs/tree`, fetched with `/resolve/<file>`; some
PDFs ship with a ready `.md`):

- *Hur riket styrdes* (administrative history; **HRS**, chapters).
- *Släktforskarna och Krigsarkivet*, January 2026 (**KA**, pages).
- *Ingång till fastighetsforskning*, Riksarkivet i Härnösand 2021 (**FF**).
- Also in the bucket, not digested: *Ingång till samisk historia* (2024),
  *Medeltidens samhälle*.

A text dump of the three lives in `data/cache/riksarkivet-guides/` for grep
(refetchable, not backed up).

## By question

| Question | Record | Creator | Period | Kept |
| --- | --- | --- | --- | --- |
| Who lived and paid tax on which farm? | Mantalslängder | Mantalskommissarie, then häradsskrivare per fögderi | 1640s–1966 | Landsarkiv; the copy sent in to Kammarkollegiet at RA (HRS 5) |
| Who held the farm, at what mantal? | Jordeböcker, taxeringslängder (jordregistret from 1909) | Landskontor, fögderi | 1600s–1917 | Landsarkiv; jordebokssocken can differ from church parish (HRS 5, 8; FF) |
| Earliest local tax | Landskapshandlingar, länsräkenskaper | Fogdar | 1539–1820 | RA, with databases (HRS 5) |
| Court case, dispute, crime | Domböcker, inneliggande handlingar | Häradsrätt (rural), rådhusrätt (town) | to 1970, then tingsrätt | Landsarkiv; fair copies in hovrätt archives without appendices (HRS 7) |
| Estate | Bouppteckningar, own series | Häradsrätt, rådhusrätt | | Landsarkiv; town series fuller (HRS 7) |
| Who owned the property? | see "Property" below | courts, inskrivningsdomare | | (FF) |
| Appeal | Hovrätt records: Svea 1614, Göta 1634, Skåne-Blekinge 1821 | Hovrätt | | Svea at RA; others regional (HRS 7) |
| Imprisoned | Länsfängelse prisoner rolls, photos | Länsstyrelse, fångvårdsstyrelsen 1825– | 1840s– | Landsarkiv, RA (HRS 7) |
| Clergy, visitations, parish reports | Domkapitel archives; herdaminne in print | Stift | 1500s– | Landsarkiv (HRS 8) |
| Parish self-government, poor relief | Sockenstämma, kyrkoråd, fattigvård minutes | Parish; civil kommun from 1863 | 1600s– | Parish archives; kommun's own after 1862 (HRS 8, 11) |
| School | Pupil and teacher registers | Läroverk (state to 1966), folkskola | 1600s– | Landsarkiv (HRS 8) |
| Health | Provinsialläkare, lasarett records | | 1700s– | Landsarkiv; central bodies at RA (HRS 8) |
| Miners, ironworks | Bergmästare, bergsrätt domböcker | Bergsstaten | 1630s–1850s | RA (bergskollegium); local at landsarkiv (HRS 6, 7) |
| Customs, shipping | Tull ledgers | Tullkammare | 1530s– | Central at RA, local poorly kept (HRS 6) |
| Pension | Pension funds (army 1756–), folkpension 1913 | State | | RA (HRS 10) |
| Soldier | see "Soldiers" below | | | Krigsarkivet (KA) |

Dates that move records between archives (HRS): län from 1634–35;
indelningsverket and church bookkeeping from the 1680s; kommunreform 1862–63;
fögderireform 1917–18; häradsskrivare to 1966; tingsrätt from 1971.

## Soldiers (KA)

A household exam usually says only *soldat*, *ryttare* or *båtsman*. The
path:

1. Take the parish he lived in while serving (else birth parish and
   neighbours).
2. Look the parish up in **Grill**, *Statistiskt sammandrag af svenska
   indelningsverket* (1855–58; a database in Digitala forskarsalen). Part I
   cavalry, II infantry, III båtsmän (IV, extra rotering, rarely). The page
   gives regiment (båtsmän: company and station, Karlskrona unless stated)
   and which company the parish's rotar belong to.
3. Open the regiment's **generalmönsterrullor**: by company, then rote
   number. They give soldier name, age, birthplace (province early, date and
   parish from the early 1800s), height, service years, marital state and
   remarks (sick, discharged, died, pension).
4. Then the regimental archive (series D, rolls): the recruitment roll in
   the year of admission gives his civil name and birth; the stamrulla
   (late 1800s) lists every holder of a number.

Pitfalls: company names change with the captain, numbers mostly do not;
the civil patronymic is rare before the mid-1800s, so match on rote number
and period, not soldier name (names recur per rote: our inference);
vargeringsmän share the rote number but have no soldier name; båtsmän have
no continuous roll series (card register in NAD); Finnish units are poorly
preserved (use Finska löneregleringskommittén 1810); after 1901
(värnplikt) you need parish, birth date and the inskrivning number. Family
details are almost never in the rolls. Centrala soldatregistret (a free
web database) helps with basic data.

## Property (FF)

Search backwards from today's fastighetsbeteckning:

- **Fastighetsböcker** 1933–c.1999 (inskrivningsdomare, then
  inskrivningsmyndighet): per parish, alphabetical by property; columns for
  formation, lagfart (owner, date, aktnummer), inteckning. Digitised for
  the whole country, but readable only in RA's reading rooms. Retired pages
  sit apart as *avställda blad*.
- **Lagfartsböcker** and inteckningsböcker c.1875–1933: a reference like
  `XI:244:3` is volume, page, row ("rum"); each row points back to the
  previous owner's row. Partly in Digitala forskarsalen.
- Before 1875: **uppbud** at three successive tings; the fastebrev and its
  basis (köpebrev, bouppteckning) are in the häradsrätt or rådhusrätt
  archive under the date of the first uppbud. Inheritance needed no
  registration until 1876, so use bouppteckningar and household exams.
- Older names: village + number + mantal ("Elgerum nr 4, 1/24 mantal") in
  the country, *stadsäga* numbers in towns.
- Inskrivning archives 1933–2008 are kept for the whole country at RA
  Härnösand; after June 2008 at Lantmäteriet, as are official servitudes.

## Search aids

- NAD (Nationell arkivdatabas): all holdings; its topographic register gives
  a parish's län and fögderi from 1720.
- Riksarkivets beståndsöversikt; *Sveriges församlingar genom tiderna*
  (parish identities); Almquist, *Lagsagor och domsagor* (which court
  served a parish); Wichman's county boundaries in *Mantalslängder
  1642–1820*.

## Beyond Riksarkivet

Links checked 2026-12-14 with curl, nothing more: a 200 means the page
loads, not that a lookup works. Which records are kept at RA is from
memory and still unchecked (start at RA's page on demographic databases,
`sok.riksarkivet.se/en/amnesomrade/demografiska-databaser`).

**Not parish archives, but still at RA.** SCB's archive is
`SE/RA/420401`, with the census returns below. Unchecked: SCB's parish
extracts on births, marriages, deaths and moves, Tabellverket 1749–1859,
and Finland's tax rolls and provincial accounts before 1809
(Kammararkivet). The census name search (`sok.riksarkivet.se/folkrakningar`)
answers scripts with a captcha: for people, not lookups. The court, tax-district, county
and regimental archives in the tables above are RA too.
`riksarkivet.py` reads any reference code, but `series_name` knows only
the parish series scheme; other archives use the general archive scheme,
whose letters mean other things (A minutes, D registers, E letters
received, G accounts). `sg gazetteer creators` gives each parish its
härad (Wikidata) and the archives of its court and fögderi found by name
(`court`, `tax` in `gazetteer/parishes.toml`; gazetteer(1)); regiments
(Grill) and town courts are not mapped yet.

**Census returns (SCB).** The extracts from the household exams and
parish books that each parish sent to SCB, imaged and filed by county;
a volume's note gives only its first and last parish by SCB's number
("Jönköpings län. 91-132. Tofteryd-Gränna"). Checked 2026-12-14 for one
county:

| Census | Series in `SE/RA/420401` | Imaged |
| --- | --- | --- |
| 1860 | `03/H 1 A` | yes |
| 1870 | `05/H 1 A` | yes |
| 1880 | `06/H 1 A` | yes |
| 1890 | `07/H 1 AA` | yes |
| 1900 | `08/H 1 AA` | yes |
| 1910 | `09/H 1 AA` | yes |
| 1920 | `10/H 1 AA` | yes (10–15 parishes a volume) |
| 1930 | `11/H 1 AAA` | yes |
| 1935–36 | `12/H 1 AA` | no |
| 1940 | `13/H 1 AA` | yes |
| 1945 | `14/H 1 AAA` | no (parishes named in the note) |

To find a parish in a volume: the first images hold SCB's printed table
of the county's parishes in census order, but the volume need not follow
it; each page's printed heading carries the parish in hand ("Utdrag ur
Husförhörslängden för … församl. i … prosteri"), so tiled header crops
(the strip under the top edge, fetched as an IIIF region in pixels; the
server refuses `pct:`) find a parish in a few looks. Apple's OCR cannot
read the hand. Returns from 1920 on are inside the 110-year line.

Two kinds of provider: **images** (volumes and pages, like RA; the
shelf takes them through IIIF manifests) and **indexes** (transcribed
entries: candidate assertions pointing at an original, weighted below
it).

| Provider | Kind | Holds | Address | Checked |
| --- | --- | --- | --- | --- |
| Arkiv Digital | images | own photos of estate inventories, tax rolls, court books | (paid; already a reader) | |
| Stockholms stadsarkiv | both | Rotemansarkivet 1878–1926, register of tax rolls 1901–1935 | `stadsarkivet.stockholm`; search `sok.stadsarkivet.stockholm.se` | 200; search site unreachable |
| Regionarkivet Göteborg | images | city and regional archives, emigrant registers | `goteborg.se/wps/portal/enheter/regionarkivet` | 200 |
| Malmö stadsarkiv | images | city archives; Emibas in its reading room | `malmo.se/stadsarkivet` | 200 |
| Lantmäteriet | images | historical maps, land survey files | `historiskakartor.lantmateriet.se` | 200 |
| KB | images | Swedish newspapers (death notices, auctions) | `tidningar.kb.se`, data at `data.kb.se` | 200 |
| Alvin | images | manuscripts, maps (IIIF) | `alvin-portal.org` | 200 |
| K-samsök / Kringla | index | farm photos, buildings register; open API, no key | `kulturarvsdata.se/ksamsok/api`, `kringla.nu` | 200, test query answered |
| Centrala soldatregistret | index | soldiers 1682–1901 | not found (`soldatregistret.se` does not exist) | |
| Emibas | index | emigrants 1840–1939 | not online; Svenska Emigrantinstitutet is now under `kulturparkensmaland.se` | |
| SSF (Rötter) | index | Sveriges dödbok, Begravda i Sverige (paid) | `rotter.se` | 200 |
| CEDAR, Umeå | index | Demographic Database, some regions | `umu.se/cedar` | 200 |
| Gravestone inventories | index | graves | `gravar.se` (no www), `svenskagravar.se` | 200 |
| Isof | index | place-name archives | `isof.se` | 200 |
| Bygdeband | index | local history portal | `bygdeband.se` | 200 |
| SCB | | published statistics (BiSOS) | `scb.se`; historical path not found | 200 home, 404 paths tried |
| Kansallisarkisto (Astia) | images | Finnish National Archives | `astia.narc.fi/uusiastia/` | 200 |
| HisKi | index | Finnish baptisms, marriages, burials | `hiski.genealogia.fi/hiski` | 200, then 522 (fragile) |
| SSHY | images | Finnish parish images (registration) | `sukuhistoria.fi/sshy/` | 200 |
| Finna | both | Finnish archives, museums, libraries | `api.finna.fi/api/v1/` | 403: Cloudflare bot check on every endpoint, OAI included |
| Kansalliskirjasto | images | Finnish newspapers | `digi.kansalliskirjasto.fi` | 200 |
| Sotasampo | index | Finland's war dead | `sotasampo.fi` | 200 |
| Digitalarkivet | both | Norway: censuses, parish books | `digitalarkivet.no` | 200 |
| Rigsarkivet | images | Denmark: Arkivalieronline | `rigsarkivet.dk/arkivalieronline/` | 200 |
| Rahvusarhiiv | images | Estonia: Saaga viewer | `ra.ee/dgs/explorer.php` | 200 |

Wiring, cheapest first: the parish→archive table (begun: `court`, `tax`
in the gazetteer); the general archive scheme in `riksarkivet.py`; then a
second image provider shaped like `riksarkivet.py` (provider-tagged
reference in, volume facts and IIIF manifest out, cached), Astia rather
than Finna while Finna blocks scripts; HisKi as the first index reader if
Finnish lines matter. Newspapers and maps are issues and sheets, not bound
volumes: "volume" may stop fitting there.
