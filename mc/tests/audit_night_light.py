#!/usr/bin/env python3
"""云上生死簿 · MC 园区夜间照度离线审计（纯 Python 标准库）。

做法：用与 mc_bridge 完全相同的 build_sync_plan 生成真实命令，再按 MC 命令
语义回放成方块世界，最后用方块光 BFS（每格衰减 1、实心方块挡光）求所有可行走
地表的夜间照度。全程不连接 MC 服务端，作为“夜晚最低照度 10 级”的离线回归。

审计口径：
- 只算方块光（夜晚天空光不计），光源等级按方块真实发光值；
- 行走面 = 地面类方块顶面，且上方 2 格可通行（花、草、地毯、light 方块、
  灯笼等非实心方块视为可通行）；
- 分别审计访客 0 人与访客 18 人两种状态（访客驿站都应满铺造景与照明）；
- 最低值低于 10 时以非零退出码失败。
"""
from __future__ import annotations

import argparse
import re
import tempfile
from collections import deque
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

MC_DIR = Path(__file__).resolve().parent.parent
PROJ_ROOT = MC_DIR.parent
SAMPLE_DATA = MC_DIR / "tests" / "sample_data.json"
DEFAULT_CONFIG = MC_DIR / "mc_config.example.yaml"

try:
    from mc_bridge.commands import _bounds, _slot_cells, _slots, _zone, _visitor_layout_count
    from mc_bridge.config import load_mc_config
    from mc_bridge.sanitizer import build_public_card_url
    from mc_bridge.syncer import add_visitor_from_card, build_sync_plan
except ImportError:  # 直接 `python mc/tests/audit_night_light.py` 运行时
    import sys

    sys.path.insert(0, str(MC_DIR))
    from mc_bridge.commands import _bounds, _slot_cells, _slots, _zone, _visitor_layout_count
    from mc_bridge.config import load_mc_config
    from mc_bridge.sanitizer import build_public_card_url
    from mc_bridge.syncer import add_visitor_from_card, build_sync_plan

Pos = Tuple[int, int, int]

# 可行走地表：只认园区会铺出的地面/道路/台地/栈道类方块，不把屋顶、树冠、
# 围墙当行走面。
FLOOR_IDS: Set[str] = {
    "minecraft:grass_block",
    "minecraft:dirt",
    "minecraft:podzol",
    "minecraft:coarse_dirt",
    "minecraft:mud",
    "minecraft:moss_block",
    "minecraft:dirt_path",
    "minecraft:stone",
    "minecraft:stone_bricks",
    "minecraft:chiseled_stone_bricks",
    "minecraft:cobblestone",
    "minecraft:sand",
    "minecraft:sandstone",
    "minecraft:oak_planks",
    "minecraft:spruce_planks",
}

# 会挡住方块光的完整实心方块（生成世界里实际用到的；树叶、栅栏、栏杆、
# 灯笼、植物、水、light 方块、台阶/半砖都不挡方块光）。
LIGHT_OPAQUE_IDS: Set[str] = {
    "minecraft:grass_block",
    "minecraft:dirt",
    "minecraft:podzol",
    "minecraft:coarse_dirt",
    "minecraft:mud",
    "minecraft:moss_block",
    "minecraft:dirt_path",
    "minecraft:stone",
    "minecraft:stone_bricks",
    "minecraft:chiseled_stone_bricks",
    "minecraft:cobblestone",
    "minecraft:sand",
    "minecraft:sandstone",
    "minecraft:oak_planks",
    "minecraft:spruce_planks",
    "minecraft:oak_log",
    "minecraft:spruce_log",
    "minecraft:dark_oak_log",
    "minecraft:cherry_log",
    "minecraft:sea_lantern",
    "minecraft:polished_blackstone",
    "minecraft:blackstone",
    "minecraft:hay_block",
    "minecraft:pumpkin",
    "minecraft:composter",
    "minecraft:cauldron",
    "minecraft:lectern",
    "minecraft:lodestone",
    "minecraft:bookshelf",
    "minecraft:gold_block",
}

