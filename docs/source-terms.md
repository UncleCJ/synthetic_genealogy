# Sources and their terms

What we may fetch, keep and publish from whom, and how our tools behave
towards providers: the principles first, then the four DNA vendors.
Dated like [decisions.md](decisions.md). Riksarkivet's terms sit with the
tool that uses them (records.md, the shelf).

Our reading, not legal advice; the law named here is unchecked. The
parties: public archives (Riksarkivet), subscription services
(ArkivDigital), DNA and tree vendors holding our own data and our
matches' (MyHeritage, FTDNA, GEDmatch, Ancestry), open projects
(Wikidata, OpenStreetMap), and the agents that build our tools.

## Principles

- **Three layers: law, terms, courtesy** (2026-12-21). Law (copyright,
  photographic and database rights, unauthorised access) always holds.
  A provider's terms bind where we accepted them (an account, a
  subscription, an API's terms); breaking them risks the account rather
  than the law, so a departure is decided here, knowingly, never by
  default, and a paid subscription is not risked for convenience.
  Courtesy (robots.txt, pace) is owed to everyone; a provider's explicit
  API terms outrank its robots.txt, which speaks to crawlers.
- **Facts are free; images and databases are not** (2026-12-21). What a
  record says about the dead (names, dates, places, a transcription) may
  be kept and published. An image belongs to whoever made it:
  Riksarkivet's scans are public domain, ArkivDigital's photographs are
  its own, read as a subscriber and never kept or published beyond its
  terms. A vendor's database as a whole (indexes, match lists) is
  theirs; we take what we cite.
- **A tool acts as the user, never in disguise** (2026-12-21). It may do
  what the user may do on a page they may see, where the provider's
  terms allow it (next entry): read what is shown, in their own browser
  and login, at a human pace, in small amounts. It never gets past a
  gate: no evading blocks, captchas, rate limits or bot checks, no faked
  browser identity, no shared or borrowed login. Why: getting past a gate
  is where a matter of terms can become unauthorised access, and where an
  agent rightly refuses to help.
- **Read the terms before building a reader** (2026-12-22). A tool for a
  provider's pages starts with its current terms, and where they forbid
  it, it is not published here. A human pace answers courtesy, not terms,
  and some terms forbid copying by hand too. Why: a MyHeritage card reader
  was published first and its terms read after; it is withdrawn.
- **A closed door is a question, not a puzzle** (2026-12-21). Where the
  open way stops (an old volume refused for want of a rights mark, a
  viewer closed in robots.txt), ask the provider or report the gap, and
  meanwhile read the page in their viewer. Why: the fix then
  helps everyone, and providers answer.
- **One paced fetcher, cached for good** (2026-12-21). Each page fetched
  once, about a request a second, reduced sizes except what is cited,
  bulk only after asking (records.md, the shelf). Why: it is what
  Riksarkivet asks for, and fair to any provider.
- **Our own data back** (2026-12-21). What a vendor holds about our own
  kits and trees we may take out, by export or, where the export is
  crippled and the terms allow it, by capture (decisions.md, Data
  sources). Others' data on the same pages is read for our research and
  stays private (decisions.md, DNA out of the commons).
- **Publish only what is free** (2026-12-21): public-domain images, CC0
  metadata, derived facts and code, with the attribution and share-alike
  that open licences ask (gazetteer/README.md); never licensed pages,
  what a login fetched, living people or others' DNA. The public build
  enforces it (site(1)).
- **Public tools, polite defaults** (2026-12-21). A stranger running our
  tools gets the pace, the cache and the gates above without configuring
  them; nothing ships whose use is getting past a gate. Why: the code is
  public and is copied by people and agents who never read this page.
## The DNA vendors' terms

- **MyHeritage: its own downloads only** (terms of 2026-10-14, read
  2026-12-22). They forbid copying or storing any part of the site,
  scraping, and scripts that automate activities (2.5), collecting
  others' DNA reports (4.12), and AI tools that collect from the site or
  run on its content (2.6); a breach can close the account and delete its
  DNA results (4.11). The genetic genealogy information belongs to the
  person tested (4.6): grounds to ask for an export, not to take one.
  Card files saved before this are still read (`myheritage_io.py`).
- **Ancestry: no page reader unless the account's holder chooses it**
  (terms of 2026-05-12, read 2026-12-22). They rule out copying any part
  of the service by a manual, automated or programmatic method beyond
  ordinary human use (1.3), and using other users' content outside the
  service (3.3); a breach can close the account without a refund (4).
  Downloading Ancestry's content for one's own genealogy is allowed, short
  of substantial parts (2.2), and one's own raw DNA data may be used
  freely (1.4.4). So a reader for its match list, even a slow one, is a
  departure, and it is the holder's account at risk; the raw data taken
  to a vendor that shows segments needs none.
- **FTDNA: its download buttons, one account per tested adult** (terms of
  2025-05-20, read 2026-12-22). What it makes available for downloading
  may be copied for personal use, unmodified and not posted online (6).
  Copying its pages by hand or by any device is forbidden without written
  consent (4), so a table pasted from a page is no substitute for the
  export; `ftdna_io.py` still reads those saved before this. Uploaded DNA
  must be one's own or one's minor child's (3), and nobody else may be
  let into an account (4).
- **GEDmatch: compare there, publish nothing of others'** (terms of
  2024-11-22, read 2026-12-22). Kits may be one's own, those of people who
  authorised it, or of the dead; use is personal genealogy, not
  institutional research. Scraping by hand or machine is forbidden, and
  so is copying a significant portion. Content may be downloaded only to
  use the site; storing it for another purpose needs written permission.
  Names and kit numbers from match lists are not published without
  leave. Open question: the few one-to-one pages saved to check the
  phasing (`gedmatch_io.py`) are small, but kept for another purpose.

## What each vendor lets out

As of 2026-12-22, from the vendors' terms, the files received and help
pages. The terms alone, not what the law makes of them.

| Vendor | List of matches | Segments | Beyond that |
| --- | --- | --- | --- |
| FTDNA | whole, as a file | whole, as a file | matches in common, by filtering the list; copying the page is forbidden |
| MyHeritage | on the page only | for the matches picked in the chromosome browser | copying the page is forbidden |
| Ancestry | on the page only | never shown | copying beyond ordinary use is forbidden; raw DNA is free to take elsewhere |
| GEDmatch | on the page; no download seen | on the page; no download seen | takes relatives' kits with their leave; copying a significant portion is forbidden |

Only FTDNA hands over both, and all four forbid or limit copying their
pages. It matters because a match list says who was *not* found as well
as who was: with the whole list, no shared DNA above the vendor's
threshold is evidence; with a few picked matches, a gap may only mean
nobody looked (genetics.md, Shared matches). It also gives the total and
the number of segments for each match, which picked segment files give
for a few.

What was tried: a reader for MyHeritage's match cards, run by the user in
their own browser. It worked, on both site languages, and was withdrawn
when the terms were read. The obstacle is the vendor's choice, not a
technical one: the page shows the list to the very person it is about,
who may read it but not keep it.

What is left, in the order to try it:

1. At FTDNA, where both files can be downloaded: each adult uploads or
   tests in an account of their own, downloads their two files and sends
   them. We cannot do it for them (check first which kits it accepts and
   what it charges). The matches there are other people, so it adds to
   the others rather than replacing them.
2. At MyHeritage, pick matches for the question at hand (a known cousin
   on each line, the same ones for every sibling) and download their
   segments ([myheritage-download.md](myheritage-download.md)).
3. Ask the vendor for the list, as a customer.
