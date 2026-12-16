"""Build the target filename: Game Name [ID][TYPE][vN].ext"""
import re
import unicodedata

ORDER = {"BASE": 0, "UPD": 1, "DLC": 2}


def clean(name):
    name = re.sub(r"[™®©℠]", "", name)
    name = unicodedata.normalize("NFKC", name).replace("’", "'")
    name = re.sub(r"\s*:\s*", " - ", name)
    name = re.sub(r'[<>"/\\|?*\x00-\x1f\[\]]', " ", name)  # illegal on NTFS, or brackets
    return re.sub(r"\s+", " ", name).strip(" .-")


def words(s):
    return re.findall(r"\w+", s.casefold())


def main_item(items):
    """The entry a file is named after: the game, else its update, else a DLC."""
    return sorted(items, key=lambda m: (ORDER[m["type"]], m["id"]))[0]


def name_from_file(items, db):
    """True when TitleDB lacks the game and the name stored in the file is used."""
    main = main_item(items)
    return bool(main.get("name")) and not (db.get(main["app"]) or db.get(main["id"]))


def display_name(item, db):
    base = db.get(item["app"])
    if item["type"] in ("BASE", "UPD"):
        name = base or db.get(item["id"]) or item.get("name")
        return clean(name) if name else None
    dlc = db.get(item["id"])
    if not dlc:
        return f"{clean(base)} - DLC" if base else None
    dlc = clean(dlc)
    if base:
        n = min(2, len(words(clean(base))))
        if words(clean(base))[:n] != words(dlc)[:n]:  # DLC name lacks the game's name
            dlc = f"{clean(base)} - {dlc}"
    return dlc


def build_name(items, db, ext):
    main = main_item(items)
    name = display_name(main, db)
    if not name:
        inside = ", ".join(f"{m['type']} {m['id']} v{m['version']}" for m in items)
        raise ValueError(f"no name found for {main['id']} in TitleDB or in the file. "
                         f"Contains: {inside}")
    tags = f"[{main['id']}][{main['type']}][v{main['version']}]"
    if len(items) > 1:  # multi-content cart or package: say what else is inside
        extra = [f"{sum(m['type'] == t for m in items) - (main['type'] == t)}{letter}"
                 for t, letter in (("BASE", "G"), ("UPD", "U"), ("DLC", "D"))]
        tags += "[+" + "+".join(x for x in extra if not x.startswith("0")) + "]"
    suffix = f" {tags}{ext.lower()}"
    while len((name + suffix).encode("utf-8")) > 240:  # filesystem name limit
        name = name[:-1].rstrip(" .-")
    return name + suffix
