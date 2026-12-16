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


# ---- 园区景观（玻尔 dsflash-high 设计、人工适配现有坐标系）----
# 约定：oy 为实体站立层，地板 oy-1；槽位 (sx,sz)/(sx,sz+1) 装饰避让；
# 全部 fill/setblock 固定坐标，重复同步幂等不叠加；确定性坐标哈希散布，不用 random。

_FLOWERS = ("minecraft:poppy", "minecraft:dandelion", "minecraft:cornflower",
            "minecraft:allium", "minecraft:short_grass", "minecraft:fern")
_CARPETS = ("minecraft:white_carpet", "minecraft:orange_carpet", "minecraft:red_carpet",
            "minecraft:lime_carpet", "minecraft:light_blue_carpet", "minecraft:pink_carpet")
_POTTED = ("minecraft:potted_poppy", "minecraft:potted_dandelion",
           "minecraft:potted_cornflower", "minecraft:potted_allium")


def _hash2(x: int, z: int, salt: int = 0) -> int:
    n = (int(x) * 73856093) ^ (int(z) * 19349663) ^ (int(salt) * 83492791)
    n &= 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return (n ^ (n >> 16)) & 0x7FFFFFFF


def _pick(seq, x: int, z: int, salt: int = 0):
    return seq[_hash2(x, z, salt) % len(seq)]


