"""
A curated gazetteer: the places this research touches, as stable entities
with their spelling variants, kept apart from the tree that cites them.

MyHeritage stays the master for people and events. Its place strings are
never edited here; they are resolved to gazetteer entries on every run, so
a fresh export gives the same output and anything new shows up as a to-do.
How it works: docs/records.md, "Reading place strings" and "Parishes,
congregations and towns".

Files (geography is public knowledge, so the gazetteer is public):

    gazetteer/parishes.toml   one table per parish: archive code, Wikidata
                              item, coordinates, aliases
    gazetteer/places.toml     villages (by), farms and crofts, keyed
                              "Parish/Name": variants, within, kind, ...
    gazetteer/cache/          Riksarkivet and Wikidata answers (public), where no shared store holds them
    data/plac_map.toml        private: a raw place string -> a place id,
                              for what the rules get wrong

`build` only adds entries and fills empty fields; it never overwrites or
deletes. Set `checked = true` on an entry once it has been looked at.
Variants are matched after `fold()`; looser matches are proposed in
data/output/gazetteer_todo.md for a person to accept by adding a variant.
Place ids are "Parish/Name"; rename by adding the old name as a variant.
Only places of record are added automatically; modern addresses stay out
of the public file. Sketch status: run on one tree.

    sg gazetteer build              # seed/extend from the tree
    sg gazetteer build --wikidata   # also fetch archive codes (Riksarkivet),
                                           # Wikidata items and coordinates
    sg gazetteer creators           # each parish's härad (Wikidata) and the
                                    # archives of its court and fögderi
                                    # (Riksarkivet, by name); no family data
    sg gazetteer creators --volumes Gnosjö   # their series with images
    sg gazetteer show Hagelstorp    # entries and what resolves to them
"""
import difflib
import functools
import re
import sys
import tomllib
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from sg.common import textfix, webcache

ROOT = Path(__file__).resolve().parents[2] / "gazetteer"


# -- folding and TOML ---------------------------------------------------------------

@functools.lru_cache(maxsize=1 << 16)
def fold(name):
    """Comparison key for place names: spelling noise removed, å/ä/ö kept.
    Cached: volumes.run folds the same few thousand names millions of times."""
    s = textfix.fix(name or "").lower().strip().rstrip(".,")
    s = re.sub(r"[\s_-]+", " ", s)
    for a, b in (("w", "v"), ("q", "k"), ("ph", "f"), ("th", "t"), ("dt", "t"),
                 ("ck", "k"), ("z", "s")):
        s = s.replace(a, b)
    s = re.sub(r"(?<=\w)gd\b|(?<=\w)g:d\b", "gård", s)      # "Bultagd" = Bultagård
    return re.sub(r"([a-zåäö])\1+", r"\1", s)


_C = "b-df-hj-np-tv-zß"         # consonants, for genitive s
_OWN_S = re.compile(r"(?:fors|ss|\bLars|\bHans)$", re.I)     # a name's own s: Swedish adds none after it


def degenitive(name):
    """A parish name without its genitive s ("Källeryds" -> "Källeryd"): a
    final s after a consonant, unless the name ends in s itself (Fors,
    Degerfors, Foss, S:t Lars, S:t Hans), whose genitive is the same."""
    name = (name or "").strip()
    return name if _OWN_S.search(name) else re.sub(rf"(?<=[{_C}])s$", "", name)


def modern(name):
    """The display spelling of a place name: the least redundant, modern
    form ("Swenshult" -> "Svenshult", "Ulfvestorp" -> "Ulvestorp",
    "Qvatarp" -> "Kvatarp"). The written forms stay as variants."""
    s = textfix.fix(name or "").strip(" .,;:")
    for a, b in (("W", "V"), ("w", "v"), ("fv", "v"), ("Qv", "Kv"), ("Qu", "Kv"),
                 ("qv", "kv"), ("qu", "kv"), ("ph", "f")):
        s = s.replace(a, b)
    s = re.sub(r"(?<=\w)gd\b\.?", "gård", s)                  # Bultagd -> Bultagård
    s = re.sub(r"\b([Vv])[eä]?st(?=er|ra\b|an)", r"\1äst", s)  # Vestergård, Vstergård -> Väster-
    return s[:1].upper() + s[1:]


def rote_name(x):
    """'Ingarps', 'Ingarp' -> 'Ingarps rote'; 'Källerö' -> 'Källerö rote'."""
    base = re.sub(rf"(?<=[{_C}])s$", "", modern(x))
    return base + ("s" if re.search(rf"[{_C}]$", base) else "") + " rote"


# How household-examination books (and MyHeritage's indexers) write a place
# inside a rote (a district of the parish) or a croft under a farm.
_ROTE = [
    re.compile(r"^Roten\s+(?P<rote>.+?)\s+Rote\.?(?:\s+(?P<rest>.+))?$", re.I),  # Roten X Rote [Y]
    re.compile(r"^Roten\s+(?P<rote>\S+)(?:\s+(?P<rest>.+))?$", re.I),              # Roten X [Y]
    re.compile(r"^(?P<rote>\S+)\s+rote\.?(?:\s*\((?P<no>\w+)\))?$", re.I),     # X rote (femte)
    re.compile(r"^(?P<rest>.+?)\s+(?P<rote>\S+)\s+Rote\.?$", re.I),               # Y X Rote
]
_TORP = re.compile(r"^(?P<farm>.+?)\s+(?:Torpet|Torp|T\.)\s+(?P<croft>.+)$")
_UNDER = re.compile(r"^(?P<croft>.+?)\s+under\s+(?P<farm>.+)$", re.I)    # "Moen under Askaremålen"
_TORP_ALONE = re.compile(r"^(?:Torpet|Torp|T\.)\s+(?P<croft>.+)$")
# "Gr. Landsförsaml. Björket", "Gr. Lunds Församling Björket": the parish
# written in front of the place (here Gränna landsförsamling)
_DESIGNATOR = re.compile(r"^(?:\S+\.?\s+)?(?:lands?\s*förs\w*|lunds?\s+förs\w*|församl\w*)\.?\s+",
                         re.I)
_ELLER = re.compile(r"\s*\beller\b\.?\s*", re.I)
# A farm's jordnatur (who owned it and took its rent: skatte, krono, frälse
# and mixed kinds) written beside its name: "Possarp Skatte", "Skatte
# Porssarp", "Mantal Elmtomta Södergård Frälse". It states the farm's legal
# status, which can change (krono bought to skatte), so it is not part of
# the name. As a compound ("Ödeshögs Skattegård") it is a name: see FARM_TYPE.
_JN = r"(?:skatte|krono|fr[äe]lse)(?:-?(?:skatte|krono|fr[äe]lse))?"
_JORDNATUR = re.compile(rf"^(?:mantal\.?\s+)?(?:(?P<pre>{_JN})\.?\s+)?(?P<name>.+?)(?:\s+(?P<post>{_JN})\.?)?$", re.I)


def jordnatur(written):
    """(name without it, jordnatur or ''): 'Possarp Skatte' -> ('Possarp',
    'skatte'), 'Skatte Porssarp' -> ('Porssarp', 'skatte'), 'Mantal Elmtomta
    Södergård Frälse' -> ('Elmtomta Södergård', 'frälse'). A bare 'Skatte'
    or a compound ('Skattegård') stays as written."""
    m = _JORDNATUR.match((written or "").strip())
    if not m or not (m["pre"] or m["post"] or re.match(r"mantal\b", written.strip(), re.I)):
        return written, ""
    jn = (m["pre"] or m["post"] or "").lower().replace("-", "").replace("frelse", "frälse")
    return m["name"], jn


def unalias(written):
    """One name for a place written with alternatives: the last one, which
    is usually the name in use ('Duve eller Dårebo' -> 'Dårebo'); an
    indexer's fragment that starts with 'Eller' loses it ('Eller Kjellerö
    Högaberg' -> 'Kjellerö Högaberg'); a parish written in front goes
    ('Gr. Landsförsaml. Björket' -> 'Björket'). The earlier alternative is
    not kept as a name of the place: it may be a farm of its own."""
    s = jordnatur(_DESIGNATOR.sub("", _clean(textfix.fix(written))))[0]
    parts = [x for x in _ELLER.split(s) if x.strip(" .")]
    return parts[-1] if parts else s


def parse(raw):
    """A written place name -> [(display name, kind)], outermost first:
    'Roten Ingarp Rote Swenshult' -> [('Ingarps rote', 'rote'), ('Svenshult', '')]
    'Swenshult Torpet Swenstorp'  -> [('Svenshult', ''), ('Svenstorp', 'torp')]
    'Moen under Askaremålen'      -> [('Askaremålen', ''), ('Moen', 'torp')]
    'Duve eller Dårebo'           -> [('Dårebo', '')]   (unalias)
    Heuristic: only the rote and torp patterns are taken apart; a village
    or rote written in front of a farm ('Skogs Hjulshult') needs the
    gazetteer to be recognised (Gazetteer.split_known)."""
    s = re.sub(r"(?<=[a-zåäö])(?=[A-ZÅÄÖ])", " ", unalias(raw))
    for rx in _ROTE:
        m = rx.match(s)
        if m:
            chain = [(rote_name(m["rote"]), "rote")]
            return chain + (parse(m["rest"]) if m.groupdict().get("rest") else [])
    m = _UNDER.match(s)
    if m:
        return parse(m["farm"]) + [(modern(m["croft"]), "torp")]
    m = _TORP.match(s)
    if m:
        return parse(m["farm"]) + [(modern(m["croft"]), "torp")]
    m = _TORP_ALONE.match(s)
    if m:
        return [(modern(m["croft"]), "torp")]
    return [(modern(s), "")]


def _toml_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_toml_value(x) for x in v) + "]"
    s = str(v).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{s}"'


def dump_toml(header, tables, order):
    """Tables {key: {field: value}} as TOML, fields in `order` first, empty
    values left out, keys sorted, so diffs stay small."""
    out = [header.rstrip(), ""]
    for key in sorted(tables, key=lambda k: (fold(k), k)):
        out.append(f"[{_toml_value(key)}]")
        t = tables[key]
        for f in order + sorted(set(t) - set(order)):
            if f in t and t[f] not in ("", None, [], ()):
                out.append(f"{f} = {_toml_value(t[f])}")
        out.append("")
    return "\n".join(out)


def _load(path):
    return tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


PARISH_FIELDS = ["archive", "archive_from", "wikidata", "label", "lat", "lon",
                 "harad", "court", "tax", "aliases", "note", "checked"]
PLACE_FIELDS = ["name", "parish", "kind", "within", "variants", "lat", "lon",
                "geo_level", "geo_source", "maps", "tora", "jordnatur", "note", "checked"]

