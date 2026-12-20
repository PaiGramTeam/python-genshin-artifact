from __future__ import annotations

from python_genshin_artifact.error import EnkaParseException

from .assets import assets

# A single avatar ID cannot identify a multi-element character.
characters_map = {int(key): row["name"] for key, row in assets.character.items() if key.isdecimal()}


def character_name(avatar_id: int, skill_depot_id: int | None = None) -> str:
    """Resolve a Mona character, requiring a matching skill depot for elemental forms."""
    character = assets.get_character(avatar_id, skill_depot_id)
    if character is None:
        raise EnkaParseException(f"Unknown avatarId={avatar_id}, skillDepotId={skill_depot_id}")
    return character["name"]
