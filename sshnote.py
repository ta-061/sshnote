#!/usr/bin/env python3
"""sshnote: remember what each SSH host is for.

~/.ssh/config is only read, never written. Notes live in a separate file.
"""
import argparse
import curses
import fnmatch
import glob
import json
import locale
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata

__version__ = "0.1.4"

TEXT = {
    "ja": {
        "title": "SSH 接続先一覧",
        "search": "検索",
        "search_hint": "（/ を押すと名前・メモ・IP で検索）",
        "no_note": "（メモなし）",
        "dest": "接続先",
        "note": "メモ",
        "last": "最終接続",
        "same": "同じ接続先",
        "never": "記録なし",
        "none": "該当する接続先がありません",
        "keys": "k/l ↑↓ 選ぶ   Enter 接続   / 検索   Tab メモ   q 終了",
        "search_keys": "↑↓ 選ぶ   Enter 接続   Tab メモ   Esc 検索をやめる",
        "edit_keys": "Enter 保存   Esc やめる   （空にして保存するとメモを削除）",
        "edit": "{} のメモ",
        "saved": "メモを保存しました",
        "today": "今日",
        "days": "{}日前",
        "no_hosts": "接続先が見つかりません: {}",
        "unknown": "config にない接続先です: {}",
        "bad_store": "メモのファイルを読めません（上書きを防ぐため終了します）: {}",
        "no_tty": "一覧画面はターミナルで実行してください。文字だけの一覧は sshnote list です。",
        "no_ssh": "ssh コマンドを実行できません: {}",
        "connecting": "{} に接続します…",
        "h_app": "SSH の接続先をメモ付きで一覧し、選んで接続する",
        "h_config": "ssh config の場所（省略時 ~/.ssh/config）",
        "h_lang": "表示言語（省略時は環境に合わせる）",
        "h_list": "一覧を文字で表示する",
        "h_note": "メモを書く（空文字 \"\" で削除）",
        "h_init": "Tab 補完の設定を出力する（自分で .zshrc に書く場合）",
        "h_comp": "Tab 補完を有効 (on) / 無効 (off) にする。状態の確認は status",
        "comp_on": "Tab 補完を有効にしました: {}",
        "comp_off": "Tab 補完を無効にしました: {}",
        "comp_already_on": "Tab 補完はすでに有効です: {}",
        "comp_already_off": "Tab 補完は有効になっていません: {}",
        "comp_backup": "変更前のファイル: {}",
        "comp_restart": "新しいターミナルを開くか、exec zsh を実行すると反映されます。",
        "comp_manual": "自分で書いた設定が残っています。次の行を手で消してください: {} の {} 行目",
        "comp_no_zsh": "Tab 補完には zsh が必要ですが、見つかりません。",
        "comp_failed": "変更できませんでした: {}",
    },
    "en": {
        "title": "SSH hosts",
        "search": "Search",
        "search_hint": "(press / to search name, note or IP)",
        "no_note": "(no note)",
        "dest": "Address",
        "note": "Note",
        "last": "Last used",
        "same": "Same address",
        "never": "never",
        "none": "No matching hosts",
        "keys": "k/l Up/Down select   Enter connect   / search   Tab note   q quit",
        "search_keys": "Up/Down select   Enter connect   Tab note   Esc leave search",
        "edit_keys": "Enter save   Esc cancel   (save empty to delete)",
        "edit": "Note for {}",
        "saved": "Note saved",
        "today": "today",
        "days": "{}d ago",
        "no_hosts": "No hosts found: {}",
        "unknown": "Host not in config: {}",
        "bad_store": "Cannot read the notes file (stopping so it is not overwritten): {}",
        "no_tty": "Run this in a terminal, or use: sshnote list",
        "no_ssh": "Cannot run ssh: {}",
        "connecting": "Connecting to {}...",
        "h_app": "Browse your SSH hosts with notes, then connect",
        "h_config": "path to the ssh config (default: ~/.ssh/config)",
        "h_lang": "display language (default: detected)",
        "h_list": "print hosts and notes as plain text",
        "h_note": "set the note for a host (\"\" deletes it)",
        "h_init": "print the Tab completion setup, to add to .zshrc yourself",
        "h_comp": "turn Tab completion on or off, or show its status",
        "comp_on": "Tab completion is now on: {}",
        "comp_off": "Tab completion is now off: {}",
        "comp_already_on": "Tab completion is already on: {}",
        "comp_already_off": "Tab completion is not on: {}",
        "comp_backup": "Previous version of the file: {}",
        "comp_restart": "Open a new terminal or run: exec zsh",
        "comp_manual": "A setup you wrote yourself remains. Remove it by hand: {}, line {}",
        "comp_no_zsh": "Tab completion needs zsh, which was not found.",
        "comp_failed": "Could not make the change: {}",
    },
}


