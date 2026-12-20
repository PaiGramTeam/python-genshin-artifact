import argparse

from python_genshin_artifact.assets import Assets
from python_genshin_artifact.skills import skill_index


def main():
    parser = argparse.ArgumentParser(description="List Mona skill keys for a character.")
    parser.add_argument("character", nargs="?")
    name = parser.parse_args().character or input("Enter character name: ").strip()
    assets = Assets()
    character = assets.character.get(name)
    if character is None:
        parser.error(f"Unknown character: {name}")

    labels = assets.locale["zh-cn"]
    for number, group in enumerate("AEQ", start=1):
        for item in character[f"skill_map{number}"]:
            key = f"{group}/{labels[item['locale_index']]}"
            try:
                value = str(skill_index(name, key))
            except ValueError as exc:
                value = str(exc)
            print(f"{key}\t{value}")


if __name__ == "__main__":
    main()
