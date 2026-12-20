from __future__ import annotations

import json
from pathlib import Path


class Assets:
    def __init__(self) -> None:
        self.reload_assets()

    def reload_assets(self) -> None:
        data = json.loads((Path(__file__).parent / "assets/mappings.json").read_bytes())
        self.character = data["characters"]
        self.weapons = {int(key): name for key, name in data["weapons"].items()}
        self.artifacts = {int(key): name for key, name in data["artifacts"].items()}

    def get_character(self, character_id: int, skill_depot_id: int | None = None) -> dict | None:
        if skill_depot_id is not None:
            form = self.character.get(f"{character_id}-{skill_depot_id}")
            if form is not None:
                return form
        return self.character.get(str(character_id))


assets = Assets()