# Replaces the host candidates used by the stock zsh ssh/scp/sftp/rsync completion.
# When sshnote has nothing to offer, the stock candidates are used instead.
ZSH_INIT = r"""
if (( ! $+functions[compdef] )); then
  autoload -Uz compinit && compinit -i
fi
_sshnote_hosts() {
  local -a names shown extra
  local name line expl
  integer i=${words[(I)-F]}
  (( i && i + 1 < CURRENT )) && extra=(--config "${(Q)words[i+1]}")
  while IFS=$'\t' read -r name line; do
    names+=("$name")
    shown+=("${(mr:COLUMNS-1:)line}")
  done < <(command sshnote $extra candidates 2>/dev/null)
  (( $#names )) || return 1
  _wanted hosts expl 'remote host name' \
    compadd -M 'm:{a-zA-Z}={A-Za-z} r:|.=* r:|=*' "$@" -l -d shown -a names
}
_sshnote_or_stock() {
  _sshnote_hosts "$@" && return
  unfunction _ssh_hosts
  autoload -Uz _ssh_hosts
  _ssh_hosts "$@"
  local ret=$?
  _ssh_hosts() { _sshnote_or_stock "$@" }
  return ret
}
_ssh_hosts() { _sshnote_or_stock "$@" }
zmodload zsh/complist
zstyle ':completion:*:*:(ssh|scp|sftp|rsync):*' menu select
zstyle ':completion:*:*:(ssh|scp|sftp|rsync):*' users
"""


# ---- ssh config -----------------------------------------------------------

def split_line(line):
    """Split a config line into (lowercase keyword, arguments)."""
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    i = 0
    while i < len(line) and not line[i].isspace() and line[i] != "=":
        i += 1
    key, rest = line[:i].lower(), line[i:].lstrip()
    if rest.startswith("="):
        rest = rest[1:].lstrip()
    try:
        args = shlex.split(rest, comments=True)
    except ValueError:
        args = rest.split()
    return (key, args) if args else None


def read_blocks(path, base=None, seen=()):
    """Return [(host patterns, {key: value})] in file order."""
    path = os.path.realpath(os.path.expanduser(path))
    base = base or os.path.expanduser("~/.ssh")
    if path in seen:
        return []
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except OSError:
        return []
    patterns, opts = ["*"], {}
    blocks = [(patterns, opts)]
    for line in lines:
        parsed = split_line(line)
        if not parsed:
            continue
        key, args = parsed
        if key == "host":
            patterns, opts = args, {}
            blocks.append((patterns, opts))
        elif key == "match":
            # Match conditions are not evaluated; their options are not shown.
            patterns, opts = [], {}
        elif key == "include":
            for arg in args:
                target = os.path.expanduser(arg)
                if not os.path.isabs(target):
                    target = os.path.join(base, target)
                for name in sorted(glob.glob(target)):
                    blocks += read_blocks(name, base, seen + (path,))
            # Keep options after an Include in a later block to preserve order.
            opts = {}
            if patterns:
                blocks.append((patterns, opts))
        else:
            opts.setdefault(key, args[0])
    return blocks