PARISH_HEADER = """\
# Parishes in the research: archive code (Riksarkivet reference code of the
# parish archive), Wikidata item, coordinates (of the parish or its socken),
# härad, and the archives of its court and fögderi (`court`, `tax`).
# Generated by gazetteer.py build, then curated by hand: a rebuild only fills
# empty fields and adds parishes. `aliases` are other spellings that should
# resolve here ("Källeryds", "Kjelleryd").
"""
PLACE_HEADER = """\
# Villages (by), farms and crofts, keyed "Parish/Name". Generated from
# record citations and pre-1950 place strings, then curated by hand:
#   variants  other spellings of the same place (also MyHeritage's readings)
#   within    the id of the village a farm lies in ("Källeryd/Hagelstorp")
#   kind      by | gård | torp | ... (free text)
#   jordnatur skatte | krono | frälse | ..., as the records state it (a list:
#             it can change over time)
#   checked   true once a person has looked at the entry
# A rebuild only adds entries and fills empty fields. Rename by adding the
# old name as a variant, so the id stays stable.
"""


# -- the gazetteer ----------------------------------------------------------------------

# A part of a farm or village rather than a place of its own: on its own it
# names dozens of places ("Sörgården", "Norrgård", "Torpet").
GENERIC = re.compile(r"^(?:(?:s[öo]r|s[öo]der|norr?|[öo]ster|v[äe]ster|mellan|stor|lill|nya|gamla|"
                     r"övre|nedre|ytter|inner)e?\s?g[åa]rd(?:en)?|gården|torpet|bygget|backen|"
                     r"stugan|byn|(?:skatte|krono|fr[äe]lse|riddare|präst|bya?)(?:g[åa]rd(?:en)?)?)$", re.I)


# Kinds of farm: neighbouring farms of one village differ by them
# ("Ödeshögs Riddaregård" / "Ödeshögs Skattegård"), and on their own they
# name no particular place.
FARM_TYPE = re.compile(r"\b(?:bya?g[åa]rd|skatte|riddare|frälse|krono|kyrko|präst|g[äa]st|rusthåll|säteri|"
                       r"l[äöe]nsman|dräng|soldat|knekt|skolhus|stenhugger)", re.I)


def generic(name):
    return bool(GENERIC.match((name or "").strip(" .")))


def _part(name):
    """A part or kind of farm rather than a name of its own, also when cut
    short ('Storgl', 'Södergl', 'Mellang', 'Säterier')."""
    n = re.sub(r"(?<=\w{3})g(?:l|t|s|\.)?$", "gård", (name or "").strip(" ."))
    return generic(n) or bool(FARM_TYPE.search(n))


# What follows a parish's name in a place string or an archive label:
# "Källeryds socken", "Gränna landsförsamling", "Gränna lf.". Dropped before
# the lookup; a genitive s left behind ("Källeryds") is dropped after it.
PARISH_SUFFIX = re.compile(r"\s+(socken|lands- och stadsförsamling|lands?\.?\s*f[öo]rs\w*|stads?f(?:[öo]rs\w*)?|"
                           r"landsf|f[öo]rs(?:amling)?|kyrkoförsamling|kyrka|lf\.?|sf\.?|fs|sn)\.?$", re.I)
# A part that is only the kind of congregation, its town in the next part:
# "Stadsförsamlingen (K), Karlskrona" is Karlskrona's stadsförsamling.
KIND_ONLY = re.compile(r"^(?:stads?|lands?)f(?:[öo]rs\w*)?\.?$", re.I)


# What may follow a place in a string without being its parish: county
# (also as MyHeritage writes it in an address, "Älvsborgs"), province,
# country. Anything else after a name could be a parish not yet in the
# gazetteer.
PROVINCES = {"skåne", "blekinge", "halland", "småland", "öland", "gotland", "västergötland",
             "östergötland", "bohuslän", "dalsland", "värmland", "närke", "södermanland",
             "uppland", "västmanland", "dalarna", "gästrikland", "hälsingland", "härjedalen",
             "jämtland", "medelpad", "ångermanland", "västerbotten", "norrbotten", "lappland"}
COUNTIES = {"stockholms", "stockholms stad", "uppsala", "södermanlands", "östergötlands",
            "jönköpings", "kronobergs", "kalmar", "gotlands", "blekinge", "kristianstads",
            "malmöhus", "skåne", "hallands", "göteborgs och bohus", "älvsborgs", "skaraborgs",
            "västra götaland", "värmlands", "örebro", "västmanlands", "kopparbergs", "dalarnas",
            "gävleborgs", "västernorrlands", "jämtlands", "västerbottens", "norrbottens"}
COUNTRIES = {"sverige", "sweden", "norge", "norway", "danmark", "denmark", "finland", "usa",
             "united states", "amerika"}
# Countries as trees write them, by ISO code; the first name is the one
# shown when a country is added ("Omaha, NE" -> ..., USA). The one country
# list for the resolver, the geocoder and the hierarchy.
COUNTRY_NAMES = {
    "se": ("Sweden", "sverige", "swe", "se", "zweden", "schweden", "suède"),
    "no": ("Norway", "norge", "noreg", "norwegen"),
    "dk": ("Denmark", "danmark", "dänemark", "dk"),
    "fi": ("Finland", "suomi", "finnland"),
    "is": ("Iceland", "island"),
    "us": ("USA", "united states", "united states of america", "u.s.a", "u.s", "us", "förenta staterna",
           "amerika", "nordamerika", "nord amerika", "nord-amerika", "america", "north america"),
    "ca": ("Canada", "kanada"),
    "de": ("Germany", "tyskland", "deutschland", "preussen", "preußen"),
    "gb": ("United Kingdom", "england", "storbritannien", "great britain", "skottland", "scotland",
           "wales", "uk"),
    "ie": ("Ireland", "irland"),
    "nl": ("Netherlands", "holland", "nederländerna", "nederland"),
    "be": ("Belgium", "belgien", "belgique", "belgië"),
    "fr": ("France", "frankrike", "frankreich"),
    "ch": ("Switzerland", "schweiz", "suisse"),
    "at": ("Austria", "österrike", "österreich"),
    "it": ("Italy", "italien", "italia"),
    "es": ("Spain", "spanien", "españa"),
    "pl": ("Poland", "polen", "polska"),
    "ru": ("Russia", "ryssland", "russland"),
    "ee": ("Estonia", "estland", "eesti"),
    "lv": ("Latvia", "lettland"),
    "lt": ("Lithuania", "litauen"),
    "au": ("Australia", "australien"),
    "nz": ("New Zealand", "nya zeeland"),
    "za": ("South Africa", "sydafrika"),
    "ar": ("Argentina",), "br": ("Brazil", "brasilien"), "cl": ("Chile",),
}
_COUNTRY = {n.lower(): c for c, ns in COUNTRY_NAMES.items() for n in ns}
# Views leave the home country out of place strings (a special case for
# now: every tree here is Swedish). Only a part after the first, followed by
# the end, another part, ")" or " to" ("from Hultsjö, Sweden to North America"):
# titles such as "Sverige, Dop, 1611-1920" or "1900 Sweden Census" stay.
_HOME_COUNTRY = re.compile(r"\s*,\s*(?:sverige|sweden)\b(?=\s*(?:,|\)|$|\sto\s))", re.I)


def without_home_country(s: str) -> str:
    """A place string with ", Sweden" and ", Sverige" left out."""
    return _HOME_COUNTRY.sub("", s)


# US states: postal codes (only in capitals), names, and the older short
# forms trees use ("Ill.", "Minn.", "Conn.").
US_STATES = dict(zip(
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY "
    "NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split(),
    ["Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut", "Delaware",
     "Florida", "Georgia", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky",
     "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota", "Mississippi",
     "Missouri", "Montana", "Nebraska", "Nevada", "New Hampshire", "New Jersey", "New Mexico",
     "New York", "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon", "Pennsylvania",
     "Rhode Island", "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah", "Vermont",
     "Virginia", "Washington", "West Virginia", "Wisconsin", "Wyoming", "District of Columbia"]))
US_STATE_ABBR = {"conn": "Connecticut", "mass": "Massachusetts", "ill": "Illinois", "minn": "Minnesota",
                 "mich": "Michigan", "wis": "Wisconsin", "wisc": "Wisconsin", "neb": "Nebraska",
                 "nebr": "Nebraska", "kan": "Kansas", "kans": "Kansas", "tex": "Texas",
                 "cal": "California", "calif": "California", "wash": "Washington", "ore": "Oregon",
                 "colo": "Colorado", "mont": "Montana", "ind": "Indiana", "penn": "Pennsylvania",
                 "fla": "Florida", "ct": "Connecticut"}
_US_STATE_NAMES = {v.lower(): v for v in US_STATES.values()}
# Norwegian fylker (today's and the older amt names) without "fylke" written.
NORWAY_REGIONS = {"østfold", "akershus", "oslo", "hedmark", "oppland", "innlandet", "buskerud",
                  "vestfold", "telemark", "aust-agder", "vest-agder", "agder", "rogaland", "hordaland",
                  "vestland", "sogn og fjordane", "møre og romsdal", "trøndelag", "sør-trøndelag",
                  "nord-trøndelag", "nordland", "troms", "finnmark", "smaalenene", "jarlsberg og larvik",
                  "bratsberg", "nedenes", "lister og mandal", "søndre bergenhus", "nordre bergenhus"}
# Danish and Norwegian words for parish, county and churchyard: "Føns Sogn",
# "Odense Amt", "Vends Herred", "Smaalenenes Amt", "Moss kirkegård".
DANO_NORWEGIAN = re.compile(r"\b(?:sogn|amt|herred|fylke|kommune|kirkegård|kirkegaard|bopæl)\b|[æø]",
                            re.I)


def us_state(part):
    """The US state a part names ("Iowa", "NE", "Ill.", "Conn"), or "".
    Postal codes only in capitals ("Ny" may be a parish), the older short
    forms only with their dot unless they are four letters or more ("Ore"
    is a parish too)."""
    s = (part or "").strip()
    if s.strip(" .") in US_STATES:
        return US_STATES[s.strip(" .")]
    k = s.strip(" .").lower()
    if k in _US_STATE_NAMES:
        return _US_STATE_NAMES[k]
    if k in US_STATE_ABBR and (s.endswith(".") or len(k) >= 4 or k == "ct"):
        return US_STATE_ABBR[k]
    return ""


def country_code(part):
    """The ISO code of the country a part names ("Norge" -> no, "U.S.A." ->
    us, "Nordamerika" -> us), or ""."""
    s = re.sub(r"\s+", " ", (part or "").strip(" .?")).lower()
    return _COUNTRY.get(s) or _COUNTRY.get(s.replace(".", ""), "")


# Historical regions now in another country: a string naming one lies
# there, whatever country it names besides ("Finland, Lempaala, Inkeri":
# Ingria, Russian since 1721, with Finnish-speaking Lutheran parishes).
HISTORIC_REGIONS = {"inkeri": "ru", "inkerinmaa": "ru", "ingria": "ru", "ingermanland": "ru"}


# Swedish province names that also name a region abroad: Lappland is
# Finnish Lapland too ("Salla, Lappland, Finland"), so it says Sweden only
# when nothing else names a country.
SHARED_REGIONS = {"lappland"}


