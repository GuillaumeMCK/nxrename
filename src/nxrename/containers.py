"""PFS0 (nsp/nsz) and HFS0 (xci/xcz) file tables, which are not encrypted.

nsz/xcz only compress the large game NCAs; the small *.cnmt.nca is unchanged.
"""
import struct


def read_at(f, offset, size):
    f.seek(offset)
    data = f.read(size)
    if len(data) != size:
        raise ValueError("file is truncated")
    return data


def partition(f, base):
    """Return [(name, absolute_offset, size)] for the partition at `base`."""
    magic, count, strsize = struct.unpack("<4sII4x", read_at(f, base, 16))
    entry = {b"PFS0": 0x18, b"HFS0": 0x40}.get(magic)
    if not entry or count > 10000 or strsize > 1 << 20:
        raise ValueError("not a valid NSP/XCI container")
    table = read_at(f, base + 16, count * entry)
    names = read_at(f, base + 16 + count * entry, strsize)
    data = base + 16 + count * entry + strsize
    out = []
    for i in range(count):
        offset, size, name_at = struct.unpack_from("<QQI", table, i * entry)
        name = names[name_at:names.index(b"\0", name_at)].decode("utf-8", "replace")
        out.append((name, data + offset, size))
    return out


def list_files(f):
    if read_at(f, 0, 4) == b"PFS0":
        return partition(f, 0)
    # XCI. Some dumps carry an extra 0x1000-byte key area in front.
    for shift in (0, 0x1000):
        if read_at(f, shift + 0x100, 4) == b"HEAD":
            root_at = shift + struct.unpack("<Q", read_at(f, shift + 0x130, 8))[0]
            for name, offset, _ in partition(f, root_at):
                if name == "secure":  # "update" holds system firmware, ignore it
                    return partition(f, offset)
            raise ValueError("XCI has no secure partition")
    raise ValueError("not a valid NSP/XCI container")