def matches(alias, patterns):
    hit = False
    for p in patterns:
        if p.startswith("!"):
            if fnmatch.fnmatchcase(alias, p[1:]):
                return False
        elif fnmatch.fnmatchcase(alias, p):
            hit = True
    return hit


def load_hosts(path):
    blocks = read_blocks(path)
    hosts, seen = [], set()
    for patterns, _ in blocks:
        for alias in patterns:
            if alias in seen or any(c in alias for c in "*?!"):
                continue
            seen.add(alias)
            merged = {}
            for pats, opts in blocks:
                if matches(alias, pats):
                    for k, v in opts.items():
                        merged.setdefault(k, v)
            hosts.append({
                "alias": alias,
                "hostname": merged.get("hostname", alias).replace("%h", alias),
                "user": merged.get("user", ""),
                "port": merged.get("port", "22"),
            })
    return hosts


def address(host):
    text = host["hostname"]
    if host["user"]:
        text = host["user"] + "@" + text
    if host["port"] != "22":
        text += ":" + host["port"]
    return text


# ---- notes ----------------------------------------------------------------

def store_path():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "sshnote", "notes.json")


class Store:
    def __init__(self, path):
        self.path = path
        self.data = {}
        try:
            with open(path, encoding="utf-8") as f:
                self.data = json.load(f)
        except FileNotFoundError:
            pass
        if not isinstance(self.data, dict) or not all(
                isinstance(v, dict) for v in self.data.values()):
            raise ValueError("unexpected format")

    def note(self, alias):
        return str(self.data.get(alias, {}).get("note", ""))

    def last(self, alias):
        value = self.data.get(alias, {}).get("last", 0)
        return value if isinstance(value, (int, float)) else 0

    def set(self, alias, key, value):
        entry = self.data.setdefault(alias, {})
        if value:
            entry[key] = value
        else:
            entry.pop(key, None)
        if not entry:
            del self.data[alias]
        self.save()

    def save(self):
        folder = os.path.dirname(self.path)
        os.makedirs(folder, mode=0o700, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=folder)  # created with mode 0600
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
                f.write("\n")
            os.replace(tmp, self.path)
        except BaseException:
            os.unlink(tmp)
            raise


# ---- turning completion on and off ----------------------------------------

BLOCK = """# >>> sshnote completion >>>
(( $+commands[sshnote] )) && eval "$(sshnote init zsh)"
# <<< sshnote completion <<<
"""
BLOCK_RE = re.compile(r"\n?^# >>> sshnote completion >>>\n.*?^# <<< sshnote completion <<<\n?",
                      re.M | re.S)
MANUAL_RE = re.compile(r"""^[ \t]*eval "\$\(sshnote init zsh\)"[ \t]*(?:\n|\Z)""", re.M)


def zshrc_path():
    return os.path.join(os.environ.get("ZDOTDIR") or os.path.expanduser("~"), ".zshrc")


def setup_lines(body):
    """Line numbers of active sshnote setup in a .zshrc."""
    return [i for i, line in enumerate(body.split("\n"), 1)
            if "sshnote init zsh" in line and not line.lstrip().startswith("#")]


def rewrite(path, new):
    """Replace a file, keeping its mode, any symlink to it, and a backup."""
    real = os.path.realpath(path)
    backup = None
    if os.path.exists(real):
        backup = path + ".sshnote-backup"
        shutil.copy2(real, backup)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(real))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
            f.write(new)
        if backup:
            shutil.copymode(real, tmp)
        else:
            os.chmod(tmp, 0o644)
        os.replace(tmp, real)
    except BaseException:
        os.unlink(tmp)
        raise
    return backup