def country(parts):
    """Where a place string lies, from its parts: an ISO code ("se" when it
    says Sweden), "dk,no" for Danish or Norwegian words and letters, or ""
    when it doesn't say (most strings in a Swedish tree). In this order: a
    country in the last part, alone or as its last words ("Chicago? Nord
    Amerika"), or in the first ("Finland, Salla"); a US state as the last
    part, not the first ("Omaha, Douglas, NE"); a Norwegian fylke; Dano-Norwegian words (Sogn, Amt, Herred,
    kirkegård) or letters (æ, ø). A Swedish county or province written
    anywhere says Sweden ("Lunda, Södermanland, Schweiz"), except one shared
    with a country abroad (SHARED_REGIONS). Unvalidated
    beyond the two families' trees."""
    parts = [re.sub(r"\([^()]*\)", " ", p).strip() for p in parts]
    parts = [p for p in parts if p]
    if not parts:
        return ""
    code = next((HISTORIC_REGIONS[k] for p in parts if (k := p.strip(" .").lower()) in HISTORIC_REGIONS), "")
    if code:
        return code
    if any(region(p) and not country_code(p) and p.strip(" .").lower() not in SHARED_REGIONS
           for p in parts):
        return "se"
    words = parts[-1].replace("?", " ").split()
    code = next((c for c in (country_code(" ".join(words[i:])) for i in range(len(words))) if c), "")
    if code:
        return code
    if len(parts) > 1 and country_code(parts[0]):      # country first: "Finland, Salla"
        return country_code(parts[0])
    if (len(parts) > 1 and us_state(parts[-1])) or (len(words) > 1 and us_state(words[-1])):
        return "us"
    if any(p.strip(" .").lower() in NORWAY_REGIONS for p in parts):
        return "no"
    if any(DANO_NORWEGIAN.search(p) for p in parts):
        return "dk,no"
    return "se" if any(p.strip(" .").lower() in SHARED_REGIONS for p in parts) else ""


def finest_first(parts):
    """A country written first runs broad to fine ("Finland, Kuusamo,
    Alakitka"): reversed, the country last, and a region written after its
    parish kept after it ("Finland, Lempaala, Inkeri" as Lempaala, Inkeri,
    Finland). Other strings as they are."""
    if not (len(parts) > 1 and country_code(parts[0]) and not country_code(parts[-1])):
        return list(parts)
    rest = parts[1:][::-1]
    return [p for p in rest if not region(p)] + [p for p in rest if region(p)] + parts[:1]


def abroad(parts):
    """The country code when a place string lies outside Sweden, else ""."""
    c = country(parts)
    return "" if c in ("", "se") else c


# Towns under an older name, written as the town is now named before any
# lookup (a village Hälsingborg in Vindeln is not meant).
TOWN_RENAMES = {"hälsingborg": "Helsingborg", "halsingborg": "Helsingborg"}


def modern_town(part):
    """A part with an old town name at its start in today's form:
    "Hälsingborgs Maria" -> "Helsingborgs Maria"."""
    m = re.match(r"^(\w+?)(s?)(\b.*)$", part or "")
    if m and m[1].lower() in TOWN_RENAMES:
        return TOWN_RENAMES[m[1].lower()] + m[2] + m[3]
    return part


# Län letters, the pre-1997 set, as parish names carry them ("Källeryd (F)").
LAN_CODES = {
    "A": "Stockholms stad", "AB": "Stockholms län", "B": "Stockholms län", "C": "Uppsala län",
    "D": "Södermanlands län", "E": "Östergötlands län", "F": "Jönköpings län", "G": "Kronobergs län",
    "H": "Kalmar län", "I": "Gotlands län", "K": "Blekinge län", "L": "Kristianstads län",
    "M": "Malmöhus län", "N": "Hallands län", "O": "Göteborgs och Bohus län", "P": "Älvsborgs län",
    "R": "Skaraborgs län", "S": "Värmlands län", "T": "Örebro län", "U": "Västmanlands län",
    "W": "Kopparbergs län", "X": "Gävleborgs län", "Y": "Västernorrlands län", "Z": "Jämtlands län",
    "AC": "Västerbottens län", "BD": "Norrbottens län",
}
_LAN_TAIL = re.compile(r"\s*(?<![\wåäö])(?:l\.|län)$", re.I)


def _letters(s, plain=False):
    k = re.sub(r"[^a-zåäöé]", "", fold(s).replace("f", "v"))     # Älfsborg = Älvsborg
    return unicodedata.normalize("NFKD", k).encode("ascii", "ignore").decode() if plain else k


def _region_keys():
    if not hasattr(_region_keys, "keys"):
        keys = {}
        for r in sorted(PROVINCES | COUNTIES | COUNTRIES, key=len):
            keys.setdefault(_letters(r).rstrip("s"), r)    # Hallands/Halland: one region
        _region_keys.keys = keys
    return _region_keys.keys


@functools.cache
def _region_table(plain):
    """Each region's letters (as region_abbrev reads a short form) -> its key."""
    return {_letters(r, plain).rstrip("s"): r for r in _region_keys().values()}


@functools.lru_cache(maxsize=65536)
def region_abbrev(part):
    """The region a short form names, as a key of PROVINCES, COUNTIES or
    COUNTRIES ("Älvsb. l." -> älvsborgs, "Ög. l." -> östergötlands,
    "Äl." -> älvsborgs, "Krist." -> kristianstads, "Jnkpng" -> jönköpings, "Swdn" -> sweden),
    or "". Read as the region's letters in order from its first one, when
    that picks one region; only with "l."/"län" after it, as a dotted
    beginning of the name ("Malm.", not "stad."; two letters only when
    one region begins with them, so "St." is none), or without vowels. Kept:
    the same few short forms are read over and over, and this only reads
    the text, from tables built once."""
    s = (part or "").strip()
    lan = bool(_LAN_TAIL.search(s))
    body = _LAN_TAIL.sub("", s).strip()
    if not body or len(body.split()) > 3:
        return ""
    code = re.fullmatch(r"([A-Z]{1,2})-?", body)
    if code and lan and code[1] in LAN_CODES:          # "AB-län"
        return re.sub(r"\s+län$", "", LAN_CODES[code[1]]).lower()
    for plain in (False, True):
        k = _letters(body, plain).rstrip("s")
        if not k:
            return ""
        table = _region_table(plain)
        if k in table:
            return table[k]
        vowelless = not re.search(r"[aeiouyåäöé]", k)
        sub = lambda key: key[0] == k[0] and _subsequence(k, key)
        if plain:                       # "Jonk.": letters lost, so no more than the beginning
            hits = [key for key in table if key.startswith(k)] if body.endswith(".") and len(k) >= 3 else []
        elif lan:
            hits = [key for key in table if sub(key)]
        elif vowelless and len(k) >= 3:
            hits = [key for key in table if sub(key)]
        elif body.endswith(".") and len(k) >= 3:      # "Krist.", "Söderml.": a beginning, then its letters
            hits = [key for key in table if key.startswith(k[:3]) and _subsequence(k, key)]
        elif body.endswith(".") and len(k) == 2:      # "Äl.": two letters one county or province begins with
            hits = [key for key in table if table[key] not in COUNTRIES      # as written: "Vi." is no Finland
                    and fold(table[key]).startswith(fold(body.rstrip(".")))]
            hits = hits if len(hits) == 1 else []
        else:
            hits = []
        hits = sorted(hits, key=len)
        if hits and all(h.startswith(hits[0]) for h in hits):  # Stockholms / Stockholms stad
            return table[hits[0]]
    return ""


def _subsequence(short, long):
    it = iter(long)
    return all(c in it for c in short)


def county_code(name):
    """The län a county letter after a name stands for ("Gällstad (P)" ->
    Älvsborgs län), or ""."""
    m = re.search(r"\(([A-ZÅÄÖ]{1,2})\)\s*$", name or "")
    return LAN_CODES.get(m[1], "") if m else ""


# "fr. A t. B", "Från A Till B", and a destination alone ("till B",
# "Till B", "from A to B"); "T." inside a part is a torp ("Källerö T. Stenshult"), not a move.
MOVE = re.compile(r"^\s*(?:(?:(?:fr\.|från)\s+.+?\s+)?(?:t\.|till)|from\s+.+?\s+to)\s+(?P<to>.+)$", re.I)


# A Swedish postcode before its post town, dropped: "Eriksfältsg 71B 214 55
# Malmö" -> "Eriksfältsg 71B, Malmö"; "Kummelvägen 4. 371 61 Lyckeby".
POSTCODE = re.compile(r"(?P<before>^|[^\s,])[.,]?\s*(?:SE-?\s?)?\b\d{3} ?\d{2}\s+(?P<town>[A-ZÅÄÖ][^\d,]*?)(?=\s*(?:,|$))")


# A street, only where there is no doubt (a farm is often "Berg 12"):
# - a word ending in a street's kind ("Parkgatan", "Skolgränd 10"), or a
#   word of its own after a name ("Sätra gränd 28", "Gustav Adolfs torg");
#   gata, väg, torget, stigen and leden only with a house number;
# - cut to g. or v. ("Ringv. 14 C"), or without the dot after a joining s
#   or a long stem's vowel ("Eriksfältsg 71B", "Svarvaretorpsv 33",
#   "Ynglingag 9"), always with a house number.
# "kv. 22 nr. 87" (a town block) and "Hoby 3:31" (a property) are no streets.
_NAME = r"(?P<name>(?:[A-ZÅÄÖ][\wåäöé]*\s+){0,2}[A-ZÅÄÖ][\wåäöé]*?)"
_NO = r"(?:\s+(?P<no>\d+(?:-\d+)?)\s*(?P<letter>[A-Za-z])?)"
STREET_ADDRESS = [
    re.compile(rf"^{_NAME}(?P<kind>gatan|vägen|gränden|gränd|allén|promenaden){_NO}?\.?$"),
    re.compile(rf"^{_NAME}(?P<kind>gata|väg|torget|stigen|leden){_NO}\.?$"),       # "Mogata" is a parish
    re.compile(rf"^{_NAME}(?P<kind>\s+(?:gata|väg|gränd|allé|torg)){_NO}?\.?$"),
    re.compile(rf"^{_NAME}(?P<cut>[gv])\.{_NO}\.?$"),
    re.compile(rf"^(?P<name>(?:[A-ZÅÄÖ][\wåäöé]*\s+){{0,2}}[A-ZÅÄÖ][\wåäöé]*?(?:s|[a-zåäö]{{4}}[aeiou]))(?P<cut>[gv]){_NO}\.?$"),
]
STREET_CUT = {"g": "gatan", "v": "vägen"}


def street(part):
    """A street address in a part, written out ("Eriksfältsg 71B" ->
    "Eriksfältsgatan 71 B", "Ringv. 14 C" -> "Ringvägen 14 C"), or ""."""
    p = (part or "").strip()
    m = next((m for rx in STREET_ADDRESS for m in [rx.match(p)] if m), None)
    if not m:
        return ""
    no = " ".join(x for x in (m["no"], (m["letter"] or "").upper()) if x)
    kind = m["kind"] if "kind" in m.re.groupindex else STREET_CUT[m["cut"]]
    return f"{m['name']}{kind}" + (f" {no}" if no else "")


