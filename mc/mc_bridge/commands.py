"""MC 1.21 命令构建器与 SNBT 语法校验器。"""
from __future__ import annotations

import json
import math
from typing import Any, Dict, List, Optional, Tuple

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


def variant_nbt_snbt(variant: Dict[str, Any]) -> str:
    """把品种外观变体 dict 序列化为 SNBT 字段串（空 dict 返回空串）。"""
    parts: List[str] = []
    for key, val in variant.items():
        if isinstance(val, bool):
            parts.append(f"{key}:{'1b' if val else '0b'}")
        elif isinstance(val, str):
            parts.append(f"{key}:{snbt_str(val)}")
        else:
            parts.append(f"{key}:{val}")
    return ",".join(parts)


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
    spacing = max(3, int(cfg.get("spacing", 8)))
    cols = max(1, int(cfg.get("columns", 6)))
    return ox, oy, oz, spacing, cols


def _bounds(ox, oz, spacing, cols, count, z_extra=0):
    """园区边界：槽位四周留 5~6 格景观带（窝棚/拱门/池塘/树/内场灯网）。

    版图放大版：默认宠物间距 8、墓碑间距 6、每行 6 槽，
    样例（6 宠/4 碑）两园面积约为旧版图（间距 5/4、每行 4 槽）的 2 倍以上。
    """
    rows = (count + cols - 1) // cols
    used = min(count, cols)
    return (ox - 5, oz - 6,
            ox + (used - 1) * spacing + 5,
            oz + (rows - 1) * spacing + 5 + z_extra, rows, used)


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
    """高亮路灯柱：灯柱 + 海晶灯座（15 级）+ 灯笼 + 隐形 light 方块补满光照。

    灵魂灯笼本身只有 10 级，单靠它夜里发暗；海晶灯座与 light[level=15]
    把每盏灯的实际照度顶满，灯体本身也看得见、不是贴图效果。
    """
    blk = "minecraft:soul_lantern" if soul else "minecraft:lantern"
    post = "minecraft:polished_blackstone_wall" if soul else "minecraft:oak_fence"
    return (_set(x, y, z, post)
            + _set(x, y + 1, z, "minecraft:sea_lantern")
            + _set(x, y + 2, z, blk)
            + _set(x, y + 3, z, "minecraft:light[level=15]"))


def _bright_post(x, y, z, post: str, soul: bool = False) -> List[str]:
    """边界柱灯：柱身 + 海晶灯座 + 灯笼 + light 方块（与 _lamp 同照度）。"""
    blk = "minecraft:soul_lantern" if soul else "minecraft:lantern"
    return (_set(x, y, z, post)
            + _set(x, y + 1, z, "minecraft:sea_lantern")
            + _set(x, y + 2, z, blk)
            + _set(x, y + 3, z, "minecraft:light[level=15]"))


