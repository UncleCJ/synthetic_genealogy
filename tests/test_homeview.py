import sqlite3
import tempfile
import unittest
from pathlib import Path

from sg.views import homeview


class Home(unittest.TestCase):
    def test_people_with_codes_first(self):
        db = sqlite3.connect(":memory:")
        db.executescript("""
            create table person(id, given, surname, sex);
            create table event(owner, tag, date);
            create table family(id, husb, wife);
            create table child(family, child);
            insert into person values ('P1','Anna* Lisa','Ek','F'),('P2','Bo','Ek','M'),
                                      ('P3','Cia','Ek','F'),('X','Dan','Berg','M');
            insert into event values ('P2','BIRT','1 JAN 1900'),('P2','DEAT','1970');
            insert into family values ('F1','P2','P3');
            insert into child values ('F1','P1');
        """)
        rows = homeview.people(db, "P1")
        self.assertEqual(rows[0][:2], ["P1", "Anna Lisa Ek"])         # the proband, its star dropped
        self.assertEqual({r[0]: r[4] for r in rows}["P2"], "F")
        self.assertEqual({r[0]: r[2:4] for r in rows}["P2"], [1900, 1970])
        self.assertEqual(rows[-1][0], "X")                             # no code: after the lines

    def test_parishes_most_cited_first(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "volume_refs.csv"
            p.write_text("parish,tier\nByn,cited\nÅs,cited\nÅs,cited\nTorp,tree\n", encoding="utf-8")
            self.assertEqual(homeview.parishes(p), [["Ås", 2], ["Byn", 1]])


if __name__ == "__main__":
    unittest.main()
