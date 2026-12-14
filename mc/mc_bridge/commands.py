"""MC 1.21 命令构建器与 SNBT 语法校验器。"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Tuple

from .mapper import MappedPet, MappedTombstone, MappedVisitor
from .sanitizer import audit_no_sensitive_leak, sanitize_display_text


def snbt_str(val: str) -> str:
    """安全转义为 SNBT 双引号字符串。"""
    escaped = (
        str(val)
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "")
    )
    return f'"{escaped}"'


def snbt_text_component(text: str, color: str = "white", bold: bool = False, use_snbt_compound: bool = False) -> str:
    """生成单个 MC 文本组件（供告示牌 messages 列表使用）。"""
    clean = sanitize_display_text(text, max_len=96, fallback="")
    if use_snbt_compound:
        parts = [f"text:{snbt_str(clean)}", f"color:{snbt_str(color)}"]
        if bold:
            parts.append("bold:1b")
        return "{" + ",".join(parts) + "}"
    obj: Dict[str, Any] = {"text": clean, "color": color}
    if bold:
        obj["bold"] = True
    return snbt_str(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))


def snbt_multiline_text_display(
    lines: List[Tuple[str, str, bool]],
    use_snbt_compound: bool = False,
) -> str:
    """生成 text_display 的单个多行 text 组件（MC 1.21 要求 text 为单个组件而非多元素数组）。"""
    if use_snbt_compound:
        items = [snbt_text_component(t, c, b, use_snbt_compound=True) for t, c, b in lines]
        return "[" + ",".join(items) + "]"
    arr: List[Dict[str, Any]] = []
    for t, c, b in lines:
        obj: Dict[str, Any] = {"text": sanitize_display_text(t, max_len=96, fallback=""), "color": c}
        if b:
            obj["bold"] = True
        arr.append(obj)
    return snbt_str(json.dumps(arr, ensure_ascii=False, separators=(",", ":")))


def validate_snbt(snbt: str) -> Tuple[bool, str]:
    """校验 SNBT 字符串括号/方括号/引号配平与基本合法性。"""
    stack: List[str] = []
    in_double = False
    in_single = False
    escaped = False
    for idx, ch in enumerate(snbt):
        if escaped:
            escaped = False
            continue
        if in_double:
            if ch == "\\":
                escaped = True
            elif ch == '"':
                in_double = False
            continue
        if in_single:
            if ch == "\\":
                escaped = True
            elif ch == "'":
                in_single = False
            continue
        if ch == '"':
            in_double = True
        elif ch == "'":
            in_single = True
        elif ch == "{":
            stack.append("}")
        elif ch == "[":
            stack.append("]")
        elif ch in ("}", "]"):
            if not stack or stack[-1] != ch:
                return False, f"SNBT 括号不匹配，位置 {idx} 遇到 {ch!r}"
            stack.pop()
    if in_double or in_single:
        return False, "SNBT 存在未闭合引号"
    if stack:
        return False, f"SNBT 存在未闭合括号：{stack}"
    return True, "OK"


def _attr_ids(attr_prefix: str) -> Dict[str, str]:
    return {
        "scale": f"minecraft:{attr_prefix}scale",
        "speed": f"minecraft:{attr_prefix}movement_speed",
        "health": f"minecraft:{attr_prefix}max_health",
    }


def _pos_tuple(origin: Dict[str, Any], dx: int = 0, dy: int = 0, dz: int = 0) -> Tuple[int, int, int]:
    return int(origin["x"]) + dx, int(origin["y"]) + dy, int(origin["z"]) + dz


def _slot_coords(origin: Dict[str, Any], index: int, spacing: int, columns: int) -> Tuple[int, int, int]:
    col = index % max(1, columns)
    row = index // max(1, columns)
    return _pos_tuple(origin, dx=col * spacing, dy=0, dz=row * spacing)


def build_forceload_commands(mc_cfg: Dict[str, Any]) -> List[str]:
    """仅对 3 个核心园区（宠物园/墓园/访客区）所在区块执行 forceload，最省内存。"""
    if not mc_cfg.get("world", {}).get("forceload_chunks", True):
        return []
    cmds: List[str] = []
    for key in ("garden_zone", "graveyard_zone", "visitor_zone"):
        origin = mc_cfg.get(key, {}).get("origin", {"x": 0, "y": 64, "z": 0})
        x, y, z = int(origin["x"]), int(origin["y"]), int(origin["z"])
        dim = mc_cfg["world"].get("dimension", "minecraft:overworld")
        cmds.append(f"execute in {dim} run forceload add {x} {z}")
    return cmds


def build_garden_decor_commands(mc_cfg: Dict[str, Any], pet_count: int) -> List[str]:
    """铺设宠物园草地与温馨小径（仅在 build_decor=true 时生成）。"""
    gz = mc_cfg.get("garden_zone", {})
    if not gz.get("build_decor", True) or pet_count <= 0:
        return []
    ox, oy, oz = int(gz["origin"]["x"]), int(gz["origin"]["y"]), int(gz["origin"]["z"])
    spacing = max(3, int(gz.get("spacing", 5)))
    cols = max(1, int(gz.get("columns", 4)))
    rows = (pet_count + cols - 1) // cols
    x2 = ox + (min(pet_count, cols) - 1) * spacing + 2
    z2 = oz + (rows - 1) * spacing + 2

    cmds = [
        f"fill {ox - 2} {oy} {oz - 2} {x2} {oy + 4} {z2} minecraft:air",
        f"fill {ox - 2} {oy - 1} {oz - 2} {x2} {oy - 1} {z2} minecraft:grass_block",
        f"fill {ox - 2} {oy} {oz - 2} {x2} {oy} {oz - 2} minecraft:oak_fence",
        f"fill {ox - 2} {oy} {z2} {x2} {oy} {z2} minecraft:oak_fence",
        f"fill {ox - 2} {oy} {oz - 2} {ox - 2} {oy} {z2} minecraft:oak_fence",
        f"fill {x2} {oy} {oz - 2} {x2} {oy} {z2} minecraft:oak_fence",
        f"setblock {ox - 2} {oy + 1} {oz - 2} minecraft:lantern",
        f"setblock {x2} {oy + 1} {oz - 2} minecraft:lantern",
        f"setblock {ox - 2} {oy + 1} {z2} minecraft:lantern",
        f"setblock {x2} {oy + 1} {z2} minecraft:lantern",
        f"setblock {(ox + x2) // 2} {oy} {oz - 2} minecraft:oak_fence_gate[facing=north,open=true]",
    ]
    return cmds


def build_graveyard_decor_commands(mc_cfg: Dict[str, Any], tomb_count: int) -> List[str]:
    """铺设肃穆云上墓园：灰化土 + 苔石砖边界 + 石砖小径 + 灵魂灯笼。"""
    gy = mc_cfg.get("graveyard_zone", {})
    if not gy.get("build_decor", True) or tomb_count <= 0:
        return []
    ox, oy, oz = int(gy["origin"]["x"]), int(gy["origin"]["y"]), int(gy["origin"]["z"])
    spacing = max(3, int(gy.get("spacing", 4)))
    cols = max(1, int(gy.get("columns", 4)))
    rows = (tomb_count + cols - 1) // cols
    x2 = ox + (min(tomb_count, cols) - 1) * spacing + 2
    z2 = oz + (rows - 1) * spacing + 3

    cmds = [
        f"fill {ox - 2} {oy} {oz - 2} {x2} {oy + 4} {z2} minecraft:air",
        f"fill {ox - 2} {oy - 1} {oz - 2} {x2} {oy - 1} {z2} minecraft:podzol",
        f"fill {ox - 2} {oy} {oz - 2} {x2} {oy} {oz - 2} minecraft:mossy_stone_brick_wall",
        f"fill {ox - 2} {oy} {z2} {x2} {oy} {z2} minecraft:mossy_stone_brick_wall",
        f"fill {ox - 2} {oy} {oz - 2} {ox - 2} {oy} {z2} minecraft:mossy_stone_brick_wall",
        f"fill {x2} {oy} {oz - 2} {x2} {oy} {z2} minecraft:mossy_stone_brick_wall",
        f"setblock {ox - 2} {oy + 1} {oz - 2} minecraft:polished_blackstone_wall",
        f"setblock {ox - 2} {oy + 2} {oz - 2} minecraft:soul_lantern",
        f"setblock {x2} {oy + 1} {oz - 2} minecraft:polished_blackstone_wall",
        f"setblock {x2} {oy + 2} {oz - 2} minecraft:soul_lantern",
        f"setblock {ox - 2} {oy + 1} {z2} minecraft:polished_blackstone_wall",
        f"setblock {ox - 2} {oy + 2} {z2} minecraft:soul_lantern",
        f"setblock {x2} {oy + 1} {z2} minecraft:polished_blackstone_wall",
        f"setblock {x2} {oy + 2} {z2} minecraft:soul_lantern",
        f"setblock {(ox + x2) // 2} {oy} {oz - 2} minecraft:air",
        f"setblock {(ox + x2) // 2} {oy} {z2} minecraft:air",
    ]
    return cmds


def build_visitor_decor_commands(mc_cfg: Dict[str, Any], visitor_count: int) -> List[str]:
    """铺设串门访客驿站。"""
    vz = mc_cfg.get("visitor_zone", {})
    if not vz.get("build_decor", True) or visitor_count <= 0:
        return []
    ox, oy, oz = int(vz["origin"]["x"]), int(vz["origin"]["y"]), int(vz["origin"]["z"])
    spacing = max(3, int(vz.get("spacing", 4)))
    cols = max(1, int(vz.get("columns", 4)))
    rows = (visitor_count + cols - 1) // cols
    x2 = ox + (min(visitor_count, cols) - 1) * spacing + 2
    z2 = oz + (rows - 1) * spacing + 2

    return [
        f"fill {ox - 2} {oy} {oz - 2} {x2} {oy + 4} {z2} minecraft:air",
        f"fill {ox - 2} {oy - 1} {oz - 2} {x2} {oy - 1} {z2} minecraft:moss_block",
        f"setblock {ox - 2} {oy + 1} {oz - 2} minecraft:sea_lantern",
        f"setblock {x2} {oy + 1} {z2} minecraft:sea_lantern",
    ]


def build_pet_commands(pet: MappedPet, mc_cfg: Dict[str, Any]) -> List[str]:
    """生成单个服务器宠物的幂等生成/更新命令（不重复刷实体，实时联动状态）。"""
    gz = mc_cfg.get("garden_zone", {})
    spacing = max(3, int(gz.get("spacing", 5)))
    cols = max(1, int(gz.get("columns", 4)))
    idx = int(pet.slot_id.split("_")[-1])
    x, y, z = _slot_coords(gz["origin"], idx, spacing, cols)

    attr = _attr_ids(mc_cfg["world"].get("attribute_prefix", ""))
    use_snbt_comp = mc_cfg["world"].get("sign_format") == "snbt"

    pet_tag = f"yssb_{pet.slot_id}"
    label_tag = f"yssb_pet_label_{idx}"
    interact_tag = f"yssb_pet_interact_{idx}"

    tags_snbt = ",".join(snbt_str(t) for t in pet.tags)
    label_tags = f"\"yssb_pet_label\",{snbt_str(pet_tag)},{snbt_str(label_tag)}"
    interact_tags = f"\"yssb_pet_interact\",{snbt_str(pet_tag)},{snbt_str(interact_tag)}"

    # 宠物本体 NBT
    sleeping_nbt = f",SleepingX:{x},SleepingY:{y},SleepingZ:{z}" if (not pet.online and pet.entity_type == "minecraft:fox") else ""
    no_ai = "0b" if pet.online else "1b"
    silent = "0b" if pet.online else "1b"
    carpet_block = "minecraft:moss_carpet" if pet.online else "minecraft:gray_carpet"

    entity_snbt = (
        f"{{CustomName:{snbt_text_component(pet.name, 'aqua', bold=True, use_snbt_compound=use_snbt_comp)},"
        f"CustomNameVisible:0b,Tags:[{tags_snbt}],"
        f"NoAI:{no_ai},Silent:{silent},Invulnerable:1b,PersistenceRequired:1b,InLove:0,"
        f"Health:{pet.max_health}f,"
        f"attributes:["
        f"{{id:{snbt_str(attr['scale'])},base:{pet.final_scale}d}},"
        f"{{id:{snbt_str(attr['speed'])},base:{pet.movement_speed}d}},"
        f"{{id:{snbt_str(attr['health'])},base:{pet.max_health}d}}"
        f"]{sleeping_nbt}}}"
    )

    # 头顶浮空牌（3 行：名字状态 / 续费倒计时 / 体力与体型胖瘦）
    bars = max(0, min(10, round(pet.vitality / 10)))
    bar_str = "█" * bars + "░" * (10 - bars)
    line1 = f"[{pet.status_tag}] {pet.name} · {pet.species}"
    line2 = pet.countdown_line
    extra_flags = []
    if pet.high_load:
        extra_flags.append("😮‍💨喘气变慢")
    if pet.hungry:
        extra_flags.append("🍖喊饿求喂")
    if pet.full_disk:
        extra_flags.append("🫃肚子撑")
    flag_txt = (" · " + " ".join(extra_flags)) if extra_flags else ""
    line3 = f"体力 [{bar_str}] {pet.vitality}% · {pet.size_tier}/{pet.plumpness_tier}{flag_txt}"

    label_offset = round(2.15 + pet.final_scale * 0.35, 2)
    label_text = snbt_multiline_text_display(
        [
            (line1, pet.status_color, True),
            ("\n" + line2, pet.countdown_color, pet.dying or not pet.online),
            ("\n" + line3, "white", False),
        ],
        use_snbt_compound=use_snbt_comp,
    )
    label_snbt = (
        f"{{billboard:\"center\",see_through:0b,line_width:280,"
        f"background:-1879048192,Tags:[{label_tags}],"
        f"text:{label_text}}}"
    )

    interact_snbt = (
        f"{{width:1.7f,height:2.1f,response:1b,Tags:[{interact_tags}]}}"
    )

    cmds = [
        f"setblock {x} {y - 1} {z} {carpet_block}",
        f"execute unless entity @e[tag=yssb_pet,tag={pet_tag}] run summon {pet.entity_type} {x} {y} {z} {entity_snbt}",
        f"execute unless entity @e[tag=yssb_pet_label,tag={label_tag}] run summon minecraft:text_display {x} {round(y + label_offset, 2)} {z} {label_snbt}",
        f"execute unless entity @e[tag=yssb_pet_interact,tag={interact_tag}] run summon minecraft:interaction {x} {y} {z} {interact_snbt}",
        # 幂等刷新本体状态与标签
        f"tag @e[tag=yssb_pet,tag={pet_tag}] remove yssb_online",
        f"tag @e[tag=yssb_pet,tag={pet_tag}] remove yssb_offline",
        f"tag @e[tag=yssb_pet,tag={pet_tag}] remove yssb_high_load",
        f"tag @e[tag=yssb_pet,tag={pet_tag}] remove yssb_hungry",
        f"tag @e[tag=yssb_pet,tag={pet_tag}] remove yssb_dying",
        f"tag @e[tag=yssb_pet,tag={pet_tag}] remove yssb_full_disk",
        f"tag @e[tag=yssb_pet,tag={pet_tag}] add {'yssb_online' if pet.online else 'yssb_offline'}",
    ]
    for extra_tag in ("yssb_high_load", "yssb_hungry", "yssb_dying", "yssb_full_disk"):
        if extra_tag in pet.tags:
            cmds.append(f"tag @e[tag=yssb_pet,tag={pet_tag}] add {extra_tag}")

    # 合并最新实时数据（含宕机解除/恢复、体型/胖瘦缩放、高负载减速）
    merge_snbt = (
        f"{{NoAI:{no_ai},Silent:{silent},Invulnerable:1b,PersistenceRequired:1b,InLove:0,"
        f"attributes:["
        f"{{id:{snbt_str(attr['scale'])},base:{pet.final_scale}d}},"
        f"{{id:{snbt_str(attr['speed'])},base:{pet.movement_speed}d}},"
        f"{{id:{snbt_str(attr['health'])},base:{pet.max_health}d}}"
        f"]{sleeping_nbt}}}"
    )
    cmds.extend([
        f"data merge entity @e[tag=yssb_pet,tag={pet_tag},limit=1] {merge_snbt}",
        f"data merge entity @e[tag=yssb_pet_label,tag={label_tag},limit=1] {label_snbt}",
        f"data merge entity @e[tag=yssb_pet_interact,tag={interact_tag},limit=1] {{width:1.7f,height:2.1f,response:1b}}",
    ])
    if pet.online and pet.entity_type == "minecraft:fox":
        cmds.extend([
            f"data remove entity @e[tag=yssb_pet,tag={pet_tag},limit=1] SleepingX",
            f"data remove entity @e[tag=yssb_pet,tag={pet_tag},limit=1] SleepingY",
            f"data remove entity @e[tag=yssb_pet,tag={pet_tag},limit=1] SleepingZ",
        ])
    # 若宕机，锚定回窝垫并清零速度；恢复在线则允许自由溜达
    if not pet.online:
        cmds.append(f"tp @e[tag=yssb_pet,tag={pet_tag},limit=1] {x} {y} {z}")
        cmds.append(f"tp @e[tag=yssb_pet_interact,tag={interact_tag},limit=1] {x} {y} {z}")
        cmds.append(f"tp @e[tag=yssb_pet_label,tag={label_tag},limit=1] {x} {round(y + label_offset, 2)} {z}")
    return cmds


def build_tombstone_commands(tomb: MappedTombstone, mc_cfg: Dict[str, Any]) -> List[str]:
    """生成单个账号墓碑方块、双面涂蜡告示牌、浮空讣告牌与右键献花交互框。"""
    gy = mc_cfg.get("graveyard_zone", {})
    spacing = max(3, int(gy.get("spacing", 4)))
    cols = max(1, int(gy.get("columns", 4)))
    idx = int(tomb.slot_id.split("_")[-1])
    x, y, z = _slot_coords(gy["origin"], idx, spacing, cols)

    use_snbt_comp = mc_cfg["world"].get("sign_format") == "snbt"
    tomb_tag = f"yssb_{tomb.slot_id}"
    label_tag = f"yssb_tomb_label_{idx}"
    interact_tag = f"yssb_tomb_interact_{idx}"

    front_msgs = ",".join(
        snbt_text_component(line, "yellow" if i == 0 else "white", bold=(i == 0), use_snbt_compound=use_snbt_comp)
        for i, line in enumerate(tomb.front_lines)
    )
    back_msgs = ",".join(
        snbt_text_component(line, "aqua" if i == 0 else "light_gray", bold=False, use_snbt_compound=use_snbt_comp)
        for i, line in enumerate(tomb.back_lines)
    )

    sign_nbt = (
        f"{{is_waxed:1b,"
        f"front_text:{{has_glowing_text:1b,color:\"black\",messages:[{front_msgs}]}},"
        f"back_text:{{has_glowing_text:1b,color:\"black\",messages:[{back_msgs}]}}}}"
    )

    badge = "【昏迷抢救】" if tomb.status == "coma" else ("【拉黑墓】" if tomb.loathed else "【R.I.P.】")
    head_line1 = f"{badge}{tomb.name}"
    head_line2 = f"死因：{tomb.cause} · 存活 {tomb.alive_days_text}"
    flower_label = f"🥚 鸡蛋 {tomb.eggs}" if tomb.loathed else f"🌸 献花 {tomb.flowers}"
    head_line3 = f"「{tomb.epitaph}」· {flower_label}"

    label_tags = f"\"yssb_tomb_label\",{snbt_str(tomb_tag)},{snbt_str(label_tag)}"
    interact_tags_core = ["yssb_tomb_interact", tomb_tag, interact_tag]
    if tomb.loathed:
        interact_tags_core.append("yssb_loathed")
    if tomb.status == "coma":
        interact_tags_core.append("yssb_coma")
    interact_tags_snbt = ",".join(snbt_str(t) for t in interact_tags_core)

    label_text = snbt_multiline_text_display(
        [
            (head_line1, "gold", True),
            ("\n" + head_line2, "white", False),
            ("\n" + head_line3, "light_gray", False),
        ],
        use_snbt_compound=use_snbt_comp,
    )
    label_snbt = (
        f"{{billboard:\"center\",see_through:0b,line_width:240,"
        f"background:-1879048192,Tags:[{label_tags}],"
        f"text:{label_text}}}"
    )

    interact_snbt = (
        f"{{CustomName:{snbt_text_component(tomb.name, 'gold', bold=False, use_snbt_compound=use_snbt_comp)},"
        f"CustomNameVisible:0b,width:1.8f,height:2.3f,response:1b,Tags:[{interact_tags_snbt}]}}"
    )

    cmds = [
        f"setblock {x} {y - 1} {z} minecraft:podzol",
        f"setblock {x} {y - 1} {z + 1} minecraft:podzol",
        f"setblock {x} {y} {z} {tomb.base_block}",
        f"setblock {x} {y + 1} {z} {tomb.stone_block}",
        f"setblock {x} {y} {z + 1} {tomb.sign_block}[rotation=8]{{is_waxed:1b}}",
        f"data merge block {x} {y} {z + 1} {sign_nbt}",
        f"kill @e[tag=yssb_tomb_label,tag={label_tag}]",
        f"kill @e[tag=yssb_tomb_interact,tag={interact_tag}]",
        f"summon minecraft:text_display {x + 0.5} {round(y + 2.45, 2)} {z + 0.5} {label_snbt}",
        f"summon minecraft:interaction {x + 0.5} {y} {z + 0.7} {interact_snbt}",
        f"scoreboard players set @e[tag=yssb_tomb_interact,tag={interact_tag},limit=1] yssb_tomb_flowers {tomb.flowers}",
    ]
    return cmds


def build_alive_board_commands(accounts: List[Dict[str, Any]], mc_cfg: Dict[str, Any]) -> List[str]:
    """在墓园入口展示仍存活/告急的 AI 账号名录（与一期右侧墓地存活区对应）。"""
    gy = mc_cfg.get("graveyard_zone", {})
    if not gy.get("include_alive_board", True):
        return []
    alive = [a for a in accounts if str(a.get("status") or "").lower() in ("alive", "dying")]
    if not alive:
        return []
    ox, oy, oz = int(gy["origin"]["x"]), int(gy["origin"]["y"]), int(gy["origin"]["z"])
    use_snbt_comp = mc_cfg["world"].get("sign_format") == "snbt"

    lines = ["[存活AI名录]"]
    for acc in alive[:2]:
        nm = sanitize_display_text(acc.get("name"), max_len=10, fallback="账号")
        ql = acc.get("quota_left", "?")
        qt = acc.get("quota_total", "?")
        lines.append(f"{nm}:{ql}/{qt}")
    while len(lines) < 4:
        lines.append("活着好好养")

    msgs = ",".join(snbt_text_component(ln, "green" if i == 0 else "white", bold=(i == 0), use_snbt_compound=use_snbt_comp) for i, ln in enumerate(lines[:4]))
    sign_nbt = (
        f"{{is_waxed:1b,"
        f"front_text:{{has_glowing_text:1b,color:\"black\",messages:[{msgs}]}}}}"
    )
    return [
        f"setblock {ox - 1} {oy} {oz - 1} minecraft:oak_sign[rotation=0]{{is_waxed:1b}}",
        f"data merge block {ox - 1} {oy} {oz - 1} {sign_nbt}",
    ]


def build_visitor_commands(visitor: MappedVisitor, mc_cfg: Dict[str, Any]) -> List[str]:
    """生成串门访客宠物命令，并强制通过零敏感信息审计（绝不含 IP/域名/配置/商家名）。"""
    vz = mc_cfg.get("visitor_zone", {})
    spacing = max(3, int(vz.get("spacing", 4)))
    cols = max(1, int(vz.get("columns", 4)))
    idx = int(visitor.slot_id.split("_")[-1])
    x, y, z = _slot_coords(vz["origin"], idx, spacing, cols)

    attr = _attr_ids(mc_cfg["world"].get("attribute_prefix", ""))
    use_snbt_comp = mc_cfg["world"].get("sign_format") == "snbt"

    vis_tag = f"yssb_{visitor.slot_id}"
    label_tag = f"yssb_visitor_label_{idx}"
    interact_tag = f"yssb_visitor_interact_{idx}"

    tags_snbt = ",".join(snbt_str(t) for t in visitor.tags)
    label_tags = f"\"yssb_visitor_label\",{snbt_str(vis_tag)},{snbt_str(label_tag)}"
    interact_tags = f"\"yssb_visitor_interact\",{snbt_str(vis_tag)},{snbt_str(interact_tag)}"

    no_ai = "1b" if "yssb_offline" in visitor.tags else "0b"
    vit_txt = f"{visitor.vitality}%" if visitor.vitality is not None else "保密"
    line1 = f"🏡 访客 · {visitor.name}（来自「{visitor.garden}」）"
    line2 = f"品种：{visitor.species} · 状态：{visitor.status} · 体力：{vit_txt}"
    line3 = "🔒 公开名片串门 · 零 IP / 域名 / 配置 / 商家名"

    entity_snbt = (
        f"{{CustomName:{snbt_text_component(visitor.name, 'aqua', bold=True, use_snbt_compound=use_snbt_comp)},"
        f"CustomNameVisible:0b,Tags:[{tags_snbt}],"
        f"NoAI:{no_ai},Invulnerable:1b,PersistenceRequired:1b,InLove:0,"
        f"Health:{visitor.max_health}f,"
        f"attributes:["
        f"{{id:{snbt_str(attr['scale'])},base:{visitor.scale}d}},"
        f"{{id:{snbt_str(attr['health'])},base:{visitor.max_health}d}}"
        f"]}}"
    )

    label_text = snbt_multiline_text_display(
        [
            (line1, "aqua", True),
            ("\n" + line2, "white", False),
            ("\n" + line3, "green", False),
        ],
        use_snbt_compound=use_snbt_comp,
    )
    label_snbt = (
        f"{{billboard:\"center\",see_through:0b,line_width:280,"
        f"background:-1879048192,Tags:[{label_tags}],"
        f"text:{label_text}}}"
    )

    interact_snbt = f"{{width:1.7f,height:2.1f,response:1b,Tags:[{interact_tags}]}}"

    cmds = [
        f"execute unless entity @e[tag=yssb_visitor,tag={vis_tag}] run summon {visitor.entity_type} {x} {y} {z} {entity_snbt}",
        f"execute unless entity @e[tag=yssb_visitor_label,tag={label_tag}] run summon minecraft:text_display {x} {round(y + 2.4, 2)} {z} {label_snbt}",
        f"execute unless entity @e[tag=yssb_visitor_interact,tag={interact_tag}] run summon minecraft:interaction {x} {y} {z} {interact_snbt}",
        f"data merge entity @e[tag=yssb_visitor,tag={vis_tag},limit=1] {{NoAI:{no_ai},Invulnerable:1b,PersistenceRequired:1b,InLove:0}}",
        f"data merge entity @e[tag=yssb_visitor_label,tag={label_tag},limit=1] {label_snbt}",
    ]

    # 防御性零泄露审计：确保访客命令流中绝不出现任何 IP / 域名 / 配置 / 商家名
    joined = "\n".join(cmds)
    leaks = audit_no_sensitive_leak(joined)
    if leaks:
        raise ValueError(f"安全拦截：访客宠物命令流检测到疑似敏感信息（{leaks}），已拒绝生成！")

    return cmds


def build_sync_bindings_function(pets: List[MappedPet], visitors: List[MappedVisitor]) -> str:
    """生成 data/yssb/function/generated/sync_bindings.mcfunction，每 tick 让头顶牌与交互框紧跟生物。"""
    lines = ["# 由 mc_bridge 自动生成：宠物与访客头顶浮空牌 + 交互框实时绑定跟随"]
    for pet in pets:
        idx = int(pet.slot_id.split("_")[-1])
        pet_tag = f"yssb_{pet.slot_id}"
        label_tag = f"yssb_pet_label_{idx}"
        interact_tag = f"yssb_pet_interact_{idx}"
        dy = round(2.15 + pet.final_scale * 0.35, 2)
        lines.append(f"execute as @e[tag=yssb_pet,tag={pet_tag}] at @s run tp @e[tag=yssb_pet_label,tag={label_tag},limit=1] ~ ~{dy} ~")
        lines.append(f"execute as @e[tag=yssb_pet,tag={pet_tag}] at @s run tp @e[tag=yssb_pet_interact,tag={interact_tag},limit=1] ~ ~ ~")

    for vis in visitors:
        idx = int(vis.slot_id.split("_")[-1])
        vis_tag = f"yssb_{vis.slot_id}"
        label_tag = f"yssb_visitor_label_{idx}"
        interact_tag = f"yssb_visitor_interact_{idx}"
        lines.append(f"execute as @e[tag=yssb_visitor,tag={vis_tag}] at @s run tp @e[tag=yssb_visitor_label,tag={label_tag},limit=1] ~ ~2.35 ~")
        lines.append(f"execute as @e[tag=yssb_visitor,tag={vis_tag}] at @s run tp @e[tag=yssb_visitor_interact,tag={interact_tag},limit=1] ~ ~ ~")
    return "\n".join(lines) + "\n"


def build_apply_high_load_speed_function(mc_cfg: Dict[str, Any]) -> str:
    """按 MC 版本生成高负载减速命令函数。"""
    attr = _attr_ids(mc_cfg["world"].get("attribute_prefix", ""))
    return (
        "# 由 mc_bridge 按 MC 版本自动生成：高负载服务器宠物减速喘气\n"
        f"execute as @e[tag=yssb_pet,tag=yssb_high_load,tag=!yssb_offline] run data merge entity @s "
        f"{{attributes:[{{id:{snbt_str(attr['speed'])},base:0.13d}}]}}\n"
    )
