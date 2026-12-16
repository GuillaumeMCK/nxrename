"""Title ID -> official name, from a locally cached TitleDB."""
import json
import re
import sys

from . import config
from .download import fetch


def name_rank(name):
    """Several store entries can share an ID; prefer the plain original one."""
    extra = re.search(r"Switch\W*(™\W*)?2 Edition|retail only|\+ .*(Pass|Membership)", name, re.I)
    return (bool(extra), len(name), name)


def pick_names(entries):
    picked = {}
    for e in entries:
        tid, name = (e.get("id") or "").upper(), (e.get("name") or "").strip()
        if tid and name and (tid not in picked or name_rank(name) < name_rank(picked[tid])):
            picked[tid] = name
    return picked


def read_names(path):
    """The cached names, or None when the cache is missing or damaged."""
    try:
        names = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return names if isinstance(names, dict) else None


def download_names(region, dest):
    full = fetch(config.TITLEDB_URL.format(region), config.CACHE / f"{region}.json")
    try:
        with open(full, encoding="utf-8") as f:
            names = pick_names(json.load(f).values())
    finally:
        full.unlink()
    part = dest.with_name(dest.name + ".part")  # an interrupted write must not count
    part.write_text(json.dumps(names), encoding="utf-8")
    part.replace(dest)
    return names


class TitleDB:
    def __init__(self, regions, refresh=False):
        self.pending = list(regions)
        self.refresh = refresh
        self.names = {}
        self._load()

    def _load(self):
        region = self.pending.pop(0)
        # only id -> name is kept: much smaller and faster than the original
        small = config.CACHE / f"{region}.names-v1.json"
        names = None if self.refresh else read_names(small)
        if names is None:
            names = download_names(region, small)
        for tid, name in names.items():
            self.names.setdefault(tid, name)  # earlier regions win

    def get(self, tid):
        """Look up a name, loading the next region only if this one lacks it."""
        while tid not in self.names and self.pending:
            try:
                self._load()
            except (OSError, ValueError) as e:
                print(f"warning: TitleDB fallback failed: {e}", file=sys.stderr)
        return self.names.get(tid)
