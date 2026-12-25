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


if __name__ == "__main__":
    unittest.main()
