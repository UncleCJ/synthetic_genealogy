"""The double-click starts. Start.command runs here with stand-ins for uv and
curl; Start.cmd is read, and run on Windows by tests/try_start.py in CI."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAC, WINDOWS = ROOT / "Start.command", ROOT / "Start.cmd"
UV = "#!/bin/sh\necho \"uv: $* cache=$UV_CACHE_DIR\"\n"
CURL = """#!/bin/sh
echo "$*" >> "$HOME/asked"
cat <<'X'
mkdir -p "$UV_UNMANAGED_INSTALL" && printf '#!/bin/sh\\necho "fetched uv: $*"\\n' > "$UV_UNMANAGED_INSTALL/uv" && chmod +x "$UV_UNMANAGED_INSTALL/uv"
X
"""


@unittest.skipIf(os.name == "nt", "a shell script")
class TestMac(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.code = self.tmp / "sg code"                # a space, as in "sg 2"
        self.code.mkdir()
        (self.tmp / "bin").mkdir()
        (self.code / "pyproject.toml").touch()
        # the script without the places a developer's uv stands in
        text = MAC.read_text(encoding="utf-8").replace(" /opt/homebrew/bin/uv /usr/local/bin/uv", "")
        self.start = self.code / "Start.command"
        self.start.write_text(text, encoding="utf-8")

    def tool(self, name, text):
        (self.tmp / "bin" / name).write_text(text, encoding="utf-8")
        (self.tmp / "bin" / name).chmod(0o755)

    def run_it(self, typed="", *args):
        for tool in ("dirname", "cat", "mkdir", "chmod", "sh"):
            if not (self.tmp / "bin" / tool).exists():
                (self.tmp / "bin" / tool).symlink_to(shutil.which(tool))
        return subprocess.run(["/bin/sh", str(self.start), *args], input=typed, text=True, capture_output=True, cwd="/",
                              env={"PATH": str(self.tmp / "bin"), "HOME": str(self.tmp)})

    def test_a_uv_already_there_is_used(self):
        self.tool("uv", UV)
        done = self.run_it("", "--lang", "sv")
        self.assertEqual(done.stdout, "uv: run --frozen --no-dev sg start --lang sv cache=\n")

    def test_uv_is_fetched_once_into_this_folder(self):
        self.tool("curl", CURL)
        self.assertIn("fetched uv: run", self.run_it("\n").stdout)
        self.assertTrue((self.code / ".uv" / "uv").exists())
        again = self.run_it().stdout
        self.assertIn("fetched uv: run", again)
        self.assertNotIn("The first time", again)
        self.assertEqual(len((self.tmp / "asked").read_text().splitlines()), 1)

    def test_no_fetches_nothing(self):
        self.tool("curl", CURL)
        self.assertEqual(self.run_it("n\n").returncode, 0)
        self.assertFalse((self.tmp / "asked").exists())

    def test_without_a_network(self):
        self.tool("curl", "#!/bin/sh\nexit 6\n")
        done = self.run_it("\n\n")
        self.assertEqual(done.returncode, 1)
        self.assertIn("internet connection", done.stdout)

    def test_alone_out_of_the_zip(self):
        (self.code / "pyproject.toml").unlink()
        self.assertIn("Unpack the whole zip", self.run_it("\n").stdout)

    def test_a_failure_stays_on_the_screen(self):
        self.tool("uv", "#!/bin/sh\nexit 3\n")
        self.assertIn("Something went wrong", self.run_it("\n").stdout)


    def test_ctrl_c_is_not_a_failure(self):
        self.tool("uv", "#!/bin/sh\nexit 130\n")
        done = self.run_it()
        self.assertEqual((done.returncode, done.stdout), (0, ""))


class TestBoth(unittest.TestCase):
    def test_the_same_uv_command_and_texts(self):
        mac, win = MAC.read_text(encoding="utf-8"), WINDOWS.read_text(encoding="utf-8")
        for what in (r"UV_VERSION=([\d.]+)", r"run (--frozen .*?sg start)", r"\S+@gmail\.com"):
            self.assertEqual(re.findall(what, mac)[0], re.findall(what, win)[0])
        for said in re.findall(r"^echo (\S.*?)\r?$", win, re.M):
            self.assertIn(said, mac)

    def test_line_ends_and_the_right_to_run(self):
        self.assertNotIn(b"\r", MAC.read_bytes())
        self.assertNotIn(b"\n", WINDOWS.read_bytes().replace(b"\r\n", b""))
        if os.name != "nt":
            self.assertTrue(os.access(MAC, os.X_OK))


if __name__ == "__main__":
    unittest.main()
