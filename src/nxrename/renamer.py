"""Plan, apply and undo renames. Nothing is ever overwritten."""
import json
import os
import time
from pathlib import Path

from . import config
from .metadata import READ_ERRORS, guess_from_filename, identify, read_control_name
from .naming import build_name, main_item, name_from_file
from .output import show_rename, show_skip


def find_files(folder, recursive=False):
    paths = folder.rglob("*") if recursive else folder.iterdir()
    return sorted(p for p in paths if p.suffix.lower() in config.EXTS and p.is_file())


def taken(target, source):
    """True if `target` is some other file (case-only renames are fine)."""
    return target.exists() and not os.path.samefile(target, source)


def rename(source, target):
    if taken(target, source):
        raise FileExistsError(f"{target.name} already exists")
    if source.name.casefold() == target.name.casefold():  # NTFS case-only change
        temp = source.with_name(source.name + ".renaming")
        if temp.exists():
            raise FileExistsError(f"{temp.name} already exists")
        source.rename(temp)
        try:
            temp.rename(target)
        except OSError:
            temp.rename(source)  # never leave a file under the temporary name
            raise
    else:
        source.rename(target)


def add_name_from_file(path, items, db, nstool, keys):
    """For games TitleDB lacks (retail-only editions, very new releases)."""
    main = main_item(items)
    if main["type"] == "DLC" or main.get("name") or db.get(main["app"]) or db.get(main["id"]):
        return
    try:
        name = read_control_name(path, nstool, keys, main)
    except READ_ERRORS:
        return  # building the name will report what is missing
    if name:
        main["name"] = name


def size_text(path):
    return f"{path.stat().st_size / 1048576:,.1f} MB"


def duplicate_message(path, other, deduped):
    if deduped:  # identical copies were already set aside, so these really differ
        verdict = "contents differ, both kept"
    elif path.stat().st_size == other.stat().st_size:
        verdict = "same size: add --dedupe to compare contents"
    else:
        verdict = "sizes differ, so not identical"
    return (f"same Title ID and version as {other.name}\n     "
            f"this file {size_text(path)}, that one {size_text(other)}: {verdict}")


def make_plan(files, db, nstool, keys, filename_fallback=False, deduped=False, doomed=()):
    """Print each decision. Return (renames, already_correct, skipped)."""
    plan, claimed, skipped, same = [], {}, 0, 0
    footnote = False
    for path in files:
        warning = ""
        try:
            try:
                items = identify(path, nstool, keys)
            except READ_ERRORS:
                if not filename_fallback:
                    raise
                items = guess_from_filename(path)
                warning = "UNVERIFIED: ID and version taken from the filename"
            add_name_from_file(path, items, db, nstool, keys)
            target = path.with_name(build_name(items, db, path.suffix))
            key = str(target).casefold()
            if key in claimed:
                raise ValueError(duplicate_message(path, claimed[key], deduped))
            if target not in doomed and taken(target, path):
                raise ValueError(duplicate_message(path, target, deduped))
            claimed[key] = path
        except READ_ERRORS as e:
            skipped += 1
            show_skip(path.name, e)
            continue
        if target.name == path.name:
            same += 1
        else:
            plan.append((path, target))
            from_file = name_from_file(items, db)
            footnote = footnote or from_file
            show_rename(path.name, target.name, from_file, warning)
    if footnote:
        print("* not in TitleDB: name taken from the file itself")
    return plan, same, skipped


def apply_plan(plan, folder, extras=()):
    """Delete identical copies, then rename, logging each step.

    Return (log_path, deleted, renamed, failed).
    """
    log = folder / f"rename-log-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
    deleted = done = failed = 0
    with open(log, "a", encoding="utf-8") as out:
        for extra, keep in extras:
            try:
                if not keep.is_file():
                    raise OSError(f"{keep.name} is gone, keeping this one")
                extra.unlink()
            except OSError as e:
                failed += 1
                print(f"FAILED  {extra.name}: {e}")
                continue
            out.write(json.dumps({"deleted": os.path.abspath(extra),
                                  "identical_to": os.path.abspath(keep)}) + "\n")
            out.flush()
            deleted += 1
        for source, target in plan:
            try:
                rename(source, target)
            except OSError as e:
                failed += 1
                print(f"FAILED  {source.name}: {e}")
                continue
            # not resolve(): for a symlink that would log the file it points to
            out.write(json.dumps([os.path.abspath(source), os.path.abspath(target)]) + "\n")
            out.flush()
            done += 1
    return log, deleted, done, failed


def undo(log):
    try:
        lines = Path(log).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as e:
        print(f"Cannot read the log: {e}")
        return 1
    failed = 0
    for number, line in reversed(list(enumerate(lines, 1))):
        try:
            entry = json.loads(line)
            if not isinstance(entry, dict):
                old, new = map(Path, entry)
        except (ValueError, TypeError):
            failed += 1
            print(f"FAILED    line {number} of the log is damaged, skipped")
            continue
        if isinstance(entry, dict):
            print(f"deleted, cannot restore: {Path(entry['deleted']).name} "
                  f"(identical to {Path(entry['identical_to']).name})")
            continue
        try:
            rename(new, old)
            print(f"restored  {old.name}")
        except OSError as e:
            failed += 1
            print(f"FAILED    {new.name}: {e}")
    return 1 if failed else 0
