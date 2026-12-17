import hashlib
import struct

import pytest

from nxrename.naming import build_name
from nxrename.nup import read_nup


def make_nup(path, packages, meta=b""):
    """Smallest file the reader needs: header, package records, one meta block."""
    size = 0x30 + 0x40 * len(packages)
    meta_at = 0x80 + size
    toc = struct.pack("<4sI40x", b"TOC\x01", len(packages))
    for i, (tid, version, kind) in enumerate(packages):
        has_meta = bool(meta) and i == 0
        toc += struct.pack("<Q12xIB7xQI20x", tid, version, kind,
                           meta_at if has_meta else 0, len(meta) if has_meta else 0)
    total = meta_at + len(meta)
    header = struct.pack("<4sHHQQ32sQQII16x32x", b"NUP\x01", 0x80, 1, 0x80, size,
                         hashlib.sha256(toc).digest(), meta_at, total, len(packages), 0)
    path.write_bytes(header + toc + meta)
    return path


def tlv(kind, payload):
    return struct.pack("<H2xI", kind, len(payload)) + payload


def test_update_stored_under_game_id_gets_its_own_id(tmp_path):
    path = make_nup(tmp_path / "a.nup", [(0x0100AAAAAAAA0000, 0, 0),
                                         (0x0100AAAAAAAA0000, 65536, 1)])
    base, update = read_nup(path)
    assert (update["id"], update["app"]) == ("0100AAAAAAAA0800", base["id"])


@pytest.mark.parametrize("meta, tag", [
    (tlv(5, b"My Game"), ""),                              # spec numbering
    (tlv(3, b"1.2.0") + tlv(4, b"My Game"), "[1.2.0]"),    # reference packer numbering
    (tlv(4, b"2.0.1a") + tlv(5, b"My Game"), "[2.0.1a]"),  # version with a letter
    (tlv(3, b"\xff\xd8icon") + tlv(4, b"1.1.10") + tlv(5, b"My Game"), "[1.1.10]"),
])
def test_name_and_version_come_from_the_file(tmp_path, meta, tag):
    items = read_nup(make_nup(tmp_path / "a.nup", [(0x0400AAAAAAAA0000, 0, 0)], meta))
    assert build_name(items, {}, ".nup") == f"My Game [0400AAAAAAAA0000]{tag}[BASE][v0].nup"


def test_display_version_of_an_update_only_file(tmp_path):
    """It may be stored with the DLC when that comes first."""
    path = make_nup(tmp_path / "a.nup", [(0x0400AAAAAAAA1001, 0, 2),
                                         (0x0400AAAAAAAA0000, 65536, 1)],
                    tlv(4, b"1.1.0") + tlv(5, b"My Game"))
    assert (build_name(read_nup(path), {}, ".nup")
            == "My Game [0400AAAAAAAA0000][1.1.0][UPD][v65536][+1 DLC].nup")


def test_absurdly_long_version_is_ignored(tmp_path):
    meta = tlv(4, b"1." + b"9" * 300) + tlv(5, b"My Game")
    [item] = read_nup(make_nup(tmp_path / "a.nup", [(0x0400AAAAAAAA0000, 0, 0)], meta))
    assert item["display"] is None


def test_initials_are_spelled_out_from_the_dump_name(tmp_path):
    meta = tlv(5, b"HWAoI") + tlv(8, b"Hyrule_Warriors_Age_of_Imprisonment")
    items = read_nup(make_nup(tmp_path / "a.nup", [(0x0400AAAAAAAA0000, 0, 0)], meta))
    assert items[0]["name"] == "Hyrule Warriors Age of Imprisonment"


def test_truncated_or_tampered_file_is_rejected(tmp_path):
    path = make_nup(tmp_path / "a.nup", [(0x0100AAAAAAAA0000, 0, 0)])
    good = path.read_bytes()
    for bad in (good[:-1], good[:0x90] + b"!" + good[0x91:]):
        path.write_bytes(bad)
        with pytest.raises(ValueError):
            read_nup(path)


def test_size_mismatch_says_which_way(tmp_path):
    path = make_nup(tmp_path / "a.nup", [(0x0100AAAAAAAA0000, 0, 0)])
    good = path.read_bytes()
    path.write_bytes(good[:-1])
    with pytest.raises(ValueError, match=r"incomplete: 239 of 240 bytes"):
        read_nup(path)
    path.write_bytes(good + b"xx")
    with pytest.raises(ValueError, match="2 bytes of extra data"):
        read_nup(path)
    # table of contents last, header size too small: still cut off, not too long
    header = bytearray(good[:0x80])
    struct.pack_into("<Q", header, 0x08, 0x180)
    struct.pack_into("<Q", header, 0x40, 200)
    path.write_bytes((bytes(header) + b"x" * 0x100 + good[0x80:])[:-1])
    with pytest.raises(ValueError, match="incomplete: 495 of 496 bytes"):
        read_nup(path)


def test_table_of_contents_at_the_end_is_accepted(tmp_path):
    path = make_nup(tmp_path / "a.nup", [(0x0400AAAAAAAA0000, 196608, 0)])
    data = path.read_bytes()
    toc, blob = data[0x80:], b"x" * 0x100
    header = bytearray(data[:0x80])
    struct.pack_into("<Q", header, 0x08, 0x80 + len(blob))  # table after the data
    struct.pack_into("<Q", header, 0x40, 999999)            # size that does not match
    good = bytes(header) + blob + toc
    path.write_bytes(good)
    assert read_nup(path)[0]["version"] == 196608
    path.write_bytes(good[:-1])
    with pytest.raises(ValueError):
        read_nup(path)