def completion(action, text):
    path = zshrc_path()
    try:
        with open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
            body = f.read()
    except FileNotFoundError:
        body = ""
    enabled = bool(setup_lines(body))
    if action == "status" or enabled == (action == "on"):
        print(text["comp_already_on" if enabled else "comp_already_off"].format(path))
        return
    if action == "on":
        if not shutil.which("zsh"):
            sys.exit(text["comp_no_zsh"])
        gap = "" if not body else "\n" if body.endswith("\n") else "\n\n"
        new = body + gap + BLOCK
    else:
        new = MANUAL_RE.sub("", BLOCK_RE.sub("", body))
    if new != body:
        backup = rewrite(path, new)
        if backup:
            print(text["comp_backup"].format(backup))
    left = setup_lines(new) if action == "off" else []
    if left:
        sys.exit(text["comp_manual"].format(path, ", ".join(map(str, left))))
    print(text["comp_" + action].format(path))
    print(text["comp_restart"])


# ---- text helpers ---------------------------------------------------------

def clean(text):
    """Drop control characters so they cannot disturb the terminal."""
    return "".join(c for c in text if unicodedata.category(c) not in ("Cc", "Cf"))


def char_width(c):
    if unicodedata.combining(c):
        return 0
    return 2 if unicodedata.east_asian_width(c) in "WF" else 1


def width(text):
    return sum(map(char_width, text))


def fit(text, size):
    """Pad or cut to exactly size columns, counting wide characters."""
    text = clean(text)
    if width(text) > size:
        out = ""
        for c in text:
            if width(out) + char_width(c) > size - 1:
                break
            out += c
        text = out + "…" if size > 0 else ""
    return text + " " * (size - width(text))


def normalize(text):
    return unicodedata.normalize("NFKC", text).casefold()


def search(hosts, store, query):
    words = normalize(query).split()
    found = []
    for h in hosts:
        target = normalize(" ".join((h["alias"], address(h), store.note(h["alias"]))))
        if all(w in target for w in words):
            found.append(h)
    return found


def ago(stamp, text):
    if not stamp:
        return text["never"]
    then, now = time.localtime(stamp), time.localtime()
    noon = lambda t: time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 12, 0, 0, 0, 0, -1))
    days = round((noon(now) - noon(then)) / 86400)
    return text["today"] if days <= 0 else text["days"].format(days)


# ---- host list screen -----------------------------------------------------

