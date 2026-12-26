"""The death work list and the record of what was looked at (synthetic
people, no network, no family data)."""
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from sg.records import deaths


TODAY = date(2026, 12, 26)


def P(i, given, y, died=None, surname="Exempel", married=(), call="", sex="U"):
    return dict(id=i, given=given, surname=surname, call=call, sex=sex, married=list(married),
                facts=[f"MH:I{i}"], birth=dict(date=str(y), year=y),
                death=dict(date=str(died), year=died) if died else None)


class FakeTree:
    """An old ancestor, a living-aged relative, a child, and a stranger."""
    def __init__(self):
        self.people = {
            "@A@": P("1", "Anna", 1935),                       # 91, no death: wanted
            "@B@": P("2", "Bertil", 1944, married=["Berg"]),   # 82, no death: wanted
            "@C@": P("3", "Cecilia", 1990),                    # 36: too young
            "@D@": P("4", "David", 1890, died=1960),           # has a death
            "@E@": P("5", "Elsa", 1880),                       # 146: past LIVE, presumed dead
        }

        self._par = {}

    def id(self, x):
        return x

    def parents(self, i):
        return self._par.get(i, [])


KIN = {"@A@": ("ancestor", "F", "FF"), "@B@": ("unlinked", "", ""), "@C@": ("relative", "M", "")}


class TestWhoToLookFor(unittest.TestCase):
    def test_only_the_old_without_a_death(self):
        t = FakeTree()
        wanted = [i for i, p in t.people.items() if deaths.worth_looking(p, TODAY)]
        self.assertEqual(wanted, ["@A@", "@B@"])

    def test_too_old_is_presumed_dead_not_looked_for(self):
        self.assertFalse(deaths.worth_looking(FakeTree().people["@E@"], TODAY))

    def test_min_age_moves_the_line(self):
        self.assertFalse(deaths.worth_looking(FakeTree().people["@C@"], TODAY))
        self.assertTrue(deaths.worth_looking(FakeTree().people["@C@"], TODAY, min_age=30))

    def test_possible_years_run_from_the_sixtieth_birthday(self):
        self.assertEqual(deaths.possible_years(FakeTree().people["@A@"], TODAY), (1995, 2026))


class TestSources(unittest.TestCase):
    def test_a_source_is_asked_only_where_its_years_overlap(self):
        kb = deaths.BY_ID["kb"]                     # 1830-1926
        self.assertFalse(deaths.covers(kb, (1995, 2026)))
        self.assertTrue(deaths.covers(kb, (1900, 2026)))
        self.assertTrue(deaths.covers(deaths.BY_ID["familjesidan"], (1995, 2026)))

    def test_open_ended_coverage(self):
        self.assertTrue(deaths.covers(deaths.BY_ID["ratsit"], (1995, 2026)))

    def test_due_skips_what_was_looked_at_and_keeps_the_rest(self):
        p, key = FakeTree().people["@A@"], "person:MH:I1"
        lookups = {(key, "dodbok"): dict(key=key, source="dodbok", result="none", date="2026-01-01")}
        ids = [s.id for s in deaths.due(p, key, lookups, TODAY)]
        self.assertNotIn("dodbok", ids)
        self.assertIn("familjesidan", ids)

    def test_a_death_found_at_one_source_ends_the_person(self):
        # the question is whether they died, not what each source says: one
        # found answers it, and the other sources are no longer owed
        p, key = FakeTree().people["@A@"], "person:MH:I1"
        lookups = {(key, "familjesidan"): dict(result="found", date="2026-01-01")}
        self.assertEqual(deaths.due(p, key, lookups, TODAY), [])
        self.assertEqual(deaths.found_death(key, lookups)["result"], "found")

    def test_an_unsure_stops_its_own_source_only(self):
        p, key = FakeTree().people["@A@"], "person:MH:I1"
        lookups = {(key, "familjesidan"): dict(result="unsure", date="2026-01-01")}
        ids = [s.id for s in deaths.due(p, key, lookups, TODAY)]
        self.assertNotIn("familjesidan", ids)
        self.assertIn("svenskagravar", ids)
        self.assertIsNone(deaths.found_death(key, lookups))

    def test_a_found_person_carries_the_answer_in_the_row(self):
        key = "person:MH:I1"
        lookups = {(key, "familjesidan"): dict(result="found", date="2026-01-01",
                                               note="notice b 1935-01-02 d 2020-03-04")}
        row = next(r for r in deaths.rows(FakeTree(), KIN, lookups, TODAY) if r["id"] == "MH:I1")
        self.assertEqual(row["due"], "")
        self.assertIn("2020-03-04", row["found"])

    def test_a_growing_source_goes_stale_a_closed_one_does_not(self):
        old = dict(result="none", date="2020-01-01")
        self.assertTrue(deaths.stale(old, deaths.BY_ID["familjesidan"], TODAY))
        self.assertFalse(deaths.stale(old, deaths.BY_ID["dodbok"], TODAY))
        self.assertFalse(deaths.stale(dict(result="none", date="2026-01-01"),
                                      deaths.BY_ID["familjesidan"], TODAY))


