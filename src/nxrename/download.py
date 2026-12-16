"""Download a file without ever leaving a half-written result behind."""
import hashlib
import shutil
import sys
import urllib.request
from pathlib import Path


def fetch(url, dest, sha256=None):
    print(f"Downloading {url}", file=sys.stderr)
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    try:
        with urllib.request.urlopen(url, timeout=120) as response, open(part, "wb") as out:
            shutil.copyfileobj(response, out, 1 << 20)
        if sha256 and hashlib.sha256(part.read_bytes()).hexdigest() != sha256:
            raise ValueError(f"checksum mismatch for {url}, file discarded")
        part.replace(dest)
    finally:
        part.unlink(missing_ok=True)
    return dest
