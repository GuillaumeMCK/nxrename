"""Command line entry point."""
import argparse
import sys
import zipfile
from pathlib import Path

from . import config, renamer
from .dedupe import find_identical
from .output import show_plan
from .titledb import TitleDB
from .tools import get_nstool


def parse_args(argv=None):
    ap = argparse.ArgumentParser(prog="nxrename",
                                 description="Rename Switch dumps (dry run by default).")
    ap.add_argument("folder", nargs="?", default=config.DEFAULT_DIR,
                    help="ROM folder (default: $NXRENAME_DIR, else the current folder)")
    ap.add_argument("--setup", action="store_true",
                    help="download nstool and TitleDB, check prod.keys, then exit")
    ap.add_argument("--apply", action="store_true", help="actually rename")
    ap.add_argument("--dedupe", action="store_true",
                    help="delete files whose SHA-256 matches another (needs --apply)")
    ap.add_argument("-r", "--recursive", action="store_true", help="include subfolders")
    ap.add_argument("-k", "--keys", default=config.DEFAULT_KEYS,
                    help="prod.keys (default: $NXRENAME_KEYS, else ~/.switch/prod.keys)")
    ap.add_argument("--nstool", help="use this nstool instead of the downloaded one")
    ap.add_argument("--regions", default=config.DEFAULT_REGIONS,
                    help="TitleDB files, in priority order")
    ap.add_argument("--update-db", action="store_true", help="re-download TitleDB")
    ap.add_argument("--filename-fallback", action="store_true",
                    help="if a file can't be read, trust the ID/version in its name")
    ap.add_argument("--undo", metavar="LOG", help="reverse an earlier --apply")
    return ap.parse_args(argv)


def prepare(args, need_nstool=True):
    """Fetch whatever is missing and return (nstool_path, title_db)."""
    try:
        nstool = get_nstool(args.nstool) if need_nstool else None
        db = TitleDB(args.regions.split(","), args.update_db)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as e:
        sys.exit(f"Setup failed: {e}")
    return nstool, db


def main(argv=None):
    args = parse_args(argv)
    if args.undo:
        return renamer.undo(args.undo)

    folder = Path(args.folder).expanduser().resolve()
    keys = Path(args.keys).expanduser()

    if args.setup:
        nstool, db = prepare(args)
        print(f"nstool     ok  {nstool}")
        print(f"TitleDB    ok  {len(db.names)} titles")
        if keys.is_file():
            print(f"prod.keys  ok  {keys}")
            return 0
        print(f"prod.keys  MISSING: copy the keys dumped from your console to {keys}")
        return 1

    if not folder.is_dir():
        sys.exit(f"Folder not found: {folder}")
    print(f"Scanning {folder}")
    files = renamer.find_files(folder, args.recursive)
    if not files:
        print("No nsp/nsz/xci/xcz/nup files found" + ("" if args.recursive else " (try -r)"))
        return 0

    encrypted = any(p.suffix.lower() != ".nup" for p in files)
    if encrypted and not keys.is_file():
        sys.exit(f"prod.keys not found: {keys} (use -k)")
    nstool, db = prepare(args, need_nstool=encrypted)
    extras = find_identical(files) if args.dedupe else []
    for extra, keep in extras:
        print(f"DELETE  {extra.relative_to(folder)}\n"
              f"        identical to {keep.relative_to(folder)}")
    doomed = {extra for extra, _ in extras}
    namer = renamer.Namer(db, nstool, keys, args.filename_fallback)
    plan, same, skipped = show_plan(renamer.make_plan(
        [f for f in files if f not in doomed], namer, args.dedupe, doomed))

    if args.apply and (plan or extras):
        log, deleted, done, failed = renamer.apply_plan(plan, folder, extras)
        print(f"\nDeleted {deleted}, renamed {done}, already correct {same}, "
              f"skipped {skipped}, failed {failed}.")
        if done:
            print(f'Undo renames with: uv run nxrename --undo "{log}"')
        return 1 if failed else 0
    print(f"\n{len(extras)} to delete, {len(plan)} to rename, "
          f"{same} already correct, {skipped} skipped.")
    if plan or extras:
        print("Dry run: nothing changed. Re-run with --apply.")
    return 0