def plac_parts(plac):
    """A place string as its comma-separated parts, repaired (textfix). A
    move written as one string ("fr. Aronsdal, Örgryte t. Haneström,
    Fuxerna", "fr. Partille t. Fuxerna", "till Maria församling,
    Stockholm", "from Ryd, Sweden to North America") gives its destination
    only. Brackets holding commas are parts. The one splitter for volumes.normalise and Gazetteer.explain_plac."""
    s = textfix.fix(plac or "")
    m = MOVE.match(s)
    if m:
        s = m["to"]
    if "," not in s and BRACKETED.search(s):
        return bracket_parts(s)
    s = re.sub(r"\s*\(([^()]*,[^()]*)\)", r", \1", s)          # "Malmö (Malmöhus län, Skåne)"
    s = POSTCODE.sub(r"\g<before>, \g<town>", s)     # "Eriksfältsg 71B 214 55 Malmö"
    s = re.sub(r",\s*(?:SE-?\s?)?\d{3} ?\d{2}\s*(?=,|$)", "", s)       # "Oskarsvägen, Stockholm, 163 43"
    parts = [modern_town(y) for x in s.split(",") if x.strip() for y in split_part(x.strip())]
    for i, x in enumerate(parts[:-1]):           # "Stadsförsamlingen (K), Karlskrona"
        if KIND_ONLY.match(drop_county_code(x).strip()):
            parts[i:i + 2] = [f"{parts[i + 1]} {drop_county_code(x).strip()}"]
            break
    return parts


# Words in front of a parish's name that are no town ("Norra Valdshult").
FORM_WORDS = {"förs", "fol", "summa", "och", "eller", "se"}   # fold()ed
HERE_WORDS = {"ibm", "ibd", "dito", "d:o", "do", "här"}   # fold()ed; ibm: "i bemälda", the parish itself
_NOT_TOWN_WORDS = {"norra", "södra", "östra", "västra", "stora", "lilla", "sankt", "sankta", "nedre", "övre"}
# A name with another in brackets: "Valdshult (Waldshult)" (not a county letter).
_ALTERNATIVE = re.compile(r"^(?P<a>[^()]*\S)\s*\((?P<b>[^()]*[a-zåäö][^()]*)\)$")
# A county letter inside a part, the place after it: "Dagsberg (E) Tångstad".
_MID_CODE = re.compile(r"^(?P<parish>.+?\S)\s*\((?P<code>[A-ZÅÄÖ]{1,2})\)\s+(?P<place>\S.*)$")


def split_part(part):
    """One comma-separated part as the parts it holds: a county letter
    inside it ("Dagsberg (E) Tångstad" -> Tångstad, Dagsberg (E)), and a
    region written after the name without a comma ("Sjötofta Älvsb. l.",
    "Everlöv Malm. l.", "Norra Ryr Göteborgs och Bohus län", "Grava
    Vrml.")."""
    m = _MID_CODE.match(part)
    if m and m["code"] in LAN_CODES:
        return [m["place"], f"{m['parish']} ({m['code']})"]
    words = part.split()
    for i in range(1, len(words)):
        tail = " ".join(words[i:])
        if (_LAN_TAIL.search(tail) or i == len(words) - 1) and region_abbrev(tail) \
                and not region(" ".join(words[:i])):
            return [" ".join(words[:i]), tail]
    return [part]


# MyHeritage's modern place style, without commas: "Åkarp (Stationsvägen 1)
# (Burlöv Kommun) (Skåne Län) Skåne Sverige (Kyrkobokförd Burlöv)". Read
# only when a bracket names a kommun, a län or the parish of registration.
BRACKETED = re.compile(r"\((?:[^()]*\b(?:kommun|län)|kyrkobokförd\b[^()]*)\)", re.I)


def bracket_parts(s):
    """The bracket style as parts, most specific first: street or farm, the
    place, the parish of registration, then kommun, län and the trailing
    regions ("Skåne", "Sverige")."""
    head = s.split("(", 1)[0].strip()
    inner = [x.strip() for x in re.findall(r"\(([^()]*)\)", s)]
    rest = [w for w in re.sub(r"\([^()]*\)", " ", s[len(head):]).split()]
    parish = [re.sub(r"(?i)^kyrkobokförd\s+", "", x) for x in inner
              if re.match(r"(?i)kyrkobokförd\b", x)]
    admin = [x for x in inner if re.search(r"(?i)\b(?:kommun|län)$", x)]
    detail = [x for x in inner if x not in admin and not re.match(r"(?i)kyrkobokförd\b", x)]
    return [x for x in detail + [head] + parish + admin + rest if x]


# A county letter after a parish ("Källeryd (F)", F = Jönköpings län;
# "Lane-Ryr (O)"): only a disambiguator, dropped before matching.
COUNTY_CODE = re.compile(r"\s*\((?:[A-ZÅÄÖ]{1,2})\)\s*$")


# An institution in a town, written after the town's name: "Lunds
# Lasarett", "Kristianstad Lasarettet". Read as the town.
INSTITUTION = re.compile(r"^(?P<town>\S.*?)\s+(?:lasarett|sjukhus|sjukhem|barnbördshus|hospital|BB)(?:et|met)?$",
                         re.I)


def _institution_town(part):
    m = INSTITUTION.match(drop_county_code(part or "").strip())
    return degenitive(m["town"]) if m else ""


def drop_county_code(name):
    return COUNTY_CODE.sub("", name or "")


def region(part):
    """A county, province or country, not a place within a parish."""
    k = re.sub(r"\s+", " ", (part or "").lower().strip(" .,"))
    k = re.sub(r"\s+län$", "", k)
    return k in PROVINCES or k in COUNTIES or k in COUNTRIES or k in HISTORIC_REGIONS or bool(region_abbrev(part))