class App:
    def __init__(self, screen, hosts, store, text):
        self.screen, self.hosts, self.store, self.text = screen, hosts, store, text
        self.query = ""
        self.searching = False  # while searching, k and l are plain text
        self.index = 0
        self.top = 0
        self.edit = None  # text being edited, or None
        self.message = ""

    def put(self, y, x, line, attr=0):
        rows, cols = self.screen.getmaxyx()
        if 0 <= y < rows and x < cols - 1:
            try:
                self.screen.addstr(y, x, fit(line, cols - 1 - x), attr)
            except curses.error:
                pass

    def draw(self, found):
        t = self.text
        self.screen.erase()
        rows, cols = self.screen.getmaxyx()
        self.put(0, 1, "{}  {}/{}".format(t["title"], len(found), len(self.hosts)), curses.A_BOLD)
        prompt = t["search"] + ": "
        self.put(1, 1, prompt + (self.query if self.searching else t["search_hint"]),
                 0 if self.searching else curses.A_DIM)

        body = max(1, rows - 9)
        self.top = min(max(self.top, self.index - body + 1), self.index)
        name_w = min(24, max([width(h["alias"]) for h in self.hosts]) + 2)
        addr_w = min(34, max([width(address(h)) for h in self.hosts]) + 2)
        if not found:
            self.put(3, 3, t["none"])
        for row, h in enumerate(found[self.top:self.top + body]):
            chosen = self.top + row == self.index
            note = self.store.note(h["alias"])
            line = (("> " if chosen else "  ") + fit(h["alias"], name_w)
                    + fit(address(h), addr_w) + (note or t["no_note"]))
            self.put(3 + row, 1, line, curses.A_REVERSE if chosen else 0)

        cursor = (1, 1 + width(prompt + self.query))
        if found:
            h = found[self.index]
            y = rows - 5
            if self.edit is None:
                same = [o["alias"] for o in self.hosts
                        if o is not h and o["hostname"] == h["hostname"]]
                info = "{}: {}   {}: {}".format(
                    t["dest"], address(h), t["last"], ago(self.store.last(h["alias"]), t))
                self.put(y, 1, info)
                self.put(y + 1, 1, "{}: {}".format(
                    t["note"], self.store.note(h["alias"]) or t["no_note"]))
                if same:
                    self.put(y + 2, 1, "{}: {}".format(t["same"], ", ".join(same)))
            else:
                self.put(y, 1, t["edit"].format(h["alias"]), curses.A_BOLD)
                shown = self.edit
                while width(shown) > cols - 6:  # show the tail of a long note
                    shown = shown[1:]
                self.put(y + 1, 1, "> " + shown)
                cursor = (y + 1, 3 + width(shown))
        keys = t["edit_keys"] if self.edit is not None else t[
            "search_keys" if self.searching else "keys"]
        self.put(rows - 1, 1, self.message or keys, curses.A_BOLD)
        try:
            self.screen.move(min(cursor[0], rows - 1), min(cursor[1], cols - 1))
        except curses.error:
            pass
        self.screen.refresh()

    def read_key(self):
        key = self.screen.get_wch()
        if key != "\x1b":
            return key
        # Tell a lone Esc from sequences curses did not decode (ESC [ B etc.)
        rest = ""
        self.screen.nodelay(True)
        try:
            while len(rest) < 16:
                c = self.screen.get_wch()
                if not isinstance(c, str):
                    break
                rest += c
                if rest not in ("[", "O") and (c.isalpha() or c == "~"):
                    break
        except curses.error:
            pass
        finally:
            self.screen.nodelay(False)
        if not rest:
            return key
        return {"[A": curses.KEY_UP, "[B": curses.KEY_DOWN,
                "OA": curses.KEY_UP, "OB": curses.KEY_DOWN}.get(rest)

    def run(self):
        """Return the chosen alias, or None to quit."""
        self.screen.keypad(True)
        while True:
            found = search(self.hosts, self.store, self.query)
            self.index = max(0, min(self.index, len(found) - 1))
            self.draw(found)
            try:
                key = self.read_key()
            except KeyboardInterrupt:
                return None
            except curses.error:
                continue
            self.message = ""
            current = found[self.index]["alias"] if found else None
            enter = key in ("\n", "\r", curses.KEY_ENTER)
            back = key in ("\x7f", "\b", curses.KEY_BACKSPACE)
            typed = isinstance(key, str) and clean(key) == key

            if self.edit is not None:
                if enter:
                    self.store.set(current, "note", self.edit.strip())
                    self.edit, self.message = None, self.text["saved"]
                    # Keep the edited host selected even if it no longer matches.
                    names = [h["alias"] for h in search(self.hosts, self.store, self.query)]
                    if current not in names:
                        self.query, self.searching = "", False
                        names = [h["alias"] for h in self.hosts]
                    self.index = names.index(current)
                elif key == "\x1b":
                    self.edit = None
                elif back:
                    self.edit = self.edit[:-1]
                elif typed:
                    self.edit += key
            elif enter:
                if current:
                    return current
            elif key == "\t":
                if current:
                    self.edit = self.store.note(current)
            elif key == "\x1b":
                if not self.searching:
                    return None
                self.query, self.searching, self.index = "", False, 0
            elif key == curses.KEY_UP:
                self.index -= 1
            elif key == curses.KEY_DOWN:
                self.index += 1
            elif key == curses.KEY_PPAGE:
                self.index -= 10
            elif key == curses.KEY_NPAGE:
                self.index += 10
            elif not self.searching:
                if key == "k":
                    self.index -= 1
                elif key in ("l", "j"):  # j as in vim
                    self.index += 1
                elif key == "/":
                    self.searching = True
                elif key == "q":
                    return None
            elif back:
                self.query, self.index = self.query[:-1], 0
            elif typed:
                self.query, self.index = self.query + key, 0