class TestTerms(unittest.TestCase):
    def test_name_and_birth_year(self):
        self.assertEqual(deaths.terms(FakeTree().people["@A@"]), "Anna Exempel 1935")

    def test_a_married_name_leads_and_the_maiden_name_follows(self):
        p = FakeTree().people["@B@"]                     # Bertil Exempel, married name Berg
        self.assertEqual(deaths.terms(p), "Bertil Berg 1944")
        self.assertIn("Bertil Exempel 1944", deaths.other_terms(p))

    def test_a_second_married_name_follows_too(self):
        p = P("9", "Cecilia", 1940, married=["Berg", "Lind"])
        self.assertEqual(deaths.terms(p), "Cecilia Berg 1940")
        self.assertEqual(deaths.other_terms(p), ["Cecilia Lind 1940", "Cecilia Exempel 1940"])

    def test_the_lead_name_is_not_repeated_among_the_others(self):
        p = P("9", "Cecilia", 1940, married=["Berg"])
        self.assertNotIn("Cecilia Berg 1940", deaths.other_terms(p))

    def test_a_married_name_leads_over_a_borrowed_one(self):
        tree = FakeTree()
        tree.people["@N@"] = P("7", "Cecilia", 1932, surname="", married=["Lind"], sex="F")
        tree.people["@F@"] = P("8", "David", 1900, surname="Nord", sex="M")
        tree._par["@N@"] = ["@F@"]
        name, _ = deaths.surname_for(tree, "@N@")
        self.assertEqual(deaths.terms(tree.people["@N@"], name), "Cecilia Lind 1932")
        self.assertIn("Cecilia Nord 1932", deaths.other_terms(tree.people["@N@"], name))

    def test_a_recorded_married_name_drops_the_warning_about_one(self):
        wed = P("2", "Cecilia", 1932, surname="", married=["Lind"], sex="F")
        unwed = P("3", "Cecilia", 1932, surname="", sex="F")
        self.assertNotIn("married", deaths.guess_note("Nord", "father", wed))
        self.assertIn("married name is likelier", deaths.guess_note("Nord", "father", unwed))

    def test_the_call_name_leads_and_the_full_names_follow(self):
        p = P("9", "Karl Erik", 1940, call="Erik")
        self.assertEqual(deaths.terms(p), "Erik Exempel 1940")
        self.assertIn("Karl Erik Exempel 1940", deaths.other_terms(p))

    def test_the_persons_own_surname_is_used_when_there_is_one(self):
        self.assertEqual(deaths.surname_for(FakeTree(), "@A@"), ("Exempel", "own"))

    def test_without_a_surname_the_fathers_stands_in(self):
        tree = FakeTree()
        tree.people["@N@"] = P("7", "Göte Emanuel", 1929, surname="")
        tree.people["@F@"] = P("8", "David", 1900, surname="Hedman", sex="M")
        tree.people["@M@"] = P("9", "Elsa", 1902, surname="Berg", sex="F")
        tree._par["@N@"] = ["@M@", "@F@"]          # the mother first: the father is still the one taken
        self.assertEqual(deaths.surname_for(tree, "@N@"), ("Hedman", "father"))
        self.assertEqual(deaths.terms(tree.people["@N@"], "Hedman"), "Göte Hedman 1929")

    def test_no_surname_and_no_father_leaves_nothing_to_search(self):
        tree = FakeTree()
        tree.people["@N@"] = P("7", "Göte", 1929, surname="")
        self.assertEqual(deaths.surname_for(tree, "@N@"), ("", "none"))
        self.assertIn("nothing to search on",
                      deaths.guess_note("", "none", tree.people["@N@"]))

    def test_a_borrowed_surname_is_marked_a_guess_and_worse_for_a_woman(self):
        man = P("1", "Göte", 1929, surname="", sex="M")
        woman = P("2", "Dagny", 1932, surname="", sex="F")
        self.assertEqual(deaths.guess_note("Hedman", "own", man), "")
        self.assertIn("the father's, a guess", deaths.guess_note("Hedman", "father", man))
        self.assertNotIn("married", deaths.guess_note("Hedman", "father", man))
        self.assertIn("married name is likelier", deaths.guess_note("Svärd", "father", woman))

    def test_the_row_searches_the_borrowed_name_and_says_so(self):
        tree = FakeTree()
        tree.people = {"@N@": P("7", "Göte Emanuel", 1929, surname=""),
                       "@F@": P("8", "David", 1900, surname="Hedman", sex="M")}
        tree._par["@N@"] = ["@F@"]
        row = next(r for r in deaths.rows(tree, {}, {}, TODAY) if r["id"] == "MH:I7")
        self.assertEqual(row["terms"], "Göte Hedman 1929")
        self.assertIn("a guess", row["guess"])

    def test_the_birth_date_goes_into_a_link_that_takes_one(self):
        p = P("9", "Cecilia", 1940)
        p["birth"] = dict(date="8 SEP 1940", year=1940)
        self.assertEqual(deaths.iso_born(p), "1940-09-08")
        url = deaths.link(deaths.BY_ID["svenskagravar"], "Cecilia Exempel 1940", "1940-09-08")
        self.assertIn("birthDate=1940-09-08", url)

    def test_no_exact_day_means_no_iso_birth_date(self):
        for bad in ("ABT 1936", "BEF 1963", "1942", "", "32 FOO 1940"):
            p = P("9", "Cecilia", 1940)
            p["birth"] = dict(date=bad, year=1940)
            self.assertEqual(deaths.iso_born(p), "", bad)

    def test_a_link_without_a_birth_date_field_ignores_it(self):
        url = deaths.link(deaths.BY_ID["familjesidan"], "Cecilia Exempel 1940", "1940-09-08")
        self.assertIn("familjesidan.se", url)
        self.assertNotIn("1940-09-08", url)

    def test_a_link_only_where_the_source_has_a_stable_one(self):
        self.assertIn("Anna+Exempel+1935", deaths.link(deaths.BY_ID["familjesidan"], "Anna Exempel 1935"))
        self.assertEqual(deaths.link(deaths.BY_ID["fonus"], "Anna Exempel 1935"), "")

    def test_the_row_link_skips_the_due_sources_that_have_none(self):
        # dodbok is due first and is offline; the link must not come out empty
        todo = [deaths.BY_ID[i] for i in ("dodbok", "svenskagravar", "familjesidan")]
        self.assertIn("svenskagravar.se", deaths.first_link(todo, "Anna Exempel 1935"))
        self.assertEqual(deaths.first_link([deaths.BY_ID["dodbok"]], "Anna Exempel 1935"), "")
        self.assertEqual(deaths.first_link([], "Anna Exempel 1935"), "")

    def test_every_row_with_a_notice_source_due_carries_a_link(self):
        rows = deaths.rows(FakeTree(), KIN, {}, TODAY)
        self.assertTrue(all(r["link"] for r in rows if "familjesidan" in r["due"].split()))