class Gazetteer:
    def __init__(self, root=ROOT, plac_map=None):
        self.root = Path(root)
        self.parishes = _load(self.root / "parishes.toml")
        self.places = _load(self.root / "places.toml")
        self.plac_map_path = Path(plac_map) if plac_map else None
        self.plac_map = {textfix.fix(k): v for k, v in
                         _load(self.plac_map_path).items()} if plac_map else {}
        self._index()

    def _index(self):
        self.parish_index = {}
        for name, p in self.parishes.items():
            for n in [name] + list(p.get("aliases", [])):
                self.parish_index[fold(n)] = name
        self.place_index = {}
        for pid, p in self.places.items():
            for n in [p.get("name", pid.split("/", 1)[-1])] + list(p.get("variants", [])):
                self.place_index[(p.get("parish", ""), fold(n))] = pid
        # a variant with its jordnatur ("Possarp Skatte") also names the farm
        # without it ("Possarp"), unless that is a place of its own
        for pid, p in self.places.items():
            for n in list(p.get("variants", [])):
                bare, jn = jordnatur(n)
                if jn:
                    self.place_index.setdefault((p.get("parish", ""), fold(bare)), pid)

    # lookups
    def parish_rule(self, name, strict=False):
        """(canonical parish or None, rule): the name as written or an alias,
        then with a suffix dropped ("Källeryds socken"), then the genitive s."""
        name = drop_county_code(name)
        f = fold(name)
        if f in self.parish_index:     # 'Skellefteå landsförsamling' as a parish of its own
            canon = self.parish_index[f]
            return canon, "parish name" if f == fold(canon) else "parish alias"
        k = fold(PARISH_SUFFIX.sub("", (name or "").strip()))
        if k in self.parish_index:
            return self.parish_index[k], "parish, suffix dropped"
        if k.endswith("s") and k[:-1] in self.parish_index:
            return self.parish_index[k[:-1]], "parish, genitive s dropped"
        if strict:                      # as written; short forms only when no part reads so
            return None, ""
        m = _ALTERNATIVE.match(name.strip())
        if m and region(m["b"]):        # "Haga (Västra Götalands län)": a namesake
            canon, rule = self.parish_rule(m["a"])   # elsewhere is not this parish
            if canon and self._in_region(canon, m["b"]):
                return canon, rule + " (county in brackets)"
        elif m:                         # "Valdshult (Waldshult)": either name
            for alt in (m["a"], m["b"]):
                canon, rule = self.parish_rule(alt)
                if canon:
                    return canon, rule + " (name in brackets)"
        from sg.records import parish_names
        hits = {self.parish_index[x] for x in parish_names.forms(name) if x in self.parish_index}
        if len(hits) == 1:              # "N Unnaryd", "St. Skedevi", "Ronneby Landsf."
            return hits.pop(), "parish, short form read"
        return None, ""

    def _in_region(self, canon, written):
        """Whether the gazetteer parish lies in a written county, by its
        Wikidata item in the parish list; a parish without one is let
        through."""
        from sg.records import parish_names
        names = parish_names.load()
        group = names.group.get(self.parishes.get(canon, {}).get("wikidata", ""))
        if group is None:
            return True
        allowed = parish_names.counties_of(written)
        return any(parish_names._county_key(names.items[q]["county"]) in allowed
                   for q in names.members(group))

    def _ascii_parishes(self):
        if not hasattr(self, "_ascii_p"):
            from sg.records import parish_names
            self._ascii_p = {}
            for k, canon in self.parish_index.items():
                self._ascii_p.setdefault(parish_names.ascii(k), set()).add(canon)
        return self._ascii_p

    def loose_parish(self, name):
        """(gazetteer parish, rule) for a name written without å/ä/ö
        ("Granna") or in old spelling (Jerfsö/Järvsö), when it names one:
        a last resort."""
        from sg.records import parish_names
        if name.isascii():
            hits = {c for x in parish_names.forms(name) for c in self._ascii_parishes().get(parish_names.ascii(x), ())}
            if len(hits) == 1:
                return hits.pop(), "parish, letters lost"
        key = old_spelling
        if not hasattr(self, "_loose_p"):
            self._loose_p = {}
            for k, canon in self.parish_index.items():
                self._loose_p.setdefault(key(k), set()).add(canon)
        ks = {key(x) for x in parish_names.forms(name)} | \
            {key(degenitive(PARISH_SUFFIX.sub("", drop_county_code(name))))}
        hits = set().union(*(self._loose_p.get(k, set()) for k in ks if len(k) >= 4))
        return (next(iter(hits)), "parish, old spelling") if len(hits) == 1 else (None, "")

    def parish(self, name):
        """Canonical parish name for a spelling, archive genitive included."""
        return self.parish_rule(name)[0]

    def place_rule(self, parish, name):
        """(place id or None, rule) for a written name: as written (name,
        variant, or variant without its jordnatur), else by its parsed
        innermost part ('Roten Ingarp Rote Swenshult' -> Svenshult), else
        a known village followed by a known place (split_known)."""
        parish = self.parish(parish) or parish
        if not name:
            return None, ""
        f = fold(name)
        pid = self.place_index.get((parish, f))
        if pid:
            if f == fold(self.label(pid)):
                return pid, "place name"
            if any(fold(v) == f for v in self.places[pid].get("variants", [])):
                return pid, "place variant"
            return pid, "variant without jordnatur"
        pid = self.place_index.get((parish, fold(parse(name)[-1][0])))
        if pid:
            return pid, "parse(): innermost level"
        split = self.split_known(parish, name)
        return (split[1], "split_known (village + place, ortho)") if split else (None, "")

    def place(self, parish, name):
        """Place id for a written name (place_rule)."""
        return self.place_rule(parish, name)[0]

    def _known(self, parish, name, exclude=None):
        """An existing place in the parish for a name: as written, by its
        parsed innermost part, or equal under ortho() (Kjellshyltan ~
        Källshyltan)."""
        for n in (name, parse(name)[-1][0]):
            hit = self.place_index.get((parish, fold(n)))
            if hit and hit != exclude:
                return hit
        o = ortho(parse(name)[-1][0])
        hits = {pid for (par, n), pid in self.place_index.items()
                if par == parish and pid != exclude and ortho(n) == o}
        return next(iter(hits)) if len(hits) == 1 else None

    def split_known(self, parish, name, exclude=None):
        """(village or rote id, place id) when a name is a known village or
        rote of the parish followed by a known place in it: 'Skogs Hjulshult'
        -> (Skogs rote, Hjulshult), 'Kjellerö Högaberg' -> (Källerö,
        Högaberg). The place must be a name of its own, not a part
        ('Tuggarp Västergård') or a kind of farm ('Ödeshögs Skattegård')."""
        words = parse(name)[-1][0].split()
        if len(words) < 2:
            return None
        head, rest = words[0], " ".join(words[1:])
        if _part(rest) or _part(head):
            return None
        parent = None
        for n in (head, re.sub(rf"(?<=[{_C}])s$", "", head), rote_name(head)):
            parent = self.place_index.get((parish, fold(n)))
            if parent:
                break
        if not parent or parent == exclude:
            return None
        pid = self._known(parish, rest, exclude)
        if not pid or pid == parent or pid in _ancestors(self, parent) \
                or _part(self.label(pid)):                    # 'Göhestra, Hagelstorp'
            return None
        within = self.places[pid].get("within")
        return (parent, pid) if within in (None, "", parent) or self.places.get(within, {}).get(
            "within") == parent else None

    def resolve(self, parish, name, raw=None):
        """(place id or None, how). An explicit plac_map entry wins."""
        for key in (raw, f"{parish}: {name}"):
            if key and textfix.fix(key) in self.plac_map:
                return self.plac_map[textfix.fix(key)].get("place"), "plac_map"
        pid = self.place(parish, name) if parish and name else None
        return pid, ("gazetteer" if pid else "")

    def unique_place(self, name):
        """The place id for a name (or variant) found in exactly one parish."""
        ks = {fold(name), fold(parse(name)[-1][0])} if name.strip() else set()
        hits = {pid for (parish, n), pid in self.place_index.items() if n in ks}
        parishes = {self.places[pid].get("parish") for pid in hits}
        return next(iter(hits)) if len(hits) == 1 and len(parishes) == 1 else None

    def explain_plac(self, plac):
        """(id, rule, parish rule, part used) for a whole place string
        ("Torpet Ödelyckan, Adelöf, Adelöv, Jönköpings län, Sverige"). The id is a
        gazetteer place, or "parish:<name>" when only the parish is known. Order
        and caveats: docs/records.md, "Reading place strings".
        """
        if not plac:
            return None, "", "", ""
        key = textfix.fix(plac)
        if key in self.plac_map:
            return self.plac_map[key].get("place"), "plac_map", "", ""
        parts = plac_parts(key)
        c = abroad(parts)
        if c:                  # no Swedish rules abroad ("Albany, NY" is not the parish Ny)
            return None, f"abroad ({c}, geocoded in the store)", "", ""
        found = next(((k, x, *self.parish_rule(x, strict)) for strict in (True, False)
                      for k, x in enumerate(parts) if self.parish_rule(x, strict)[0]
                      and self._county_fits(self.parish_rule(x, strict)[0], parts[k + 1:])), None)
        # ("Åryd, Östergötlands län": not the Blekinge parish, but the village in Ödeshög)
        for k, x, par, prule in [found] if found else []:
            before = parts[:k]
            pairs = [f"{a} {b}" for a, b in zip(before, before[1:])]
            for i, t in enumerate(pairs + [y for y in before if not generic(y)]):
                pid, rule = self.place_rule(par, t)
                if pid and not generic(self.label(pid)):
                    return pid, rule + (" (two parts joined)" if i < len(pairs) else ""), prule, t
            return f"parish:{par}", "parish only" + (" (farm part unknown)" if before else ""), prule, x
        listed = self._listed_parish(parts)
        if listed:
            par = self.parish(listed[0])          # a gazetteer parish written otherwise ("Granna")
            if par:
                before = parts[:parts.index(listed[1])]
                for t in [f"{a} {b}" for a, b in zip(before, before[1:])] + [y for y in before if not generic(y)]:
                    pid, rule = self.place_rule(par, t)
                    if pid and not generic(self.label(pid)):
                        return pid, rule, "parish list", t
            return f"parish:{par or listed[0]}", "parish list", "parish list", listed[1]
        for i, x in enumerate(parts):
            pid = None if region(x) else self.unique_place(x)
            par = self.places[pid].get("parish") if pid else None
            if pid and all(region(y) or self._near_parish(y, par) or self.place(par, y)
                           for y in parts[i + 1:]) and self._county_fits(par, parts[i + 1:]):
                return pid, "unique village name", "", x
        # Last resorts, after every farm, in this order: a lone name the
        # parish list knows ("Hedvig Eleonora (AB)", "Gällstad (P)"); a
        # gazetteer parish without å/ä/ö or in old spelling ("Granna",
        # "Adelöf"); a town, also with an institution in it ("Lunds
        # Lasarett"; geocoded by the store); a parish of the list in
        # old spelling or as a dotted short form ("Jerfsö", "Sexdr."). Only
        # for a part followed by regions alone ("Leiden, South Holland" is
        # left), and not for a farm.
        listed = self._listed_parish(parts, lone=True) if len(parts) == 1 else None
        if listed:
            return f"parish:{listed[0]}", "parish list, lone name", "parish list", listed[1]
        from sg.records import parish_names
        names = parish_names.load()
        last = [(i, x) for i, x in enumerate(parts)
                if not (region(x) or _part(x) or re.search(r"gården?\b|\d", x, re.I))
                and all(region(y) for y in parts[i + 1:])]
        for i, x in last:
            par, prule = self.loose_parish(x)
            if par:
                for t in [y for y in parts[:i] if not generic(y)]:     # "Svenstorp, Adelöf (F)"
                    pid, rule = self.place_rule(par, t)
                    if pid and not generic(self.label(pid)):
                        return pid, rule, prule, t
                return f"parish:{par}", prule.replace("parish, ", "parish only, "), prule, x
        town = next((x for x in parts if names.is_town(x) or names.is_kommun(drop_county_code(x))), None) \
            or next((t for t in map(_institution_town, parts) if t and names.is_town(t)), None)
        if town:
            return None, "town (geocoded in the store)", "", town
        regions = [x for x in parts if region(x)] + [county_code(x) for x in parts if county_code(x)]
        allowed = set().union(*(parish_names.counties_of(r) for r in regions)) if regions else set()

        def in_county(gs):
            if not allowed:
                return gs
            return {g for g in gs if any(parish_names._county_key(names.items[q]["county"]) in allowed
                                         for q in names.members(g))}
        for i, x in last:
            for gs, rule in ((names.loose(x), "old spelling"), (names.prefixed(x), "short form")):
                gs = in_county(gs)
                if len(gs) == 1:
                    return f"parish:{names.label(gs.pop())}", f"parish list, {rule}", rule, x
        return None, "unresolved", "", ""

    def _listed_parish(self, parts, lone=False):
        """(parish name, part) from the full parish list (parish_names.py)
        when no part is a gazetteer parish: the rightmost part it knows,
        skipping counties, provinces, countries and towns; a kommun after a
        parish gives way to it; a county written beside it rules namesakes
        out; a lone name (one part, no suffix) is left to the gazetteer's
        farms. Same reading as volumes.normalise, without the family's
        own names."""
        from sg.records import parish_names
        names = parish_names.load()
        is_region = lambda p: region(p) or region(p.strip() + "s") or bool(parish_names.counties_of(p))
        regions = [p for p in parts if is_region(p)] + [county_code(p) for p in parts if county_code(p)]
        if len(parts) == 1 and not PARISH_SUFFIX.search(drop_county_code(parts[0])) \
                and (not lone or names.is_kommun(drop_county_code(parts[0]))):
            return None                 # a lone kommun's name is its town ("Tranås", "Halmstad")

        def one(k):
            if is_region(parts[k]) or names.is_town(parts[k]):
                return None
            c = names.candidates(parts[k], counties=regions, towns=parts[:k] + parts[k + 1:])
            words = drop_county_code(parts[k]).strip(" .").split()
            if not c and len(words) > 1:           # "Maria Stockholm", "Stockholm Hedvig Eleonora"
                for town, rest in ((words[-1], words[:-1]), (words[0], words[1:])):
                    if names.is_town(town) and town.lower() not in _NOT_TOWN_WORDS:
                        c = names.candidates(" ".join(rest), counties=regions, towns=[town])
                        if c:
                            break
            return names.label(next(iter(c))) if len(c) == 1 else None
        for k in reversed(range(len(parts))):
            name = one(k)
            if not name:
                continue
            if k and names.is_kommun(parts[k]) and one(k - 1):
                return one(k - 1), parts[k - 1]
            return name, parts[k]
        return None

    def _county_fits(self, parish, parts):
        """No county or town written among `parts`, or ones the parish lies
        in (by the parish list; a parish it does not know is let through).
        A namesake the parish list prefers for them rules the parish out
        ("Haga, Göteborg" is not the gazetteer's Haga in Uppland)."""
        from sg.records import parish_names
        regions = [p for p in parts if region(p)]
        names = parish_names.load()
        towns = [p for p in parts if not region(p) and names.is_town(p)]
        every = names.candidates(parish)
        if not (regions or towns) or not every:
            return True
        fitting = names.candidates(parish, counties=regions, towns=towns)
        own = names.group.get(self.parishes.get(parish, {}).get("wikidata", ""))
        if own in every:
            return own in fitting
        return bool(names.candidates(parish, counties=regions))

    def _near_parish(self, part, parish):
        """A part that may stand after a place of `parish` without naming
        another parish: a kommun, or the parish itself however written
        ("Källaryd")."""
        if re.search(r"\bkommun\b|\bkn\b", part or "", re.I):
            return True
        a = fold(PARISH_SUFFIX.sub("", drop_county_code(part)).strip())
        b = fold(parish or "")
        return bool(a and b) and (a == b or difflib.SequenceMatcher(None, a, b).ratio() >= 0.8)

    def resolve_plac(self, plac):
        """A whole place string -> (id, how); how is "plac_map", "gazetteer",
        "unique village name", "parish" or "" (unresolved). The rule in
        detail: explain_plac."""
        pid, rule, _, _ = self.explain_plac(plac)
        if rule in ("", "unresolved") or not pid:
            return None, ""
        if rule in ("plac_map", "unique village name"):
            return pid, rule
        return pid, "parish" if rule.startswith("parish only") else "gazetteer"

    def parish_of(self, pid):
        """The parish of an explain_plac id: "parish:<name>"'s name, a
        gazetteer place's parish."""
        if not pid:
            return ""
        return pid[7:] if pid.startswith("parish:") else self.places.get(pid, {}).get("parish", "")

    def written_parish(self, written, home=""):
        """(parish or town, rule) for a place a register of `home` (a
        parish) writes, a birthplace say ("Adelöf", "St. Åby", "ibm"); ("",
        rule) when it names none. In order: a word for the parish itself
        ("ibm", "d:o"); explain_plac's reading (a stray letter after the
        name dropped: "Linderås v"), a farm counting only in `home`, and
        a parish or a town before a farm ("Hultsjö", "Malmö"); a lone name with
        namesakes, the one in home's county ("Tuna"); home's own name
        misread ("Öderhög" in Ödeshög), then the gazetteer's own parishes
        misread ("Lindenås"). Words of the form, not places
        ("förs.", "Summa"), name none."""
        w = re.sub(r"(\s+\w\.?)+$", "", (written or "").strip(" .,")) or written or ""
        f = fold(w)
        if f in HERE_WORDS:
            return home, "home parish (word for it)"
        if f in FORM_WORDS:
            return "", "word of the form"
        pid, rule, _, part = self.explain_plac(w)
        from sg.records import parish_names
        names = parish_names.load()
        if rule.startswith("town") or names.is_town(w):
            return part or w, "town"
        if home and f == fold(home):
            return home, "home parish"
        par = self.parish_of(pid)
        gs = names.candidates(w)
        if par and rule == "unique village name" and len(gs) == 1:     # "Hultsjö": the parish, not a farm
            return names.label(next(iter(gs))), "parish list, lone name"
        if par and (rule != "unique village name" or par == home):
            return par, rule
        hs = names.candidates(home) if home else {}
        county = next((names.items[q]["county"] for g in hs for q in names.members(g)
                       if names.items[q]["county"]), "") if len(hs) == 1 else ""
        gs = names.candidates(w, counties=[county]) if county else {}
        if len(gs) == 1:
            return names.label(next(iter(gs))), "parish list, namesake in home's county"
        if home and len(f) >= 4 and difflib.SequenceMatcher(None, f, fold(home)).ratio() >= 0.75:
            return home, "home parish misread"
        near = self.misread_parish(w) if len(f) >= 5 else None
        return (near, "gazetteer parish misread") if near else ("", "unresolved")

    def misread_parish(self, name, cutoff=0.82):
        """The gazetteer parish a misread name is closest to ("Lindenås",
        "Kälteryd"), when one alone comes that close and starts with the
        same letter (å/ä/ö read as a/o: "Ådelöf")."""
        f = fold(old_spelling(name))
        first = lambda x: unicodedata.normalize("NFKD", x[:1]).encode("ascii", "ignore").decode()
        score = {}
        for k, canon in self.parish_index.items():
            k = fold(old_spelling(k))
            if first(k) != first(f):
                continue
            r = difflib.SequenceMatcher(None, f, k).ratio()
            score[canon] = max(score.get(canon, 0), r)
        best = sorted(score.items(), key=lambda x: -x[1])[:2]
        if best and best[0][1] >= cutoff and (len(best) < 2 or best[1][1] < best[0][1] - 0.05):
            return best[0][0]
        return None

    def coords(self, pid):
        """(lat, lon, level, source) for a place id or "parish:<name>", using
        the place it lies within, then its parish, when it has no point."""
        if not pid:
            return None
        if pid.startswith("parish:"):
            p = self.parishes.get(pid[7:], {})
            if p.get("lat"):
                return p["lat"], p["lon"], "parish", "wikidata"
            from sg.records import parish_names                  # a parish not in the gazetteer
            return parish_names.load().coords(pid[7:])
        p = self.places.get(pid, {})
        if p.get("lat"):
            return p["lat"], p["lon"], p.get("geo_level", "farm"), p.get("geo_source", "")
        seen = {pid}
        w = p.get("within")
        while w and w not in seen and w in self.places:     # the village it lies in
            seen.add(w)
            q = self.places[w]
            if q.get("lat"):
                return q["lat"], q["lon"], "village", f"within:{w}"
            w = q.get("within")
        return self.coords(f"parish:{p['parish']}") if p.get("parish") else None

    def label(self, pid):
        p = self.places.get(pid, {})
        return p.get("name") or pid.split("/", 1)[-1]

    # editing (fill-only)
    def add_parish(self, name, **fields):
        p = self.parishes.setdefault(name, {})
        for k, v in fields.items():
            if v not in ("", None) and p.get(k) in ("", None, [], ()):
                p[k] = v
        return p

    def add_alias(self, name, alias):
        p = self.parishes.setdefault(name, {})
        if fold(alias) != fold(name) and alias not in p.get("aliases", []):
            p["aliases"] = sorted(set(p.get("aliases", [])) | {alias})

    def add_place(self, parish, name, **fields):
        pid = f"{parish}/{name}"
        p = self.places.setdefault(pid, dict(name=name, parish=parish))
        for k, v in fields.items():
            if v not in ("", None) and p.get(k) in ("", None, [], ()):
                p[k] = v
        self._index()
        return pid

    def add_variant(self, pid, written):
        p = self.places[pid]
        if written and written != p.get("name", "") and written not in p.get("variants", []):
            p["variants"] = sorted(set(p.get("variants", [])) | {written})
            self._index()

    def add_written(self, parish, written):
        """Enter a written name: each level of parse() as its own place
        (a farm `within` its rote, a croft `within` its farm), the written
        form as a variant of the innermost one. Returns its id."""
        known = any((parish, fold(n)) in self.place_index    # a checked 'Näs Hagelstorp'
                    for n in (written, parse(written)[-1][0]))
        split = None if known else self.split_known(parish, written)
        if split:                                             # 'Skogs Hjulshult'
            parent, pid = split
            if not self.places[pid].get("within") and \
                    not any(q.get("within") == pid for q in self.places.values()):
                self.places[pid]["within"] = parent
            self.add_variant(pid, _clean(textfix.fix(written)))
            return pid
        parent = None
        for name, kind in parse(written):
            pid = self.place_index.get((parish, fold(name)))
            if not pid:
                pid = self.add_place(parish, name, kind=kind, within=parent or "")
            else:                                             # fill-only
                if parent and not self.places[pid].get("within") and pid != parent:
                    self.places[pid]["within"] = parent
                if kind and not self.places[pid].get("kind"):
                    self.places[pid]["kind"] = kind
            parent = pid
        self.add_variant(parent, _clean(textfix.fix(written)))
        return parent

    def save(self):
        self.root.mkdir(exist_ok=True)
        (self.root / "parishes.toml").write_text(
            dump_toml(PARISH_HEADER, self.parishes, PARISH_FIELDS), encoding="utf-8")
        (self.root / "places.toml").write_text(
            dump_toml(PLACE_HEADER, self.places, PLACE_FIELDS), encoding="utf-8")


