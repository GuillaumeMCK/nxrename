"""Work out what a file contains: Title ID, type, version."""
import re
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path

from .containers import list_files, read_at
from .naming import DISPLAY_VERSION
from .nup import read_nup
from .titleid import make_item

TYPES = {0x80: "BASE", 0x81: "UPD", 0x82: "DLC"}
# everything that can go wrong with one bad file without stopping the batch
READ_ERRORS = (OSError, ValueError, struct.error, subprocess.TimeoutExpired)


def parse_cnmt(data):
    title_id, version, kind = struct.unpack_from("<QIB", data, 0)
    app_id = title_id
    if kind in (0x81, 0x82):  # extended header starts with the base game's ID
        app_id = struct.unpack_from("<Q", data, 0x20)[0]
    item = {"id": f"{title_id:016X}", "version": version,
            "type": TYPES.get(kind), "app": f"{app_id:016X}"}
    # content records follow the extended header; type 3 is the Control NCA
    ext_size, count = struct.unpack_from("<HH", data, 0x0E)
    for at in range(0x20 + ext_size, 0x20 + ext_size + count * 0x38, 0x38):
        if at + 0x38 <= len(data) and data[at + 0x36] == 3:
            item["control"] = data[at + 0x20:at + 0x30].hex()
    return item


def extract_nca(nstool, keys, nca, out, tik=None):
    """Decrypt an NCA's files into `out`. Return nstool's first error line."""
    cmd = [nstool, "-t", "nca", "-k", str(keys), "-x", str(out)]
    if tik:
        cmd += ["--tik", str(tik)]
    run = subprocess.run(cmd + [str(nca)], capture_output=True, text=True,
                         errors="replace", timeout=60)
    return next((x.strip() for x in (run.stderr + run.stdout).splitlines()
                 if "error" in x.lower()), "")


def copy_out(f, offset, size, dest):
    if size > 64 << 20:
        raise ValueError(f"{dest.name} is implausibly large")
    dest.write_bytes(read_at(f, offset, size))
    return dest


def decrypt_cnmt(nstool, keys, f, offset, size):
    with tempfile.TemporaryDirectory() as tmp:
        nca = copy_out(f, offset, size, Path(tmp, "meta.cnmt.nca"))
        out = Path(tmp, "out")
        error = extract_nca(nstool, keys, nca, out)
        found = list(out.rglob("*.cnmt"))
        if not found:
            why = f" ({error})" if error else ""
            raise ValueError("nstool could not decrypt the metadata; "
                             "wrong or outdated prod.keys?" + why)
        return parse_cnmt(found[0].read_bytes())


def parse_nacp(data):
    """Game title from control.nacp, English first."""
    if len(data) < 0x4000:
        return None
    titles = data[:0x3000]
    if data[0x3215] == 1:  # newer games deflate the title table
        try:
            length = struct.unpack_from("<H", data)[0]
            titles = zlib.decompress(data[2:2 + length], -15)
        except zlib.error:
            return None
    for at in range(0, len(titles), 0x300):  # American, then British English first
        name = titles[at:at + 0x200].split(b"\0")[0].decode("utf-8", "replace").strip()
        if name:
            return name
    return None


def read_control_name(path, nstool, keys, item):
    """The official title stored in the file itself, or None."""
    if not item.get("control"):
        return None
    with open(path, "rb") as f, tempfile.TemporaryDirectory() as tmp:
        files = {name.lower(): (off, size) for name, off, size in list_files(f)}
        entry = files.get(item["control"] + ".nca")
        if not entry:
            return None
        nca = copy_out(f, *entry, Path(tmp, "control.nca"))
        # eShop content is locked with a title key, which sits in the ticket
        ticket = next((files[n] for n in files
                       if n.endswith(".tik") and n.startswith(item["id"].lower())), None)
        tik = copy_out(f, *ticket, Path(tmp, "title.tik")) if ticket else None
        out = Path(tmp, "out")
        extract_nca(nstool, keys, nca, out, tik)
        found = list(out.rglob("control.nacp"))
        return parse_nacp(found[0].read_bytes()) if found else None


def identify(path, nstool, keys):
    """All BASE/UPD/DLC entries inside one file."""
    if path.suffix.lower() == ".nup":  # unencrypted: no keys or nstool needed
        return read_nup(path)
    with open(path, "rb") as f:
        metas = [x for x in list_files(f) if x[0].lower().endswith(".cnmt.nca")]
        if not metas:
            raise ValueError("no metadata (.cnmt.nca) inside")
        found = [decrypt_cnmt(nstool, keys, f, off, size) for _, off, size in metas]
    found = [m for m in found if m["type"]]
    if not found:
        raise ValueError("contains no game, update or DLC")
    return found


def guess_from_filename(path):
    """Unverified fallback: only for names that already carry ID and version."""
    tid = re.search(r"(?<![0-9A-Fa-f])(0[14][0-9A-Fa-f]{14})(?![0-9A-Fa-f])", path.name)
    ver = re.search(r"\[v(\d+)\]", path.name, re.I)
    tag = re.search(r"\[(BASE|UPD|DLC)\]", path.name, re.I)
    if not tid:
        raise ValueError("no Title ID in filename either")
    if "[+" in path.name:
        raise ValueError("cannot check what else this bundle contains, name left as it is")
    tid = tid.group(1).upper()
    n = int(tid, 16)
    if n & 0x1000:  # DLC IDs are the game's ID + 0x1000 + a number
        kind = "DLC"
    elif n & 0xFFF == 0x800:
        kind = "UPD"
    elif tid.startswith("04"):  # Switch 2 updates can share the game's ID
        if not tag and ver and int(ver.group(1)):
            raise ValueError("filename does not say whether this is a game or an update")
        kind = "UPD" if tag and tag.group(1).upper() == "UPD" else "BASE"
    else:
        kind = "DLC" if n & 0xFFF else "BASE"
    if not ver and kind != "BASE":
        raise ValueError("no version in filename")
    item = make_item(n, int(ver.group(1)) if ver else 0, kind)
    display = re.search(rf"\]\s*\[({DISPLAY_VERSION})\]", path.name)
    if display and path.suffix.lower() == ".nup":
        item["display"] = display.group(1)
    return [item]
