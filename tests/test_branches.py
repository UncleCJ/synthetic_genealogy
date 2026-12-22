"""sg branches on a small repository made for the test."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from sg import branches


class Branches(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name).resolve()
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env |= {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
        env |= {f"GIT_{w}_{k}": v for w in ("AUTHOR", "COMMITTER")
                for k, v in (("NAME", "Anna Example"), ("EMAIL", "anna@example.org"))}
        patch = mock.patch.dict(os.environ, env, clear=True)
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(os.chdir, os.getcwd())
        self.repo = self.d / "repo"
        self.git("init", "-q", "--bare", "-b", "main", str(self.d / "origin"), at=self.d)
        self.git("init", "-q", "-b", "main", str(self.repo), at=self.d)
        os.chdir(self.repo)
        self.commit("a.txt", "a\n", "Start")
        self.git("remote", "add", "origin", str(self.d / "origin"))
        self.git("push", "-q", "origin", "main")

    def git(self, *args, at=None):
        subprocess.run(["git", *args], cwd=at or self.repo, check=True, capture_output=True)

    def commit(self, name, text, message):
        (self.repo / name).write_text(text, encoding="utf-8")
        self.git("add", name)
        self.git("commit", "-q", "-m", message)

    def topic(self, name, file, text, message="Work", start="main"):
        self.git("switch", "-q", "-c", name, start)
        self.commit(file, text, message)
        self.git("switch", "-q", "main")

    def find(self, name):
        return branches.branch(name, branches._base())

    def test_open_pushed_and_only_here(self):
        self.topic("pushed", "b.txt", "b\n")
        self.git("push", "-q", "origin", "pushed")
        self.topic("local", "c.txt", "c\n", "fixup! Work")
        self.assertEqual(self.find("pushed")[1:6], ("open", 1, 0, 0, 0))
        self.assertEqual(self.find("local")[1:6], ("open", 1, 0, 1, 1))

    def test_landed_by_its_change_not_its_commit(self):
        self.topic("rebased", "b.txt", "b\n")
        self.commit("c.txt", "c\n", "Other")
        self.git("cherry-pick", "rebased")
        self.assertEqual(self.find("rebased").state, "landed")

    def test_the_remote_main_counts_when_it_is_ahead(self):
        self.topic("topic", "b.txt", "b\n")
        self.git("push", "-q", "origin", "topic:main")
        self.assertEqual(branches._base(), "origin/main")
        self.assertEqual(self.find("topic").state, "landed")
        self.assertIn("main: 1 to pull", branches.report()[0])

    def test_unrelated_history(self):
        self.git("switch", "-q", "--orphan", "old")
        self.commit("z.txt", "z\n", "Another start")
        self.git("switch", "-q", "main")
        self.assertEqual(self.find("old").state, "unrelated")

    def test_conflicts_and_containment(self):
        self.topic("one", "a.txt", "one\n")
        self.topic("two", "a.txt", "two\n")
        self.topic("more", "b.txt", "b\n", start="one")
        text = "\n".join(branches.report())
        self.assertIn("more includes one", text)
        self.assertIn("one conflicts with two: a.txt", text)
        self.assertNotIn("conflicts with origin/main", text)

    def test_uncommitted_and_detached_worktrees(self):
        self.topic("tree", "b.txt", "b\n")
        self.git("worktree", "add", "-q", str(self.d / "wt"), "tree")
        self.git("worktree", "add", "-q", "--detach", str(self.d / "spare"))
        (self.d / "wt" / "new file.txt").write_text("x", encoding="utf-8")
        text = "\n".join(branches.report())
        self.assertRegex(text, r"tree +1 +1 +0 +\S*new file.txt\S* +\S+ +wt")
        self.assertIn("spare: -", text)

    def test_without_a_remote(self):
        self.git("remote", "remove", "origin")
        self.assertEqual(branches.report(), ["main: no remote"])


if __name__ == "__main__":
    unittest.main()