def _interior_lamps(x1, z1, x2, z2, oy, occ, soul: bool = False) -> List[str]:
    """内场灯网：每 5 格一盏高亮灯柱铺满园区内部。

    版图放大后只靠边界/主路灯，槽位之间夜里照度会掉到个位数；
    内场灯网与边界灯同照度，保证全园夜晚最低照度不低于加亮版口径。
    """
    out = []
    for px in range(x1 + 3, x2 - 1, 5):
        for pz in range(z1 + 3, z2 - 1, 5):
            if (px, pz) not in occ:
                out += _lamp(px, oy, pz, soul=soul)
                occ.add((px, pz))
    return out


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
    # 南侧多留 4 格草坪带放大池塘与长椅区，窝棚排不挤
    x1, z1, x2, z2, rows, used = _bounds(ox, oz, sp, cols, pet_count, z_extra=4)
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
    for px in range(x1 + 3, x2 - 1, 3):
        posts.add((px, z1)); posts.add((px, z2))
    for pz in range(z1 + 3, z2 - 1, 3):
        posts.add((x1, pz)); posts.add((x2, pz))
    for px, pz in sorted(posts):
        cmds += _bright_post(px, oy, pz, "minecraft:oak_log")

    # 北门（开着）+ 门柱
    cmds += _set(mx, oy, z1, "minecraft:oak_fence_gate[facing=north,open=true]")
    for px in (mx - 1, mx + 1):
        cmds += _bright_post(px, oy, z1, "minecraft:oak_log")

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
        # 窝棚顶灯：间距拉开后窝内不留暗角（灯笼 + 满级 light 方块）
        cmds += _set(sx, sy + 3, sz + 1, "minecraft:lantern[hanging=true]")
        cmds += _set(sx, sy + 4, sz - 1, "minecraft:light[level=15]")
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

    # 大池塘（7x7 沙岸/5x5 水面）：全园扫描候选位，优先靠角，选第一个不撞槽位/窝棚的
    hard = _slot_cells(slots)
    for sx, _sy, sz in slots:
        for px in range(sx - 1, sx + 2):
            hard.add((px, sz - 1)); hard.add((px, sz - 2))
    pond_cands = sorted(
        ((cx, cz) for cx in range(x1 + 4, x2 - 3) for cz in range(z1 + 4, z2 - 3)),
        key=lambda c: min(abs(c[0] - kx) + abs(c[1] - kz)
                          for kx, kz in ((x1, z1), (x2, z1), (x1, z2), (x2, z2))))
    for cx, cz in pond_cands:
        ring = [(x, z) for x in range(cx - 3, cx + 4) for z in range(cz - 3, cz + 4)]
        if not all(x1 < x < x2 and z1 < z < z2 and (x, z) not in hard for x, z in ring):
            continue
        cmds += _fill(cx - 3, oy - 1, cz - 3, cx + 3, oy - 1, cz + 3, "minecraft:sandstone")
        cmds += _fill(cx - 2, oy - 1, cz - 2, cx + 2, oy - 1, cz + 2, "minecraft:water")
        cmds += _set(cx, oy - 1, cz, "minecraft:sea_lantern")  # 池底灯，夜里水面发光不留暗格
        for dx, dz in ((0, 0), (-1, 1), (1, -1), (-2, -1), (2, 1)):
            cmds += _set(cx + dx, oy, cz + dz, "minecraft:lily_pad")
        occ.update(ring)
        # 池塘角灯：水面占地不插灯，岸角补两盏防暗角
        for lx, lz in ((cx - 3, cz + 3), (cx + 3, cz - 3)):
            cmds += _lamp(lx, oy, lz)
        break

    # 树（角落内侧，不同高度）+ 长椅 + 主路灯
    trees = 0
    for tx, tz, th in ((x1 + 1, z1 + 1, 4), (x2 - 1, z1 + 1, 5), (x1 + 1, z2 - 1, 5),
                       (x2 - 1, z2 - 1, 4), (x1 + 1, (z1 + z2) // 2, 5), (x2 - 1, (z1 + z2) // 2, 4)):
        if trees >= 6 or (tx, tz) in occ:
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
    for pz in range(z1 + 2, z2 - 1, 3):
        for lx in (mx - 2, mx + 2):
            if x1 < lx < x2 and (lx, pz) not in occ:
                cmds += _lamp(lx, oy, pz)
                occ.add((lx, pz))
    # 路面嵌海晶灯地砖（每 4 格一盏，夜里路面本身发亮）
    for pz in range(z1 + 2, z2 - 1, 4):
        cmds += _set(mx, oy - 1, pz, "minecraft:sea_lantern")
    for r in range(rows):
        pz = oz + r * sp + 2
        if pz < z2:
            for px in range(x1 + 2, x2 - 1, 4):
                cmds += _set(px, oy - 1, pz, "minecraft:sea_lantern")

    cmds += _interior_lamps(x1, z1, x2, z2, oy, occ)
    cmds += _scatter_flowers(x1 + 1, z1 + 1, x2 - 1, z2 - 1, oy, occ, 40, 11)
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
    # 每座碑旁的长明烛保留位（x+2,z），避免内场灯网/路面盖掉它
    for sx, _sy, sz in slots:
        occ.add((sx + 2, sz))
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
    for px in range(x1 + 3, x2 - 1, 3):
        posts.add((px, z1)); posts.add((px, z2))
    for pz in range(z1 + 3, z2 - 1, 3):
        posts.add((x1, pz)); posts.add((x2, pz))
    for px, pz in sorted(posts):
        cmds += _bright_post(px, oy, pz, "minecraft:mossy_stone_brick_wall", soul=True)

    # 北侧入口拱门：柱高4 + 横梁 + 楼梯檐口 + 悬挂灵魂灯 + 铁栏杆装饰
    cmds += _fill(mx - 1, oy, z1, mx + 1, oy + 3, z1, "minecraft:air")
    for px in (mx - 2, mx + 2):
        cmds += _fill(px, oy, z1, px, oy + 3, z1, "minecraft:stone_bricks")
    cmds += _fill(mx - 2, oy + 4, z1, mx + 2, oy + 4, z1, "minecraft:stone_bricks")
    cmds += _set(mx - 2, oy + 4, z1, "minecraft:stone_brick_stairs[facing=east,half=bottom]")
    cmds += _set(mx + 2, oy + 4, z1, "minecraft:stone_brick_stairs[facing=west,half=bottom]")
    cmds += _fill(mx - 1, oy + 5, z1, mx + 1, oy + 5, z1, "minecraft:stone_brick_slab[type=bottom]")
    cmds += _set(mx, oy + 3, z1, "minecraft:soul_lantern[hanging=true]")
    cmds += _set(mx, oy + 2, z1, "minecraft:light[level=15]")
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
        for lx in (sx - 2, sx + 2):
            if x1 < lx < x2 and (lx, sz + 1) not in occ:
                cmds += _set(lx, sy, sz + 1, "minecraft:sea_lantern")
                cmds += _set(lx, sy + 1, sz + 1, "minecraft:soul_lantern")
                cmds += _set(lx, sy + 2, sz + 1, "minecraft:light[level=15]")
                occ.add((lx, sz + 1))
        if (sx, sz - 1) not in occ:
            cmds += _set(sx, sy, sz - 1,
                         _pick(("minecraft:wither_rose", "minecraft:dead_bush"), sx, sz, 31))
            occ.add((sx, sz - 1))

    # 主路两侧长明灯柱（每 3 格）+ 路面嵌海晶灯
    for pz in range(z1 + 2, z2 - 1, 3):
        for lx in (mx - 2, mx + 2):
            if x1 < lx < x2 and (lx, pz) not in occ:
                cmds += _lamp(lx, oy, pz, soul=True)
                occ.add((lx, pz))
    for pz in range(z1 + 2, z2 - 1, 4):
        cmds += _set(mx, oy - 1, pz, "minecraft:sea_lantern")

    cmds += _interior_lamps(x1, z1, x2, z2, oy, occ, soul=True)

    # 枯树（深色橡木少叶）+ 角落祭坛蜡烛
    for tx, tz, th in ((x1 + 1, z1 + 1, 4), (x2 - 1, z2 - 1, 5), (x2 - 1, z1 + 1, 4)):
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


def build_graveyard_message_board_commands(mc_cfg: Dict[str, Any], tomb_count: int) -> List[str]:
    """墓园入口内侧的纪念留言墙：4 块可编辑木牌 + 浮空指引。

    木牌只在缺失时放置，玩家已经写下的留言不会被后续同步覆盖；浮空指引
    每次造景重建。木牌不涂蜡，右键即可原生编辑。
    """
    zc = _zone(mc_cfg, "graveyard_zone")
    if zc is None or tomb_count <= 0:
        return []
    ox, oy, oz, sp, cols = zc
    x1, z1, x2, z2, rows, used = _bounds(ox, oz, sp, cols, tomb_count, z_extra=1)
    board_z = z1 + 2
    board_xs = [x1 + 1, x1 + 2, x1 + 3, x1 + 4]
    if board_xs[-1] >= x2:
        return []
    use_snbt_comp = (mc_cfg.get("world") or {}).get("sign_format") == "snbt"
    cmds: List[str] = ["kill @e[tag=yssb_grave_board_label]"]
    for px in board_xs:
        # 已有木牌（包括玩家写了字的）保持原样，只补缺失的空白牌
        cmds.append(
            f"execute unless block {px} {oy} {board_z} minecraft:oak_sign run "
            f"setblock {px} {oy} {board_z} minecraft:oak_sign[rotation=0]"
        )
    label_text = snbt_multiline_text_display(
        [
            ("纪念留言墙", "gold", True),
            ("右键空白木牌写下想说的话", "white", False),
        ],
        use_snbt_compound=use_snbt_comp,
    )
    label_snbt = (
        f"{{billboard:\"center\",see_through:0b,line_width:200,"
        f"background:-1879048192,Tags:[\"yssb_grave_board_label\"],text:{label_text}}}"
    )
    cmds.append(
        f"summon minecraft:text_display {board_xs[0] + 2.0} {round(oy + 2.2, 2)} {board_z + 0.5} {label_snbt}"
    )
    return cmds


def build_tomb_light_dispatch_function(tombs: List[MappedTombstone],
                                       mc_cfg: Dict[str, Any]) -> str:
    """生成墓碑点灯查表：按执行位置（墓碑交互框）找到对应碑位并点亮长明烛。"""
    lines = ["# 由 mc_bridge 自动生成：按墓碑交互位置识别碑位并点亮碑旁长明烛"]
    gy = (mc_cfg or {}).get("graveyard_zone") or {}
    for tomb in tombs:
        idx = _bind_slot_index(tomb.slot_id)
        x, y, z = _zone_slot_xyz(gy, idx)
        candle_x = x + 2
        selector = f"@e[tag=yssb_tomb_interact,tag=yssb_{tomb.slot_id},distance=..1.5]"
        lines.append(
            f"execute if entity {selector} run "
            f"setblock {candle_x} {y} {z} minecraft:candle[lit=true]"
        )
        lines.append(
            f"execute if entity {selector} run particle minecraft:flame "
            f"{candle_x + 0.5:.1f} {y + 1.0:.1f} {z + 0.5:.1f} 0.12 0.25 0.12 0.01 8 force"
        )
        lines.append(
            f"execute if entity {selector} run particle minecraft:soul_fire_flame "
            f"{candle_x + 0.5:.1f} {y + 1.0:.1f} {z + 0.5:.1f} 0.1 0.2 0.1 0.01 4 force"
        )
        lines.append(
            f"execute if entity {selector} run scoreboard players set @s yssb_tmp 1"
        )
    if not tombs:
        lines.append("# 当前没有可点灯的墓碑")
    return "\n".join(lines) + "\n"


def _visitor_layout_count(mc_cfg: Dict[str, Any], visitor_count: int) -> int:
    """访客驿站布局槽数：按 max_visitors（默认 18）定容，不随当前访客增减。

    夜景造景与灯网覆盖整座驿站；当前访客只决定实际入住实体，不再让
    空驿站在夜里变成黑块或只亮一个槽位。
    """
    vz = (mc_cfg or {}).get("visitor_zone") or {}
    try:
        cap = int(vz.get("max_visitors", 18))
    except (TypeError, ValueError):
        cap = 18
    return max(1, int(visitor_count), cap)


def build_visitor_decor_commands(mc_cfg: Dict[str, Any], visitor_count: int) -> List[str]:
    """访客驿站景观：橡木拱门/窝垫/盆栽/小径/灯笼柱/花丛（幂等）。

    无访客（visitor_count=0）时也按 max_visitors（默认 18）铺满整座驿站
    场地、窝垫、盆栽、拱门、灯网与花丛，夜里不会变成黑块；实际访客
    数量只影响随后生成的访客实体，不缩减照明与造景范围。
    """
    zc = _zone(mc_cfg, "visitor_zone")
    if zc is None:
        return []
    ox, oy, oz, sp, cols = zc
    layout_count = _visitor_layout_count(mc_cfg, visitor_count)
    x1, z1, x2, z2, rows, used = _bounds(ox, oz, sp, cols, layout_count)
    layout_slots = list(_slots(ox, oy, oz, sp, cols, layout_count))
    occ = _slot_cells(layout_slots)
    mx = ox + ((used - 1) * sp) // 2
    cmds: List[str] = []

    cmds += _fill(x1, oy, z1, x2, oy + 7, z2, "minecraft:air")
    cmds += _fill(x1, oy - 1, z1, x2, oy - 1, z2, "minecraft:moss_block")
    for bx1, bz1, bx2, bz2 in ((x1, z1, x2, z1), (x1, z2, x2, z2),
                               (x1, z1, x1, z2), (x2, z1, x2, z2)):
        cmds += _fill(bx1, oy, bz1, bx2, oy, bz2, "minecraft:oak_fence")
    for px, pz in ((x1, z1), (x1, z2), (x2, z1), (x2, z2)):
        cmds += _bright_post(px, oy, pz, "minecraft:oak_log")

    # 北侧橡木小拱门
    cmds += _fill(mx - 1, oy, z1, mx + 1, oy + 2, z1, "minecraft:air")
    for px in (mx - 2, mx + 2):
        if x1 <= px <= x2:
            cmds += _fill(px, oy, z1, px, oy + 2, z1, "minecraft:oak_log")
    cmds += _fill(mx - 2, oy + 3, z1, mx + 2, oy + 3, z1, "minecraft:oak_planks")
    cmds += _set(mx, oy + 2, z1, "minecraft:lantern[hanging=true]")
    cmds += _set(mx, oy + 4, z1, "minecraft:sea_lantern")
    cmds += _set(mx, oy + 5, z1, "minecraft:light[level=15]")

    for pz in range(z1 + 1, z2):
        if (mx, pz) not in occ:
            cmds += _set(mx, oy - 1, pz, "minecraft:dirt_path")
            occ.add((mx, pz))
    for idx, (sx, sy, sz) in enumerate(layout_slots):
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
    cmds += _interior_lamps(x1, z1, x2, z2, oy, occ)
    cmds += _scatter_flowers(x1 + 1, z1 + 1, x2 - 1, z2 - 1, oy, occ, 24, 51)
    return cmds


VISITOR_BIND_OFFSET = 10000


def _bind_slot_index(slot_id: str) -> int:
    """从 pet_3 / vis_17 这类槽位 id 取数字索引；异常时退回 0。"""
    try:
        return max(0, int(str(slot_id).rsplit("_", 1)[-1]))
    except (TypeError, ValueError, IndexError):
        return 0


def build_bind_desks_commands(mc_cfg: Dict[str, Any]) -> List[str]:
    """访客驿站入口服务区：名片台 / 账号绑定台 / 寻宠台 / 合影点（幂等重建）。

    两个交互框位于服务台正上方 1 格，避免实心台面挡住右键命中；
    每次造景同步先清掉旧实体再重建，位置随 visitor_zone 配置变化。
    """
    zc = _zone(mc_cfg, "visitor_zone")
    if zc is None:
        return []
    ox, oy, oz, sp, cols = zc
    x1, z1, x2, z2, rows, used = _bounds(
        ox, oz, sp, cols, _visitor_layout_count(mc_cfg, 0))
    arch_x = ox + ((used - 1) * sp) // 2
    desk_z = z1 + 2
    bind_x, find_x = arch_x - 3, arch_x + 3
    cards_x = arch_x - 9
    hunt_x = arch_x - 15
    use_snbt_comp = (mc_cfg.get("world") or {}).get("sign_format") == "snbt"

    cmds: List[str] = []
    for tag in ("yssb_bind_desk", "yssb_bind_desk_label",
                "yssb_find_desk", "yssb_find_desk_label",
                "yssb_cards_desk", "yssb_cards_desk_label",
                "yssb_photo_desk", "yssb_photo_desk_label",
                "yssb_hunt_desk", "yssb_hunt_desk_label",
                "yssb_report_desk", "yssb_report_desk_label",
                "yssb_lang_desk", "yssb_lang_desk_label",
                "yssb_music_desk", "yssb_music_desk_label",
                "yssb_escape_desk", "yssb_escape_desk_label"):
        cmds.append(f"kill @e[tag={tag}]")

    desks = (
        (bind_x, "minecraft:lectern[facing=south]", "yssb_bind_desk", "yssb_bind_desk_label",
         [("访客账号绑定台 Bind Desk", "gold", True),
          ("右键进入绑定 Right-click to bind", "white", False)]),
        (find_x, "minecraft:lodestone", "yssb_find_desk", "yssb_find_desk_label",
         [("寻宠台 Find Pet", "aqua", True),
          ("右键指引绑定宠物 Right-click", "white", False)]),
    )
    for px, block, tag, label_tag, label_lines in desks:
        # 清掉可能落在台位上的花草/灯，保证服务台与浮空牌不被遮挡
        cmds += _fill(px, oy, desk_z, px, oy + 2, desk_z, "minecraft:air")
        cmds += _set(px, oy, desk_z, block)
        cmds.append(
            f"summon minecraft:interaction {px} {oy + 1} {desk_z} "
            f"{{width:1.6f,height:1.8f,response:1b,Tags:[\"yssb_desk\",{snbt_str(tag)}]}}"
        )
        label_text = snbt_multiline_text_display(label_lines, use_snbt_compound=use_snbt_comp)
        cmds.append(
            f"summon minecraft:text_display {px} {oy + 2.2} {desk_z} "
            f"{{billboard:\"center\",see_through:0b,line_width:220,"
            f"background:-1879048192,Tags:[{snbt_str(label_tag)}],text:{label_text}}}"
        )

    # 访客名片台：右键查看当前全部访客的公开名片目录（独立 advancement）
    cmds += _fill(cards_x, oy, desk_z, cards_x, oy + 2, desk_z, "minecraft:air")
    cmds += _set(cards_x, oy, desk_z, "minecraft:bookshelf")
    cmds.append(
        f"summon minecraft:interaction {cards_x} {oy + 1} {desk_z} "
        f"{{width:1.6f,height:1.8f,response:1b,Tags:[{snbt_str('yssb_cards_desk')}]}}"
    )
    cards_label_text = snbt_multiline_text_display(
        [
            ("访客名片台 Visitor Cards", "aqua", True),
            ("右键查看公开名片 Right-click", "white", False),
        ],
        use_snbt_compound=use_snbt_comp,
    )
    cmds.append(
        f"summon minecraft:text_display {cards_x} {oy + 2.2} {desk_z} "
        f"{{billboard:\"center\",see_through:0b,line_width:220,"
        f"background:-1879048192,Tags:[\"yssb_cards_desk_label\"],text:{cards_label_text}}}"
    )

    # 寻宝台：小游戏交互入口（独立 advancement）
    cmds += _fill(hunt_x, oy, desk_z, hunt_x, oy + 2, desk_z, "minecraft:air")
    cmds += _set(hunt_x, oy, desk_z, "minecraft:gold_block")
    cmds.append(
        f"summon minecraft:interaction {hunt_x} {oy + 1} {desk_z} "
        f"{{width:1.6f,height:1.8f,response:1b,Tags:[{snbt_str('yssb_hunt_desk')}]}}"
    )
    hunt_label_text = snbt_multiline_text_display(
        [("寻宝台 Treasure Hunt", "gold", True), ("右键开始寻宝 Right-click", "white", False)],
        use_snbt_compound=use_snbt_comp,
    )
    cmds.append(
        f"summon minecraft:text_display {hunt_x} {oy + 2.2} {desk_z} "
        f"{{billboard:\"center\",see_through:0b,line_width:200,"
        f"background:-1879048192,Tags:[\"yssb_hunt_desk_label\"],text:{hunt_label_text}}}"
    )

    # 合影点：入口中轴地垫，右键让当前访客面向镜头并在 3 秒后闪光
    photo_x = arch_x
    cmds += _fill(photo_x, oy, desk_z, photo_x, oy + 2, desk_z, "minecraft:air")
    cmds += _set(photo_x, oy - 1, desk_z, "minecraft:light_blue_carpet")
    cmds.append(
        f"summon minecraft:interaction {photo_x} {oy} {desk_z} "
        f"{{width:1.6f,height:1.8f,response:1b,Tags:[{snbt_str('yssb_photo_desk')}]}}"
    )
    photo_label_text = snbt_multiline_text_display(
        [("合影点 Photo Spot", "light_purple", True), ("右键访客面向镜头 Right-click", "white", False)],
        use_snbt_compound=use_snbt_comp,
    )
    cmds.append(
        f"summon minecraft:text_display {photo_x} {oy + 2.2} {desk_z} "
        f"{{billboard:\"center\",see_through:0b,line_width:160,"
        f"background:-1879048192,Tags:[\"yssb_photo_desk_label\"],text:{photo_label_text}}}"
    )

    # 语言 / 音乐 / 入口回程三台（入口服务区西侧，双语标签，幂等重建）
    control_desks = (
        (arch_x - 18, "minecraft:bookshelf", "yssb_lang_desk", "yssb_lang_desk_label",
         [("🌐 语言 Language", "aqua", True), ("右键切换 Right-click", "white", False)]),
        (arch_x - 12, "minecraft:jukebox", "yssb_music_desk", "yssb_music_desk_label",
         [("🎵 音乐 Music", "yellow", True), ("右键开关 Right-click", "white", False)]),
        (arch_x - 6, "minecraft:respawn_anchor", "yssb_escape_desk", "yssb_escape_desk_label",
         [("🏠 回入口 Spawn", "green", True), ("右键回到入口 Return", "white", False)]),
    )
    for px, block, tag, label_tag, label_lines in control_desks:
        cmds += _fill(px, oy, desk_z, px, oy + 2, desk_z, "minecraft:air")
        cmds += _set(px, oy, desk_z, block)
        cmds.append(
            f"summon minecraft:interaction {px} {oy + 1} {desk_z} "
            f"{{width:1.6f,height:1.8f,response:1b,Tags:[{snbt_str(tag)}]}}"
        )
        ctl_label_text = snbt_multiline_text_display(label_lines, use_snbt_compound=use_snbt_comp)
        cmds.append(
            f"summon minecraft:text_display {px} {oy + 2.2} {desk_z} "
            f"{{billboard:\"center\",see_through:0b,line_width:200,"
            f"background:-1879048192,Tags:[{snbt_str(label_tag)}],text:{ctl_label_text}}}"
        )
    return cmds


def build_bind_capture_pet_function(pets: List[MappedPet]) -> str:
    """生成绑定模式下的宠物槽位捕获函数（执行位置须在宠物交互框处）。"""
    lines = ["# 由 mc_bridge 自动生成：绑定模式下记录被右键的宠物槽位（0=无目标）"]
    for pet in pets:
        idx = _bind_slot_index(pet.slot_id)
        lines.append(
            f"execute if score @s yssb_bind_try matches 0 if entity "
            f"@e[tag=yssb_pet,tag=yssb_{pet.slot_id},limit=1,sort=nearest,distance=..4] "
            f"run scoreboard players set @s yssb_bind_try {idx + 1}"
        )
    if not pets:
        lines.append("# 当前没有可绑定的服务器宠物")
    return "\n".join(lines) + "\n"


def build_bind_capture_visitor_function(visitors: List[MappedVisitor]) -> str:
    """生成绑定模式下的访客槽位捕获函数（访客分数从 10001 起）。"""
    lines = ["# 由 mc_bridge 自动生成：绑定模式下记录被右键的访客槽位（0=无目标）"]
    for vis in visitors:
        idx = _bind_slot_index(vis.slot_id)
        lines.append(
            f"execute if score @s yssb_bind_try matches 0 if entity "
            f"@e[tag=yssb_visitor,tag=yssb_{vis.slot_id},limit=1,sort=nearest,distance=..4] "
            f"run scoreboard players set @s yssb_bind_try {VISITOR_BIND_OFFSET + idx + 1}"
        )
    if not visitors:
        lines.append("# 当前没有可绑定的访客宠物")
    return "\n".join(lines) + "\n"


def _zone_slot_xyz(zone_cfg: Dict[str, Any], idx: int) -> Tuple[int, int, int]:
    """按园区配置把槽位号换算成展示坐标，配置异常时退回 0。"""
    try:
        origin = zone_cfg["origin"]
        spacing = max(3, int(zone_cfg.get("spacing", 8)))
        cols = max(1, int(zone_cfg.get("columns", 6)))
        return _slot_coords(origin, idx, spacing, cols)
    except (KeyError, TypeError, ValueError):
        return 0, 0, 0


def build_find_bound_function(pets: List[MappedPet], visitors: List[MappedVisitor],
                              mc_cfg: Dict[str, Any]) -> str:
    """生成寻宠查表函数：按账号绑定分数给出目标名字、槽位坐标并高亮目标。"""
    lines = ["# 由 mc_bridge 自动生成：按账号绑定分数定位宠物/访客"]
    gz = (mc_cfg or {}).get("garden_zone") or {}
    vz = (mc_cfg or {}).get("visitor_zone") or {}

    def add_target(code: int, kind_tag: str, slot_tag: str, name: str,
                   x: int, y: int, z: int, zone_label: str, zone_label_en: str) -> None:
        safe = sanitize_display_text(str(name), max_len=40, fallback="无名")
        zh_parts = [
            {"text": "[寻宠台] ", "color": "gold"},
            {"text": "账号已绑定 ", "color": "#e2e8f0"},
            {"text": safe, "color": "aqua", "bold": True},
            {"text": f"（{zone_label} x={x} y={y} z={z}），已高亮 15 秒。", "color": "gray"},
        ]
        en_parts = [
            {"text": "[Find Pet] ", "color": "gold"},
            {"text": "Bound account: ", "color": "#e2e8f0"},
            {"text": safe, "color": "aqua", "bold": True},
            {"text": f" ({zone_label_en} x={x} y={y} z={z}), highlighted 15s.", "color": "gray"},
        ]
        zh_tellraw = "tellraw @s " + json.dumps(zh_parts, ensure_ascii=False, separators=(",", ":"))
        en_tellraw = "tellraw @s " + json.dumps(en_parts, ensure_ascii=False, separators=(",", ":"))
        selector = f"@e[tag={kind_tag},tag={slot_tag},limit=1]"
        check = f"execute if score @s yssb_bind matches {code}"
        lines.append(f"{check} unless score @s yssb_lang matches 1 run {zh_tellraw}")
        lines.append(f"{check} if score @s yssb_lang matches 1 run {en_tellraw}")
        lines.append(f"{check} run scoreboard players set @s yssb_tmp 1")
        lines.append(f"{check} as {selector} run effect give @s minecraft:glowing 15 0 true")
        lines.append(
            f"{check} as {selector} at @s run "
            f"particle minecraft:happy_villager ~ ~1 ~ 0.5 0.7 0.5 0.02 16 normal"
        )
        lines.append(
            f"{check} as {selector} at @s run "
            f"particle minecraft:end_rod ~ ~1.6 ~ 0.3 0.6 0.3 0.02 6 normal"
        )

    for pet in pets:
        idx = _bind_slot_index(pet.slot_id)
        x, y, z = _zone_slot_xyz(gz, idx)
        add_target(idx + 1, "yssb_pet", f"yssb_{pet.slot_id}", pet.name,
                   x, y, z, "宠物园窝位", "pet garden slot")
    for vis in visitors:
        idx = _bind_slot_index(vis.slot_id)
        x, y, z = _zone_slot_xyz(vz, idx)
        add_target(VISITOR_BIND_OFFSET + idx + 1, "yssb_visitor",
                   f"yssb_{vis.slot_id}", vis.name, x, y, z, "访客驿站槽位", "visitor station slot")
    if not pets and not visitors:
        lines.append("# 当前园区没有可查找的宠物")
    return "\n".join(lines) + "\n"


def build_visitor_cards_function(visitors: List[MappedVisitor]) -> str:
    """生成访客名片目录：一次右键输出当前全部访客的公开 5 字段（双语）。"""
    lines = ["# 由 mc_bridge 自动生成：当前访客公开名片目录（仅 5 个公开字段，双语）"]
    if not visitors:
        zh = [
            {"text": "[访客名片] ", "color": "aqua", "bold": True},
            {"text": "当前没有访客宠物名片。", "color": "#cbd5e1"},
        ]
        en = [
            {"text": "[Visitor Cards] ", "color": "aqua", "bold": True},
            {"text": "No visitor pet cards yet.", "color": "#cbd5e1"},
        ]
        lines.append("execute unless score @s yssb_lang matches 1 run tellraw @s " + json.dumps(zh, ensure_ascii=False, separators=(",", ":")))
        lines.append("execute if score @s yssb_lang matches 1 run tellraw @s " + json.dumps(en, ensure_ascii=False, separators=(",", ":")))
        return "\n".join(lines) + "\n"
    zh_parts = [
        {"text": "[访客名片] ", "color": "aqua", "bold": True},
        {"text": f"共 {len(visitors)} 位 · 仅展示公开名片字段\n", "color": "white"},
    ]
    en_parts = [
        {"text": "[Visitor Cards] ", "color": "aqua", "bold": True},
        {"text": f"{len(visitors)} visitors · public fields only\n", "color": "white"},
    ]
    for i, vis in enumerate(visitors, 1):
        name = sanitize_display_text(vis.name, max_len=24, fallback="无名访客")
        species = sanitize_display_text(vis.species, max_len=16, fallback="神秘品种")
        status = sanitize_display_text(vis.status, max_len=16, fallback="状态未知")
        garden = sanitize_display_text(vis.garden, max_len=24, fallback="匿名园子")
        vit = f"{vis.vitality}%" if vis.vitality is not None else "保密"
        zh_parts.append({"text": f"{i}. ", "color": "gray"})
        zh_parts.append({"text": name, "color": "aqua", "bold": True})
        zh_parts.append({
            "text": f"｜{species}｜{status}｜体力 {vit}｜来自「{garden}」",
            "color": "#e2e8f0",
        })
        en_parts.append({"text": f"{i}. ", "color": "gray"})
        en_parts.append({"text": name, "color": "aqua", "bold": True})
        en_parts.append({
            "text": f" | {species} | {status} | vitality {vit} | from \"{garden}\"",
            "color": "#e2e8f0",
        })
        if i != len(visitors):
            zh_parts.append({"text": "\n", "color": "white"})
            en_parts.append({"text": "\n", "color": "white"})
    lines.append("execute unless score @s yssb_lang matches 1 run tellraw @s " + json.dumps(zh_parts, ensure_ascii=False, separators=(",", ":")))
    lines.append("execute if score @s yssb_lang matches 1 run tellraw @s " + json.dumps(en_parts, ensure_ascii=False, separators=(",", ":")))
    return "\n".join(lines) + "\n"


def _visitor_photo_spot(mc_cfg: Dict[str, Any]):
    """合影点（入口中轴摄影师位）的坐标；未配置访客驿站时返回 None。"""
    zc = _zone(mc_cfg, "visitor_zone")
    if zc is None:
        return None
    ox, oy, oz, sp, cols = zc
    x1, z1, x2, z2, rows, used = _bounds(
        ox, oz, sp, cols, _visitor_layout_count(mc_cfg, 0))
    return ox + ((used - 1) * sp) // 2, oy, z1 + 2


def build_photo_pose_function(visitors: List[MappedVisitor],
                              mc_cfg: Dict[str, Any]) -> str:
    """生成合影姿势：每位当前访客回到自己的槽位并面向入口合影点。"""
    lines = ["# 由 mc_bridge 自动生成：合影时访客回到槽位并面向入口合影点"]
    spot = _visitor_photo_spot(mc_cfg)
    if spot is None:
        lines.append("# 未配置访客驿站，无法生成合影机位")
        return "\n".join(lines) + "\n"
    if not visitors:
        lines.append("# 当前没有可合影的访客")
        return "\n".join(lines) + "\n"
    cam_x, cam_y, cam_z = spot
    vz = (mc_cfg or {}).get("visitor_zone") or {}
    for vis in visitors:
        idx = _bind_slot_index(vis.slot_id)
        x, y, z = _zone_slot_xyz(vz, idx)
        dx = cam_x - x
        dz = cam_z - z
        yaw = math.degrees(math.atan2(-dx, dz))
        horiz = max(0.1, math.hypot(dx, dz))
        pitch = -math.degrees(math.atan2((cam_y + 1.6) - (y + 0.8), horiz))
        lines.append(
            f"tp @e[tag=yssb_visitor,tag=yssb_{vis.slot_id},limit=1] "
            f"{x} {y} {z} {yaw:.1f} {pitch:.1f}"
        )
    return "\n".join(lines) + "\n"


def _pet_report_flags(pet: MappedPet) -> List[str]:
    """晨报里给单只宠物标注需要关注的状态标签。"""
    flags: List[str] = []
    if not pet.online:
        flags.append("宕机躺平")
    if pet.high_load:
        flags.append("高负载")
    if pet.hungry:
        flags.append("流量吃紧")
    if pet.full_disk:
        flags.append("磁盘满")
    if pet.dying:
        flags.append("续费临期")
    return flags


def _hunt_targets(pets: List[MappedPet], visitors: List[MappedVisitor]) -> List[Dict[str, str]]:
    """寻宝目标顺序：先服务器宠物，再访客宠物；三张生成函数共用此顺序。"""
    targets: List[Dict[str, str]] = []
    for pet in pets:
        name = sanitize_display_text(pet.name, max_len=28, fallback="无名宠物")
        species = sanitize_display_text(pet.species, max_len=16, fallback="神秘品种")
        status = sanitize_display_text(pet.status_tag, max_len=16, fallback="状态未知")
        targets.append({
            "kind": "pet",
            "kind_tag": "yssb_pet",
            "slot_tag": f"yssb_{pet.slot_id}",
            "name": name,
            "zone": "宠物园",
            "zone_en": "Pet Garden",
            "clue": f"目标在宠物园：品种「{species}」、状态「{status}」、名字共 {len(name)} 个字。",
            "clue_en": f"Target in the Pet Garden: species \"{species}\", status \"{status}\", name has {len(name)} characters.",
        })
    for vis in visitors:
        name = sanitize_display_text(vis.name, max_len=24, fallback="无名访客")
        species = sanitize_display_text(vis.species, max_len=16, fallback="神秘品种")
        status = sanitize_display_text(vis.status, max_len=16, fallback="状态未知")
        garden = sanitize_display_text(vis.garden, max_len=24, fallback="匿名园子")
        targets.append({
            "kind": "visitor",
            "kind_tag": "yssb_visitor",
            "slot_tag": f"yssb_{vis.slot_id}",
            "name": name,
            "zone": "访客驿站",
            "zone_en": "Visitor Station",
            "clue": f"目标在访客驿站：来自「{garden}」、品种「{species}」、状态「{status}」、名字共 {len(name)} 个字。",
            "clue_en": f"Target in the Visitor Station: from \"{garden}\", species \"{species}\", status \"{status}\", name has {len(name)} characters.",
        })
    return targets


def build_hunt_roll_function(pets: List[MappedPet], visitors: List[MappedVisitor]) -> str:
    """寻宝台随机选宝并公布线索（每次重开覆盖上一轮）。"""
    targets = _hunt_targets(pets, visitors)
    n = len(targets)
    lines = [
        "# 由 mc_bridge 自动生成：寻宝台随机目标与线索",
        "scoreboard players set #hunt_target yssb_hunt 0",
        "scoreboard players set #hunt_active yssb_hunt 0",
        f"scoreboard players set #hunt_total yssb_hunt {n}",
    ]
    if n == 0:
        lines.append("execute if score #hunt_total yssb_hunt matches 0 run function yssb:hunt/no_target")
        return "\n".join(lines) + "\n"
    lines.append("execute if score #hunt_total yssb_hunt matches 1.. run scoreboard players set #hunt_active yssb_hunt 1")
    lines.append(
        f"execute if score #hunt_total yssb_hunt matches 1.. store result score "
        f"#hunt_target yssb_hunt run random value 1..{n}"
    )
    for i, target in enumerate(targets, 1):
        zh_parts = [
            {"text": "[寻宝台] ", "color": "gold"},
            {"text": "寻宝开始！", "color": "green"},
            {"text": target["clue"] + " 找到它即可领取宝藏！", "color": "#e2e8f0"},
        ]
        en_parts = [
            {"text": "[Treasure Hunt] ", "color": "gold"},
            {"text": "Hunt started! ", "color": "green"},
            {"text": target["clue_en"] + " Find it to claim the treasure!", "color": "#e2e8f0"},
        ]
        zh_run = json.dumps(zh_parts, ensure_ascii=False, separators=(",", ":"))
        en_run = json.dumps(en_parts, ensure_ascii=False, separators=(",", ":"))
        lines.append(
            f"execute if score #hunt_active yssb_hunt matches 1 "
            f"if score #hunt_target yssb_hunt matches {i} "
            f"as @a unless score @s yssb_lang matches 1 run tellraw @s {zh_run}"
        )
        lines.append(
            f"execute if score #hunt_active yssb_hunt matches 1 "
            f"if score #hunt_target yssb_hunt matches {i} "
            f"as @a if score @s yssb_lang matches 1 run tellraw @s {en_run}"
        )
    return "\n".join(lines) + "\n"


def _hunt_home(mc_cfg: Dict[str, Any], target: Dict[str, str]):
    """返回寻宝目标所在槽位的坐标；用于只在槽位区块已加载时判断目标失踪。"""
    zone_key = "garden_zone" if target["kind"] == "pet" else "visitor_zone"
    zc = _zone(mc_cfg, zone_key)
    if zc is None:
        return None
    ox, oy, oz, sp, cols = zc
    idx = _bind_slot_index(target["slot_tag"].removeprefix("yssb_"))
    return ox + (idx % cols) * sp, oy, oz + (idx // cols) * sp


def build_hunt_check_function(pets: List[MappedPet], visitors: List[MappedVisitor],
                              mc_cfg: Optional[Dict[str, Any]] = None) -> str:
    """寻宝命中/目标失踪检测：玩家靠近目标宠物即获胜。"""
    targets = _hunt_targets(pets, visitors)
    lines = ["# 由 mc_bridge 自动生成：寻宝命中与目标失踪检测"]
    for i, target in enumerate(targets, 1):
        ent = f"@e[tag={target['kind_tag']},tag={target['slot_tag']}"
        lines.append(
            f"execute if score #hunt_active yssb_hunt matches 1 "
            f"if score #hunt_target yssb_hunt matches {i} "
            f"as @a[gamemode=!spectator] at @s if entity {ent},distance=..3] "
            f"run function yssb:hunt/found"
        )
        home = _hunt_home(mc_cfg or {}, target)
        if home is not None:
            # 只在目标槽位区块已加载时判断失踪，避免把未加载区块误判成宠物消失
            lines.append(
                f"execute if score #hunt_active yssb_hunt matches 1 "
                f"if score #hunt_target yssb_hunt matches {i} "
                f"if loaded {home[0]} {home[1]} {home[2]} unless entity {ent}] "
                f"run function yssb:hunt/target_lost"
            )
    if not targets:
        lines.append("# 当前没有可藏宝的宠物或访客")
    return "\n".join(lines) + "\n"


def build_hunt_reveal_function(pets: List[MappedPet], visitors: List[MappedVisitor]) -> str:
    """寻宝成功时公布本轮藏宝宠物名字与所在区域。"""
    targets = _hunt_targets(pets, visitors)
    lines = ["# 由 mc_bridge 自动生成：寻宝成功后公布目标"]
    for i, target in enumerate(targets, 1):
        zh_parts = [
            {"text": "[寻宝台] ", "color": "gold"},
            {"text": "本轮藏宝宠物：", "color": "gray"},
            {"text": target["name"], "color": "aqua", "bold": True},
            {"text": f"（{target['zone']}）", "color": "gray"},
        ]
        en_parts = [
            {"text": "[Treasure Hunt] ", "color": "gold"},
            {"text": "The treasure pet was: ", "color": "gray"},
            {"text": target["name"], "color": "aqua", "bold": True},
            {"text": f" ({target['zone_en']})", "color": "gray"},
        ]
        zh_run = json.dumps(zh_parts, ensure_ascii=False, separators=(",", ":"))
        en_run = json.dumps(en_parts, ensure_ascii=False, separators=(",", ":"))
        lines.append(
            f"execute if score #hunt_target yssb_hunt matches {i} "
            f"as @a unless score @s yssb_lang matches 1 run tellraw @s {zh_run}"
        )
        lines.append(
            f"execute if score #hunt_target yssb_hunt matches {i} "
            f"as @a if score @s yssb_lang matches 1 run tellraw @s {en_run}"
        )
    if not targets:
        lines.append("# 当前没有可公布的目标")
    return "\n".join(lines) + "\n"


def _report_attention_pet(pets: List[MappedPet]):
    """挑出晨报最该关注的一只宠物，返回 (宠物, 标签列表)。"""
    weights = {"宕机躺平": 50, "高负载": 40, "流量吃紧": 30, "磁盘满": 20, "续费临期": 10}
    best = None
    best_flags: List[str] = []
    best_score = -1
    for pet in pets:
        flags = _pet_report_flags(pet)
        if not flags:
            continue
        score = max(weights.get(flag, 1) for flag in flags)
        if score > best_score:
            best, best_flags, best_score = pet, flags, score
    return best, best_flags


def _report_counts(pets: List[MappedPet], tombs: List[MappedTombstone],
                   visitors: List[MappedVisitor], raw_accounts: List[Dict[str, Any]]):
    online = sum(1 for pet in pets if pet.online)
    alive = sum(
        1 for acc in raw_accounts
        if str(acc.get("status") or "").lower() in ("alive", "dying")
    )
    return len(pets), online, len(visitors), alive, len(tombs)


def build_morning_report_commands(mc_cfg: Dict[str, Any], pets: List[MappedPet],
                                  tombs: List[MappedTombstone],
                                  visitors: List[MappedVisitor],
                                  raw_accounts: List[Dict[str, Any]],
                                  garden: Dict[str, Any]) -> List[str]:
    """访客驿站服务区晨报牌：实体牌面 + 当前数据摘要（每次同步刷新，幂等）。"""
    zc = _zone(mc_cfg, "visitor_zone")
    if zc is None:
        return []
    ox, oy, oz, sp, cols = zc
    x1, z1, x2, z2, rows, used = _bounds(
        ox, oz, sp, cols, _visitor_layout_count(mc_cfg, 0))
    arch_x = ox + ((used - 1) * sp) // 2
    report_x, report_z = arch_x + 9, z1 + 2
    use_snbt_comp = (mc_cfg.get("world") or {}).get("sign_format") == "snbt"
    garden_name = sanitize_display_text(
        (garden or {}).get("nickname") or "匿名园子", max_len=20, fallback="园子")
    pet_n, online_n, vis_n, alive_n, tomb_n = _report_counts(
        pets, tombs, visitors, raw_accounts)
    attention, attention_flags = _report_attention_pet(pets)
    if attention is not None:
        attention_line = f"今日关注：{attention.name}（{' / '.join(attention_flags)}）"
    elif pets:
        attention_line = "园子平稳，早安"
    else:
        attention_line = "暂无服务器宠物，早安"
    summary_lines = [
        (f"晨报牌 Morning Report · {garden_name}", "gold", True),
        (f"宠物 Pets {pet_n} (在线 online {online_n}) · 访客 visitors {vis_n}", "white", False),
        (f"AI存活 alive {alive_n} · 墓园 graves {tomb_n}", "white", False),
        (attention_line, "aqua" if attention is not None else "green", False),
        ("右键 Right-click · 查看详细晨报", "gray", False),
    ]
    label_text = snbt_multiline_text_display(summary_lines, use_snbt_compound=use_snbt_comp)
    label_snbt = (
        f"{{billboard:\"center\",see_through:0b,line_width:300,"
        f"background:-1879048192,Tags:[\"yssb_report_desk_label\"],text:{label_text}}}"
    )
    cmds: List[str] = [
        "kill @e[tag=yssb_report_desk]",
        "kill @e[tag=yssb_report_desk_label]",
    ]
    cmds += _fill(report_x, oy, report_z, report_x, oy + 3, report_z, "minecraft:air")
    cmds += _set(report_x, oy, report_z, "minecraft:oak_planks")
    cmds.append(
        f"summon minecraft:interaction {report_x} {oy + 1} {report_z} "
        f"{{width:1.6f,height:1.8f,response:1b,Tags:[\"yssb_report_desk\"]}}"
    )
    cmds.append(
        f"summon minecraft:text_display {report_x + 0.5} {oy + 2.6} {report_z + 0.5} {label_snbt}"
    )
    return cmds


def build_morning_report_function(pets: List[MappedPet], tombs: List[MappedTombstone],
                                  visitors: List[MappedVisitor],
                                  raw_accounts: List[Dict[str, Any]],
                                  garden: Dict[str, Any]) -> str:
    """右键晨报牌时输出的详细晨报（只含公开/计数信息，数据来自当前同步结果）。"""
    garden_name = sanitize_display_text(
        (garden or {}).get("nickname") or "匿名园子", max_len=20, fallback="园子")
    pet_n, online_n, vis_n, alive_n, tomb_n = _report_counts(
        pets, tombs, visitors, raw_accounts)
    zh_parts = [
        {"text": f"[晨报牌 · {garden_name}] ", "color": "gold", "bold": True},
        {"text": f"宠物 {pet_n} 只（在线 {online_n}）｜访客 {vis_n} 位｜AI账号存活 {alive_n}｜墓园 {tomb_n} 座", "color": "white"},
    ]
    en_parts = [
        {"text": f"[Morning Report · {garden_name}] ", "color": "gold", "bold": True},
        {"text": f"Pets {pet_n} (online {online_n}) | visitors {vis_n} | AI alive {alive_n} | graves {tomb_n}", "color": "white"},
    ]
    attention, attention_flags = _report_attention_pet(pets)
    if attention is not None:
        zh_parts += [
            {"text": "\n今日关注：", "color": "gray"},
            {"text": attention.name, "color": "aqua", "bold": True},
            {"text": f"（{' / '.join(attention_flags)}）", "color": "#e2e8f0"},
        ]
        en_parts += [
            {"text": "\nToday's focus: ", "color": "gray"},
            {"text": attention.name, "color": "aqua", "bold": True},
            {"text": f" ({' / '.join(attention_flags)})", "color": "#e2e8f0"},
        ]
    elif pets:
        zh_parts.append({"text": "\n园子平稳，早安。", "color": "green"})
        en_parts.append({"text": "\nGarden steady, good morning.", "color": "green"})
    else:
        zh_parts.append({"text": "\n暂无服务器宠物记录。", "color": "gray"})
        en_parts.append({"text": "\nNo server pet records yet.", "color": "gray"})
    if pets:
        zh_parts.append({"text": "\n宠物明细：", "color": "gray"})
        en_parts.append({"text": "\nPet details:", "color": "gray"})
        for pet in pets:
            flags = _pet_report_flags(pet)
            zh_parts += [
                {"text": "\n· ", "color": "gray"},
                {"text": sanitize_display_text(pet.name, max_len=28, fallback="无名宠物"), "color": "aqua"},
                {"text": f"：{sanitize_display_text(pet.status_tag, max_len=16, fallback='状态未知')}", "color": "#e2e8f0"},
                {"text": (f"｜{' / '.join(flags)}" if flags else "｜状态良好"), "color": "#cbd5e1"},
            ]
            en_parts += [
                {"text": "\n· ", "color": "gray"},
                {"text": sanitize_display_text(pet.name, max_len=28, fallback="unnamed pet"), "color": "aqua"},
                {"text": f": {sanitize_display_text(pet.status_tag, max_len=16, fallback='unknown')}", "color": "#e2e8f0"},
                {"text": (f" | {' / '.join(flags)}" if flags else " | healthy"), "color": "#cbd5e1"},
            ]
    zh_parts.append({"text": "\n访客名片可到入口「访客名片台」右键查看。", "color": "gray"})
    en_parts.append({"text": "\nSee visitor cards at the entrance Visitor Cards desk.", "color": "gray"})
    zh_run = json.dumps(zh_parts, ensure_ascii=False, separators=(",", ":"))
    en_run = json.dumps(en_parts, ensure_ascii=False, separators=(",", ":"))
    return (
        "# 由 mc_bridge 自动生成：晨报牌详细晨报（双语）\n"
        + "execute unless score @s yssb_lang matches 1 run tellraw @s " + zh_run + "\n"
        + "execute if score @s yssb_lang matches 1 run tellraw @s " + en_run + "\n"
    )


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
            cmds += _bright_post(wall_x, oy, pz, pillar, soul=soul)
    # 路灯交错 + 路缘花草（确定性）
    lamp_cells = set()
    for px in range(xs + 1, xe, 3):
        for pz in (rz - 2, rz + 2):
            cmds += _lamp(px, oy, pz)
            lamp_cells.add((px, pz))
    for px in range(xs + 1, xe, 4):
        cmds += _set(px, oy - 1, rz, "minecraft:sea_lantern")
    for px in range(xs, xe + 1):
        for pz in (rz - 2, rz + 2):
            if (px, pz) in lamp_cells or _hash2(px, pz, 61) % 3:
                continue
            cmds += _set(px, oy, pz, _pick(_FLOWERS, px, pz, 62))
    return cmds



# ---- 大世界扩展（玻尔 deepseek-v4.1-flash-1214 设计、人工适配现有坐标系）----
# 总版图约 200x128：北林间路/小山观景台/东北幽林，南池塘湿地/花海，
# 三旧区（宠物园/墓园/访客驿站）为保护区不写，环路+支路连接七区。
# 全部固定坐标 fill/setblock 幂等；散布用确定性哈希；地形只在保护区外抬升。

_FLOWER_SEA = ("minecraft:pink_petals", "minecraft:poppy", "minecraft:oxeye_daisy",
               "minecraft:cornflower", "minecraft:allium", "minecraft:red_tulip",
               "minecraft:orange_tulip", "minecraft:white_tulip", "minecraft:azure_bluet")


def _spruce_tree(x, y, z, height: int = 7) -> List[str]:
    out = _fill(x, y, z, x, y + height - 1, z, "minecraft:spruce_log")
    for dy, r in ((height - 4, 2), (height - 3, 1), (height - 2, 2), (height - 1, 1)):
        out += _fill(x - r, y + dy, z - r, x + r, y + dy, z + r,
                     "minecraft:spruce_leaves[persistent=true]")
    out += _set(x, y + height, z, "minecraft:spruce_leaves[persistent=true]")
    return out


def _cherry_tree(x, y, z, height: int = 5) -> List[str]:
    out = _fill(x, y, z, x, y + height - 1, z, "minecraft:cherry_log")
    top = y + height
    out += _fill(x - 2, top - 1, z - 2, x + 2, top - 1, z + 2,
                 "minecraft:cherry_leaves[persistent=true]")
    out += _fill(x - 1, top, z - 1, x + 1, top, z + 1,
                 "minecraft:cherry_leaves[persistent=true]")
    out += _set(x, top + 1, z, "minecraft:cherry_leaves[persistent=true]")
    return out


def _road_h(cmds, x1, x2, z, oy, soul=False):
    """宽 3 横路：中线石砖、两侧泥土路，路灯每 6 格交错、路面嵌海晶灯。

    在 y=oy+2 再铺一条满级 light 连续线，避免路灯之间出现 9 级暗点。
    """
    cmds += _fill(x1, oy, z - 1, x2, oy + 4, z + 1, "minecraft:air")
    cmds += _fill(x1, oy - 1, z - 1, x2, oy - 1, z + 1, "minecraft:dirt_path")
    cmds += _fill(x1, oy - 1, z, x2, oy - 1, z, "minecraft:stone_bricks")
    for px in range(x1 + 3, x2, 6):
        cmds += _set(px, oy - 1, z, "minecraft:sea_lantern")
        side = z - 2 if (px // 6) % 2 else z + 2
        cmds += _lamp(px, oy, side, soul=soul)
    cmds += _fill(x1, oy + 2, z, x2, oy + 2, z,
                  "minecraft:light[level=15] replace minecraft:air")


def _road_v(cmds, x, z1, z2, oy, soul=False):
    """宽 3 纵路，并在 y=oy+2 铺满级 light 连续线。"""
    cmds += _fill(x - 1, oy, z1, x + 1, oy + 4, z2, "minecraft:air")
    cmds += _fill(x - 1, oy - 1, z1, x + 1, oy - 1, z2, "minecraft:dirt_path")
    cmds += _fill(x, oy - 1, z1, x, oy - 1, z2, "minecraft:stone_bricks")
    for pz in range(z1 + 3, z2, 6):
        cmds += _set(x, oy - 1, pz, "minecraft:sea_lantern")
        side = x - 2 if (pz // 6) % 2 else x + 2
        cmds += _lamp(side, oy, pz, soul=soul)
    cmds += _fill(x, oy + 2, z1, x, oy + 2, z2,
                  "minecraft:light[level=15] replace minecraft:air")


def build_world_expansion_commands(mc_cfg: Dict[str, Any], pet_count: int,
                                   tomb_count: int) -> List[str]:
    """大世界扩展：装配 helpers H 并调用 expansion2 三段组装入口。"""
    from .expansion2 import build_world_expansion_commands2
    H = {
        "fill": _fill,
        "set": _set,
        "lamp": _lamp,
        "hash2": _hash2,
        "pick": _pick,
        "zone": _zone,
        "spruce": _spruce_tree,
        "cherry": _cherry_tree,
        "tree": _tree,
        "road_h": _road_h,
        "road_v": _road_v,
    }
    return build_world_expansion_commands2(mc_cfg, pet_count, tomb_count, H)


def _head_light_rows(x1: int, z1: int, x2: int, z2: int, oy: int) -> List[str]:
    """在 y=oy+1（站立头部层）沿 x 铺满级光方块线，只替换空气。

    树冠、屋顶和窝棚会遮挡 y=oy+2 的灯线，头部层灯线补足树下与檐下暗点，
    使用 replace air 保留原有灯具、告示牌和建筑方块。
    light 方块无碰撞体积、可穿过，也不阻挡方块光（离线照度审计与真客户端
    实测均已确认），因此放在 y=oy+1 不会卡住玩家；这样才能让灯线位于树冠
    下方向地面送光，保证夜间全园最低照度 10 级。地面到灯线 1 格、step=6
    时最远水平 3 格，15-1-3=11，叠加路灯与海晶灯后最暗不低于 10 级。
    """
    zs = list(range(min(z1, z2), max(z1, z2) + 1, 6))
    if zs[-1] != max(z1, z2):
        zs.append(max(z1, z2))
    out: List[str] = []
    for pz in zs:
        out += _fill(min(x1, x2), oy + 1, pz, max(x1, x2), oy + 1, pz,
                     "minecraft:light[level=15] replace minecraft:air")
    return out


def build_park_head_light_commands(mc_cfg: Dict[str, Any], pet_count: int,
                                   tomb_count: int, visitor_count: int) -> List[str]:
    """全园夜间兜底补光：三旧区 + 林间路/幽林/池塘/花海头部层光方块线。

    这些命令在宠物/墓碑/访客实体命令之后执行，只替换空气，不破坏已有建筑；
    与 y=oy+2 灯线、高亮路灯共同保证离线 BFS 与真服暗点复核不低于 10 级。
    """
    cmds: List[str] = []
    g = _zone(mc_cfg, "garden_zone")
    if g is not None and pet_count > 0:
        ox, oy, oz, sp, cols = g
        x1, z1, x2, z2, _rows, _used = _bounds(ox, oz, sp, cols, pet_count, z_extra=4)
        cmds += _head_light_rows(x1, z1, x2, z2, oy)
    t = _zone(mc_cfg, "graveyard_zone")
    if t is not None and tomb_count > 0:
        tox, toy, toz, tsp, tcols = t
        x1, z1, x2, z2, _rows, _used = _bounds(tox, toz, tsp, tcols, tomb_count, z_extra=1)
        cmds += _head_light_rows(x1, z1, x2, z2, toy)
    v = _zone(mc_cfg, "visitor_zone")
    if v is not None:
        vox, voy, voz, vsp, vcols = v
        x1, z1, x2, z2, _rows, _used = _bounds(
            vox, voz, vsp, vcols, _visitor_layout_count(mc_cfg, visitor_count))
        cmds += _head_light_rows(x1, z1, x2, z2, voy)
    if g is not None and pet_count > 0:
        gx, gy, gz, _gsp, _gcols = g
        if (t is not None and t[1] != gy) or (v is not None and v[1] != gy):
            return cmds
        for x1, z1, x2, z2 in (
            (gx - 70, gz - 54, gx - 26, gz - 26),
            (gx + 62, gz - 54, gx + 104, gz - 27),
            (gx - 68, gz + 20, gx - 10, gz + 54),
            (gx + 2, gz + 20, gx + 100, gz + 54),
        ):
            cmds += _head_light_rows(x1, z1, x2, z2, gy)
    return cmds


def build_pet_commands(pet: MappedPet, mc_cfg: Dict[str, Any]) -> List[str]:
    """生成单个服务器宠物的幂等生成/更新命令（不重复刷实体，实时联动状态）。"""
    gz = mc_cfg.get("garden_zone", {})
    spacing = max(3, int(gz.get("spacing", 8)))
    cols = max(1, int(gz.get("columns", 6)))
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
    variant_part = variant_nbt_snbt(pet.variant_nbt)
    variant_part = f",{variant_part}" if variant_part else ""

    entity_snbt = (
        f"{{CustomName:{snbt_text_component(pet.name, 'aqua', bold=True, use_snbt_compound=use_snbt_comp)},"
        f"CustomNameVisible:0b,Tags:[{tags_snbt}],"
        f"NoAI:{no_ai},Silent:{silent},Invulnerable:1b,PersistenceRequired:1b,InLove:0{variant_part},"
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
        f"{{NoAI:{no_ai},Silent:{silent},Invulnerable:1b,PersistenceRequired:1b,InLove:0{variant_part},"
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
    spacing = max(3, int(gy.get("spacing", 6)))
    cols = max(1, int(gy.get("columns", 6)))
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
    candle_x = x + 2
    candle_label_tag = f"yssb_tomb_candle_label_{idx}"
    candle_label_text = snbt_multiline_text_display(
        [
            ("点灯", "gold", True),
            ("手持蜡烛/火把右键墓碑", "white", False),
        ],
        use_snbt_compound=use_snbt_comp,
    )
    candle_label_snbt = (
        f"{{billboard:\"center\",see_through:0b,line_width:150,"
        f"background:-1879048192,"
        f"Tags:[\"yssb_tomb_candle_label\",{snbt_str(tomb_tag)},{snbt_str(candle_label_tag)}],"
        f"text:{candle_label_text}}}"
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
        # 碑旁长明烛：已有蜡烛（包括已点亮）不重置；首次放置为未点燃状态
        f"execute unless block {candle_x} {y} {z} minecraft:candle run "
        f"setblock {candle_x} {y} {z} minecraft:candle[lit=false]",
        f"kill @e[tag=yssb_tomb_candle_label,tag={candle_label_tag}]",
        f"summon minecraft:text_display {candle_x + 0.5} {round(y + 1.15, 2)} {z + 0.5} {candle_label_snbt}",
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
    spacing = max(3, int(vz.get("spacing", 6)))
    cols = max(1, int(vz.get("columns", 6)))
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
    variant_part = variant_nbt_snbt(visitor.variant_nbt)
    variant_part = f",{variant_part}" if variant_part else ""
    vit_txt = f"{visitor.vitality}%" if visitor.vitality is not None else "保密"
    line1 = f"🏡 访客 · {visitor.name}（来自「{visitor.garden}」）"
    line2 = f"品种：{visitor.species} · 状态：{visitor.status} · 体力：{vit_txt}"
    line3 = "🔒 公开名片串门 · 零 IP / 域名 / 配置 / 商家名"

    entity_snbt = (
        f"{{CustomName:{snbt_text_component(visitor.name, 'aqua', bold=True, use_snbt_compound=use_snbt_comp)},"
        f"CustomNameVisible:0b,Tags:[{tags_snbt}],"
        f"NoAI:{no_ai},Invulnerable:1b,PersistenceRequired:1b,InLove:0{variant_part},"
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
        f"data merge entity @e[tag=yssb_visitor,tag={vis_tag},limit=1] {{NoAI:{no_ai},Invulnerable:1b,PersistenceRequired:1b,InLove:0{variant_part}}}",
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

# =============================================================================
# 活园区升级：窝棚锚点 / 昼夜氛围粒子 / 出生与立碑仪式
# =============================================================================

def _zone_center(mc_cfg: Dict[str, Any], key: str, count: int):
    zc = _zone(mc_cfg, key)
    if zc is None:
        cfg = (mc_cfg or {}).get(key) or {}
        og = cfg.get("origin") or {}
        try:
            return int(og["x"]), int(og["y"]), int(og["z"]), [], 5.5, 4.0
        except (KeyError, TypeError, ValueError):
            return None
    ox, oy, oz, sp, cols = zc
    x1, z1, x2, z2, _rows, _used = _bounds(ox, oz, sp, cols, max(1, count))
    corners = [(x1, oy + 2, z1), (x2, oy + 2, z1), (x1, oy + 2, z2), (x2, oy + 2, z2)]
    return (x1 + x2) // 2, oy, (z1 + z2) // 2, corners, max(4.0, (x2 - x1) / 4), max(3.0, (z2 - z1) / 4)


def build_home_anchor_commands(pets: List[MappedPet], mc_cfg: Dict[str, Any]) -> List[str]:
    """把每只宠物的窝棚槽位写进 scoreboard，供 wander 越界回拉与夜晚回窝。"""
    gz = mc_cfg.get("garden_zone", {})
    spacing = max(3, int(gz.get("spacing", 8)))
    cols = max(1, int(gz.get("columns", 6)))
    cmds = []
    for pet in pets:
        idx = int(pet.slot_id.split("_")[-1])
        x, _y, z = _slot_coords(gz["origin"], idx, spacing, cols)
        sel = f"@e[tag=yssb_pet,tag=yssb_{pet.slot_id},limit=1]"
        cmds.append(f"scoreboard players set {sel} yssb_home_x {x}")
        cmds.append(f"scoreboard players set {sel} yssb_home_z {z}")
    return cmds


def build_home_anchors_function(pets: List[MappedPet], mc_cfg: Dict[str, Any]) -> str:
    lines = ["# 由 mc_bridge 自动生成：宠物窝棚锚点（活园区走动/回窝判定）"]
    lines += build_home_anchor_commands(pets, mc_cfg)
    return "\n".join(lines) + "\n"


def build_park_ambience_function(mc_cfg: Dict[str, Any], pet_count: int, tomb_count: int) -> str:
    """昼夜氛围：白天宠物园花瓣，夜晚墓园长明灯粒子更明显。由 tick_slow 每 2 秒调用。"""
    lines = ["# 由 mc_bridge 自动生成：昼夜氛围粒子（#daytime 由 tick_slow 写入）"]
    garden = _zone_center(mc_cfg, "garden_zone", pet_count)
    if garden:
        cx, cy, cz, corners, dx, dz = garden
        lines.append(
            f"execute if score #daytime yssb_timer matches 0..11999 run "
            f"particle minecraft:cherry_leaves {cx} {cy + 3} {cz} {dx:.1f} 1.5 {dz:.1f} 0.0 10 normal"
        )
        for lx, ly, lz in corners:
            lines.append(
                f"execute if score #daytime yssb_timer matches 12000..23999 run "
                f"particle minecraft:flame {lx} {ly} {lz} 0.15 0.2 0.15 0.01 2 normal"
            )
        lines.append(
            f"execute if score #daytime yssb_timer matches 12000..23999 run "
            f"particle minecraft:glow {cx} {cy + 2} {cz} {dx:.1f} 1.5 {dz:.1f} 0.0 10 normal"
        )
    # 大世界扩展氛围：花海白天花瓣、湿地夜晚萤光、观景台夜灯粒子
    g = _zone(mc_cfg, "garden_zone")
    if g:
        gx, oy, gz = g[0], g[1], g[2]
        lines.append(
            f"execute if score #daytime yssb_timer matches 0..11999 run "
            f"particle minecraft:cherry_leaves {gx + 51} {oy + 3} {gz + 37} 24.0 1.5 8.0 0.0 14 normal")
        lines.append(
            f"execute if score #daytime yssb_timer matches 12000..23999 run "
            f"particle minecraft:end_rod {gx - 39} {oy + 2} {gz + 37} 16.0 1.0 7.0 0.0 8 normal")
        lines.append(
            f"execute if score #daytime yssb_timer matches 12000..23999 run "
            f"particle minecraft:glow {gx - 39} {oy + 2} {gz + 37} 20.0 2.0 8.0 0.0 18 normal")
        lines.append(
            f"execute if score #daytime yssb_timer matches 12000..23999 run "
            f"particle minecraft:glow {gx + 51} {oy + 2} {gz + 37} 48.0 2.0 16.0 0.0 24 normal")
        lines.append(
            f"execute if score #daytime yssb_timer matches 12000..23999 run "
            f"particle minecraft:glow {gx - 48} {oy + 2} {gz - 40} 20.0 3.0 12.0 0.0 14 normal")
        lines.append(
            f"execute if score #daytime yssb_timer matches 12000..23999 run "
            f"particle minecraft:glow {gx + 83} {oy + 2} {gz - 40} 18.0 3.0 12.0 0.0 12 normal")
        lines.append(
            f"execute if score #daytime yssb_timer matches 12000..23999 run "
            f"particle minecraft:flame {gx + 23} {oy + 11} {gz - 41} 0.3 0.4 0.3 0.01 3 normal")
    grave = _zone_center(mc_cfg, "graveyard_zone", tomb_count)
    if grave:
        cx, cy, cz, corners, dx, dz = grave
        lines.append(
            f"execute if score #daytime yssb_timer matches 12000..23999 run "
            f"particle minecraft:soul {cx} {cy + 1} {cz} {dx:.1f} 1.2 {dz:.1f} 0.0 8 normal"
        )
        for lx, ly, lz in corners:
            lines.append(
                f"execute if score #daytime yssb_timer matches 12000..23999 run "
                f"particle minecraft:soul_fire_flame {lx} {ly} {lz} 0.25 0.35 0.25 0.01 3 normal"
            )
    # 萤火虫（夜里肉眼可见）：湿地水岸 / 幽林纪念亭 / 宠物园 / 花海四片发光粒子群，
    # force 确保客户端「粒子:最少」时也显示；白天时段不出现。
    if g:
        gx, oy, gz = g[0], g[1], g[2]
        firefly_swarms = (
            (gx - 39, gz + 37, 16.0, 10.0, 26, 12),
            (gx + 83, gz - 40, 18.0, 12.0, 26, 12),
            (gx + 20, gz - 2, 26.0, 18.0, 24, 10),
            (gx + 51, gz + 37, 28.0, 18.0, 24, 10),
        )
        for fx, fz, dx, dz, cnt, sparks in firefly_swarms:
            lines.append(
                f"execute if score #daytime yssb_timer matches 12000..23999 run "
                f"particle minecraft:glow {fx} {oy + 1} {fz} {dx:.1f} 1.4 {dz:.1f} 0.02 {cnt} force"
            )
            lines.append(
                f"execute if score #daytime yssb_timer matches 12000..23999 run "
                f"particle minecraft:end_rod {fx} {oy + 2} {fz} {dx:.1f} 1.8 {dz:.1f} 0.0 {sparks} force"
            )
    return "\n".join(lines) + "\n"


def build_species_sound_function(pets, visitors, kind: str) -> str:
    """生成按品种的原生叫声函数。

    kind: ambient=周期性靠近才叫；pat=摸头开心叫声；eat=喂食开心叫声。
    每只宠物/访客按其 entity_type 的原生音效发声，实现「叫声按品种各异」。
    """
    lines = [f"# 由 mc_bridge 自动生成：品种原生叫声（{kind}）"]
    if kind == "eat":
        attr = "eat_sound"
    else:
        attr = "ambient_sound"
    for tag_prefix, items in (("yssb_pet", pets), ("yssb_visitor", visitors)):
        for m in items:
            snd = getattr(m, attr) or ""
            if not snd:
                continue
            if kind == "ambient":
                lines.append(
                    f"execute as @e[tag={tag_prefix},tag=yssb_{m.slot_id},tag=yssb_online] at @s "
                    f"if entity @a[distance=..7,limit=1] run "
                    f"playsound {snd} neutral @a[distance=..9] ~ ~1 ~ 0.5 1"
                )
            else:
                lines.append(
                    f"execute if entity @e[tag={tag_prefix},tag=yssb_{m.slot_id},distance=..4,limit=1] run "
                    f"playsound {snd} neutral @a[distance=..16] ~ ~1.2 ~ 0.75 1.1"
                )
    return "\n".join(lines) + "\n"


def build_spawn_entry_function(mc_cfg: Dict[str, Any]) -> str:
    """生成入口安全点函数：把新玩家/点回程台的玩家送到西环路与访客驿站连接道交点，面向园区。"""
    g = _zone(mc_cfg, "garden_zone")
    if g is None:
        return "# 无园区配置，入口回程占位（无操作）\n"
    gx, oy, gz = g[0], g[1], g[2]
    ex, ez = gx - 70, gz
    ey = oy
    yaw = -90  # 面朝东（+X），正对园区
    return (
        "# 由 mc_bridge 自动生成：入口安全点（西环路连接道，地面层已由环路铺设）\n"
        f"tp @s {ex} {ey} {ez} {yaw} 0\n"
        f"spawnpoint @s {ex} {ey} {ez}\n"
        "scoreboard players set @s yssb_spawned 1\n"
    )


def build_entrance_plaza_commands(mc_cfg: Dict[str, Any],
                                  radius_x: int = 8,
                                  radius_z: int = 10) -> List[str]:
    """入口安全点小广场：在入口四周补地面（只填空气），并在头部层补光。

    修复背景：入口安全点（garden origin 西 70 格）落在连接道与西环路的
    交叉口，原地面只有宽 3 的连接道/环路，玩家从出生点向北、向南或向西
    走一两步就会踩空坠落。这里以入口为中心补一块可走地面，已有步道、
    路灯与海晶灯保持不变（replace air 幂等），再按全园同一照度模型在
    y=oy+1 铺 step=6 的满级光方块线（light 无碰撞、可穿过，不挡行走），
    夜间照度仍不低于 10 级。
    """
    g = _zone(mc_cfg, "garden_zone")
    if g is None:
        return []
    gx, oy, gz = g[0], g[1], g[2]
    ex, ez = gx - 70, gz
    x1, x2 = ex - radius_x, ex + radius_x
    z1, z2 = ez - radius_z, ez + radius_z
    cmds: List[str] = []
    cmds += _fill(min(x1, x2), oy - 1, min(z1, z2),
                  max(x1, x2), oy - 1, max(z1, z2),
                  "minecraft:dirt_path replace minecraft:air")
    # 入口广场四边加一圈石砖收边（只替换刚铺的泥土路/广场土路，不碰原有建筑）
    for pz in (z1, z2):
        cmds += _fill(min(x1, x2), oy - 1, pz, max(x1, x2), oy - 1, pz,
                      "minecraft:stone_bricks replace minecraft:dirt_path")
    for px in (x1, x2):
        cmds += _fill(px, oy - 1, min(z1, z2), px, oy - 1, max(z1, z2),
                      "minecraft:stone_bricks replace minecraft:dirt_path")
    cmds += _head_light_rows(min(x1, x2), min(z1, z2),
                             max(x1, x2), max(z1, z2), oy)
    return cmds


def build_ceremony_commands(kind: str, name: str, x: int, y: int, z: int) -> List[str]:
    """新宠物出生 / 新墓碑落成仪式：粒子 + 音效 + 园区广播。"""
    safe = sanitize_display_text(str(name))[:40] or "无名"
    if kind == "pet":
        zh = [
            {"text": "[云上生死簿] ", "color": "gold"},
            {"text": "新生命降临：", "color": "gray"},
            {"text": safe, "color": "green", "bold": True},
            {"text": "，已在窝棚安家", "color": "gray"},
        ]
        en = [
            {"text": "[YSSB] ", "color": "gold"},
            {"text": "A new life arrived: ", "color": "gray"},
            {"text": safe, "color": "green", "bold": True},
            {"text": " has settled into its shelter", "color": "gray"},
        ]
        return [
            f"particle minecraft:happy_villager {x} {y + 1} {z} 0.6 0.8 0.6 0.05 24 force",
            f"particle minecraft:firework {x} {y + 2} {z} 0.4 0.4 0.4 0.12 40 force",
            f"playsound minecraft:entity.player.levelup master @a {x} {y} {z} 0.9 1.2 0.3",
            f"playsound minecraft:entity.firework_rocket.twinkle master @a {x} {y} {z} 1.0 1.1 0.3",
            "execute as @a unless score @s yssb_lang matches 1 run tellraw @s " + json.dumps(zh, ensure_ascii=False, separators=(",", ":")),
            "execute as @a if score @s yssb_lang matches 1 run tellraw @s " + json.dumps(en, ensure_ascii=False, separators=(",", ":")),
        ]
    if kind == "tomb":
        zh = [
            {"text": "[云上生死簿] ", "color": "gold"},
            {"text": "墓园立碑：", "color": "gray"},
            {"text": safe, "color": "aqua"},
            {"text": "，长明灯已点亮", "color": "gray"},
        ]
        en = [
            {"text": "[YSSB] ", "color": "gold"},
            {"text": "A grave was raised: ", "color": "gray"},
            {"text": safe, "color": "aqua"},
            {"text": ", memorial lamp lit", "color": "gray"},
        ]
        return [
            f"particle minecraft:soul {x} {y + 1} {z} 0.5 0.7 0.5 0.02 18 force",
            f"particle minecraft:soul_fire_flame {x} {y + 1} {z} 0.3 0.3 0.3 0.01 12 force",
            f"playsound minecraft:block.bell.resonate master @a {x} {y} {z} 0.7 0.6 0.4",
            f"playsound minecraft:ambient.soul_sand_valley.mood ambient @a {x} {y} {z} 0.6 0.8 0.3",
            "execute as @a unless score @s yssb_lang matches 1 run tellraw @s " + json.dumps(zh, ensure_ascii=False, separators=(",", ":")),
            "execute as @a if score @s yssb_lang matches 1 run tellraw @s " + json.dumps(en, ensure_ascii=False, separators=(",", ":")),
        ]
    raise ValueError(f"unknown ceremony kind: {kind!r}")
