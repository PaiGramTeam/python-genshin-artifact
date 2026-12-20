# 技能选择与迁移

同一角色的技能下标会随引擎更新而变化。保存技能分组和原始条目名，例如 `Q/技能伤害`。A、E、Q 分别对应普通攻击、元素战技、元素爆发。名称取自引擎简中元数据，和面板展示文案分开保存。

```python
from python_genshin_artifact import SkillInterface
from python_genshin_artifact.skills import skill_index

burst = SkillInterface(index=skill_index("Zhongli", "Q/技能伤害"))
shield = SkillInterface(index=skill_index("钟离", "E/护盾吸收量"))
```

在开发仓库运行 `uv run --no-sync python tools/get_character_skill_index.py Zhongli` 可列出指定角色的键与当前下标。直接传给 `SkillInterface` 的整数始终按当前引擎解释。

## 迁移已有面板

输入 JSON 顶层按角色简中名称或 Mona 枚举名分组，每个角色包含 `skills` 数组。对只含数字下标的规则，首次迁移必须指定这些下标来自哪个版本。

```sh
uv run --no-sync python -m python_genshin_artifact.skills rules.json --source 1.0.15 -o migrated.json
uv run --no-sync python -m python_genshin_artifact.skills migrated.json --check
```

例如 1.0.15 中钟离的天星是第 13 号条目。迁移器在旧快照中查到 `Q/技能伤害`，再用当前引擎解析该键，生成 `skill_key` 和新的 `index`。原有的展示名称、反应与其他参数会保留。只指定 `transformative_damage_key` 的剧变反应不需要技能下标迁移。

可以在加载规则时调用同一个接口，返回值是新字典。

```python
from python_genshin_artifact.skills import migrate_rules

rules = {"钟离": {"skills": [{"name": "天星", "index": 13, "damage_key": "normal"}]}}
migrated = migrate_rules(rules, source="1.0.15")
refreshed = migrate_rules(migrated)
```

迁移会补齐已有角色、技能和武器配置缺少的默认字段。迪卢克普攻融化、蒸发场景在缺少技能配置时会启用火附魔。显式给出的参数优先。命座、敌人、队伍与层数假设仍需按实际业务核对。

## 后续升级

- 已保存 `skill_key` 的规则直接再次迁移，无需指定旧版本。用 `--check` 检查规则是否仍需更新。
- 如果手上只有当前引擎的数字下标，升级前用 `--source current` 写入语义键，或用 `--snapshot previous.json` 导出旧引擎目录。升级后可用 `--source previous.json` 迁移。Python API 接收 `pathlib.Path` 类型的快照路径。
- 当条目改名、缺失或同一旧下标有多个解释时，迁移失败并指出角色与条目。根据当前技能列表确认后，为该行填写明确的 `skill_key` 再运行。迁移不会按相似名称或下标位置猜测。
- 月感电等机制需要使用对应结果字段。例如菲林斯的 `Q/最终段月感电伤害` 应读取 `direct_moonelectro`。技能键只确定攻击段，不替用户选择反应。
