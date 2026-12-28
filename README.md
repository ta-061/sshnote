# sshnote

[![test](https://github.com/ta-061/sshnote/actions/workflows/test.yml/badge.svg)](https://github.com/ta-061/sshnote/actions/workflows/test.yml)
[![release](https://img.shields.io/github/v/release/ta-061/sshnote)](https://github.com/ta-061/sshnote/releases)
[![license](https://img.shields.io/github/license/ta-061/sshnote)](https://github.com/ta-061/sshnote/blob/main/LICENSE)

**Remember what each SSH host is for.** English | [日本語](https://github.com/ta-061/sshnote/blob/main/README.ja.md)

sshnote lists the hosts in your `~/.ssh/config` next to notes you write yourself, and connects to the one you pick.

![Demo: notes in Tab completion, then finding a host by its note and connecting](https://raw.githubusercontent.com/ta-061/sshnote/main/docs/images/demo.gif)

- **Your SSH config is never modified.** Notes are kept in a separate file.
- **Search by note.** Type `gpu` or `backup` instead of recalling a host name.
- **Notes in Tab completion.** `ssh <Tab>` shows them too (zsh).
- **Spots shared addresses.** Aliases that point to the same address are listed together.
- **No dependencies.** One Python file, standard library only. English and Japanese interface.

## Requirements

| | |
|---|---|
| OS | macOS or Linux |
| Python | 3.9 or later |
| SSH | OpenSSH client (`ssh`) |
| Shell | Any. Tab completion needs zsh |

Native Windows is not supported.

## Install

### Homebrew (macOS, Linux)

```sh
brew tap ta-061/sshnote https://github.com/ta-061/sshnote
brew install ta-061/sshnote/sshnote
```

### uv

```sh
uv tool install sshnote
```

### pipx

```sh
pipx install sshnote
```

Inside a virtual environment, `pip install sshnote` works too.

### npm

```sh
npm install -g sshnote
```

sshnote is written in Python, so Python 3.9 or later is still required.

### Single file

```sh
mkdir -p ~/.local/bin
curl -fsSL https://raw.githubusercontent.com/ta-061/sshnote/v0.1.4/sshnote.py -o ~/.local/bin/sshnote
chmod +x ~/.local/bin/sshnote
```

Make sure `~/.local/bin` is in your `PATH`.

### From source

```sh
git clone https://github.com/ta-061/sshnote.git
cd sshnote
./sshnote.py
```

## Usage

Run `sshnote` to open the list.

| Key | Action |
|---|---|
| `k` / `l` | Move up / down (`j` and the arrow keys work too) |
| `Enter` | Connect |
| `Tab` | Write a note |
| `/` | Search names, notes and addresses |
| `Esc` | Leave search, or quit |
| `q` | Quit |

While searching, letters go into the search box, so move with the arrow keys.

![Editing a note](https://raw.githubusercontent.com/ta-061/sshnote/main/docs/images/edit.png)

You can also work from the command line:

```sh
sshnote list                              # print hosts and notes
sshnote note gpu "Lab GPU box"            # set a note ("" deletes it)
sshnote --config ./other_config           # use another ssh config
```

## Tab completion (zsh)

Turn it on with one command, then open a new terminal:

```sh
sshnote completion on
```

Type `ssh ` and press `Tab` to see your hosts. Press `Tab` again to choose one with the arrow keys. It also works for `scp`, `sftp` and `rsync`.

![Tab completion with notes](https://raw.githubusercontent.com/ta-061/sshnote/main/docs/images/completion.png)

| Command | Action |
|---|---|
| `sshnote completion on` | Turn it on |
| `sshnote completion off` | Turn it off |
| `sshnote completion status` | Show whether it is on |

It is off until you turn it on. `on` adds a short marked block to the end of your `.zshrc`, and `off` removes it. The previous version of the file is saved as `.zshrc.sshnote-backup`.

To manage `.zshrc` yourself, add this line at the end instead:

```sh
eval "$(sshnote init zsh)"
```

### Working with other completion tools

- sshnote replaces only the list of host names. Options such as `-i` and `-p` still use the standard zsh completion.
- If sshnote has nothing to offer, the standard host list is used.
- Plugins that also change `Tab` for `ssh`, such as zsh-ssh, may conflict. Use one or the other.
- If you use a framework such as Oh My Zsh, keep the sshnote setup after it.
- If zsh completion is not enabled yet, sshnote enables it.

## Language

The interface follows your locale, or your system language on macOS. To choose it yourself, set `SSHNOTE_LANG=en` or `SSHNOTE_LANG=ja`, or pass `--lang`.

## Where notes are stored

Notes and last-used dates are in `~/.config/sshnote/notes.json` (or under `$XDG_CONFIG_HOME`), readable only by you. The file is **not encrypted**, so do not put passwords in it.

sshnote makes no network connections itself. It only starts `ssh`.

## Limitations

- Options inside `Match` blocks are not shown in the list. `ssh` still applies them when you connect.
- "Last used" only counts connections started from the sshnote list.

## Development

```sh
python3 -m unittest discover tests
```

The tests drive the real interface in a pseudo-terminal with a fake `ssh`. Bug reports and pull requests are welcome.

## License

[MIT](https://github.com/ta-061/sshnote/blob/main/LICENSE)
