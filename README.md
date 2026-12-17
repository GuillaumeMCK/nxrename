# nxrename

Renames `nsp`, `nsz`, `xci`, `xcz` and `nup` files to

    Game Name [TITLEID][BASE|UPD|DLC][vN].ext

When one file also contains updates or DLC, a last tag lists them:
`[BASE][v0][+UPD v327680, 2 DLC]` is the game plus update v327680 and two DLCs.

Title ID, type and version come from the metadata inside each file. Names come
from TitleDB.

[`nup`](https://github.com/a55uka/nup) files are unencrypted, so they need neither
`prod.keys` nor `nstool`. If TitleDB lacks a title, the name stored in the `nup`
is used and the line is marked as such. If a `nup` stores the version shown to
players, it follows the Title ID: `[TITLEID][1.1.10][BASE][v0]`.

The same applies to other formats: retail-only editions and very new games that
TitleDB lacks are named from the title stored inside the file.

## Start

Install [uv](https://docs.astral.sh/uv/) if you don't have it:

    curl -LsSf https://astral.sh/uv/install.sh | sh

Copy the keys dumped from your own console to `~/.switch/prod.keys`, then:

    uv run nxrename --setup     # download nstool and TitleDB, check keys
    uv run nxrename /path/to/roms           # dry run
    uv run nxrename /path/to/roms --apply   # rename

The dry run shows each old and new name, with removed parts in red and added parts
in green. Set `NO_COLOR=1` to turn colours off.

`--setup` is optional: a normal run downloads anything missing.
`prod.keys` is never downloaded.

## Which folder is scanned

1. the path you pass on the command line
2. otherwise `$NXRENAME_DIR`
3. otherwise the current folder

To run it from anywhere, install it once from the project folder:

    uv tool install .
    cd /path/to/roms && nxrename

To set a permanent folder:

    echo 'export NXRENAME_DIR="/path/to/roms"' >> ~/.bashrc

`prod.keys` works the same way: `-k`, then `$NXRENAME_KEYS`, then
`~/.switch/prod.keys`.

## Options

| Option | Effect |
| --- | --- |
| `FOLDER` | folder to scan |
| `-r` | include subfolders |
| `--dedupe` | delete byte-identical copies (see below) |
| `-k FILE` | other location for `prod.keys` |
| `--update-db` | refresh TitleDB (do this for new releases) |
| `--nstool FILE` | use your own `nstool` |
| `--filename-fallback` | for unreadable files, trust the ID and version in the name (bundles are skipped) |
| `--undo LOG` | reverse an `--apply` run |

The exit code is 1 when a rename, deletion or undo step fails. Skipped files do
not count as failures.

Downloads are cached in `~/.cache/nxrename`
(override with `NXRENAME_CACHE`).

The `nstool` version is pinned with SHA-256 checksums in
`src/nxrename/config.py`. Prebuilt downloads: Linux x86-64, macOS
(Intel and Apple Silicon), Windows x86-64.

## Identical files

`--dedupe` compares SHA-256 hashes and lists what it would delete. Add `--apply`
to delete. One copy is always kept, preferably the one already well named.

**Deletion is permanent** (no Recycle Bin, and `--undo` cannot bring files back).
Files with the same Title ID but different contents are never deleted.

## Tests

    uv run pytest

## Layout

    src/nxrename/
      cli.py          command line
      config.py       paths, URLs, checksums
      download.py     safe downloads
      tools.py        nstool lookup and install
      containers.py   nsp/xci file tables
      metadata.py     Title ID, type, version
      nup.py          .nup reader
      titleid.py      how game, update and DLC IDs relate
      titledb.py      official names
      naming.py       filename format
      renamer.py      plan, apply, undo
      output.py       old/new comparison
      dedupe.py       identical files
