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
        if self.refresh or not small.exists():
            full = fetch(config.TITLEDB_URL.format(region), config.CACHE / f"{region}.json")
            try:
                with open(full, encoding="utf-8") as f:
                    picked = pick_names(json.load(f).values())
                small.write_text(json.dumps(picked), encoding="utf-8")
            finally:
                full.unlink()
        for tid, name in json.loads(small.read_text(encoding="utf-8")).items():
            self.names.setdefault(tid, name)  # earlier regions win

    def get(self, tid):
        """Look up a name, loading the next region only if this one lacks it."""
        while tid not in self.names and self.pending:
            try:
                self._load()
            except (OSError, ValueError) as e:
                print(f"warning: TitleDB fallback failed: {e}", file=sys.stderr)
        return self.names.get(tid)
