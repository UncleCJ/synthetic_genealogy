# DEATHS(1)

## NAME

sg deaths — who may have died, which source would say so, and what we have already looked at

## SYNOPSIS

    sg deaths [--age <years>]
    sg deaths <person>
    sg deaths looked <person> <source> <result> [<note> ...]
    sg deaths found <person> <gedcom date> --source <source> [<note> ...]

## DESCRIPTION

A tree keeps the dead and forgets the rest: someone born in 1935 with no
death recorded is not alive, only unlooked-at. With no argument this writes
the work list — everyone past 60 (`--age`) with a birth year and no death —
and says, per person, which sources could cover the years their death would
fall in and which of those have not been asked.

Nothing is fetched. Several of these sites forbid automated search in
`robots.txt` or answer scripts with a captcha, and the source with the best
coverage is offline, so the sites are opened by hand; each row carries the
terms to search with, and a ready-made URL only where the site has a stable
one. The verdict comes back through `looked` or `found`.

**A look that finds nothing is a result**, not a blank: absence is observed
only inside a scope (glossary, "Scope and panel"). Each look is recorded
with its source, its scope and the day, so no search is made twice and the
next session can see what has been covered. A source that keeps growing
(notices are published daily) goes stale after three years and is asked
again; a closed source is asked once. A death `found` at any one source ends
that person: the question was whether they died, and it is answered. An
`unsure` stops its own source and no other, since asking it again will not
resolve the doubt but another source may.