class TestWorkList(unittest.TestCase):
    def test_nearest_first(self):
        out = deaths.rows(FakeTree(), KIN, {}, TODAY)
        self.assertEqual([r["name"] for r in out], ["Anna Exempel", "Bertil Exempel"])
        self.assertEqual([r["rank"] for r in out], [1, 2])
        self.assertEqual(out[0]["kin"], "ancestor")
        self.assertEqual(out[0]["age"], 91)

    def test_oldest_first_within_one_kin_class(self):
        tree = FakeTree()
        tree.people = {"@Y@": P("7", "Yngve", 1960), "@G@": P("8", "Gunhild", 1930),
                       "@M@": P("9", "Majken", 1945)}
        kin = {i: ("relative", "F", "") for i in tree.people}
        self.assertEqual([r["age"] for r in deaths.rows(tree, kin, {}, TODAY)], [96, 81, 66])

    def test_a_row_says_what_is_due_and_what_was_looked_at(self):
        key = "person:MH:I1"
        lookups = {(key, "dodbok"): dict(result="none", date="2026-01-01")}
        row = deaths.rows(FakeTree(), KIN, lookups, TODAY)[0]
        self.assertNotIn("dodbok", row["due"].split())
        self.assertEqual(row["looked"], "dodbok none 2026-01-01")

    def test_the_full_birth_date_rides_along_to_judge_a_hit_by(self):
        # the search can only carry the year; two of a name born the same
        # year is common, so the row must hold the date that tells them apart
        tree = FakeTree()
        tree.people["@A@"]["birth"] = dict(date="10 JUL 1930", year=1930)
        row = deaths.rows(tree, KIN, {}, TODAY)[0]
        self.assertEqual(row["birth"], "10 JUL 1930")
        self.assertEqual(row["born"], 1930)
        self.assertIn("1930", row["terms"])
        self.assertNotIn("JUL", row["terms"])

    def test_a_birth_with_no_date_leaves_the_column_empty(self):
        tree = FakeTree()
        tree.people["@A@"]["birth"] = dict(year=1935)
        self.assertEqual(deaths.rows(tree, KIN, {}, TODAY)[0]["birth"], "")

    def test_the_tsv_holds_every_column(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "deaths.tsv"
            deaths.write_tsv(deaths.rows(FakeTree(), KIN, {}, TODAY), path)
            head, first, *_ = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(head.split("\t"), list(deaths.COLUMNS))
            self.assertIn("Anna Exempel", first)


class TestRecording(unittest.TestCase):
    def test_a_look_is_appended_with_its_day(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "deaths.toml"
            deaths.record(path, "person:MH:I1", "dodbok", "none", "no hit", TODAY)
            deaths.record(path, "person:MH:I1", "familjesidan", "unsure", "two women", TODAY)
            lookups = deaths.load_lookups(path)
            self.assertEqual(lookups[("person:MH:I1", "dodbok")]["result"], "none")
            self.assertEqual(lookups[("person:MH:I1", "dodbok")]["date"], "2026-12-26")
            self.assertEqual(lookups[("person:MH:I1", "familjesidan")]["note"], "two women")

    def test_hand_written_text_survives_a_later_look(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "deaths.toml"
            path.write_text('# kept by hand\n[[looked]]\nkey = "person:MH:I9"\n'
                            'source = "kb"\nresult = "none"\ndate = "2026-01-01"\n', encoding="utf-8")
            deaths.record(path, "person:MH:I1", "dodbok", "none", when=TODAY)
            self.assertIn("# kept by hand", path.read_text(encoding="utf-8"))
            self.assertEqual(len(deaths.load_lookups(path)), 2)

    def test_a_newer_look_replaces_an_older_one(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "deaths.toml"
            deaths.record(path, "person:MH:I1", "dodbok", "none", when=date(2020, 1, 1))
            deaths.record(path, "person:MH:I1", "dodbok", "found", when=TODAY)
            self.assertEqual(deaths.load_lookups(path)[("person:MH:I1", "dodbok")]["result"], "found")

    def test_an_unknown_source_or_result_is_refused(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "deaths.toml"
            with self.assertRaises(SystemExit):
                deaths.record(path, "person:MH:I1", "nowhere", "none", when=TODAY)
            with self.assertRaises(SystemExit):
                deaths.record(path, "person:MH:I1", "dodbok", "maybe", when=TODAY)
            self.assertFalse(path.exists())

    def test_a_found_death_is_written_as_an_errata_fix(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "errata.toml"
            path.write_text("# errata\n", encoding="utf-8")
            deaths.errata_fix(path, "person:MH:I1", "21 nov 2010", "familjesidan", TODAY)
            text = path.read_text(encoding="utf-8")
            self.assertIn('now = "21 NOV 2010"', text)
            self.assertIn('was = ""', text)
            self.assertIn("familjesidan.se", text)

    def test_a_date_that_is_no_gedcom_date_is_refused(self):
        with TemporaryDirectory() as d:
            with self.assertRaises(SystemExit):
                deaths.errata_fix(Path(d) / "errata.toml", "person:MH:I1", "2010-11-21",
                                  "familjesidan", TODAY)


class TestReport(unittest.TestCase):
    def test_one_person_lists_the_sources_that_cover_their_years(self):
        text = deaths.report(FakeTree().people["@A@"], "person:MH:I1", {}, TODAY)
        self.assertIn("1995–2026", text)
        self.assertIn("Anna Exempel 1935", text)
        self.assertIn("familjesidan", text)
        self.assertNotIn("tidningar.kb.se", text)      # ends 1926, before she could die

    def test_a_look_is_ticked_off(self):
        lookups = {("person:MH:I1", "dodbok"): dict(result="none", date="2026-01-01")}
        text = deaths.report(FakeTree().people["@A@"], "person:MH:I1", lookups, TODAY)
        self.assertIn("[x] dodbok", text)
        self.assertIn("[ ] familjesidan", text)


if __name__ == "__main__":
    unittest.main()