# ---- command line ---------------------------------------------------------

def connect(alias, args, store, text):
    store.set(alias, "last", int(time.time()))
    print(text["connecting"].format(clean(alias)), flush=True)
    command = ["ssh"] + (["-F", args.config] if args.config else []) + ["--", alias]
    try:
        os.execvp("ssh", command)
    except OSError as e:
        sys.exit(text["no_ssh"].format(e))


def detect_language():
    """SSHNOTE_LANG, then the locale, then the macOS system language."""
    env = os.environ
    forced = env.get("SSHNOTE_LANG", "")
    if forced in TEXT:
        return forced
    name = env.get("LC_ALL") or env.get("LC_MESSAGES") or env.get("LANG") or ""
    if name.startswith("ja"):
        return "ja"
    if sys.platform == "darwin" and not env.get("LC_ALL"):
        # Terminals on macOS often set LANG=en_US regardless of the system language.
        try:
            out = subprocess.run(["defaults", "read", "-g", "AppleLanguages"],
                                 capture_output=True, text=True, timeout=2).stdout
        except (OSError, subprocess.SubprocessError):
            out = ""
        if out.strip("( \n\"").startswith("ja"):
            return "ja"
    return "en"


def build_parser(text):
    parser = argparse.ArgumentParser(prog="sshnote", description=text["h_app"])
    parser.add_argument("--config", metavar="PATH", help=text["h_config"])
    parser.add_argument("--lang", choices=sorted(TEXT), help=text["h_lang"])
    parser.add_argument("--version", action="version", version="sshnote " + __version__)
    sub = parser.add_subparsers(dest="command", metavar="{list,note,completion,init}")
    sub.add_parser("list", help=text["h_list"])
    p = sub.add_parser("note", help=text["h_note"])
    p.add_argument("host")
    p.add_argument("text")
    p = sub.add_parser("completion", help=text["h_comp"])
    p.add_argument("action", choices=["on", "off", "status"])
    p = sub.add_parser("init", help=text["h_init"])
    p.add_argument("shell", choices=["zsh"])
    sub.add_parser("candidates")  # used by the completion function
    return parser


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    lang = "en" if "candidates" in argv or "init" in argv else detect_language()
    args = build_parser(TEXT[lang]).parse_args(argv)
    text = TEXT[args.lang or lang]
    if args.command == "init":
        print(ZSH_INIT.strip())
        return
    if args.command == "completion":
        try:
            completion(args.action, text)
        except OSError as e:
            sys.exit(text["comp_failed"].format(e))
        return

    config = args.config or "~/.ssh/config"
    hosts = load_hosts(config)
    if not hosts:
        sys.exit(text["no_hosts"].format(config))
    path = store_path()
    try:
        store = Store(path)
    except (OSError, ValueError):
        sys.exit(text["bad_store"].format(path))

    if args.command in ("list", "candidates"):
        name_w = max(width(h["alias"]) for h in hosts) + 2
        addr_w = max(width(address(h)) for h in hosts) + 2
        for h in hosts:
            line = (fit(h["alias"], name_w) + fit(address(h), addr_w)
                    + clean(store.note(h["alias"]))).rstrip()
            print(h["alias"] + "\t" + line if args.command == "candidates" else line)
        return
    if args.command == "note":
        if args.host not in [h["alias"] for h in hosts]:
            sys.exit(text["unknown"].format(args.host))
        store.set(args.host, "note", clean(args.text).strip())
        print(text["saved"])
        return

    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit(text["no_tty"])
    locale.setlocale(locale.LC_ALL, "")
    curses.set_escdelay(25)
    alias = curses.wrapper(lambda screen: App(screen, hosts, store, text).run())
    if alias:
        connect(alias, args, store, text)


if __name__ == "__main__":
    main()
