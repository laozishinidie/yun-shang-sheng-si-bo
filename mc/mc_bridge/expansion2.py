"""大世界扩展 2 分段 1：林间路与小山观景台。

坐标约定：garden 区基准 (gx, oy, gz)，地面层在 oy-1，命令均以 fill 为主。
本模块只提供第 1 段函数，由 commands.py 末尾汇总 helpers 字典 H 后统一调用：
    H = {fill, set, lamp, hash2, pick, zone, spruce, cherry, tree, road_h, road_v}
helpers 兼容两种签名：带 cmds 首参的原地写入函数，或返回命令列表的纯函数。
"""

import inspect
from typing import Any, Dict, List


def _call(cmds: List[str], fn, *args, **kwargs) -> None:
    """调用 H 中 helper：自动识别是否首个参数为 cmds，并把返回列表并入 cmds。"""
    try:
        params = list(inspect.signature(fn).parameters)
    except (TypeError, ValueError):
        params = ["cmds"]
    if params and params[0] == "cmds":
        res = fn(cmds, *args, **kwargs)
    else:
        res = fn(*args, **kwargs)
    if res is None:
        return
    if isinstance(res, str):
        cmds.append(res)
    else:
        cmds.extend(res)


def _light_rows(cmds: List[str], x1: int, z1: int, x2: int, z2: int,
                oy: int, H: Dict[str, Any], step: int = 6) -> None:
    """在 y=oy+2 沿 x 方向每 step 格铺一排 fill 线 light[level=15]。

    定版夜里全园最低照度 10 级：方块光每格衰减 1，地面 y=oy 距灯线
    y=oy+2 为 2 格，step 若为 8 最远 z 距 4，最暗只能到 15-2-4=9。
    step 收紧到 6 后最远 z 距 3，理论下限提升到 15-2-3=10；
    再叠加路灯海晶灯与光方块，实际最低值由离线照度审计和真服实测复核。
    """
    lx1, lx2 = (x1, x2) if x1 <= x2 else (x2, x1)
    lz1, lz2 = (z1, z2) if z1 <= z2 else (z2, z1)
    y = oy + 2
    z_lines = list(range(lz1, lz2 + 1, max(1, step)))
    if z_lines[-1] != lz2:
        z_lines.append(lz2)  # 收边：最后一条灯线贴齐边界，避免 4 格空档
    for pz in z_lines:
        _call(cmds, H["fill"], lx1, y, pz, lx2, y, pz,
              "minecraft:light[level=15] replace minecraft:air")


def _clear_floor(cmds: List[str], x1: int, z1: int, x2: int, z2: int,
                 oy: int, floor: str, H: Dict[str, Any]) -> None:
    """清空区域上方 15 格空气并在 y=oy-1 铺一层地表。"""
    _call(cmds, H["fill"], x1, oy, z1, x2, oy + 14, z2, "minecraft:air")
    _call(cmds, H["fill"], x1, oy - 1, z1, x2, oy - 1, z2, floor)


def _hill_terrace_light_rings(cmds: List[str], gx: int, oy: int, gz: int,
                              H: Dict[str, Any]) -> None:
    """给 9 层台地的每一圈外沿加满级方块光，保证坡面/台阶旁也 ≥10。

    只补不可见 light 方块，不增加灯笼数量；每层外沿四边各一条 fill 线。
    """
    for h in range(1, 9):
        x1 = gx - 8 + 2 * (h - 1)
        x2 = gx + 54 - 2 * (h - 1)
        z1 = gz - 56 + (h - 1)
        z2 = gz - 27 - (h - 1)
        y = oy + h + 1
        for a, b, c, d in ((x1, z1, x2, z1), (x1, z2, x2, z2),
                           (x1, z1, x1, z2), (x2, z1, x2, z2)):
            _call(cmds, H["fill"], a, y, b, c, y, d,
                  "minecraft:light[level=15] replace minecraft:air")