**The order** is the coverage argument: closeness first (an ancestor's death
dates a generation, a stranger's dates nothing), then age. Within a person,
sources run widest-coverage first — which is not the order they will be
worked in, since the widest is offline and closed (below).

**<person>** alone prints one person: the years a death could fall in, the
terms to search under, and each source ticked off or not.

**A married name leads the search** where the tree records one, and the
maiden name moves to `also`: a notice names a woman as she died, not as she
was born. Two of this sweep's finds were invisible under the maiden name
and plain under the married one. Any further married name, and the full
given names where a call name was used, follow in `also` too.

**A person with no surname** — a child entered under the family's head, a
woman entered by her given names — is searched under their father's, and
the row's `guess` column says so, since a miss recorded against a borrowed
name is worth less than one against the person's own. For a woman it is
weaker still: a notice is likelier to print a married name than her
father's. Where there is no father either, the column says there is nothing
to search on, and the row is a tree gap before it is a lookup.

## SOURCES

| id | source | covers | gives |
|---|---|---|---|
| `dodbok` | Sveriges dödbok 1830–2020 (Släktforskarförbundet) | 1830–2020 | death and birth date, last parish and address |
| `svenskagravar` | svenskagravar.se | 1900– | death date, grave, often the spouse in it |
| `familjesidan` | familjesidan.se | 2000– | the notice: date, and signatures naming the children |
| `fonus` | fonus.se, minnessidor | 2000– | the notice and memorial page |
| `ratsit` | ratsit.se (folkbokföringen as it stands) | today | nobody: someone listed who no longer is has died or emigrated |
| `kb` | tidningar.kb.se | 1830–1926 | the notice as printed |

`dodbok` is bought once (USB or DVD) and searched in its own program. It is
the only source that answers many people in one pass, and we do not hold it:
a closed dataset, searched in a program of its own, is not a route a stranger
can follow us down (roadmap, waypoint 4), and buying coverage is not how this
project gets it. It stays listed because the gap it leaves is worth seeing —
without it the free sources are the route, person by person, slower and with
misses that stay misses. `ratsit` is negative
evidence and weak: a protected identity or a move abroad looks like a death.
`kb` is free to read from home only for material over 100 years old, so it
answers the old deaths, not the recent ones; later issues are reading-room
only. A search by name and year is weak where the name is common, so every
hit is a candidate to confirm against the birth date, never an identity.

Church death books, which end in 1991, are not here: they are read through
the shelf (shelf(1)), not searched by name.

## RESULTS

`none` (searched, nothing there), `found`, `unsure` (hits that may or may
not be the person — a question for a person, not for the work list).

**The notice itself is a scanned image** on the notice sites, so a search
result gives the dates as text but the signatures — the survivors, which is
where the children are — only as a picture. Reading one means an image
read, and it is worth the trouble: a notice names a generation the tree may
not hold, and a thanks notice, printed weeks later, often lists the children
plainly where the death notice only arranges them by household.

Where a notice sets names in capitals, they mark the nearest surviving
line: the widow where there is one, the children where there is not. The
rest is read from the indentation, which is why a household's shape is a
reading and not a fact. Not every notice uses capitals at all.

`found` writes the look **and** appends an errata fix carrying the death
date upstream to MyHeritage, the master (errata(5), tree-edits(7)); the
date must be a GEDCOM date (`21 NOV 2010`, `NOV 2010`, `ABT 2010`). What a
notice says beyond the date — the signatures, which name the children — is
worth more than the date and belongs in an errata note, written by hand.

## FILES

Writes `data/output/deaths.tsv`, the work list (private: it holds names).

Reads and appends to `data/notes/deaths.toml`, the record of every look
(private). Entries are appended, never rewritten, so hand-written entries
and comments are kept; the last entry for a person and source wins.

    [[looked]]
    key    = "person:MH:I123"
    source = "svenskagravar"
    scope  = "name and birth year"
    result = "none"
    date   = "2026-12-26"
    note   = "two hits, neither with her birth date"

`found` also appends to `data/notes/errata.toml`. Reads the GEDCOM named in
`family.toml`.

## ENVIRONMENT

`FAMILY_CONFIG` — another family's `family.toml` (and so its tree and notes).

## EXAMPLES

    sg deaths                       # the work list, nearest and oldest first
    sg deaths --age 80              # only the oldest
    sg deaths MH:I123               # one person: what to search, what we looked at
    sg deaths looked MH:I123 dodbok none
    sg deaths looked MH:I123 familjesidan unsure "two women born that day"
    sg deaths found MH:I123 "21 NOV 2010" --source familjesidan

## DIAGNOSTICS

An unknown source or result, a `found` without `--source`, or a date that is
no GEDCOM date, prints the usage and exits 1, writing nothing.

## BUGS

**Where a source searches on the birth date, search the given name, not
the surname.** The date does the narrowing on its own, so the surname buys
almost nothing and costs the women: one who married is on her grave under a
name the tree may not hold, and a search under her maiden name or her
father's borrowed one cannot reach her. The given name survives marriage.
Judge the hit by the full given names and the date together, as ever.

**Where the names cannot settle a hit, the grave's company can.** A grave
index that gives one given name only defeats the name test; but the grave
holds more than one person, and searching its number returns everyone in it.
A husband, a parent or a forebear already in the tree, with the dates the
tree has for them, identifies the person beside them beyond what their own
record could.

**Two sources that take the birth date check each other.** A death notice
often prints one given name where a grave index prints them all, so neither
on its own can settle a hit that the name test has to decide. Put the same
birth date to both: one gives the full name, the other gives the death, and
between them the person is named and dated. Where they disagree about who
was born that day, they have found two people, and that settles it too.

**A control for a way of searching cannot be drawn from the cases the
source already missed.** Trying a new search on people another source found
is circular: they are in that other source precisely because this one did
not hold them, so the search fails for a reason that says nothing about the
search. Test it instead on people this source did find under a name the tree
does not hold, and see whether the new way still reaches them.

**A source's coverage is worth measuring against this family, not reading
off its front page.** svenskagravar searches 144 kyrkogardsforvaltningar, a
minority of Sweden's; whether an absence there means anything depends on
whether the parishes this family actually lived in are among them, which its
own list of forvaltningar answers and the work list does not. The same holds
for a newspaper site: it aggregates particular papers, so it is strong in
some districts and silent in others.

The coverage years are what each source claims for itself, not measured, so
"nothing there" is weaker for a thinly covered source than the record of the
look suggests. A person's death can fall outside the sources we have
(abroad, above all), and the list cannot say so.

A birth date given as "about", "before" or "after" has no day for a hit
to carry, so the one test that turns a page of namesakes into a yes or no
is missing and the search cannot be settled either way. The row still
prints its terms, which makes it look as workable as the rest; it is not.

The borrowed surname is the father's only. A child who took the mother's
name, which an illegitimate birth often meant, is not covered, and neither
is a woman's married name unless the tree records one.

A hit must match the name as well as the birth date. Two people sharing a
birthday are not rare, and a search for a man has turned up a woman born on
his very day. The date narrows; the name decides.

## SEE ALSO

errata(5), tree-edits(7), residences(1), shelf(1), `docs/records.md`
