# Python-Genshin-Artifact

A Python library that binds to the
[Genshin Artifact fork](https://github.com/1803233552/genshin_artifact)
damage calculation and analysis engine.

## Calculation errors

Both calculation functions validate the supplied build on every call. Invalid values raise
`ValueError`. PyO3 can also raise `TypeError` or `OverflowError` when constructing or assigning
fields, for example when a negative value is passed to an unsigned field.

- Character levels currently range from 1 to 100, bounded by both reaction tables. Constellations
  range from 0 to 6 and talent indices `skill1`, `skill2`, `skill3` from 0 to 14.
- Weapon levels range from 1 to 90 and refinement from 1 to 5.
- `get_damage_analysis` checks the selected character's published skill indices.
  `get_transformative_damage` ignores the skill selector.
- Neuvillette defaults to full health. Below 30% HP the passive contributes zero bonus.
- Jahoda's hits and Illuga's burst buff use the same zero-based talent inputs as other characters.

An unexpected unwinding panic in a calculation or metadata generator raises `RuntimeError`.
Callers can skip the failed estimate and continue rendering. The default Rust panic hook may
still print diagnostics. Aborting panics and process failures cannot be recovered this way.

## Skill migration

Use the original engine version to resolve old numeric skill indices before switching calculations.

```sh
uv run --no-sync python -m python_genshin_artifact.skills rules.json --source 1.0.15 -o migrated.json
uv run --no-sync python -m python_genshin_artifact.skills migrated.json --check
```

Each migrated hit carries a group and label such as `Q/技能伤害`. Keep this key with the rule.
After later engine updates, run the same migration without `--source`. Unknown or ambiguous hits
require review. Raw `SkillInterface(index=...)` always uses the installed engine's numbering.
See [skill selection and snapshots](docs/SkillInfo.md).

## Updating game data

The wheel includes the generated Enka mappings and the legacy skill catalog. Calculations run offline.
For a development checkout, initialize the pinned submodule and install the build tools once.

```sh
git submodule update --init -- genshin_artifact
uv venv --python 3.14
uv pip install "maturin>=1.16,<2" pytest
```

Select the desired commit in the Mona submodule. When updating game assets, pin the matching
[EnkaNetwork.py](https://github.com/PaiGramTeam/EnkaNetwork.py) commit in `tools/generate_mappings.py`.
Run `scripts/update.ps1` on Windows or `bash scripts/update.sh` on Unix to rebuild and regenerate.
Use `--assets <directory>` for an offline copy of `enkanetwork/assets` at that revision.
The generator checks identities against the installed extension and stops on unmapped or ambiguous
definitions except explicitly reviewed exclusions. Review the generated diff together with the submodule change.

```sh
uv run --no-sync python -I tools/generate_mappings.py --check
uv run --no-sync python -I -m pytest tests
```

For multi-element avatars use `enka.characters.character_name(avatar_id, skill_depot_id)` or pass
the full Enka response to `enka.enka_parser.enka_parser`. The single-ID dictionary only contains
unambiguous characters. Mona models the [9% ATK Prized Isshin Blade](https://gensh.honeyhunterworld.com/i_n11419/?lang=EN).
The [zero](https://gensh.honeyhunterworld.com/i_n11420/?lang=EN) and
[4.5%](https://gensh.honeyhunterworld.com/i_n11421/?lang=EN&ver=7_0_53) variants remain unsupported.