def seg_forest_hill(cmds: List[str], gx: int, oy: int, gz: int,
                    H: Dict[str, Any]) -> None:
    """段 1：林间路（云杉约 40 棵/蕨<=60/路灯）+ 小山（9 层台地/顶台/南坡道/顶台灯）。"""
    hash2 = H["hash2"]

    # ---- 北区两块地基清场 ----
    _clear_floor(cmds, gx - 70, gz - 54, gx - 26, gz - 26, oy,
                 "minecraft:podzol", H)
    _clear_floor(cmds, gx - 8, gz - 56, gx + 54, gz - 27, oy,
                 "minecraft:grass_block", H)

    # ---- 林间路：南北主径 + 云杉林 + 蕨类散布 + 路灯 ----
    fx = gx - 48
    _call(cmds, H["road_v"], fx, gz - 54, gz - 26, oy)

    trees = 0
    for px in range(gx - 68, gx - 27, 4):
        if trees >= 40:
            break
        for pz in range(gz - 52, gz - 27, 5):
            if trees >= 40:
                break
            jx = px + hash2(px, pz, 71) % 3 - 1
            jz = pz + hash2(px, pz, 72) % 3 - 1
            if abs(jx - fx) <= 3:
                continue
            jx = max(gx - 70, min(gx - 27, jx))
            jz = max(gz - 54, min(gz - 27, jz))
            if abs(jx - fx) <= 3:
                continue
            height = 6 + hash2(jx, jz, 73) % 4
            _call(cmds, H["spruce"], jx, oy, jz, height)
            trees += 1

    ferns = 0
    for px in range(gx - 69, gx - 26):
        if ferns >= 60:
            break
        for pz in range(gz - 53, gz - 26):
            if ferns >= 60:
                break
            if abs(px - fx) <= 1 or hash2(px, pz, 74) % 9:
                continue
            _call(cmds, H["set"], px, oy, pz, "minecraft:fern")
            ferns += 1

    for pz in range(gz - 51, gz - 26, 6):
        _call(cmds, H["lamp"], fx - 3, oy, pz)
        _call(cmds, H["lamp"], fx + 3, oy, pz)

    _light_rows(cmds, gx - 70, gz - 54, gx - 26, gz - 26, oy, H)

    # ---- 小山观景台：9 层台地（整块台阶）+ 顶台 + 南坡道 ----
    for h in range(1, 10):
        x1, x2 = gx - 8 + 2 * (h - 1), gx + 54 - 2 * (h - 1)
        z1, z2 = gz - 56 + (h - 1), gz - 27 - (h - 1)
        mat = "minecraft:grass_block" if h >= 8 else (
            "minecraft:dirt" if h % 2 else "minecraft:stone")
        _call(cmds, H["fill"], x1, oy + h - 1, z1, x2, oy + h - 1, z2, mat)

    # 顶台石砖面 + 中央基座 + 顶台灯
    _call(cmds, H["fill"], gx + 8, oy + 8, gz - 48, gx + 38, oy + 8, gz - 35,
          "minecraft:stone_bricks")
    _call(cmds, H["fill"], gx + 21, oy + 9, gz - 43, gx + 25, oy + 9, gz - 40,
          "minecraft:chiseled_stone_bricks")
    _call(cmds, H["lamp"], gx + 23, oy + 9, gz - 41)
    for lx, lz in ((gx + 9, gz - 47), (gx + 37, gz - 47),
                   (gx + 9, gz - 36), (gx + 37, gz - 36)):
        _call(cmds, H["lamp"], lx, oy + 9, lz)
    _light_rows(cmds, gx + 10, gz - 47, gx + 36, gz - 36, oy + 7, H, step=6)

    # 南坡道宽 3：z gz-27 -> gz-35 每进 1 格升 1 格，直通顶台南缘
    for i in range(1, 10):
        pz = gz - 26 - i
        _call(cmds, H["fill"], gx + 22, oy + i - 1, pz,
              gx + 24, oy + i - 1, pz, "minecraft:stone_bricks")
        _call(cmds, H["fill"], gx + 22, oy + i, pz,
              gx + 24, oy + 12, pz, "minecraft:air")
        if i % 3 == 0:
            _call(cmds, H["lamp"], gx + 20, oy + i - 1, pz)
            _call(cmds, H["lamp"], gx + 26, oy + i - 1, pz)

    # 台地坡面补光：楼梯清空之后再加，避免被楼梯空气填充清掉
    _hill_terrace_light_rings(cmds, gx, oy, gz, H)