def _fill(x1, y1, z1, x2, y2, z2, blk: str) -> List[str]:
    """fill 并按 32000 体积沿 X 切片，永不触发服务端 32768 上限。"""
    xs1, xs2 = sorted((int(x1), int(x2)))
    ys1, ys2 = sorted((int(y1), int(y2)))
    zs1, zs2 = sorted((int(z1), int(z2)))
    plane = (ys2 - ys1 + 1) * (zs2 - zs1 + 1)
    step = max(1, 32000 // max(1, plane))
    out, x = [], xs1
    while x <= xs2:
        xe = min(x + step - 1, xs2)
        out.append(f"fill {x} {ys1} {zs1} {xe} {ys2} {zs2} {blk}")
        x = xe + 1
    return out


def _set(x, y, z, blk: str) -> List[str]:
    return [f"setblock {int(x)} {int(y)} {int(z)} {blk}"]


def _zone(mc_cfg: Dict[str, Any], key: str):
    cfg = (mc_cfg or {}).get(key)
    if not isinstance(cfg, dict) or not cfg.get("build_decor", True):
        return None
    og = cfg.get("origin") or {}
    try:
        ox, oy, oz = int(og["x"]), int(og["y"]), int(og["z"])
    except (KeyError, TypeError, ValueError):
        return None
    spacing = max(3, int(cfg.get("spacing", 5)))
    cols = max(1, int(cfg.get("columns", 4)))
    return ox, oy, oz, spacing, cols


def _bounds(ox, oz, spacing, cols, count, z_extra=0):
    """园区边界：槽位四周留 3~4 格景观带（窝棚/拱门/池塘/树的位置）。"""
    rows = (count + cols - 1) // cols
    used = min(count, cols)
    return (ox - 3, oz - 4,
            ox + (used - 1) * spacing + 3,
            oz + (rows - 1) * spacing + 3 + z_extra, rows, used)


def _slots(ox, oy, oz, spacing, cols, count):
    for i in range(count):
        yield ox + (i % cols) * spacing, oy, oz + (i // cols) * spacing


def _slot_cells(slots) -> set:
    cells = set()
    for sx, _sy, sz in slots:
        cells.add((sx, sz))
        cells.add((sx, sz + 1))
    return cells


def _lamp(x, y, z, soul: bool = False) -> List[str]:
    blk = "minecraft:soul_lantern" if soul else "minecraft:lantern"
    post = "minecraft:polished_blackstone_wall" if soul else "minecraft:oak_fence"
    return _fill(x, y, z, x, y + 1, z, post) + _set(x, y + 2, z, blk)


def _tree(x, y, z, height: int = 4, dark: bool = False) -> List[str]:
    log = "minecraft:dark_oak_log" if dark else "minecraft:oak_log"
    leaf = ("minecraft:dark_oak_leaves[persistent=true]" if dark
            else "minecraft:oak_leaves[persistent=true]")
    top = y + height
    out = _fill(x, y, z, x, top - 1, z, log)
    out += _fill(x - 1, top - 1, z - 1, x + 1, top - 1, z + 1, leaf)
    out += _fill(x - 1, top, z - 1, x + 1, top, z + 1, leaf)
    out += _set(x, top + 1, z, leaf)
    return out


def _scatter_flowers(x1, z1, x2, z2, oy, occ, cap, salt) -> List[str]:
    out, placed = [], 0
    for px in range(x1, x2 + 1):
        for pz in range(z1, z2 + 1):
            if placed >= cap:
                return out
            if (px, pz) in occ or _hash2(px, pz, salt) % 7:
                continue
            out += _set(px, oy, pz, _pick(_FLOWERS, px, pz, salt + 1))
            occ.add((px, pz))
            placed += 1
    return out


def build_garden_decor_commands(mc_cfg: Dict[str, Any], pet_count: int) -> List[str]:
    """宠物园景观：窝棚/食盆/池塘/树/花丛/石板小径/路灯（build_decor 时生成，幂等）。"""
    zc = _zone(mc_cfg, "garden_zone")
    if zc is None or pet_count <= 0:
        return []
    ox, oy, oz, sp, cols = zc
    x1, z1, x2, z2, rows, used = _bounds(ox, oz, sp, cols, pet_count)
    slots = list(_slots(ox, oy, oz, sp, cols, pet_count))
    occ = _slot_cells(slots)
    mx = ox + ((used - 1) * sp) // 2
    cmds: List[str] = []

    # 清场盖过树顶/屋脊 + 草地地板
    cmds += _fill(x1, oy, z1, x2, oy + 8, z2, "minecraft:air")
    cmds += _fill(x1, oy - 1, z1, x2, oy - 1, z2, "minecraft:grass_block")

    # 单层栅栏 + 间隔原木柱灯
    for bx1, bz1, bx2, bz2 in ((x1, z1, x2, z1), (x1, z2, x2, z2),
                               (x1, z1, x1, z2), (x2, z1, x2, z2)):
        cmds += _fill(bx1, oy, bz1, bx2, oy, bz2, "minecraft:oak_fence")
    posts = {(x1, z1), (x1, z2), (x2, z1), (x2, z2)}
    for px in range(x1 + 4, x2 - 1, 6):
        posts.add((px, z1)); posts.add((px, z2))
    for pz in range(z1 + 4, z2 - 1, 6):
        posts.add((x1, pz)); posts.add((x2, pz))
    for px, pz in sorted(posts):
        cmds += _fill(px, oy, pz, px, oy + 1, pz, "minecraft:oak_log")
        cmds += _set(px, oy + 2, pz, "minecraft:lantern")

    # 北门（开着）+ 门柱
    cmds += _set(mx, oy, z1, "minecraft:oak_fence_gate[facing=north,open=true]")
    for px in (mx - 1, mx + 1):
        cmds += _fill(px, oy, z1, px, oy + 1, z1, "minecraft:oak_log")
        cmds += _set(px, oy + 2, z1, "minecraft:lantern")

    # 主路 dirt_path（北门纵贯）+ 每排横路 stone_bricks
    for pz in range(z1 + 1, z2):
        if (mx, pz) not in occ:
            cmds += _set(mx, oy - 1, pz, "minecraft:dirt_path")
            occ.add((mx, pz))
    for r in range(rows):
        pz = oz + r * sp + 2
        if pz < z2:
            for px in range(x1 + 1, x2):
                if (px, pz) not in occ:
                    cmds += _set(px, oy - 1, pz, "minecraft:stone_bricks")
                    occ.add((px, pz))

    # 每宠半开放窝棚：北侧矮墙 + 四柱 + 双排拼色楼梯顶 + 屋脊，槽位正上方不封死
    for idx, (sx, sy, sz) in enumerate(slots):
        hw = min(3, max(1, sp - 1))
        hx0 = sx - (hw - 1) // 2
        hx1 = hx0 + hw - 1
        if hw == 3 and sz - 2 > z1 and hx0 > x1 and hx1 < x2:
            cmds += _fill(hx0, sy, sz - 2, hx1, sy + 1, sz - 2, "minecraft:oak_planks")
            for px in (hx0, hx1):
                for pz in (sz - 2, sz + 1):
                    if (px, pz) not in occ:
                        post = "minecraft:oak_log" if pz == sz - 2 else "minecraft:oak_fence"
                        cmds += _fill(px, sy, pz, px, sy + 2, pz, post)
                        occ.add((px, pz))
            for px in range(hx0, hx1 + 1):
                cmds += _set(px, sy + 3, sz - 2, "minecraft:spruce_stairs[facing=south,half=bottom]")
                cmds += _set(px, sy + 3, sz - 1, "minecraft:oak_stairs[facing=north,half=bottom]")
            cmds += _fill(hx0, sy + 4, sz - 2, hx1, sy + 4, sz - 2, "minecraft:spruce_slab[type=bottom]")
            cmds += _fill(hx0, sy, sz - 1, hx1, sy, sz - 1, _CARPETS[idx % len(_CARPETS)])
            for px in range(hx0, hx1 + 1):
                occ.add((px, sz - 1)); occ.add((px, sz - 2))
        # 食盆 + 干草捆/南瓜
        bx = sx + 2 if sx + 2 < x2 else sx - 2
        if (bx, sz + 1) not in occ:
            cmds += _set(bx, sy, sz + 1, _pick(("minecraft:cauldron", "minecraft:composter"), sx, sz, 7))
            occ.add((bx, sz + 1))
        for dx, dz, blk in ((sx - 2, sz + 1, "minecraft:hay_block"),
                            (sx + 2, sz - 1, "minecraft:pumpkin")):
            if x1 < dx < x2 and z1 < dz < z2 and (dx, dz) not in occ:
                cmds += _set(dx, sy, dz, blk)
                occ.add((dx, dz))

    # 角落池塘：候选四角，选第一个不撞槽位/窝棚的
    for cx, cz in ((x2 - 3, z2 - 3), (x1 + 3, z2 - 3), (x2 - 3, z1 + 3), (x1 + 3, z1 + 3)):
        ring = [(x, z) for x in range(cx - 2, cx + 3) for z in range(cz - 2, cz + 3)]
        # 池塘只避槽位与窝棚（小径是地板层，可被沙岸覆盖）
        hard = _slot_cells(slots)
        for sx, _sy, sz in slots:
            for px in range(sx - 1, sx + 2):
                hard.add((px, sz - 1)); hard.add((px, sz - 2))
        if not all(x1 < x < x2 and z1 < z < z2 and (x, z) not in hard for x, z in ring):
            continue
        cmds += _fill(cx - 2, oy - 1, cz - 2, cx + 2, oy - 1, cz + 2, "minecraft:sandstone")
        cmds += _fill(cx - 1, oy - 1, cz - 1, cx + 1, oy - 1, cz + 1, "minecraft:water")
        for dx, dz in ((0, 0), (-1, 0), (1, 0)):
            cmds += _set(cx + dx, oy, cz + dz, "minecraft:lily_pad")
        occ.update(ring)
        break

    # 树（角落内侧，不同高度）+ 长椅 + 主路灯
    trees = 0
    for tx, tz, th in ((x1 + 1, z1 + 1, 4), (x2 - 1, z1 + 1, 5), (x1 + 1, z2 - 1, 5)):
        if trees >= 3 or (tx, tz) in occ:
            continue
        cmds += _tree(tx, oy, tz, th)
        occ.add((tx, tz))
        trees += 1
    for px in range(x1 + 1, x2 - 1):
        if (px, z2 - 1) not in occ and (px + 1, z2 - 1) not in occ:
            for ex in (px, px + 1):
                cmds += _set(ex, oy, z2 - 1, "minecraft:oak_stairs[facing=north,half=bottom]")
                occ.add((ex, z2 - 1))
            break
    k = 0
    for pz in range(z1 + 3, z2 - 1, 6):
        lx = mx - 2 if k % 2 == 0 else mx + 2
        if x1 < lx < x2 and (lx, pz) not in occ:
            cmds += _lamp(lx, oy, pz)
            occ.add((lx, pz))
        k += 1

    cmds += _scatter_flowers(x1 + 1, z1 + 1, x2 - 1, z2 - 1, oy, occ, 16, 11)
    return cmds


def build_graveyard_decor_commands(mc_cfg: Dict[str, Any], tomb_count: int) -> List[str]:
    """墓园景观：入口拱门/长明灯/祭坛/枯树/混铺地面/苔石墙（幂等）。"""
    zc = _zone(mc_cfg, "graveyard_zone")
    if zc is None or tomb_count <= 0:
        return []
    ox, oy, oz, sp, cols = zc
    x1, z1, x2, z2, rows, used = _bounds(ox, oz, sp, cols, tomb_count, z_extra=1)
    slots = list(_slots(ox, oy, oz, sp, cols, tomb_count))
    occ = _slot_cells(slots)
    occ.add((ox - 1, oz - 1))  # alive board 告示牌保留位，装饰不占
    mx = ox + ((used - 1) * sp) // 2
    cmds: List[str] = []

    cmds += _fill(x1, oy, z1, x2, oy + 8, z2, "minecraft:air")
    cmds += _fill(x1, oy - 1, z1, x2, oy - 1, z2, "minecraft:podzol")
    # 地面确定性混铺（只动地板层，不碰槽位地板由墓碑命令后写覆盖）
    for px in range(x1 + 1, x2):
        for pz in range(z1 + 1, z2):
            h = _hash2(px, pz, 21) % 100
            if h < 12:
                cmds += _set(px, oy - 1, pz, "minecraft:coarse_dirt")
            elif h < 20:
                cmds += _set(px, oy - 1, pz, "minecraft:cobblestone")

    # 苔石墙边界 + 柱顶灵魂灯笼
    for bx1, bz1, bx2, bz2 in ((x1, z1, x2, z1), (x1, z2, x2, z2),
                               (x1, z1, x1, z2), (x2, z1, x2, z2)):
        cmds += _fill(bx1, oy, bz1, bx2, oy, bz2, "minecraft:mossy_stone_brick_wall")
    posts = {(x1, z1), (x1, z2), (x2, z1), (x2, z2)}
    for px in range(x1 + 4, x2 - 1, 6):
        posts.add((px, z1)); posts.add((px, z2))
    for pz in range(z1 + 4, z2 - 1, 6):
        posts.add((x1, pz)); posts.add((x2, pz))
    for px, pz in sorted(posts):
        cmds += _fill(px, oy, pz, px, oy + 1, pz, "minecraft:mossy_stone_brick_wall")
        cmds += _set(px, oy + 2, pz, "minecraft:soul_lantern")

    # 北侧入口拱门：柱高4 + 横梁 + 楼梯檐口 + 悬挂灵魂灯 + 铁栏杆装饰
    cmds += _fill(mx - 1, oy, z1, mx + 1, oy + 3, z1, "minecraft:air")
    for px in (mx - 2, mx + 2):
        cmds += _fill(px, oy, z1, px, oy + 3, z1, "minecraft:stone_bricks")
    cmds += _fill(mx - 2, oy + 4, z1, mx + 2, oy + 4, z1, "minecraft:stone_bricks")
    cmds += _set(mx - 2, oy + 4, z1, "minecraft:stone_brick_stairs[facing=east,half=bottom]")
    cmds += _set(mx + 2, oy + 4, z1, "minecraft:stone_brick_stairs[facing=west,half=bottom]")
    cmds += _fill(mx - 1, oy + 5, z1, mx + 1, oy + 5, z1, "minecraft:stone_brick_slab[type=bottom]")
    cmds += _set(mx, oy + 3, z1, "minecraft:soul_lantern[hanging=true]")
    for px in (mx - 3, mx + 3):
        if x1 < px < x2:
            cmds += _fill(px, oy, z1, px, oy + 2, z1, "minecraft:iron_bars")
    # 南侧开口
    cmds += _fill(mx, oy, z2, mx, oy + 2, z2, "minecraft:air")

    # 主路 dirt_path + 每排碑前 cobblestone 横路
    for pz in range(z1 + 1, z2):
        if (mx, pz) not in occ:
            cmds += _set(mx, oy - 1, pz, "minecraft:dirt_path")
            occ.add((mx, pz))
    for r in range(rows):
        pz = oz + r * sp + 2
        if pz < z2:
            for px in range(x1 + 1, x2):
                if (px, pz) not in occ:
                    cmds += _set(px, oy - 1, pz, "minecraft:cobblestone")
                    occ.add((px, pz))

    # 每碑长明灯（黑石垫）+ 碑后枯花
    for sx, sy, sz in slots:
        lx = sx + 2 if sx + 2 < x2 else sx - 2
        if (lx, sz + 1) not in occ:
            cmds += _set(lx, sy, sz + 1, "minecraft:polished_blackstone_slab[type=bottom]")
            cmds += _set(lx, sy + 1, sz + 1, "minecraft:soul_lantern")
            occ.add((lx, sz + 1))
        if (sx, sz - 1) not in occ:
            cmds += _set(sx, sy, sz - 1,
                         _pick(("minecraft:wither_rose", "minecraft:dead_bush"), sx, sz, 31))
            occ.add((sx, sz - 1))

    # 枯树（深色橡木少叶）+ 角落祭坛蜡烛
    for tx, tz, th in ((x1 + 1, z1 + 1, 4), (x2 - 1, z2 - 1, 5)):
        if (tx, tz) in occ:
            continue
        cmds += _fill(tx, oy, tz, tx, oy + th - 1, tz, "minecraft:dark_oak_log")
        cmds += _set(tx + 1, oy + th - 2, tz, "minecraft:dark_oak_log")
        cmds += _set(tx, oy + th, tz, "minecraft:dark_oak_leaves[persistent=true]")
        occ.add((tx, tz))
    ax, az = x1 + 1, z2 - 1
    if (ax, az) not in occ and (ax + 1, az) not in occ:
        cmds += _fill(ax, oy, az, ax + 1, oy, az, "minecraft:polished_blackstone")
        cmds += _set(ax, oy + 1, az, "minecraft:blackstone")
        cmds += _set(ax + 1, oy + 1, az, "minecraft:candle[lit=true,candles=3]")
        occ.add((ax, az)); occ.add((ax + 1, az))
    return cmds


def build_visitor_decor_commands(mc_cfg: Dict[str, Any], visitor_count: int) -> List[str]:
    """访客驿站景观：橡木拱门/窝垫/盆栽/小径/灯笼柱/花丛（幂等）。"""
    zc = _zone(mc_cfg, "visitor_zone")
    if zc is None or visitor_count <= 0:
        return []
    ox, oy, oz, sp, cols = zc
    x1, z1, x2, z2, rows, used = _bounds(ox, oz, sp, cols, visitor_count)
    slots = list(_slots(ox, oy, oz, sp, cols, visitor_count))
    occ = _slot_cells(slots)
    mx = ox + ((used - 1) * sp) // 2
    cmds: List[str] = []

    cmds += _fill(x1, oy, z1, x2, oy + 7, z2, "minecraft:air")
    cmds += _fill(x1, oy - 1, z1, x2, oy - 1, z2, "minecraft:moss_block")
    for bx1, bz1, bx2, bz2 in ((x1, z1, x2, z1), (x1, z2, x2, z2),
                               (x1, z1, x1, z2), (x2, z1, x2, z2)):
        cmds += _fill(bx1, oy, bz1, bx2, oy, bz2, "minecraft:oak_fence")
    for px, pz in ((x1, z1), (x1, z2), (x2, z1), (x2, z2)):
        cmds += _fill(px, oy, pz, px, oy + 1, pz, "minecraft:oak_log")
        cmds += _set(px, oy + 2, pz, "minecraft:lantern")

    # 北侧橡木小拱门
    cmds += _fill(mx - 1, oy, z1, mx + 1, oy + 2, z1, "minecraft:air")
    for px in (mx - 2, mx + 2):
        if x1 <= px <= x2:
            cmds += _fill(px, oy, z1, px, oy + 2, z1, "minecraft:oak_log")
    cmds += _fill(mx - 2, oy + 3, z1, mx + 2, oy + 3, z1, "minecraft:oak_planks")
    cmds += _set(mx, oy + 2, z1, "minecraft:lantern[hanging=true]")

    for pz in range(z1 + 1, z2):
        if (mx, pz) not in occ:
            cmds += _set(mx, oy - 1, pz, "minecraft:dirt_path")
            occ.add((mx, pz))
    for idx, (sx, sy, sz) in enumerate(slots):
        cmds += _set(sx, sy - 1, sz, "minecraft:oak_planks")
        px = sx + 2 if sx + 2 < x2 else sx - 2
        if (px, sz + 1) not in occ:
            cmds += _set(px, sy, sz + 1, _POTTED[idx % len(_POTTED)])
            occ.add((px, sz + 1))
    for pz in (z1 + 2, z2 - 2):
        for lx in (mx - 2, mx + 2):
            if x1 < lx < x2 and (lx, pz) not in occ:
                cmds += _lamp(lx, oy, pz)
                occ.add((lx, pz))
    cmds += _scatter_flowers(x1 + 1, z1 + 1, x2 - 1, z2 - 1, oy, occ, 10, 51)
    return cmds


def build_link_road_commands(mc_cfg: Dict[str, Any], pet_count: int, tomb_count: int) -> List[str]:
    """宠物园东门 ↔ 墓园西门连接道路（坐标由两园边界推导，幂等）。

    两园 y 不同、z 范围无交集、间距不合理时返回 []，绝不写死绝对坐标。
    须在两园 decor 之后执行：开门洞会覆盖边界栅栏/墙。
    """
    g = _zone(mc_cfg, "garden_zone")
    t = _zone(mc_cfg, "graveyard_zone")
    if g is None or t is None or pet_count <= 0 or tomb_count <= 0:
        return []
    gx, gy, gz, gsp, gcols = g
    tx, ty, tz, tsp, tcols = t
    if gy != ty:
        return []
    gx1, gz1, gx2, gz2, _gr, _gu = _bounds(gx, gz, gsp, gcols, pet_count)
    tx1, tz1, tx2, tz2, _tr, _tu = _bounds(tx, tz, tsp, tcols, tomb_count, z_extra=1)
    if tx1 <= gx2:  # 只支持墓园在宠物园东侧的既有布局
        return []
    lo, hi = max(gz1, tz1), min(gz2, tz2)
    if lo + 2 > hi:  # 交集至少容纳宽 3 道路
        return []
    rz = (lo + hi) // 2
    xs, xe = gx2 + 1, tx1 - 1
    if xe - xs + 1 < 2 or xe - xs + 1 > 96:
        return []
    oy = gy
    cmds: List[str] = []
    # 路基清场 + 路面（中间圆石、两侧石砖）+ 路缘草地
    cmds += _fill(xs, oy, rz - 2, xe, oy + 5, rz + 2, "minecraft:air")
    cmds += _fill(xs, oy - 1, rz - 2, xe, oy - 1, rz + 2, "minecraft:grass_block")
    cmds += _fill(xs, oy - 1, rz - 1, xe, oy - 1, rz + 1, "minecraft:stone_bricks")
    cmds += _fill(xs, oy - 1, rz, xe, oy - 1, rz, "minecraft:cobblestone")
    # 两端门洞（宽3高3）+ 门柱灯
    for wall_x, soul in ((gx2, False), (tx1, True)):
        cmds += _fill(wall_x, oy, rz - 1, wall_x, oy + 2, rz + 1, "minecraft:air")
        cmds += _fill(wall_x, oy - 1, rz - 1, wall_x, oy - 1, rz + 1, "minecraft:stone_bricks")
        for pz in (rz - 2, rz + 2):
            pillar = "minecraft:stone_bricks" if soul else "minecraft:oak_log"
            cmds += _fill(wall_x, oy, pz, wall_x, oy + 1, pz, pillar)
            cmds += _set(wall_x, oy + 2, pz,
                         "minecraft:soul_lantern" if soul else "minecraft:lantern")
    # 路灯交错 + 路缘花草（确定性）
    lamp_cells = set()
    k = 0
    for px in range(xs + 2, xe, 6):
        pz = rz - 2 if k % 2 == 0 else rz + 2
        cmds += _lamp(px, oy, pz)
        lamp_cells.add((px, pz))
        k += 1
    for px in range(xs, xe + 1):
        for pz in (rz - 2, rz + 2):
            if (px, pz) in lamp_cells or _hash2(px, pz, 61) % 3:
                continue
            cmds += _set(px, oy, pz, _pick(_FLOWERS, px, pz, 62))
    return cmds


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
        snbt_text_component(line, "aqua" if i == 0 else "gray", bold=False, use_snbt_compound=use_snbt_comp)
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
            ("\n" + head_line3, "gray", False),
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
