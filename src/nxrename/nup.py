"""Reader for .nup, a community container for decrypted dumps (NUP v1).

Spec: https://github.com/a55uka/nup/blob/meow/SPEC.md
Only the header, table of contents and per-package metadata are read.
"""
import hashlib
import os
import re
import struct

from .containers import read_at
from .titleid import make_item

KINDS = {0: "BASE", 1: "UPD", 2: "DLC"}
VERSION_TEXT = re.compile(rb"\d+(\.\d+)+[a-z]?", re.I)  # "1.2.0", "2.0.1a"


def parse_tlv(block):
    records, at = {}, 0
    while at + 8 <= len(block):
        kind, size = struct.unpack_from("<H2xI", block, at)
        if at + 8 + size > len(block):
            break
        records[kind] = block[at + 8:at + 8 + size]
        at += 8 + size
    return records


def title_name(records):
    """The spec numbers the name field 5, the reference packer writes it as 4.

    The display version sits just before the name in both, which tells them
    apart. If neither pattern fits, return nothing rather than guess.
    """
    if 0 in records or VERSION_TEXT.fullmatch(records.get(3, b"")):
        raw = records.get(4)  # reference packer numbering
    elif VERSION_TEXT.fullmatch(records.get(4, b"")) or 4 not in records:
        raw = records.get(5)  # spec numbering
    else:
        raw = None
    if not raw:
        return None
    name = raw.decode("utf-8", "replace").strip()
    # some dumps store only initials ("HWAoI"); the dump name then spells them out
    dump = records.get(8, b"").decode("utf-8", "replace").replace("_", " ").split()
    if len(dump) > 1 and "".join(w[0] for w in dump) == name:
        return " ".join(dump)
    return name


def entry(title_id, version, kind):
    n = title_id
    if kind == "UPD" and n >> 56 == 0x01 and n & 0x1FFF == 0:
        n |= 0x800  # stored under the game's ID; use the update's own ID
    return make_item(n, version, kind)


def read_nup(path):
    """All BASE/UPD/DLC packages in one .nup file."""
    total = os.path.getsize(path)
    with open(path, "rb") as f:
        header = read_at(f, 0, 0x80)
        if header[:4] != b"NUP\x01":
            raise ValueError("not a version 1 NUP file")
        toc_at, toc_size = struct.unpack_from("<QQ", header, 0x08)
        file_size, count = struct.unpack_from("<QI", header, 0x40)
        # Some packers put the table of contents last and a different size in the
        # header. A table ending exactly at the end of the file (its checksum is
        # verified below) proves that nothing was cut off.
        toc_is_last = toc_at > 0x80 and toc_at + toc_size == total
        if file_size != total and not toc_is_last:
            expected = max(file_size, toc_at + toc_size)
            if total < expected:
                raise ValueError(
                    f"incomplete: {total:,} of {expected:,} bytes (still copying?)")
            raise ValueError(f"file has {total - expected:,} bytes of extra data")
        if not 0 < count <= 4096 or not 0x30 + count * 0x40 <= toc_size <= min(total, 1 << 28):
            raise ValueError("invalid NUP header")
        toc = read_at(f, toc_at, toc_size)
        if hashlib.sha256(toc).digest() != header[0x18:0x38]:
            raise ValueError("NUP table of contents is corrupt (checksum mismatch)")

        items, name = [], None
        for i in range(count):
            at = 0x30 + i * 0x40
            title_id, version, kind, meta_at, meta_size = struct.unpack_from(
                "<Q12xIB7xQI", toc, at)
            if meta_size:
                if meta_size > 16 << 20 or meta_at + meta_size > total:
                    raise ValueError("invalid NUP metadata block")
                name = name or title_name(parse_tlv(read_at(f, meta_at, meta_size)))
            if kind in KINDS:
                if not title_id:
                    raise ValueError("NUP package has no Title ID")
                items.append(entry(title_id, version, KINDS[kind]))
    if not items:
        raise ValueError("contains no game, update or DLC")
    for item in items:
        if name and item["type"] != "DLC":
            item["name"] = name
    return items
