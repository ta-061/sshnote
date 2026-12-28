# sshnote

[![test](https://github.com/ta-061/sshnote/actions/workflows/test.yml/badge.svg)](https://github.com/ta-061/sshnote/actions/workflows/test.yml)
[![release](https://img.shields.io/github/v/release/ta-061/sshnote)](https://github.com/ta-061/sshnote/releases)
[![license](https://img.shields.io/github/license/ta-061/sshnote)](https://github.com/ta-061/sshnote/blob/main/LICENSE)

**「この SSH 接続先、何だっけ？」をなくすツールです。** [English](https://github.com/ta-061/sshnote/blob/main/README.md) | 日本語

`~/.ssh/config` の接続先を、自分で書いたメモと並べて表示し、選んで接続できます。

![デモ：Tab 補完でのメモ表示と、メモで検索して接続する様子](https://raw.githubusercontent.com/ta-061/sshnote/main/docs/images/demo-ja.gif)

- **SSH の設定を書き換えません。** メモは別のファイルに保存します。
- **メモで検索できます。** 接続先の名前を忘れても、「研究室」や「バックアップ」で探せます。
- **Tab 補完にもメモが出ます。** `ssh ` のあとに `Tab` を押すだけです（zsh）。
- **同じ接続先に気づけます。** 同じアドレスを指す名前をまとめて表示します。
- **追加のライブラリは不要です。** Python ファイル1つで動き、画面は日本語と英語に対応しています。

## 動作環境

| | |
|---|---|
| OS | macOS / Linux |
| Python | 3.9 以上 |
| SSH | OpenSSH クライアント（`ssh`） |
| シェル | 何でも可。Tab 補完は zsh のみ |

Windows では直接動きません。

## インストール

### Homebrew（macOS / Linux）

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

仮想環境の中なら `pip install sshnote` でも入ります。

### npm

```sh
npm install -g sshnote
```

sshnote は Python 製なので、npm で入れる場合も Python 3.9 以上が必要です。

### ファイル1つだけ置く

```sh
mkdir -p ~/.local/bin
curl -fsSL https://raw.githubusercontent.com/ta-061/sshnote/v0.1.4/sshnote.py -o ~/.local/bin/sshnote
chmod +x ~/.local/bin/sshnote
```

`~/.local/bin` が `PATH` に入っている必要があります。

### ソースから使う

```sh
git clone https://github.com/ta-061/sshnote.git
cd sshnote
./sshnote.py
```

## 使い方

`sshnote` で一覧を開きます。

| キー | 動作 |
|---|---|
| `k` / `l` | 上 / 下に動く（`j` や矢印キーも可） |
| `Enter` | 接続する |
| `Tab` | メモを書く |
| `/` | 名前・メモ・アドレスで検索する |
| `Esc` | 検索をやめる / 終了する |
| `q` | 終了する |

検索中は文字がそのまま入力されるので、矢印キーで動いてください。

![メモの編集](https://raw.githubusercontent.com/ta-061/sshnote/main/docs/images/edit-ja.png)

コマンドだけでも使えます。

```sh
sshnote list                              # 一覧を文字で表示
sshnote note gpu "研究室のGPUサーバー"      # メモを書く（"" で削除）
sshnote --config ./other_config           # 別の ssh config を使う
```

## Tab 補完（zsh）

次のコマンドで有効にして、新しいターミナルを開きます。

```sh
sshnote completion on
```

`ssh ` と打って `Tab` を押すと接続先が出ます。もう一度 `Tab` を押すと矢印キーで選べます。`scp`、`sftp`、`rsync` でも使えます。

![メモ付きの Tab 補完](https://raw.githubusercontent.com/ta-061/sshnote/main/docs/images/completion-ja.png)

| コマンド | 動作 |
|---|---|
| `sshnote completion on` | 有効にする |
| `sshnote completion off` | 無効にする |
| `sshnote completion status` | 有効かどうかを表示する |

最初は無効です。`on` は `.zshrc` の最後に目印付きの短い設定を足し、`off` はそれを取り除きます。変更前のファイルは `.zshrc.sshnote-backup` に残ります。

`.zshrc` を自分で管理したい場合は、代わりに次の1行を最後に足してください。

```sh
eval "$(sshnote init zsh)"
```

### ほかの補完ツールとの関係

- 差し替えるのは接続先の候補だけです。`-i` や `-p` などのオプションは、zsh 標準の補完がそのまま働きます。
- sshnote が候補を出せないときは、標準の候補に戻ります。
- zsh-ssh のように `ssh` の `Tab` を変えるプラグインとは、競合することがあります。どちらか一方を使ってください。
- Oh My Zsh などを使っている場合は、sshnote の設定をそれより後に置いてください。
- zsh の補完機能が無効だった場合は、sshnote が有効にします。

## 表示言語

ロケールに合わせて切り替わります。macOS ではシステムの言語も見ます。自分で決めるときは、環境変数 `SSHNOTE_LANG` に `ja` か `en` を設定するか、`--lang` を付けてください。

## メモの保存場所

メモと最終接続日は `~/.config/sshnote/notes.json`（`$XDG_CONFIG_HOME` があればその下）に、自分だけが読める権限で保存します。**暗号化はしない**ので、パスワードは書かないでください。

sshnote 自身は通信しません。`ssh` を起動するだけです。

## 制限

- `Match` ブロック内の設定は一覧に反映されません。接続時は `ssh` が通常どおり適用します。
- 最終接続に記録されるのは、sshnote の一覧から始めた接続だけです。

## 開発

```sh
python3 -m unittest discover tests
```

テストは、偽の `ssh` を使って実際の画面を擬似端末で操作します。不具合の報告やプルリクエストを歓迎します。

## ライセンス

[MIT](https://github.com/ta-061/sshnote/blob/main/LICENSE)
