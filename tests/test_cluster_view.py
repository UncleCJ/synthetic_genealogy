"""One cluster's page, on made-up segments (cluster_view(1))."""
import unittest

import pandas as pd

from sg.common import intervals as iv
from sg.genetics import footprints as foot
from sg.views import cluster_view as cv
from sg.views.match_view import md_to_html

MAP = iv.GeneticMap.flat()          # 1 cM per Mb, so positions read as cM


def seg(subject, match, start=0, end=30_000_000, cM=30.0, gp="FF", chrom="1",
        platform="MyHeritage"):
    return dict(subject=subject, match=match, match_key=match, platform=platform, chrom=chrom,
                start=start, end=end, cM=cM, grandparent=gp)


def segs(rows):
    return pd.DataFrame(rows, columns=["subject", "match", "match_key", "platform", "chrom",
                                       "start", "end", "cM", "grandparent"])


def nodes(rows, subject="anna", platform="MyHeritage"):
    return pd.DataFrame([dict(subject=subject, platform=platform, match_key=m, match=m,
                              cM=cm, cluster=c, tree_size=None) for m, c, cm in rows])


THREE = nodes([("m1", "1", 90.0), ("m2", "1", 60.0), ("m3", "2", 50.0)])


class Members(unittest.TestCase):
    def test_only_this_run_s_cluster(self):
        m = cv.members(THREE, "anna", "MyHeritage", "1")
        self.assertEqual(sorted(m.match), ["m1", "m2"])

    def test_another_donor_s_cluster_1_is_not_this_one(self):
        self.assertEqual(len(cv.members(THREE, "bo", "MyHeritage", "1")), 0)

    def test_the_run_s_cm_comes_along(self):
        m = cv.members(THREE, "anna", "MyHeritage", "1")
        self.assertEqual(list(m.cM), [90.0, 60.0])      # largest first


class Runs(unittest.TestCase):
    def test_the_runs_are_listed_as_the_data_spells_them(self):
        self.assertEqual(cv.runs_of(THREE), [("anna", "MyHeritage")])

    def test_a_name_off_a_link_finds_the_run(self):
        """The index writes both folded down; the data keeps MyHeritage."""
        self.assertEqual(cv.resolve_run(THREE, "ANNA", "myheritage"), ("anna", "MyHeritage"))

    def test_the_spelling_that_fits_is_left_alone(self):
        self.assertEqual(cv.resolve_run(THREE, "anna", "MyHeritage"), ("anna", "MyHeritage"))

    def test_a_run_that_is_not_there_comes_back_as_asked(self):
        """So the caller says it in the words that were typed."""
        self.assertEqual(cv.resolve_run(THREE, "bo", "Ancestry"), ("bo", "Ancestry"))

    def test_unclustered_matches_are_no_run(self):
        self.assertEqual(cv.runs_of(nodes([("m1", "", 90.0)])), [])


class Copies(unittest.TestCase):
    def test_the_codes_are_listed_by_cm(self):
        s = segs([seg("anna", "m1", cM=10.0, gp="MM"), seg("anna", "m2", cM=40.0, gp="FF")])
        self.assertEqual(cv.codes_of(s), ["FF", "MM"])

    def test_unplaced_segments_name_no_copy(self):
        self.assertEqual(cv.codes_of(segs([seg("anna", "m1", gp="")])), [])


class Partings(unittest.TestCase):
    def test_one_stopping_where_another_starts_is_a_parting(self):
        """Three ends at the spot, so it is called and the pair abuts."""
        rows = [seg("anna", "m1", 0, 30_000_000), seg("anna", "m2", 30_000_000, 60_000_000),
                seg("anna", "m3", 30_000_000, 50_000_000)]
        pt = foot.partings(segs(rows), MAP)
        self.assertTrue(len(pt))
        self.assertEqual(set(pt.stops), {"m1"})
        self.assertEqual(set(pt.starts), {"m2", "m3"})

    def test_matches_that_overlap_do_not_abut(self):
        pt = foot.partings(segs([seg("anna", "m1", 0, 30_000_000),
                                 seg("anna", "m2", 10_000_000, 40_000_000)]), MAP)
        self.assertEqual(len(pt), 0)


