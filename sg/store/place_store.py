"""
Places in the tree store: the public gazetteer as an import step.

    sg tree_store import-places [label]

One import (origin "import:gazetteer <label> <date>"): replaces the
imported rows of table `place` with the gazetteer (parishes "parish:<name>",
villages, farms, crofts "<Parish>/<Name>", plus parishes from the full list
that events link to), keeps place rows edited in the store, then sets
event.place_id and event.place_how for every event with a place text or
address, resolved as a whole string (gazetteer.resolve_plac); towns and
regions are looked up through geocode.py (street parts never sent, cached
in cache/geocode_private.json; offline=True or GEOCODE_OFFLINE=1 uses the
cache alone) and get private ids "osm:<type>/<id>". Events edited in the
store keep their place_id; event.place is never changed. Not yet:
valid_from/valid_to and county or härad at an event's date.
How it works: docs/records.md, "The tree store".
"""
import json
import os
import re
import time
from datetime import date

from sg.common import status
from sg.records import gazetteer as gz


class Clock:
    """Seconds per phase of the import, so a slow run says where it went:
    a download's first run geocodes every place string it has, and until
    this it only looked hung. Phases shorter than a second are dropped,
    the rest go into the step's counts and so into its log."""

    def __init__(self):
        self.t = self.last = time.monotonic()
        self.phases = {}

    SAY = 30                  # seconds between lines while a phase is slow

    def tick(self, done, total, what):
        """A line while a phase runs long, with what is left to do and how
        long it looks like taking: a step that prints nothing for 40
        minutes is read as a hang, and was."""
        now = time.monotonic()
        if now - self.last < self.SAY or not done:
            return
        self.last = now
        left = (total - done) * (now - self.t) / done
        print(f"  {what}: {done} of {total}, about {round(left / 60)} min left", flush=True)

    def mark(self, phase):
        now = time.monotonic()
        self.phases[phase] = round(now - self.t, 1)
        self.t = self.last = now

    def said(self):
        return {f"seconds, {k}": v for k, v in self.phases.items() if v >= 1}


