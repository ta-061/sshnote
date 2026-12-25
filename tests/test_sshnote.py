import contextlib
import io
import os
import re
import stat
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sshnote as n


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name

    def write(self, name, body):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)
        return path


class ConfigTest(Base):
    def test_hosts_and_wildcards(self):
        path = self.write("config", "Host a b\n  HostName=10.0.0.1\n  Port 2222\n"
                          "Host web-* !web-x\n  User deploy\nHost web-1 web-x\n"
                          "Host *\n  User me\n")
        hosts = {h["alias"]: n.address(h) for h in n.load_hosts(path)}
        self.assertEqual(hosts, {"a": "me@10.0.0.1:2222", "b": "me@10.0.0.1:2222",
                                 "web-1": "deploy@web-1", "web-x": "me@web-x"})

    def test_include_and_cycle(self):
        path = os.path.join(self.dir, "config")
        self.write("extra", "Host inner\n  HostName 1.1.1.1\nInclude %s\n" % path)
        self.write("config", "Include %s\nHost outer\n  HostName 2.2.2.2\n"
                   % os.path.join(self.dir, "ext*"))
        self.assertEqual([h["alias"] for h in n.load_hosts(path)], ["inner", "outer"])

    def test_match_does_not_leak(self):
        path = self.write("config", "Host a\n  HostName 1.1.1.1\nMatch user x\n  User bad\n")
        self.assertEqual(n.address(n.load_hosts(path)[0]), "1.1.1.1")

    def test_missing(self):
        self.assertEqual(n.load_hosts(os.path.join(self.dir, "none")), [])


class StoreTest(Base):
    def test_roundtrip_permissions_and_delete(self):
        path = os.path.join(self.dir, "x", "notes.json")
        n.Store(path).set("a", "note", "研究室のGPU")
        self.assertEqual(n.Store(path).note("a"), "研究室のGPU")
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
        n.Store(path).set("a", "note", "")
        self.assertEqual(n.Store(path).data, {})

    def test_broken_file_is_refused(self):
        for body in ("{", "[]", '{"a": 1}'):
            with self.assertRaises(ValueError):
                n.Store(self.write("bad.json", body))


class TextTest(Base):
    def test_width(self):
        self.assertEqual(n.fit("研究室", 8), "研究室  ")
        self.assertEqual(n.width(n.fit("研究室のGPU", 6)), 6)
        self.assertEqual(n.clean("a\x1b[31m"), "a[31m")

    def test_search(self):
        store = n.Store(os.path.join(self.dir, "m.json"))
        store.set("a", "note", "研究室 GPU")
        hosts = [dict(alias=x, hostname=x, user="", port="22") for x in "ab"]
        found = n.search(hosts, store, "研究 ｇｐｕ")
        self.assertEqual([h["alias"] for h in found], ["a"])


class CommandTest(Base):
    def run_main(self, *argv):
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": self.dir}), \
                contextlib.redirect_stdout(out):
            n.main(list(argv))
        return out.getvalue()

    def test_candidates_include_note(self):
        config = self.write("config", "Host a\n  HostName 1.1.1.1\n")
        self.run_main("--config", config, "note", "a", "研究室")
        self.assertEqual(self.run_main("--config", config, "candidates"),
                         "a\ta  1.1.1.1  研究室\n")

    def test_init_needs_no_config(self):
        self.assertIn("_ssh_hosts()", self.run_main("init", "zsh"))

    def test_language(self):
        for env, want in (({"SSHNOTE_LANG": "ja", "LC_ALL": "C"}, "ja"),
                          ({"LC_ALL": "ja_JP.UTF-8"}, "ja"),
                          ({"LC_ALL": "en_US.UTF-8"}, "en")):
            with mock.patch.dict(os.environ, env, clear=True):
                self.assertEqual(n.detect_language(), want)

    def test_versions_agree(self):
        root = os.path.dirname(os.path.abspath(n.__file__))
        for name in ("pyproject.toml", "package.json"):
            with open(os.path.join(root, name), encoding="utf-8") as f:
                found = re.search(r'^\s*"?version"?\s*[=:]\s*"([^"]+)"', f.read(), re.M)
            self.assertEqual(found.group(1), n.__version__, name)


class CompletionTest(Base):
    def setUp(self):
        super().setUp()
        self.rc = os.path.join(self.dir, ".zshrc")

    def run_action(self, action):
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"ZDOTDIR": self.dir}), \
                mock.patch("shutil.which", return_value="/bin/zsh"), \
                contextlib.redirect_stdout(out):
            n.main(["--lang", "en", "completion", action])
        return out.getvalue()

    def read(self):
        with open(self.rc, "rb") as f:
            return f.read()

    def test_on_and_off_restore_the_file(self):
        original = "export A=1\n# 日本語\n".encode() + b"# \xff\r\n"
        with open(self.rc, "wb") as f:
            f.write(original)
        os.chmod(self.rc, 0o640)
        self.assertIn("now on", self.run_action("on"))
        self.assertTrue(self.read().startswith(original))
        self.assertIn("already on", self.run_action("on"))
        self.assertEqual(self.read().count(b"sshnote init zsh"), 1)
        self.assertIn("already on", self.run_action("status"))
        self.assertIn("now off", self.run_action("off"))
        self.assertEqual(self.read(), original)
        self.assertEqual(stat.S_IMODE(os.stat(self.rc).st_mode), 0o640)
        self.assertIn("not on", self.run_action("off"))

    def test_new_file(self):
        self.assertIn("not on", self.run_action("status"))
        self.assertFalse(os.path.exists(self.rc))
        self.run_action("on")
        self.assertEqual(self.read().decode(), n.BLOCK)

    def test_symlink_is_kept(self):
        real = self.write("dotfile", "x=1\n")
        os.symlink(real, self.rc)
        self.run_action("on")
        self.assertTrue(os.path.islink(self.rc))
        with open(real) as f:
            self.assertIn(n.BLOCK, f.read())

    def test_manual_setup(self):
        self.write(".zshrc", 'a=1\neval "$(sshnote init zsh)"\nb=2\n')
        self.assertIn("already on", self.run_action("on"))
        self.run_action("off")
        self.assertEqual(self.read(), b"a=1\nb=2\n")

    def test_custom_setup_is_reported_not_edited(self):
        body = 'if true; then eval "$(sshnote init zsh)"; fi\n'
        self.write(".zshrc", body)
        with self.assertRaises(SystemExit) as caught:
            self.run_action("off")
        self.assertIn("line 1", str(caught.exception))
        self.assertEqual(self.read().decode(), body)


if __name__ == "__main__":
    unittest.main()
