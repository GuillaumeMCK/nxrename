"""How game, update and DLC Title IDs relate.

    game    ...0000   (Switch 2 editions also end in 0001)
    update  game + 0x800   (Switch 2 updates can share the game's ID)
    DLC     game + 0x1000 + a number
"""


def game_id(title_id, kind):
    """The ID of the game that an update or DLC belongs to."""
    if kind == "UPD" and title_id & 0xFFF == 0x800:
        return title_id - 0x800
    if kind == "DLC":
        return (title_id & ~0xFFF) - 0x1000
    return title_id


def make_item(title_id, version, kind):
    """One entry of a file, in the form the other modules use."""
    return {"id": f"{title_id:016X}", "version": version, "type": kind,
            "app": f"{game_id(title_id, kind):016X}"}
