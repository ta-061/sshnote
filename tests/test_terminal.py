"""Drive the real program in a pseudo-terminal, with a fake ssh."""
import fcntl
import json
import os
import pty
import select
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sshnote.py")
CONFIG = """Host gpu
  HostName 192.0.2.10
  User me
Host web
  HostName 192.0.2.20
"""


class Terminal:
    def __init__(self, argv, env):
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 90, 0, 0))
            os.execvpe(argv[0], argv, env)
        self.seen = b""

    def expect(self, wanted, timeout=20):
        """Wait until the text appears, then forget everything up to it."""
        wanted = wanted.encode()
        end = time.time() + timeout
        while wanted not in self.seen:
            if time.time() > end or not self.read():
                raise AssertionError("%r not in %r" % (wanted, self.seen[-1500:]))
        self.seen = self.seen.split(wanted, 1)[1]

    def read(self):
        if select.select([self.fd], [], [], 0.2)[0]:
            try:
                data = os.read(self.fd, 65536)
            except OSError:
                return False
            self.seen += data
            return bool(data)
        return True

    def send(self, keys):
        os.write(self.fd, keys.encode())

    def close(self):
        try:
            os.kill(self.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        # Close first: on macOS a dying process waits for unread terminal output.
        os.close(self.fd)
        os.waitpid(self.pid, 0)


class TerminalTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = tmp.name
        self.write(".ssh/config", CONFIG)
        self.write("bin/ssh", '#!/bin/sh\necho "FAKE-SSH: $*"\n', 0o755)
        self.write("bin/sshnote", '#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, SCRIPT), 0o755)
        self.env = dict(os.environ, HOME=self.home, TERM="xterm", SSHNOTE_LANG="en",
                        LC_ALL="en_US.UTF-8" if sys.platform == "darwin" else "C.UTF-8",
                        PATH=self.home + "/bin:" + os.environ["PATH"])
        for name in ("XDG_CONFIG_HOME", "ZDOTDIR"):
            self.env.pop(name, None)

    def write(self, name, body, mode=0o600):
        path = os.path.join(self.home, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(body)
        os.chmod(path, mode)

    def start(self, *argv):
        term = Terminal(argv, self.env)
        self.addCleanup(term.close)
        return term

    def test_write_note_search_and_connect(self):
        term = self.start("sshnote")
        term.expect("q quit")
        term.send("l\t")
        term.expect("Note for web")
        term.send("公開サイト\r")
        term.expect("Note saved")
        term.send("/公開")
        term.expect("Esc leave search")
        term.send("\r")
        term.expect("FAKE-SSH: -- web")
        with open(os.path.join(self.home, ".config/sshnote/notes.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["web"]["note"], "公開サイト")

    def start_zsh(self):
        self.write(".zshrc", 'PATH="$HOME/bin:$PATH"\nPS1="READY> "\n')
        subprocess.run(["sshnote", "completion", "on"], env=self.env, check=True,
                       stdout=subprocess.DEVNULL)
        term = self.start("zsh", "-i")
        term.expect("READY> ")
        return term

    @unittest.skipUnless(shutil.which("zsh"), "zsh is not installed")
    def test_zsh_falls_back_to_stock_hosts(self):
        self.write(".zshenv", "skip_global_compinit=1\n")
        self.write(".config/sshnote/notes.json", "broken")
        term = self.start_zsh()
        for _ in range(2):  # the fallback must not disable itself
            term.send("ssh gp\t\r")
            term.expect("FAKE-SSH: gpu")

    @unittest.skipUnless(shutil.which("zsh"), "zsh is not installed")
    def test_zsh_completion(self):
        self.write(".config/sshnote/notes.json", '{"gpu": {"note": "Lab-GPU-box"}}')
        # Ubuntu's /etc/zsh/zshrc runs its own compinit, which can stop at a prompt.
        self.write(".zshenv", "skip_global_compinit=1\n")
        term = self.start_zsh()
        term.send("ssh \t")
        term.expect("Lab-GPU-box")
        term.send("\x15ssh gp\t\r")
        term.expect("FAKE-SSH: gpu")


if __name__ == "__main__":
    unittest.main()