def import_places(store, label="gazetteer", gaz=None, offline=None):
    clock = Clock()
    from sg.common import config
    gaz = gaz or gz.load(config.load())
    origin = f"import:gazetteer {label} {date.today().isoformat()}"
    db = store.db
    db.execute("delete from place where origin like 'import:%'")
    rows = []
    for name, p in gaz.parishes.items():
        rows.append((f"parish:{name}", name, "parish", None, name, p.get("wikidata"),
                     p.get("archive"), None, None, p.get("lat"), p.get("lon"),
                     "parish" if p.get("lat") else None, "wikidata" if p.get("lat") else None,
                     json.dumps(p.get("aliases", []), ensure_ascii=False),
                     json.dumps({k: p[k] for k in ("archive_from", "harad", "label") if p.get(k)},
                                ensure_ascii=False), origin))
    for pid, p in gaz.places.items():
        parent = p.get("within") or f"parish:{p.get('parish')}"
        kind = p.get("kind") or ("farm part" if gz.generic(p.get("name")) else "")
        rows.append((pid, p.get("name"), kind, parent, p.get("parish"), None, None, None, None,
                     p.get("lat"), p.get("lon"), p.get("geo_level"), p.get("geo_source"),
                     json.dumps(p.get("variants", []), ensure_ascii=False),
                     json.dumps({k: p[k] for k in ("tora", "note") if p.get(k)} |
                                ({"checked": True} if p.get("checked") else {}), ensure_ascii=False),
                     origin))
    db.executemany("insert or ignore into place values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)

    clock.mark("the gazetteer into the store")
    # link events (imported ones; edited events keep their link)
    from sg.records import geocode
    private = geocode.Cache(config.load()["data_dir"] / "geocode_private.json")
    if offline is None:
        offline = os.environ.get("GEOCODE_OFFLINE") == "1"
    geocode.OFFLINE[0] = offline           # towns: new strings looked up online, then cached
    stats, cache, towns = {}, {}, {}
    events = db.execute("select n, place, extra from event where origin not like 'edit:%' "
                        "and (place <> '' or extra like '%\"ADDR\"%')").fetchall()
    _link_events(db, gaz, events, cache, towns, private, stats, clock)
    clock.mark("link events")
    _near_anchors(db, private, cache, towns, stats)
    clock.mark("look near the family's towns")
    _same_name(db, gaz, cache, towns, stats)
    clock.mark("names written bare")
    _municipalities(cache, towns)
    private.save()
    clock.mark("municipalities")
    _outside_the_gazetteer(db, towns, origin, stats)
    _near_own(db, private, origin, stats)
    db.commit()
    clock.mark("look near their own places")
    stats.update(clock.said())
    located = db.execute("select count(*) from event e join place p on p.id = e.place_id "
                         "where p.lat is not null and p.kind <> 'parish'").fetchone()[0]
    store.note("import", f"places from the gazetteer as '{label}': {len(gaz.parishes)} parishes, "
                         f"{len(gaz.places)} places; events linked: "
                         + ", ".join(f"{k} {v}" for k, v in sorted(stats.items()))
                         + f"; {located} at a farm, village or town of their own (not just the parish)")
    return dict(parishes=len(gaz.parishes), places=len(gaz.places), located=located, **stats)


def _link_events(db, gaz, events, cache, towns, private, stats, clock):
    """Each event's place string to a place id: the gazetteer, then a
    lookup of the town's name. The slow part of a first run, since every
    string the caches don't hold is a request a second apart, so it says
    how far it has come while it waits."""
    from sg.records import geocode
    for done, (n, text, extra) in enumerate(events):
        clock.tick(done, len(events), "places looked up")
        via = "plac"
        if not text:
            text, via = addr_text(extra), "addr"
            if not text:
                continue
        if text not in cache:
            pid, how = gaz.resolve_plac(text)
            if pid and pid.startswith("wikidata:") and pid not in towns:     # plac_map to a Finnish kunta
                hit = _listed_finnish(pid)
                if hit:
                    towns[pid] = (hit[4], hit)
            if not pid:
                _, rule, _, part = gaz.explain_plac(text)      # a town: look up its name alone
                try:
                    hit = (geocode.locality(private, part) if rule.startswith("town") else None) \
                        or geocode.locality(private, text)
                except (RuntimeError, OSError) as e:          # no network: the cache alone from here
                    status.warn(f"geocode offline from here ({e}); new places get no coordinates",
                                "run again when online")
                    geocode.OFFLINE[0] = True
                    hit = geocode.locality(private, text)
                if hit:
                    pid, how = hit[3], "town"
                    towns[pid] = (hit[4], hit)
            cache[text] = (pid, how)
        pid, how = cache[text]
        how = f"{how} ({via})" if how and via == "addr" else how
        db.execute("update event set place_id=?, place_how=? where n=?", (pid, how or None, n))
        key = (how or "unresolved").replace(" (addr)", "")
        stats[key] = stats.get(key, 0) + 1
        if via == "addr":
            stats["from address"] = stats.get("from address", 0) + 1


def _near_anchors(db, private, cache, towns, stats, top=3):
    """Strings placed at their country only ("Finland, Vallovaara"), at a
    region ("Finland, Lappland, Välitalo"), or by a name searched across
    Sweden or a country with a GeoNames dump ("Finland, Salmela" found 800
    km from the family; in Sweden only these, not a kommun's name): looked
    up again near the tree's most used towns in that country, in Sweden
    its most used parishes (geocode.near_anchor;
    abroad the dump alone but for the country, so a US county is not
    searched again); events linked to what is found there, when they
    agree on it."""
    from sg.records import geocode, geonames, parish_names
    used = {}
    for text, (pid, _) in cache.items():
        if pid in towns and towns[pid][1][2] not in ("country", "region"):
            c = gz.country(text.split(",")) or "se"
            n = db.execute("select count(*) from event where place = ?", (text,)).fetchone()[0]
            used.setdefault(c, {})
            used[c][pid] = used[c].get(pid, 0) + n
    # in Sweden the family's own parishes, from the gazetteer
    parishes = [(lat, lon) for lat, lon, _ in db.execute(
        "select p.lat, p.lon, count(*) c from event e join place p on p.id = e.place_id "
        "where p.kind = 'parish' and p.lat is not null group by p.id order by c desc limit ?", (top,))]
    for text, (pid, how) in list(cache.items()):
        hit = towns[pid][1] if pid in towns else None
        c = gz.country(text.split(",")) or "se"
        level = hit[2] if hit else ""
        search = c == "se" or bool(geonames.dump(c).index)     # a place to look near the family's own
        lone = (level == "town" and pid.startswith("osm:") and not hit[5] and search
                and not (c == "se" and parish_names.is_kommun(hit[4])))      # Lund is the town
        if not lone and (level not in ("country", "region") or c == "se"):
            continue                           # a Swedish county string may name a parish we misread
        if c == "se":
            anchors = parishes
        else:
            anchors = [towns[a][1][:2] for a, _ in sorted(used.get(c, {}).items(), key=lambda x: -x[1])[:top]
                       if a != pid]
        hit = anchors and geocode.near_anchor(private, text, anchors,
                                              dump_only=level != "country" and c != "se")
        if not hit:
            continue
        new = hit[3]
        towns[new] = (hit[4], hit)
        cache[text] = (new, how)
        moved = db.execute("update event set place_id=? where place=? and place_id=? and origin not like 'edit:%'",
                           (new, text, pid)).rowcount
        stats["near the tree's towns"] = stats.get("near the tree's towns", 0) + moved


def _municipalities(cache, towns):
    """Villages and towns found with no parish take the municipality they lie
    in (geocode.in_municipality), for their labels: last, as the retries
    near the family look for exactly these."""
    from sg.records import geocode
    for text, (pid, _) in cache.items():
        if pid in towns:
            name, hit = towns[pid]
            towns[pid] = (name, geocode.in_municipality(hit, gz.country(gz.plac_parts(text)) or "se"))


def _listed_finnish(pid):
    """A geocode hit for a Finnish parish id ("wikidata:Q…") from the parish
    list, for a place string plac_map.toml sends there; None if unlisted."""
    from sg.records import parish_names
    fi = parish_names.finnish()
    qid = pid.removeprefix("wikidata:")
    c = fi.coords(qid)
    if not c:
        return None
    label = fi.items[qid]["label"]
    return (*c, "parish", pid, label, label)


def _town_row(pid, name, h, origin):
    """A place row for a geocode hit (lat, lon, level, source, name, parish)."""
    return (pid, name, h[2], None, h[5] or None, pid.removeprefix("wikidata:") if h[2] == "parish" else None,
            None, None, None, h[0], h[1], h[2], h[3], "[]", "{}", origin)


OWN_KM = 50               # one person's own places are a closer clue than the tree's towns


def _near_own(db, private, origin, stats):
    """Strings abroad still at their country or a region ("Finland, Lappland,
    Niemelä": a village of that name near each of the tree's towns), or at
    in Finland at a village farther than OWN_KM from every other place of
    the people who wrote them (a namesake 500 km off), looked up in the GeoNames dump near
    those places (a family's events count for husband and wife, and theirs
    for it), within OWN_KM, a one-letter slip allowed ("Tuohinkylä"), and
    taken when the places agree (geocode.near_anchor); a Finnish name found
    nowhere in Finland is looked for across the border in Cyrillic, the
    ceded parishes (geocode.near_ceded: Sotkajärvi in old Salla)."""
    from sg.records import geocode, geonames, parish_names
    left = db.execute("select distinct e.place, e.place_id, p.kind, p.lat, p.lon from event e "
                      "join place p on p.id = e.place_id where p.kind in ('country', 'region', 'town', "
                      "'village', 'farm') and e.origin not like 'edit:%'").fetchall()
    for text, pid, kind, lat, lon in left:
        c = gz.country(gz.plac_parts(text)) or "se"
        if c == "se":
            continue                           # a Swedish county string may name a parish we misread
        if kind not in ("country", "region") and (c not in geonames.MUNICIPAL or parish_names.finnish().find(
                gz.finest_first(gz.plac_parts(text))[0])):
            continue                           # a town far off is still the town (Aalborg, Kemijärvi)
        anchors = _own_points(db, text)
        if kind not in ("country", "region") and (lat is None or not anchors or any(
                geocode.km((lat, lon), a) <= OWN_KM for a in anchors)):
            continue                           # a place found near where they lived stays
        hit = anchors and geocode.near_anchor(private, text, anchors, dump_only=True, box_km=OWN_KM, slip=True)
        if not hit and anchors and c == "fi":          # a village of the ceded parishes, now in Russia
            name = next((p for p in gz.finest_first(gz.plac_parts(text))
                         if not gz.country_code(p) and not gz.region(p)), "")
            hit = name and geocode.near_ceded(private, name, anchors, OWN_KM)
        if not hit or hit[3] == pid:
            continue
        hit = geocode.in_municipality(hit, c)
        db.execute("insert or ignore into place values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   _town_row(hit[3], hit[4], hit, origin))
        moved = db.execute("update event set place_id=? where place=? and place_id=? and origin not like 'edit:%'",
                           (hit[3], text, pid)).rowcount
        stats["near the people's own places"] = stats.get("near the people's own places", 0) + moved


def _own_points(db, text):
    """(lat, lon) of the other places of the people whose events say text,
    finer than a region."""
    owners = {r[0] for r in db.execute("select distinct owner from event where place = ?", (text,))}
    people = owners | {x for r in db.execute(
        f"select husb, wife from family where id in ({','.join('?' * len(owners))})", list(owners)) for x in r if x}
    fams = {r[0] for r in db.execute(
        f"select id from family where husb in ({','.join('?' * len(people))}) "
        f"or wife in ({','.join('?' * len(people))})", list(people) * 2)}
    who = list(people | fams)
    return [(lat, lon) for lat, lon in db.execute(
        f"select distinct round(p.lat, 3), round(p.lon, 3) from event e join place p on p.id = e.place_id "
        f"where e.owner in ({','.join('?' * len(who))}) and e.place <> ? and p.lat is not null "
        f"and p.kind not in ('country', 'region')", who + [text])]


def _name_and_regions(text):
    """A place string as its finest part, the parts between, and the county,
    province and country parts as written."""
    parts = gz.plac_parts(text)
    if parts and gz.country_code(parts[0]):           # "Finland, Salla, Niemelä"
        parts = parts[::-1]
    regions = [p for p in parts[1:] if gz.region(p)]
    between = [p for p in parts[1:] if not gz.region(p)]
    return (parts[0] if parts else ""), between, regions


def _region_keys(regions):
    """Region parts folded, "Jönköpings län" and "Jönköping" alike."""
    return {re.sub(r"s?( län)?$", "", gz.fold(p)) for p in regions} - {"sverige", "sweden"}


NEAR_PARISH_KM = 10       # a bare name found this near its parish is the place, finer


def _lends(pid, name, between, par, c, towns):
    """(folded part, place id, lent) for each part of a string found in parish
    par that the same name written bare may go to. Its finest part goes to
    the place found. Abroad the other parts are lent too: to the place when
    it is the parish, else to the parish ("Nousu, Kemikylä, Sodankylä": Nousu
    the village, Kemikylä Sodankylä). A Swedish string lends nothing: its
    middle parts are often other units ("Farstorp, Åsaka" is no farm Åsaka)."""
    at_parish = pid.startswith("parish:") or (pid in towns and towns[pid][1][2] == "parish")
    own = gz.fold(name) if at_parish or pid not in towns else gz.fold(towns[pid][1][4])
    lend_to = None if c == "se" else pid if at_parish else _finnish_parish_pid(par, towns) if c == "fi" else None
    out = []
    for part in [name, *between]:
        k = gz.fold(part)
        if k == gz.fold(par):
            continue
        if k == own or (at_parish and part == name):
            out.append((k, pid, False))
        elif lend_to:
            out.append((k, lend_to, True))
    return out


def _finnish_parish_pid(label, towns):
    """The id of a Finnish parish by its label, its row ready in towns."""
    from sg.records import parish_names
    r = parish_names.finnish().find(label)
    pid = r and f"wikidata:{r['qid']}"
    if pid and pid not in towns:
        hit = _listed_finnish(pid)
        if not hit:
            return None
        towns[pid] = (hit[4], hit)
    return pid


def _same_name(db, gaz, cache, towns, stats):
    """A name written bare ("Linneryd, Jönköpings län") that the tree also
    writes with its parish ("Linneryd, Hultsjö, Jönköpings län") is the same
    place: linked where the qualified strings are, when they agree on one
    parish and name no other county (a string placed at its parish lends
    each part it names: "Kemikylä" alone goes where "Nousu, Kemikylä,
    Sodankylä" went), unless what the bare name found lies
    within NEAR_PARISH_KM of it already (a village in that parish). A
    parish's or a kommun's own name in that county is left alone (Husby,
    Lund)."""
    from sg.records import geocode, parish_names
    names = parish_names.load()
    rows = {r[0]: r[1:] for r in db.execute(
        "select id, coalesce(parish, case when kind = 'parish' then name end), lat, lon from place")}

    def parish_of(pid):
        if not pid:
            return None
        if pid.startswith("parish:"):
            return pid.removeprefix("parish:")
        if pid in towns:                       # a parish, or a village found in its parish
            return (towns[pid][1][5] or towns[pid][0]) if towns[pid][1][2] == "parish" else towns[pid][1][5] or None
        return rows.get(pid, (None,))[0]

    def point(pid):
        if pid in towns:
            return towns[pid][1][:2]
        if pid in rows and rows[pid][1] is not None:
            return rows[pid][1:]
        c = names.coords(parish_of(pid) or "") if pid and pid.startswith("parish:") else None
        return c[:2] if c else None

    qualified, bare = {}, []
    for text, (pid, _) in cache.items():
        name, between, regions = _name_and_regions(text)
        key = gz.fold(name)
        if not key or gz.region(name):
            continue
        if between and parish_of(pid):
            par = parish_of(pid)
            c = gz.country(gz.plac_parts(text)) or "se"
            for k, target, lent in _lends(pid, name, between, par, c, towns):
                qualified.setdefault(k, []).append((target, par, _region_keys(regions), c, lent))
        elif not between and not parish_of(pid) and key not in gaz.parish_index \
                and not names.candidates(name, counties=regions) and not parish_names.is_kommun(name):
            bare.append((text, pid, key, _region_keys(regions), gz.country(gz.plac_parts(text)) or "se"))
    for text, pid, key, regions, c in bare:
        level = towns[pid][1][2] if pid in towns else None
        found = [f for f in qualified.get(key, []) if f[3] == c
                 and not (f[4] and level not in (None, "country", "region"))]   # a lent part lifts only these
        if len({f[1] for f in found}) != 1 or not regions <= set().union(*(f[2] for f in found)):
            continue                           # no parish, two, or another county named
        new = max({f[0] for f in found}, key=[f[0] for f in found].count)
        here, there = point(pid), point(new)
        if new == pid or (here and there and geocode.km(here, there) <= NEAR_PARISH_KM):
            continue
        cache[text] = (new, "same name with its parish")
        moved = db.execute("update event set place_id=?, place_how=? where place=? and origin not like 'edit:%'",
                           (new, "same name with its parish", text)).rowcount
        stats["same name with its parish"] = stats.get("same name with its parish", 0) + moved


def listed_parishes(db, origin):
    """Place rows for linked parish ids ("parish:Burlöv") with no row yet,
    from parish_names: its församling's Wikidata item, archive code and
    point (else its socken's)."""
    from sg.records import parish_names
    names = parish_names.load()
    missing = [r[0] for r in db.execute(
        "select distinct e.place_id from event e left join place p on p.id = e.place_id "
        "where e.place_id like 'parish:%' and p.id is null")]
    rows = []
    for pid in missing:
        name = pid[len("parish:"):]
        g = names.by_label(name)
        if g is None:
            continue
        qs = sorted(names.members(g),
                    key=lambda q: names.items[q]["kind"] != "församling")
        item = names.items[qs[0]]
        pt = next((names.items[q] for q in qs if names.items[q].get("lat")), {})
        lat, lon = (float(pt["lat"]), float(pt["lon"])) if pt else (None, None)
        rows.append((pid, name, "parish", None, name, item["qid"], item.get("archive") or None,
                     None, None, lat, lon, "parish" if pt else None,
                     "wikidata parish list" if pt else None, "[]",
                     json.dumps({"label": item["label"], "from": "parish list"}, ensure_ascii=False),
                     origin))
    return rows


def _outside_the_gazetteer(db, towns, origin, stats):
    """Place rows for what the gazetteer doesn't hold: parishes the events
    link to, read from the national parish list and public like the
    gazetteer's; then towns and regions, which are private, so they live
    in the store alone. A parish the gazetteer holds without a point
    takes the list's point here too."""
    db.executemany("insert or ignore into place values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   listed_parishes(db, origin))
    stats["parish point from the list"] = point_from_list(db)
    db.executemany("insert or ignore into place values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   [_town_row(pid, name, h, origin) for pid, (name, h) in towns.items()])


def point_from_list(db):
    """Give a parish row the national list's point, where the gazetteer
    holds the parish but no coordinates: a town's congregations are in
    parishes.toml for their archive codes, with nothing to put on the map,
    and every event in them then counts as "not on the map". Only a null
    is filled, so anything placed by hand stands. Returns how many."""
    from sg.records import parish_names
    names = parish_names.load()
    want = [r[0] for r in db.execute(
        "select p.id from place p join event e on e.place_id = p.id "
        "where p.kind = 'parish' and p.lat is null group by p.id")]
    done = 0
    for pid in want:
        point = names.coords(pid[len("parish:"):])
        if point:
            db.execute("update place set lat=?, lon=?, geo_level='parish', "
                       "geo_source='wikidata parish list' where id=? and lat is null",
                       (point[0], point[1], pid))
            done += 1
    return done


def addr_text(extra):
    """MyHeritage 2026 writes residences as ADDR (ADR1 farm, ADR2 croft,
    CITY parish, STAE county, CTRY country): the parts as one place string."""
    for node in json.loads(extra or "[]"):
        if node.get("tag") == "ADDR":
            parts = [node.get("value", "")] + [s["value"] for t in ("ADR1", "ADR2", "ADR3", "CITY",
                                                                     "STAE", "CTRY")
                                                for s in node.get("sub", []) if s["tag"] == t]
            return ", ".join(p.strip() for p in parts if p and p.strip())
    return ""


def events_with_coords(store, owner=None):
    """Events joined to their place's coordinates (falling back to the
    parish's point), for maps: (owner, n, tag, type, date, place text,
    place id, name, lat, lon, level)."""
    q = ("select e.owner, e.n, e.tag, e.type, e.date, e.place, e.place_id, p.name, "
         "coalesce(p.lat, pp.lat), coalesce(p.lon, pp.lon), "
         "case when p.lat is not null then coalesce(p.geo_level, 'farm') "
         "when pp.lat is not null then 'parish' end "
         "from event e left join place p on p.id = e.place_id "
         "left join place pp on pp.id = 'parish:' || p.parish "
         "where e.place_id is not null" + (" and e.owner = ?" if owner else ""))
    return store.db.execute(q, (owner,) if owner else ()).fetchall()