def load(cfg=None):
    from sg.common import config
    cfg = cfg or config.load()
    return Gazetteer(ROOT, config.path(cfg, "plac_map.toml"))


# -- building from the tree's citations -------------------------------------------------

def _clean(name):
    return re.sub(r"\s+", " ", (name or "").strip(" ,.;"))


def _year(r):
    m = re.search(r"\d{4}", r.get("event_date") or r.get("years") or "")
    return int(m.group(0)) if m else None


# Not places: "of no fixed abode", "in the parish", "unknown"
NONPLACE = re.compile(r"^(?:på socknen|i socknen|socknen|utan (?:bestämd|fast|känd) (?:bostad|hemvist)|"
                      r"obefintlig[ae]?|okänd(?: ort)?|ej känd|flyttad|utflyttad|död)$", re.I)
STREET = re.compile(r"gatan\b|gat\.?$|vägen\b|gränd\b|kvarteret|\bkv\.|torget\b", re.I)
# Circumstances written where a place should be: kept out of the public file.
PERSONAL = re.compile(r"foster|fattig(?:hjon|vård)|\bhos\b|\binhyst|\bpiga\b|\bdräng\b", re.I)


def archive_alias(archive):
    """The parish spelling an archive name gives ("Kjelleryds kyrkoarkiv" ->
    "Kjelleryd"), or "" when it is no church archive ("In- och
    utflyttningslängder") or needs no alias: the citation's "Källa:" label
    and the genitive s are read by parish_rule anyway."""
    m = re.match(r"(?:Källa:\s*)?(.+?)\s+kyrkoarkiv", archive or "")
    return degenitive(m[1]) if m else ""


def build(g, rows, parishes_info=None, extra_parishes=()):
    """Add parishes and places of record from volume rows (volumes.build).
    Returns proposals: (parish, [names]) clusters of likely variants."""
    parishes_info = parishes_info or {}
    for name in extra_parishes:
        g.add_parish(textfix.fix(name))
    for r in rows:
        name = r.get("parish")
        if not name or not (r.get("volume") or r.get("ra_code") or r.get("archive_code")):
            continue
        canon = g.parish(name) or name
        archive = (r.get("ra_code") or "").rsplit("/", 2)[0] or r.get("archive_code", "")
        info = parishes_info.get(name, {})
        g.add_parish(canon, archive=archive, archive_from=r.get("code_from", ""),
                     wikidata=info.get("qid", ""), label=info.get("label", ""),
                     lat=info.get("lat"), lon=info.get("lon"), harad=info.get("harad", ""))
        alias = archive_alias(r.get("ra_archive"))
        if alias:
            g.add_alias(canon, alias)
    g._index()

    seen = defaultdict(Counter)
    for r in rows:
        parish = g.parish(r.get("parish") or "")
        name = _clean(r.get("farm"))
        if not parish or not name or re.search(r"\d", name) or STREET.search(name) \
                or NONPLACE.match(name) \
                or PERSONAL.search(name) or g.parish(name) == parish or region(name) \
                or _near_county(name):
            # (the parish itself, a country or county, a circumstance)
            continue
        of_record = r.get("tier") in ("mh-record", "ra-full", "ra-link")
        y = _year(r)
        if not of_record and not (y and y < 1950):
            continue
        seen[parish][name] += 1
    for parish, names in seen.items():
        for name, _ in names.most_common():
            g.add_written(parish, name)     # levels, `within` links, variant
    g.merged = getattr(g, "merged", []) + reresolve(g)
    fill_jordnatur(g)
    counts = Counter()
    for parish, names in seen.items():
        for name, n in names.items():
            for level, _ in parse(name):
                counts[(parish, level)] += n
            counts[(parish, name)] += n
    g.merged = getattr(g, "merged", []) + auto_merge(g, counts)
    return proposals(g)


