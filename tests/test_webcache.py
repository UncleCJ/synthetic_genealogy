import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from sg.common import webcache


class WebCache(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name).resolve()
        (self.d / "Anna").mkdir()
        self.config = self.d / "Anna" / "family.toml"
        self.config.write_text('[shared]\ndir = "../Shared"\n', encoding="utf-8")
        env = mock.patch.dict(os.environ, FAMILY_CONFIG=str(self.config))
        env.start()
        self.addCleanup(env.stop)

    def test_shared_store_else_repository(self):
        self.assertEqual(webcache.path("a.json"), self.d / "Shared" / "cache" / "a.json")
        self.config.write_text("", encoding="utf-8")
        self.assertEqual(webcache.path("a.json"), webcache.REPO / "a.json")
        with mock.patch.dict(os.environ, FAMILY_CONFIG=str(self.d / "none.toml")):
            self.assertEqual(webcache.folder(), webcache.REPO)

    def test_first_save_carries_the_repository_copy_over(self):
        repo = self.d / "repo"
        repo.mkdir()
        (repo / "a.json").write_text('{"old": 1}', encoding="utf-8")
        with mock.patch.object(webcache, "REPO", repo):
            p = webcache.path("a.json")
            d = webcache.load(p)
            d["new"] = 2
            webcache.save(p, d)
            self.assertEqual(webcache.load(p), {"old": 1, "new": 2})
        self.assertEqual(json.loads((repo / "a.json").read_text()), {"old": 1})

    def test_a_save_keeps_what_another_session_saved_meanwhile(self):
        p = webcache.path("a.json")
        ours, theirs = webcache.load(p), webcache.load(p)
        webcache.save(p, {**theirs, "theirs": 1})
        webcache.save(p, {**ours, "ours": 2})
        self.assertEqual(webcache.load(p), {"theirs": 1, "ours": 2})

    def test_nothing_new_leaves_the_file_alone(self):
        p = webcache.path("a.json")
        webcache.save(p, {"a": 1})
        before = p.stat().st_mtime_ns, p.stat().st_ino
        webcache.save(p, {"a": 1})
        self.assertEqual((p.stat().st_mtime_ns, p.stat().st_ino), before)

    def test_parallel_processes_leave_a_whole_file(self):
        p = webcache.path("a.json")
        code = ("import sys; from pathlib import Path; from sg.common import webcache\n"
                "p = Path(sys.argv[1]); n = sys.argv[2]\n"
                "for i in range(20): webcache.save(p, {f'{n}-{j}': 'x' * 500 for j in range(i + 1)})")
        runs = [subprocess.Popen([sys.executable, "-c", code, str(p), str(n)], cwd=webcache.ROOT) for n in range(4)]
        self.assertEqual([r.wait() for r in runs], [0] * 4)
        self.assertTrue(webcache.load(p))
        self.assertEqual([q.name for q in p.parent.iterdir()], ["a.json"])


if __name__ == "__main__":
    unittest.main()