def seg_grove_pond(cmds: List[str], gx: int, oy: int, gz: int,
                   H: Dict[str, Any]) -> None:
    """段 2：东北幽林（深色橡木/纪念亭/灵魂灯）与西南湿地（椭圆池/栈道/芦苇）。"""
    hash2 = H["hash2"]

    # ================= 东北幽林 =================
    g_x1, g_z1, g_x2, g_z2 = gx + 62, gz - 54, gx + 104, gz - 27
    _clear_floor(cmds, g_x1, g_z1, g_x2, g_z2, oy, "minecraft:podzol", H)
    _light_rows(cmds, g_x1, g_z1, g_x2, g_z2, oy, H)

    # 纪念亭中心 (gx+83, gz-40)：石台 + 四柱 + 顶棚 + 灵魂灯
    px0, pz0 = gx + 83, gz - 40
    _call(cmds, H["fill"], px0 - 5, oy - 1, pz0 - 5, px0 + 5, oy - 1, pz0 + 5,
          "minecraft:stone_bricks")
    for dx, dz in ((-4, -4), (4, -4), (-4, 4), (4, 4)):
        _call(cmds, H["fill"], px0 + dx, oy, pz0 + dz,
              px0 + dx, oy + 3, pz0 + dz, "minecraft:stone_bricks")
        _call(cmds, H["lamp"], px0 + dx, oy + 4, pz0 + dz, soul=True)
    _call(cmds, H["fill"], px0 - 5, oy + 4, pz0 - 5, px0 + 5, oy + 4, pz0 + 5,
          "minecraft:stone_brick_slab[type=bottom]")
    _call(cmds, H["fill"], px0 - 3, oy + 5, pz0 - 3, px0 + 3, oy + 5, pz0 + 3,
          "minecraft:stone_brick_slab[type=bottom]")
    _call(cmds, H["set"], px0, oy, pz0, "minecraft:polished_blackstone")
    _call(cmds, H["set"], px0, oy + 1, pz0, "minecraft:soul_lantern")
    _call(cmds, H["set"], px0, oy + 2, pz0, "minecraft:light[level=15]")

    # 灵魂路灯网格（避开亭体）
    lamp_cells = set()
    for px in range(g_x1 + 2, g_x2 + 1, 8):
        for pz in range(g_z1 + 2, g_z2 + 1, 8):
            if abs(px - px0) <= 5 and abs(pz - pz0) <= 6:
                continue
            _call(cmds, H["lamp"], px, oy, pz, soul=True)
            lamp_cells.add((px, pz))

    # 深色橡木约 30 棵：确定性抖动，避开纪念亭与灯柱
    trees = 0
    for bx in range(g_x1 + 2, g_x2, 5):
        if trees >= 30:
            break
        for bz in range(g_z1 + 2, g_z2, 5):
            if trees >= 30:
                break
            tx = bx + hash2(bx, bz, 181) % 3 - 1
            tz = bz + hash2(bx, bz, 182) % 3 - 1
            tx = max(g_x1 + 1, min(g_x2 - 1, tx))
            tz = max(g_z1 + 1, min(g_z2 - 1, tz))
            if abs(tx - px0) <= 6 and abs(tz - pz0) <= 6:
                continue
            if (tx, tz) in lamp_cells:
                continue
            _call(cmds, H["tree"], tx, oy, tz,
                  4 + hash2(tx, tz, 183) % 3, dark=True)
            trees += 1

    # ================= 西南湿地 =================
    w_x1, w_z1, w_x2, w_z2 = gx - 68, gz + 20, gx - 10, gz + 54
    _clear_floor(cmds, w_x1, w_z1, w_x2, w_z2, oy, "minecraft:mud", H)

    cx, cz, rx, rz = gx - 39, gz + 37, 24, 13
    # 池底沙：整块一 fill
    _call(cmds, H["fill"], cx - rx, oy - 2, cz - rz,
          cx + rx, oy - 2, cz + rz, "minecraft:sand")
    # 椭圆水面：按 z 切片 fill 到 oy-1
    for pz in range(cz - rz, cz + rz + 1):
        dz = (pz - cz) / float(rz)
        inner = 1.0 - dz * dz
        if inner <= 0.0:
            continue
        half = int((inner ** 0.5) * rx)
        _call(cmds, H["fill"], cx - half, oy - 1, pz,
              cx + half, oy - 1, pz, "minecraft:water")

    # 海晶灯约 10：池底补光
    for dx, dz in ((-16, 0), (-8, -6), (-8, 6), (0, -8), (0, 8),
                   (8, -6), (8, 6), (16, 0), (-4, -9), (4, 9)):
        _call(cmds, H["set"], cx + dx, oy - 2, cz + dz,
              "minecraft:sea_lantern")
        # 海晶灯本身 15 级；再叠加一层满级光方块，保证水面/岸线也不掉档
        _call(cmds, H["set"], cx + dx, oy, cz + dz,
              "minecraft:light[level=15]")

    # 睡莲 <=20：避开栈道
    lilies = 0
    for pz in range(cz - rz + 1, cz + rz):
        if lilies >= 20:
            break
        if abs(pz - cz) <= 1:
            continue
        dz = (pz - cz) / float(rz)
        inner = 1.0 - dz * dz
        if inner <= 0.0:
            continue
        half = int((inner ** 0.5) * rx) - 1
        if half < 1:
            continue
        for px in range(cx - half, cx + half + 1):
            if lilies >= 20:
                break
            if hash2(px, pz, 192) % 19:
                continue
            _call(cmds, H["set"], px, oy, pz, "minecraft:lily_pad")
            lilies += 1

    # 岸边芦苇 <=20
    reeds = 0
    for pz in range(cz - rz, cz + rz + 1):
        if reeds >= 20:
            break
        if abs(pz - cz) <= 1:
            continue
        dz = (pz - cz) / float(rz)
        inner = 1.0 - dz * dz
        if inner < 0.0:
            continue
        half = int((inner ** 0.5) * rx)
        for px in (cx - half - 1, cx + half + 1):
            if reeds >= 20:
                break
            if px < w_x1 + 1 or px > w_x2 - 1:
                continue
            if hash2(px, pz, 193) % 2:
                continue
            _call(cmds, H["set"], px, oy, pz, "minecraft:sugar_cane")
            reeds += 1

    _light_rows(cmds, w_x1, w_z1, w_x2, w_z2, oy, H)

    # 栈道宽 3（z=cz）+ 栏杆 + 灯
    _call(cmds, H["fill"], w_x1, oy, cz - 1, w_x2, oy, cz + 1,
          "minecraft:oak_planks")
    lamp_xs = set(range(w_x1 + 4, w_x2 - 1, 10))
    for px in range(w_x1 + 3, w_x2, 4):
        if px in lamp_xs:
            continue
        _call(cmds, H["set"], px, oy + 1, cz - 1, "minecraft:oak_fence")
        _call(cmds, H["set"], px, oy + 1, cz + 1, "minecraft:oak_fence")
    for i, px in enumerate(sorted(lamp_xs)):
        side = cz - 1 if i % 2 == 0 else cz + 1
        _call(cmds, H["lamp"], px, oy + 1, side)