def _near_county(name):
    """A county name misspelt as a farm ("Älsvborg", "Alvsborg")."""
    k = re.sub(r"\s+län$", "", name or "", flags=re.I).lower()
    return any(difflib.SequenceMatcher(None, k, c.rstrip("s")).ratio() >= 0.85 for c in COUNTIES)


# Words that tell farms of one village apart: names that differ in one of
# these are neighbours, not spellings ("Tuggarp Västergård" / "Östergård").
_SIDES = [("väst", r"v[äe]?st|vest|wst"), ("öst", r"öst|ost"), ("nor", r"nor"),
          ("söd", r"söd|sod|sön|son"), ("mel", r"mel"), ("sto", r"stor"),
          ("lil", r"lil"), ("övr", r"övr|ofr|övf"), ("ned", r"ned"), ("ny", r"ny"),
          ("gam", r"gaml")]
_SIDE = [(k, re.compile(rf"^(?:{rx})", re.I)) for k, rx in _SIDES]


def _distinct_words(a, b):
    """Names that differ in a word telling neighbouring farms apart
    (Väster/Öster, Norr/Söder, Stora/Lilla, ...) are different places."""
    def marks(s):
        out = set()
        for w in modern(s).lower().split():
            w = w.replace("w", "v")
            for k, rx in _SIDE:
                if rx.match(w) and (len(w) <= 6 or re.match(r"^(v[äe]?ster|öster|oster|norr|"
                                                             r"nore|söder|soder|södra|sodra|"
                                                             r"norra|västra|vestra|östra|"
                                                             r"mellan|stora|lilla|övre|nedre|"
                                                             r"nya|gamla|vst|wst)", w)):
                    out.add(k)
                    break
        return out
    kind = lambda s: {re.sub(r"[aeäö]", "", m.group(0).lower())[:3]       # läns ~ löns
                      for m in FARM_TYPE.finditer(modern(s))}
    ta, tb = kind(a), kind(b)
    return marks(a) != marks(b) or bool(ta and tb and ta != tb)


FILLER = re.compile(r"\b(hemman|hemmanet|byn|nr|n:o|no)\b\.?|[():]", re.I)
# A farm word cut short in the books: "Mellang", "Skatteg.", "Riddareg", "Smedsgt"
_GARD_CUT = re.compile(r"(?<=\w{3})g(?:t|s|\.)?$")


def ortho(name):
    """A looser key for *automatic* merging: historic orthography evened out
    on top of fold(): e/ä, o/å/ö, kj/k, -gården/-gård, genitive s, filler
    words ("Hemman."). Used only within one parish, never across."""
    s = fold(modern(FILLER.sub(" ", name or "")))
    for a, b in (("gårdens", "gård"), ("gården", "gård"), ("ä", "e"), ("å", "o"), ("ö", "o"),
                 ("kj", "k")):
        s = s.replace(a, b)
    s = re.sub(r"[dt]s(?=torp)|d(?=storp)", "s", s)        # Algud-/Algut-/Algustorp
    s = re.sub(r"(?<=[aeiouyåäö])h(?=[^aeiouyåäö\s])|(?<=d)h", "", s)   # Sundsdahlen, Dahl
    s = " ".join(re.sub(rf"(?<=[{_C}])s$", "", w) for w in s.split())
    return re.sub(r"([a-z])\1+", r"\1", s)


def old_spelling(name):
    """A key for a parish written in old spelling (Jerfsö/Järvsö,
    Skepsås/Skeppsås, Sexdräga/Sexdrega, Adelöf/Adelöv): ortho() with f
    as v. Not _loose(): parishes are many, and a/o or a dropped d would
    join different ones (Hagstad/Hogstad)."""
    return re.sub(r"([a-z])\1+", r"\1", ortho(name).replace("f", "v"))


def _no_e(s):
    return re.sub(r"(?<=\w)e(?=\w)", "", s)


def _loose(s):
    """Second-tier key: cut-short gård written out, joint s/d between
    consonants dropped (Valdshult/Valshult, Svenhult/Svenshult), -stad as
    -sta, f as v, a/å/o as one vowel (Grimsas/Grimsås, -tarp/-torp)."""
    words = []
    for w in s.split():
        w = _GARD_CUT.sub("gård", w) if not w.endswith("gård") else w
        words.append(w)
    s = " ".join(words)
    s = re.sub(r"stad\b", "sta", s).replace("f", "v")
    s = re.sub(rf"(?<=[{_C}])[sd](?=[{_C}])", "", s)
    s = re.sub(r"[åo]", "a", s)
    return re.sub(r"([a-zåäö])\1+", r"\1", _no_e(s))


def clear_variant(a, b):
    """True when two names in one parish are the same place written two
    ways: equal under ortho(); or equal once unstressed e's are dropped
    ("Storegården"/"Storgården", "Måleskog"/"Målskog") and close overall;
    or equal under the looser _loose() key and close overall. Neighbour
    farms (Väster-/Öster-, Norra/Södra, Stora/Lilla) never merge."""
    fa, fb = ortho(a), ortho(b)
    if _distinct_words(a, b) or len(fa) < 4:
        return False
    if fa == fb:
        return True
    close = difflib.SequenceMatcher(None, fa, fb).ratio()
    if _no_e(fa) == _no_e(fb) and close >= 0.85:
        return True
    return _loose(fa) == _loose(fb) and close >= 0.8


def merge(g, keep, drop):
    """Fold place `drop` into `keep`: its name and variants become variants,
    `within` links to it move to `keep`. Checked entries are never dropped."""
    d = g.places.pop(drop)
    k = g.places[keep]
    names = {d.get("name", "")} | set(d.get("variants", []))
    k["variants"] = sorted((set(k.get("variants", [])) | names) - {k.get("name")})
    for f in ("lat", "lon", "tora", "kind", "within", "note"):
        if not k.get(f) and d.get(f):
            k[f] = d[f]
    for p in g.places.values():
        if p.get("within") == drop:
            p["within"] = keep
    if k.get("within") == keep:
        k.pop("within")


# Common endings of Swedish farm and village names, correctly spelled.
SUFFIX = re.compile(r"(gård|gården|torp|torpet|hult|ryd|by|byn|berg|näs|bo|stad|sta|"
                    r"arp|holm|lid|mon|mo|ås|sjö|vik|dal|dalen|kulla|hög|tofta|bol|"
                    r"strand|säter|hagen|hage|backe|backen|mad|ed|rud|red|ö)$", re.I)


def best_name(g, pid, counts):
    """The prettiest of a place's written forms, in modern spelling: not a
    genitive of another form, abbreviations written out, the most å/ä/ö
    (modern orthography over e/o spellings), then the most frequent."""
    p = g.places[pid]
    written = [p.get("name", "")] + list(p.get("variants", []))
    cands = {}
    for w in written:
        for level, _ in parse(w)[-1:]:
            cands.setdefault(level, 0)
            cands[level] += counts.get((p.get("parish"), w), 0) + counts.get((p.get("parish"), level), 0)
    folds = {fold(c) for c in cands}
    def score(c):
        genitive = c.endswith("s") and fold(c[:-1]) in folds
        proper = bool(SUFFIX.search(c))
        return (not genitive, "." not in c, proper, sum(ch in "åäöÅÄÖ" for ch in c), cands[c], c)
    return max(cands, key=score)


def rename(g, pid, name):
    """Give a place a new display name; its id follows ("Parish/Name"), the
    old name stays a variant, `within` links follow."""
    p = g.places[pid]
    if name == p.get("name"):
        return pid
    new = f"{p['parish']}/{name}"
    if new in g.places and new != pid:
        return pid
    old = p.get("name")
    p["name"] = name
    p["variants"] = sorted((set(p.get("variants", [])) | {old}) - {name})
    g.places[new] = g.places.pop(pid)
    for q in g.places.values():
        if q.get("within") == pid:
            q["within"] = new
    return new


def auto_merge(g, counts=None):
    """Merge clear variants within each parish. The entry kept is the one
    whose names were written most often in the records (counts: written
    name -> n), else the checked one. Returns [(parish, kept, [dropped])]."""
    counts = counts or {}
    weight = lambda pid: (bool(g.places[pid].get("checked")),
                          sum(counts.get((g.places[pid].get("parish"), n), 0)
                              for n in [g.label(pid)] + g.places[pid].get("variants", [])))
    by_parish = defaultdict(list)
    for pid, p in g.places.items():
        by_parish[p.get("parish", "")].append(pid)
    done = []
    for parish, pids in sorted(by_parish.items()):
        groups = []                                    # union of clear pairs
        for pid in sorted(pids):
            hit = [grp for grp in groups if any(clear_variant(g.label(pid), g.label(o)) for o in grp)]
            new = {pid}.union(*hit) if hit else {pid}
            groups = [grp for grp in groups if grp not in hit] + [new]
        for grp in groups:
            if len(grp) < 2:
                continue
            keep = max(sorted(grp), key=weight)
            dropped = [x for x in sorted(grp) if x != keep and not g.places[x].get("checked")]
            names = sorted({g.label(x) for x in grp})
            for x in dropped:
                merge(g, keep, x)
            if dropped:
                if not g.places[keep].get("checked"):
                    keep = rename(g, keep, best_name(g, keep, counts))
                done.append((parish, keep, [n for n in names if n != g.label(keep)]))
    g._index()
    return done


def fill_jordnatur(g):
    """Record on each place the jordnaturer its written forms state, as a
    list (it can change over time: krono bought to skatte). Fill-only."""
    for p in g.places.values():
        seen = {jordnatur(n)[1] for n in [p.get("name", "")] + list(p.get("variants", []))} - {""}
        if seen - set(p.get("jordnatur", [])):
            p["jordnatur"] = sorted(seen | set(p.get("jordnatur", [])))


def reresolve(g):
    """Bring unchecked entries in line with the current naming rules, so a
    new rule cleans up what earlier runs added: an entry whose name now
    resolves to another place ('Duve Eller Dårebo' -> Dårebo, 'Skogs
    Hjulshult' -> Hjulshult within Skogs rote) is merged into it; one whose
    name only reads differently now ('Ryssebo eller Folarp' -> Folarp,
    'Kalfhult Vestergård' -> Kalfhult Västergård) is renamed. Returns
    [(parish, kept, [old names])] like auto_merge."""
    done = []
    changed = True
    while changed:
        changed = False
        for pid in sorted(g.places):
            p = g.places[pid]
            if p.get("checked"):
                continue
            parish, name = p.get("parish", ""), g.label(pid)
            split = g.split_known(parish, name, exclude=pid)
            target = split[1] if split else None
            if not target:
                inner = parse(name)
                hit = g.place_index.get((parish, fold(inner[-1][0])))
                target = hit if hit != pid and len(inner) == 1 else None
            if target and pid not in _ancestors(g, target):
                merge(g, target, pid)
                if split and not g.places[target].get("within") and split[0] != target \
                        and not any(q.get("within") == target for q in g.places.values()):
                    g.places[target]["within"] = split[0]
                g._index()
                done.append((parish, target, [name]))
                changed = True
                break
            new = parse(name)
            if len(new) == 1 and new[0][0] != name and f"{parish}/{new[0][0]}" not in g.places:
                rename(g, pid, new[0][0])
                g._index()
                done.append((parish, f"{parish}/{new[0][0]}", [name]))
                changed = True
                break
    return done