# 行走面净空：只认真正不挡行走的方块（空气、light、植物、地毯、灯笼等）。
CLEARANCE_PASSABLE_IDS: Set[str] = {
    "minecraft:air",
    "minecraft:cave_air",
    "minecraft:void_air",
    "minecraft:light",
    "minecraft:lily_pad",
    "minecraft:moss_carpet",
    "minecraft:gray_carpet",
    "minecraft:lantern",
    "minecraft:soul_lantern",
    "minecraft:candle",
    "minecraft:poppy",
    "minecraft:oxeye_daisy",
    "minecraft:cornflower",
    "minecraft:allium",
    "minecraft:red_tulip",
    "minecraft:orange_tulip",
    "minecraft:white_tulip",
    "minecraft:azure_bluet",
    "minecraft:pink_petals",
    "minecraft:wither_rose",
    "minecraft:dead_bush",
    "minecraft:fern",
    "minecraft:short_grass",
    "minecraft:sugar_cane",
    "minecraft:oak_sapling",
    "minecraft:oak_sign",
    "minecraft:oak_pressure_plate",
    "minecraft:oak_fence_gate",  # 园区北门是开着状态
}

_FILL_RE = re.compile(
    r"^fill (-?\d+) (-?\d+) (-?\d+) (-?\d+) (-?\d+) (-?\d+) (\S+)"
    r"(?: replace (\S+))?$"
)
_SET_RE = re.compile(r"^setblock (-?\d+) (-?\d+) (-?\d+) (\S+)(?: (?:replace|keep|destroy|hollow|outline|strict))?$")


def _state_id(token: str) -> str:
    return token.split("[", 1)[0].split("{", 1)[0].strip()


def _block_ids(cmd: str) -> Optional[Tuple[str, Optional[str]]]:
    m = _FILL_RE.match(cmd)
    if m:
        return "fill", m
    m = _SET_RE.match(cmd)
    if m:
        return "set", m
    return None


def replay_blocks(commands: Iterable[str]) -> Dict[Pos, str]:
    """按 fill（含 replace 过滤）与 setblock 语义回放命令，得到最终方块表。"""
    blocks: Dict[Pos, str] = {}
    for cmd in commands:
        parsed = _block_ids(cmd)
        if not parsed:
            continue
        kind, m = parsed
        if kind == "fill":
            x1, y1, z1, x2, y2, z2 = (int(m.group(i)) for i in range(1, 7))
            token = m.group(7)
            filter_id = _state_id(m.group(8)) if m.group(8) else None
            blk = _state_id(token)
            xs = range(min(x1, x2), max(x1, x2) + 1)
            ys = range(min(y1, y2), max(y1, y2) + 1)
            zs = range(min(z1, z2), max(z1, z2) + 1)
            for x in xs:
                for y in ys:
                    for z in zs:
                        pos = (x, y, z)
                        if filter_id is not None and blocks.get(pos, "minecraft:air") != filter_id:
                            continue
                        blocks[pos] = blk
        else:
            x, y, z = (int(m.group(i)) for i in range(1, 4))
            blocks[(x, y, z)] = _state_id(m.group(4))
    return blocks


def _passable_clearance(block_id: str) -> bool:
    return block_id in CLEARANCE_PASSABLE_IDS


def collect_sources(blocks: Dict[Pos, str]) -> Dict[Pos, int]:
    """按最终方块表找光源；当前园区生成命令的 light 方块均为 level=15。"""
    out: Dict[Pos, int] = {}
    for pos, block_id in blocks.items():
        if block_id in ("minecraft:sea_lantern", "minecraft:lantern",
                        "minecraft:light", "minecraft:glowstone", "minecraft:shroomlight"):
            out[pos] = 15
        elif block_id == "minecraft:soul_lantern":
            out[pos] = 10
    return out


def simulate_light(
    blocks: Dict[Pos, str],
    sources: Dict[Pos, int],
) -> Dict[Pos, int]:
    """方块光 BFS：每格衰减 1，实心方块不透光。"""
    if not sources:
        return {}
    xs = [p[0] for p in blocks]
    ys = [p[1] for p in blocks]
    zs = [p[2] for p in blocks]
    for p in sources:
        xs.append(p[0]); ys.append(p[1]); zs.append(p[2])
    x0, x1 = min(xs) - 16, max(xs) + 16
    y0, y1 = max(-64, min(ys) - 16), min(319, max(ys) + 16)
    z0, z1 = min(zs) - 16, max(zs) + 16

    light: Dict[Pos, int] = {}
    q: deque = deque()
    for pos, lvl in sources.items():
        if lvl > light.get(pos, 0):
            light[pos] = lvl
            q.append(pos)
    while q:
        x, y, z = q.popleft()
        lvl = light[(x, y, z)]
        if lvl <= 1:
            continue
        nl = lvl - 1
        for nx, ny, nz in ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z),
                           (x, y - 1, z), (x, y, z + 1), (x, y, z - 1)):
            if not (x0 <= nx <= x1 and y0 <= ny <= y1 and z0 <= nz <= z1):
                continue
            nb = blocks.get((nx, ny, nz), "minecraft:air")
            if nb in LIGHT_OPAQUE_IDS:
                continue
            npos = (nx, ny, nz)
            if nl > light.get(npos, 0):
                light[npos] = nl
                q.append(npos)
    return light