class Links(unittest.TestCase):
    def test_a_member_opens_their_match_report(self):
        self.assertEqual(cv.report_link("Anna Example"), "report_anna_example.html")

    def test_a_stretch_opens_the_locus_view_at_its_start(self):
        self.assertEqual(cv.locus_link("2", 30.0, MAP), "locus_chr2_30Mb.html")

    def test_the_page_renders_them_as_links(self):
        html = md_to_html("| who |\n|---|\n| [Anna](report_anna.html) |")
        self.assertIn('<a href="report_anna.html">Anna</a>', html)


class Index(unittest.TestCase):
    def index(self, **kw):
        s = segs([seg("anna", "m1", 0, 30_000_000), seg("anna", "m2", 10_000_000, 40_000_000)])
        return foot.index(THREE, s, MAP, **kw)

    def page(self, refused=()):
        return cv.render_index(self.index(), list(refused))

    def test_each_run_is_its_own_section(self):
        ix = pd.concat([self.index(), self.index().assign(subject="bo")])
        md = cv.render_index(ix, [])
        self.assertIn("## anna, MyHeritage", md)
        self.assertIn("## bo, MyHeritage", md)

    def test_a_cluster_links_to_its_own_page(self):
        self.assertIn("[1](cluster_anna_myheritage_1.html)", self.page())

    def test_the_link_matches_the_file_the_tool_writes(self):
        self.assertEqual(cv.page_name("anna", "MyHeritage", "1"), "cluster_anna_myheritage_1")

    def test_a_refused_run_is_said_not_silently_dropped(self):
        self.assertIn("shares with 61% of the others", self.page([("bo", "MyHeritage", 0.61)]))

    def test_nothing_to_browse_is_said(self):
        md = cv.render_index(foot.index(THREE, segs([]), MAP), [])
        self.assertIn("no run has a cluster with two placed members", md)


class Page(unittest.TestCase):
    def rows(self):
        return segs([seg("anna", "m1", 0, 30_000_000), seg("anna", "m2", 10_000_000, 40_000_000),
                     seg("bo", "m1", 0, 30_000_000, gp="MM")])

    def page(self):
        mem = cv.members(THREE, "anna", "MyHeritage", "1")
        s = cv.placed_of(self.rows(), mem, "MyHeritage")
        foots = {c: foot.footprint(s[s.grandparent == c], MAP) for c in cv.codes_of(s)}
        parts = {c: foot.partings(s[s.grandparent == c], MAP) for c in cv.codes_of(s)}
        return cv.render_md("anna", "MyHeritage", "1", mem, s,
                            {c: f for c, f in foots.items() if len(f)},
                            {c: p for c, p in parts.items() if len(p)}, gm=MAP)

    def test_it_names_the_run_it_came_from(self):
        self.assertIn("Cluster 1 of anna's MyHeritage run", self.page())

    def test_each_copy_gets_its_own_footprint(self):
        md = self.page()
        self.assertIn("### FF", md)             # where m1 and m2 share
        self.assertNotIn("### MM", md)          # bo's lone segment shares nothing

    def test_it_says_a_stretch_is_not_a_triangulation(self):
        self.assertIn("neither side says they share", self.page())

    def test_nothing_shared_is_said_rather_than_left_blank(self):
        mem = cv.members(THREE, "anna", "MyHeritage", "1")
        md = cv.render_md("anna", "MyHeritage", "1", mem, segs([]), {}, {}, gm=MAP)
        self.assertIn("nothing to group yet", md)
        self.assertIn("no member has a placed segment", md.lower())


if __name__ == "__main__":
    unittest.main()