def seg_flower_ring(cmds: List[str], gx: int, oy: int, gz: int,
                    t, v, H: Dict[str, Any]) -> None:
    """段 3：花海（分色花带/樱花树/喷泉广场/路灯）与环路支路。"""
    hash2 = H["hash2"]

    # ================= 花海 x[gx+2,gx+100] z[gz+20,gz+54] =================
    f_x1, f_z1, f_x2, f_z2 = gx + 2, gz + 20, gx + 100, gz + 54
    _clear_floor(cmds, f_x1, f_z1, f_x2, f_z2, oy, "minecraft:grass_block", H)

    # 分色花带：8 条 fill 色带（<=8 带），沿 x 等分
    bands = ("minecraft:poppy", "minecraft:oxeye_daisy",
             "minecraft:cornflower", "minecraft:allium",
             "minecraft:red_tulip", "minecraft:orange_tulip",
             "minecraft:white_tulip", "minecraft:azure_bluet")
    span = f_x2 - f_x1 + 1
    for i, flower in enumerate(bands):
        bx1 = f_x1 + (i * span) // len(bands)
        bx2 = f_x1 + ((i + 1) * span) // len(bands) - 1
        if bx1 <= bx2:
            _call(cmds, H["fill"], bx1, oy, f_z1, bx2, oy, f_z2, flower)

    # 喷泉广场：清除花带 → 石砖广场 → 圆形水池 → 中央海晶灯
    pcx, pcz = gx + 51, gz + 37
    _call(cmds, H["fill"], pcx - 8, oy, pcz - 8, pcx + 8, oy + 8, pcz + 8,
          "minecraft:air")
    _call(cmds, H["fill"], pcx - 8, oy - 1, pcz - 8,
          pcx + 8, oy - 1, pcz + 8, "minecraft:stone_bricks")
    _call(cmds, H["fill"], pcx - 4, oy, pcz - 4, pcx + 4, oy, pcz + 4,
          "minecraft:stone_bricks")
    _call(cmds, H["fill"], pcx - 3, oy, pcz - 3, pcx + 3, oy, pcz + 3,
          "minecraft:water")
    _call(cmds, H["set"], pcx, oy + 1, pcz, "minecraft:chiseled_stone_bricks")
    _call(cmds, H["set"], pcx, oy + 2, pcz, "minecraft:sea_lantern")
    _call(cmds, H["set"], pcx, oy + 3, pcz, "minecraft:light[level=15]")
    for dx, dz in ((-7, -7), (7, -7), (-7, 7), (7, 7)):
        _call(cmds, H["lamp"], pcx + dx, oy, pcz + dz)

    # 樱花树约 12 棵：确定性抖动，避开喷泉广场
    trees = 0
    for bx in range(gx + 8, gx + 98, 10):
        if trees >= 12:
            break
        for bz in range(gz + 26, gz + 52, 11):
            if trees >= 12:
                break
            tx = bx + hash2(bx, bz, 121) % 5 - 2
            tz = bz + hash2(bx, bz, 122) % 5 - 2
            tx = max(f_x1 + 2, min(f_x2 - 2, tx))
            tz = max(f_z1 + 2, min(f_z2 - 2, tz))
            if (tx - pcx) ** 2 + (tz - pcz) ** 2 <= 144:
                continue
            _call(cmds, H["cherry"], tx, oy, tz, 4 + hash2(tx, tz, 123) % 2)
            trees += 1

    # 花海路灯（南北两侧交错）
    for i, px in enumerate(range(gx + 8, gx + 99, 12)):
        pz = f_z1 + 2 if i % 2 == 0 else f_z2 - 2
        _call(cmds, H["lamp"], px, oy, pz)

    # ================= 环路（宽 3 矩形环）与支路 =================
    rx1, rx2, rz1, rz2 = gx - 72, gx + 106, gz - 24, gz + 60
    _call(cmds, H["road_h"], rx1, rx2, rz1, oy)
    _call(cmds, H["road_h"], rx1, rx2, rz2, oy)
    _call(cmds, H["road_v"], rx1, rz1, rz2, oy)
    _call(cmds, H["road_v"], rx2, rz1, rz2, oy, soul=True)

    # 支路：宠物园南门、墓园南（灵魂灯）、访客西、观景台、幽林（灵魂灯）
    _call(cmds, H["road_v"], gx + 20, gz + 10, gz + 20, oy)
    if t:
        _call(cmds, H["road_v"], t[0] + 9, gz + 7, gz + 20, oy, soul=True)
    if v:
        _call(cmds, H["road_h"], rx1, v[0] - 6, gz, oy)
    _call(cmds, H["road_v"], gx + 23, gz - 27, gz - 24, oy)
    _call(cmds, H["road_v"], gx + 83, gz - 27, gz - 24, oy, soul=True)

    # 支路会清掉花海边缘的光方块，所有道路完成后再补一次灯线
    _light_rows(cmds, f_x1, f_z1, f_x2, f_z2, oy, H)



def build_world_expansion_commands2(mc_cfg: Dict[str, Any], pet_count: int,
                                    tomb_count: int,
                                    H: Dict[str, Any]) -> List[str]:
    """段 4：取三区配置并依次调度林间小山/幽林湿地/花海环路三段。"""
    zone = H["zone"]
    g = zone(mc_cfg, "garden_zone")
    t = zone(mc_cfg, "graveyard_zone")
    v = zone(mc_cfg, "visitor_zone")
    if g is None or pet_count <= 0:
        return []
    gx, oy, gz, _gsp, _gcols = g
    if (t and t[1] != oy) or (v and v[1] != oy):
        return []
    cmds: List[str] = []
    seg_forest_hill(cmds, gx, oy, gz, H)
    seg_grove_pond(cmds, gx, oy, gz, H)
    seg_flower_ring(cmds, gx, oy, gz, t, v, H)
    return cmds