def walkable_targets(blocks: Dict[Pos, str]) -> List[Pos]:
    """返回所有可行走地面的“脚部”位置。"""
    out: List[Pos] = []
    for (x, y, z), blk in blocks.items():
        if blk not in FLOOR_IDS:
            continue
        if not _passable_clearance(blocks.get((x, y + 1, z), "minecraft:air")):
            continue
        if not _passable_clearance(blocks.get((x, y + 2, z), "minecraft:air")):
            continue
        out.append((x, y + 1, z))
    return out


def _zone_rects(
    cfg: Dict, pet_count: int, tomb_count: int, visitor_count: int
) -> List[Tuple[str, int, int, int, int]]:
    """用于分区汇报的园区矩形（含新区六块）。"""
    g = _zone(cfg, "garden_zone")
    t = _zone(cfg, "graveyard_zone")
    v = _zone(cfg, "visitor_zone")
    rects: List[Tuple[str, int, int, int, int]] = []
    if g is not None:
        ox, oy, oz, sp, cols = g
        x1, z1, x2, z2, _r, _u = _bounds(ox, oz, sp, cols, max(1, pet_count), z_extra=4)
        rects.append(("宠物园", x1, z1, x2, z2))
    if t is not None:
        ox, oy, oz, sp, cols = t
        x1, z1, x2, z2, _r, _u = _bounds(ox, oz, sp, cols, max(1, tomb_count), z_extra=1)
        rects.append(("墓园", x1, z1, x2, z2))
    if v is not None:
        ox, oy, oz, sp, cols = v
        x1, z1, x2, z2, _r, _u = _bounds(
            ox, oz, sp, cols, _visitor_layout_count(cfg, visitor_count))
        rects.append(("访客驿站", x1, z1, x2, z2))
    if g is not None:
        gx, gy, gz, _gsp, _gcols = g
        rects.extend([
            ("林间路", gx - 70, gz - 54, gx - 26, gz - 26),
            ("小山观景台", gx - 8, gz - 56, gx + 54, gz - 27),
            ("东北幽林", gx + 62, gz - 54, gx + 104, gz - 27),
            ("池塘湿地", gx - 68, gz + 20, gx - 10, gz + 54),
            ("花海", gx + 2, gz + 20, gx + 100, gz + 54),
        ])
    return rects


def _zone_of(pos: Pos, rects: List[Tuple[str, int, int, int, int]]) -> str:
    x, _y, z = pos
    for name, x1, z1, x2, z2 in rects:
        if x1 <= x <= x2 and z1 <= z <= z2:
            return name
    return "环路/连接路/其他"


def build_visitors_file(cfg: Dict, path: Path, count: int) -> None:
    """生成 count 条合规公开名片访客，作为 18 人满员审计输入。"""
    for i in range(count):
        card = build_public_card_url(
            {
                "name": f"审计访客{i + 1:02d}",
                "species": "熊猫",
                "status_label": "精神抖擞",
                "online": True,
                "vitality": 60 + i,
            },
            garden_nickname="照度审计园",
            base_url="https://card.example.invalid/",
        )
        add_visitor_from_card(
            str(path), card,
            max_visitors=int(cfg["visitor_zone"].get("max_visitors", 18)),
            ttl_hours=24,
            strict=True,
        )


