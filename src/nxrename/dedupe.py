"""Find byte-identical files. Deleting happens later, and only with --apply."""
import hashlib
import os
import re
from collections import defaultdict

from .naming import DISPLAY_VERSION

EXTRA = r"(UPD v\d+|\d+ (BASE|UPD|DLC))"  # one entry of a [+UPD v65536, 2 DLC] tag
CANONICAL = re.compile(rf" \[[0-9A-F]{{16}}\](\[{DISPLAY_VERSION}\])?"
                       r"\[(BASE|UPD|DLC)\]\[v\d+\]"
                       rf"(\[\+{EXTRA}(, {EXTRA})*\])?\.\w+$")


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(4 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def keep_order(path):
    """Keep the copy that is already well named, then the least nested one."""
    return (not CANONICAL.search(path.name), len(path.parts), len(path.name), str(path))


def find_identical(files):
    """Return [(extra_copy, kept_file)]. Only same-size files are hashed."""
    by_size = defaultdict(list)
    for path in files:
        if not path.is_symlink():  # a link is not a second copy of the data
            by_size[path.stat().st_size].append(path)

    extras = []
    for group in by_size.values():
        if len(group) < 2:
            continue
        by_hash = defaultdict(list)
        for path in group:
            print(f"Hashing {path.name}", flush=True)
            try:
                by_hash[sha256(path)].append(path)
            except OSError as e:
                print(f"SKIP  {path.name}\n      {e}")
        for same in by_hash.values():
            keep, *others = sorted(same, key=keep_order)
            extras += [(p, keep) for p in others if not os.path.samefile(p, keep)]
    return extras