def _ancestors(g, pid):
    seen = []
    while pid in g.places and pid not in seen:
        seen.append(pid)
        pid = g.places[pid].get("within")
    return seen


def proposals(g, cutoff=0.8):
    """Likely variants not yet joined: names in one parish whose folded
    forms are close (difflib ratio >= cutoff), or one ending in the other
    ("Skogs Algutstorp" ~ "Algutstorp", a part or an alternative name)."""
    by_parish = defaultdict(list)
    for pid, p in g.places.items():
        by_parish[p.get("parish", "")].append(pid)
    out = []
    for parish, pids in sorted(by_parish.items()):
        pids = sorted(pids)
        for i, a in enumerate(pids):
            for b in pids[i + 1:]:
                fa, fb = fold(g.label(a)), fold(g.label(b))
                r = difflib.SequenceMatcher(None, fa, fb).ratio()
                part = fa.endswith(" " + fb) or fb.endswith(" " + fa)
                if (r >= cutoff or part) and not _distinct_words(g.label(a), g.label(b)) \
                        and not (g.places[a].get("within") == b or g.places[b].get("within") == a):
                    out.append((parish, a, b, round(r, 2), "part of / alternative" if part
                                else "spelling"))
    return out


def wikidata_fill(g, wd):
    """Wikidata item and coordinates for parishes that have an archive code
    but no item yet (one search per code; coordinates from the church
    parish or, failing that, the socken it replaced)."""
    from sg.records import places
    for name, p in sorted(g.parishes.items()):
        if p.get("wikidata") or not p.get("archive"):
            continue
        try:
            items = places.items_for_code(wd, p["archive"])
        except places.NO_ANSWER as ex:
            print(f"  {name}: {ex.__class__.__name__}")
            continue
        if not items:
            continue
        info = places.parish(wd, items[0])
        lat = lon = None
        harad = ""
        for q in [items[0]] + [l["item"] for l in info["replaces"] if l["item"]]:
            e = wd.entity(q)
            c = places._claims(e, "P625")
            if not harad and q != items[0]:
                h = places._claims(e, "P131")
                harad = wd.label(h[0][0]) if h and h[0][0] else ""
            if c and isinstance(c[0][0], dict):
                lat, lon = c[0][0]["latitude"], c[0][0]["longitude"]
                break
        g.add_parish(name, wikidata=items[0], label=info["label"],
                     lat=round(lat, 4) if lat else None, lon=round(lon, 4) if lon else None,
                     harad=harad)


# A parish's härad: its own, or that of the socken it replaced (P1365);
# härad i Sverige and skeppslag, the units the courts and fögderier served.
HARAD_QUERY = """
SELECT ?p (GROUP_CONCAT(DISTINCT ?hl; SEPARATOR="|") AS ?harad) WHERE {
  VALUES ?p { %s }
  { ?p wdt:P131 ?h } UNION { ?p wdt:P1365 ?s . ?s wdt:P131 ?h }
  VALUES ?c { wd:Q26678373 wd:Q3218517 }
  ?h wdt:P31 ?c ; rdfs:label ?hl . FILTER(LANG(?hl) = "sv")
} GROUP BY ?p
"""


def harads_of(qids, sparql):
    """Wikidata items -> {qid: [härad labels]}, in batches of 200."""
    out, qids = {}, sorted(set(qids))
    for i in range(0, len(qids), 200):
        rows = sparql(HARAD_QUERY % " ".join(f"wd:{q}" for q in qids[i:i + 200]))
        for r in rows:
            out[r["p"].rsplit("/", 1)[-1]] = sorted(set(r["harad"].split("|")))
    return out


def fill_creators(g, ra, sparql, offline=False):
    """Record each parish's härad (Wikidata) and the archives of its record
    creators found by name at Riksarkivet: `court` and `tax`, lists of
    reference codes. Fill-only; a parish in two härader is reported and
    left for a person. Returns the parishes still without a härad."""
    if not offline:
        want = [p["wikidata"] for p in g.parishes.values()
                if p.get("wikidata") and not p.get("harad")]
        harads = harads_of(want, sparql) if want else {}
        for name, p in sorted(g.parishes.items()):
            hs = harads.get(p.get("wikidata"), [])
            if len(hs) == 1:
                g.add_parish(name, harad=hs[0])
            elif len(hs) > 1:
                print(f"  {name}: several härader {hs}, left for a person")
    for name, p in sorted(g.parishes.items()):
        if p.get("harad"):
            found = ra.creator_archives(p["harad"], offline=offline)
            g.add_parish(name, **{kind: sorted({c for codes in caps.values() for c in codes})
                                  for kind, caps in found.items()})
    return sorted(n for n, p in g.parishes.items() if not p.get("harad"))


def creator_volumes(g, ra, names=(), offline=False):
    """Markdown lines: per härad (its parishes named), each court and tax
    archive and its series with images (imaged/all volumes, years)."""
    captions = {c: k[len("codes:"):] for k, codes in ra.cache.items()
                if k.startswith("codes:") for c in codes}
    by_harad = defaultdict(list)
    for name, p in sorted(g.parishes.items()):
        if p.get("harad") and (not names or name in names):
            by_harad[p["harad"]].append(name)
    lines = []
    for harad, parishes in sorted(by_harad.items()):
        lines += [f"## {harad}", "", "Parishes: " + ", ".join(parishes), ""]
        for kind in ("court", "tax"):
            codes = sorted({c for n in parishes for c in g.parishes[n].get(kind, [])})
            for code in codes:
                series = ra.imaged_series(code, offline=offline)
                lines.append(f"- {kind} `{code}` {captions.get(code, '')}"
                             + ("" if series else ": no images"))
                lines += [f"  - `{x['series']}` {x['title']}: {x['imaged']}/{x['volumes']} "
                          f"imaged, {x['years']}" for x in series]
        lines.append("")
    return lines


def write_todo(path, g, props, rows):
    """Review list: variant proposals and place strings that resolve to no
    parish (most frequent first)."""
    lines = ["# Gazetteer to-do (generated; private)", "",
             "Accept a proposal by adding one name to the other's `variants` in",
             "gazetteer/places.toml (or set `within` for a part of a village), then",
             "delete the redundant entry. Fix a single odd string in data/plac_map.toml.", "",
             "## Likely variants", ""]
    for parish, a, b, r, why in props:
        lines.append(f"- {parish}: **{g.label(a)}** ~ **{g.label(b)}** ({why}, {r})")
    merged = getattr(g, "merged", [])
    lines += ["", f"## Merged automatically this run ({len(merged)})", "",
              "Clear spelling variants (e/ä, o/å/ö, kj/k, -gården/-gård, gd = gård,",
              "genitive s, dropped e). Undo one by moving the name out of `variants`",
              "into an entry of its own with `checked = true`.", ""]
    lines += [f"- {parish}: **{g.label(k)}** ← " + ", ".join(ds)
              for parish, k, ds in merged]
    unresolved = Counter(r.get("event_place") for r in rows
                         if r.get("event_place") and not g.parish(r.get("parish") or "")
                         and r.get("tier") == "plac-only")
    lines += ["", f"## Place strings with no known parish ({len(unresolved)})", "",
              "Add the parish to gazetteer/parishes.toml (or an alias), or map the",
              "string in data/plac_map.toml.", ""]
    lines += [f"- {n} × {s}" for s, n in unresolved.most_common(150)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")   # BOM: some viewers guess Latin-1


# -- command line -------------------------------------------------------------------------

def _creators(argv):
    """`sg gazetteer creators [--offline] [--volumes [PARISH ...]]`: needs no
    family data."""
    from sg.records import parish_names, riksarkivet
    g = Gazetteer(ROOT)
    ra = riksarkivet.Riksarkivet(webcache.path("riksarkivet.json"))
    offline = "--offline" in argv
    if "--volumes" in argv:
        names = [a for a in argv if not a.startswith("--")]
        try:
            print("\n".join(creator_volumes(g, ra, names, offline=offline)))
        finally:
            ra.save()
        return
    try:
        missing = fill_creators(g, ra, parish_names._sparql, offline=offline)
    finally:
        ra.save()
    g.save()
    n = len(g.parishes)
    have = {k: sum(1 for p in g.parishes.values() if p.get(k)) for k in ("harad", "court", "tax")}
    print(f"{n} parishes: härad {have['harad']}, court {have['court']}, tax {have['tax']}; "
          f"no härad: {', '.join(missing[:20])}{' …' if len(missing) > 20 else ''}")


def _main(argv):
    if argv[:1] == ["creators"]:
        return _creators(argv[1:])
    from sg.common import config
    from sg.records import volumes
    cfg = config.load()
    g = load(cfg)
    cmd = argv[0] if argv else "build"
    if cmd == "build":
        before = (len(g.parishes), len(g.places))
        # Resolution feeds back (a place added now lets the next pass place
        # more strings), so repeat until the files stop changing.
        # Online (--wikidata), Riksarkivet is asked too: a parish new to the
        # gazetteer gets its archive code there, and wikidata_fill finds
        # its item and coordinates by that code.
        online = "--wikidata" in argv
        for _ in range(3):
            snap = (dump_toml("", g.parishes, PARISH_FIELDS), dump_toml("", g.places, PLACE_FIELDS))
            rows, parishes_info, _ = volumes.run(cfg, wikidata=False, gazetteer=g,
                                                 riksarkivet_lookups=online)
            props = build(g, rows, parishes_info,
                          (cfg.get("volumes") or {}).get("parishes", []))
            if snap == (dump_toml("", g.parishes, PARISH_FIELDS),
                        dump_toml("", g.places, PLACE_FIELDS)):
                break
        if "--wikidata" in argv:
            from sg.records import places
            wd = places.Wikidata(webcache.path("wikidata.json"))
            try:
                wikidata_fill(g, wd)
            finally:
                wd.save()
        g.save()
        write_todo(config.path(cfg, "gazetteer_todo.md"), g, props, rows)
        print(f"parishes {before[0]} -> {len(g.parishes)}, places {before[1]} -> "
              f"{len(g.places)}; {len(props)} variant proposals in {config.path(cfg, 'gazetteer_todo.md')}")
    elif cmd == "show":
        rx = re.compile(" ".join(argv[1:]), re.I)
        for pid, p in sorted(g.places.items()):
            if rx.search(pid) or any(rx.search(v) for v in p.get("variants", [])):
                print(pid, {k: v for k, v in p.items() if k not in ("name", "parish")})
        for name, p in sorted(g.parishes.items()):
            if rx.search(name):
                print(name, p)
    else:
        print(__doc__)


if __name__ == "__main__":
    _main(sys.argv[1:])