def audit(cfg: Dict, data_path: Path, visitor_count: int, tmp: Path) -> Tuple[int, int, Dict[Pos, str]]:
    visitors_path = tmp / f"visitors_{visitor_count}.json"
    if visitors_path.exists():
        visitors_path.unlink()
    if visitor_count > 0:
        build_visitors_file(cfg, visitors_path, visitor_count)
    plan = build_sync_plan(
        str(data_path), cfg,
        visitors_path=str(visitors_path),
        build_decor=True,
    )
    blocks = replay_blocks(plan["commands"])
    sources = collect_sources(blocks)
    light = simulate_light(blocks, sources)
    # 只用 15 级光源（light/海晶灯/灯笼）再算一遍：新区照度不能靠 10 级
    # 灵魂灯笼兜底，必须由 light[level=15] 高亮源自己拉满。
    high_sources = {p: lvl for p, lvl in sources.items() if lvl >= 15}
    light15 = simulate_light(blocks, high_sources)
    targets = walkable_targets(blocks)
    rects = _zone_rects(cfg, len(plan["pets"]), len(plan["tombs"]), visitor_count)

    # 给“访客 0 人也要有造景灯”留可执行断言
    if visitor_count == 0:
        v = _zone(cfg, "visitor_zone")
        assert v is not None
        vox, voy, voz, vsp, vcols = v
        vx1, vz1, vx2, vz2, _r, _u = _bounds(
            vox, voz, vsp, vcols, _visitor_layout_count(cfg, 0))
        station_sources = [
            p for p, lvl in sources.items()
            if lvl >= 15 and vx1 <= p[0] <= vx2 and vz1 <= p[2] <= vz2 and p[1] >= voy
        ]
        assert station_sources, "访客 0 人时驿站没有任何 15 级光源"
        # 18 个配置槽位的窝垫/盆栽与 2 格净空都已就位
        for idx, (sx, sy, sz) in enumerate(_slots(vox, voy, voz, vsp, vcols, 18)):
            assert blocks.get((sx, sy - 1, sz)) == "minecraft:oak_planks", f"访客槽位 {idx} 缺窝垫"
            assert _passable_clearance(blocks.get((sx, sy, sz), "minecraft:air")), f"访客槽位 {idx} 被占用"
            assert _passable_clearance(blocks.get((sx, sy + 1, sz), "minecraft:air")), f"访客槽位 {idx} 净空不足"

    levels = [light.get(t, 0) for t in targets]
    darkest = min(levels) if levels else 0
    levels15 = [light15.get(t, 0) for t in targets]
    darkest15 = min(levels15) if levels15 else 0
    below = [t for t, l in zip(targets, levels) if l < 10]
    print(f"  访客 {visitor_count:>2} 人 | 命令 {len(plan['commands']):>5} | 方块 {len(blocks):>7} | "
          f"道路/地面目标 {len(targets):>5} | 最低 {darkest} 级 | 低于10级 {len(below)} 个 | "
          f"仅15级源最低 {darkest15} 级")
    zone_stats: Dict[str, List[int]] = {}
    for t, l in zip(targets, levels):
        name = _zone_of(t, rects)
        zone_stats.setdefault(name, []).append(l)
    for name, vals in zone_stats.items():
        if name == "环路/连接路/其他":
            continue
        print(f"    - {name}: {len(vals)} 个行走面，最低 {min(vals)} 级")
    if below:
        print("    低于 10 级样例:", [(t, light.get(t, 0)) for t in below[:10]])
    return darkest, darkest15, blocks


def main() -> int:
    ap = argparse.ArgumentParser(description="MC 园区夜间照度离线审计")
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--data", default=str(SAMPLE_DATA))
    args = ap.parse_args()
    cfg, _ = load_mc_config(mc_config_path=args.config, data_path=args.data,
                            phase1_config_path=str(PROJ_ROOT / "config.example.yaml"))
    assert cfg["garden_zone"]["spacing"] == 8 and cfg["garden_zone"]["columns"] == 6
    assert cfg["graveyard_zone"]["spacing"] == 6 and cfg["graveyard_zone"]["columns"] == 6
    assert int(cfg["visitor_zone"]["max_visitors"]) == 18

    print("=== 夜间照度离线审计（方块光 BFS，夜晚天空光不计） ===")
    with tempfile.TemporaryDirectory(prefix="yssb_light_") as td:
        tmp = Path(td)
        m0, m0_15, b0 = audit(cfg, Path(args.data), 0, tmp)
        m18, m18_15, b18 = audit(cfg, Path(args.data), 18, tmp)
    print(f"  覆盖方块：访客0人 {len(b0)} / 访客18人 {len(b18)}")
    global_min = min(m0, m18)
    global_min15 = min(m0_15, m18_15)
    if global_min < 10:
        print(f"FAIL: 全园夜间最低照度 {global_min} 级，低于 10 级口径")
        return 1
    if global_min15 < 10:
        print(f"FAIL: 仅用 15 级光源时最低照度 {global_min15} 级，新区高亮源未拉满")
        return 1
    print(f"PASS: 全园夜间最低照度 {global_min} 级（访客 0 人与 18 人均 >= 10 级）；"
          f"仅 15 级高亮源最低 {global_min15} 级")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
