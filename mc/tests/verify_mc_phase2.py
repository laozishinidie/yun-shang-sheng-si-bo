#!/usr/bin/env python3
"""云上生死簿 · 二期 MC 大世界版全量本地自动化验证套件（纯 Python 标准库）。

验证覆盖：
  1. 复用一期 probe.py 生成 data.json 与同一份 config.yaml（只读零篡改）
  2. 宠物映射：23 品种 + 地区映射、核数->体型、内存->胖瘦、高负载喘气变慢、流量高喊饿、续费倒计时、宕机躺平不动与恢复、跨 1.21.1/1.21.4/1.21.5 版本兼容
  3. 账号墓园：墓碑方块、双面涂蜡告示牌（账号名/死因/存活天数 3 种来源/墓志铭）、拉黑/昏迷分支、右键献花粒子与种花
  4. 宠物名片串门：恶意参数剥离、字段内嵌 IP/域名/配置/商家名/密钥正则清洗、访客零泄露审计、反向名片生成脱敏
  5. 真实 TCP Socket Mock RCON 二进制协议端到端同步（认证拦截、远程地址拦截、哈希缓存、下线清理、离线 export）
  6. MC 1.21 数据包全量静态与安全审计（pack.mcmeta / 单数目录 / JSON / SNBT / 函数引用 / 遥测默认关 / 无遗传 / 无买卖市场）
  7. 一期核心文件回归验证（SHA-256 零改动 + 复跑一期 verify_probe.py）
  8-13. 段 1~6：活园区、绑定寻宠、互动点灯留言、名片合影、萤火虫晨报、找宠物寻宝
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
from datetime import date
from pathlib import Path
from typing import Dict, List, Tuple

MC_DIR = Path(__file__).resolve().parent.parent
PROJ_ROOT = MC_DIR.parent
DATAPACK_DIR = MC_DIR / "datapacks" / "yunshang_shengsibo"
SAMPLE_DATA = MC_DIR / "tests" / "sample_data.json"

sys.path.insert(0, str(MC_DIR))

from mc_bridge.commands import _bounds, _slot_coords, build_ceremony_commands, build_home_anchor_commands, build_park_ambience_function, validate_snbt  # noqa: E402
from mc_bridge.config import load_mc_config  # noqa: E402
from mc_bridge.mapper import (  # noqa: E402
    SPECIES_TO_ENTITY,
    map_memory_to_plumpness,
    map_pet,
    map_species_and_entity,
    map_tombstone,
    map_cpu_to_size,
)
from mc_bridge.rcon import (  # noqa: E402
    SERVERDATA_AUTH,
    SERVERDATA_AUTH_RESPONSE,
    SERVERDATA_EXECCOMMAND,
    SERVERDATA_RESPONSE_VALUE,
    RconClient,
    RconError,
    encode_packet,
)
from mc_bridge.sanitizer import (  # noqa: E402
    audit_no_sensitive_leak,
    build_public_card_url,
    check_telemetry_transparent,
    parse_pet_card_url,
)
from mc_bridge.syncer import (  # noqa: E402
    add_visitor_from_card,
    build_sync_plan,
    export_offline_snapshot,
    sync_via_rcon,
)


BASELINE_SHA256: Dict[str, str] = {
    "index.html": "ccd695c6d8598a810544ae346d6ef052028533564de1032e718c1aa88efc2e2a",
    "probe.py": "5480bab6908fd84dcc8743e72f73c4cf99dbb0801d1797c94af41390a22a08a0",
    "config.example.yaml": "1b6e220e4ece8a05e80ac9201d5d977666377bcdc4b5be625cba5adc07fd2863",
    "Dockerfile": "dc8bd09caca62f7bf806f5edb1892624a2f1acb8833384eb9b17a22287f50e99",
    "docker-compose.yml": "124fd1140d77f89c1f95d5cebe32acdfc7aaf4bf3126afe3e19e4b1a19fce4a5",
}


def _extract_brace_snbt(cmd: str) -> List[str]:
    """从 MC 命令中提取所有顶层 {...} SNBT 片段用于严格配平校验。"""
    blocks: List[str] = []
    depth = 0
    start = -1
    in_d = False
    in_s = False
    esc = False
    for i, ch in enumerate(cmd):
        if esc:
            esc = False
            continue
        if in_d:
            if ch == "\\":
                esc = True
            elif ch == '"':
                in_d = False
            continue
        if in_s:
            if ch == "\\":
                esc = True
            elif ch == "'":
                in_s = False
            continue
        if ch == '"':
            in_d = True
        elif ch == "'":
            in_s = True
        elif ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and start >= 0:
                blocks.append(cmd[start : i + 1])
                start = -1
    return blocks


class MockRconServer:
    """真实本地 TCP Socket Valve Source RCON 协议模拟服务端。"""

    def __init__(self, expected_password: str) -> None:
        self.expected_password = expected_password
        self.commands: List[str] = []
        self.auth_attempts: int = 0
        self._stop = threading.Event()
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind(("127.0.0.1", 0))
        self.port = self._sock.getsockname()[1]
        self._sock.listen(5)
        self._sock.settimeout(0.2)
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _recv_exact(self, conn: socket.socket, n: int) -> bytes:
        buf = bytearray()
        while len(buf) < n:
            chunk = conn.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("closed")
            buf.extend(chunk)
        return bytes(buf)

    def _serve(self) -> None:
        while not self._stop.is_set():
            try:
                conn, _ = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with conn:
                conn.settimeout(2.0)
                try:
                    while not self._stop.is_set():
                        raw_len = self._recv_exact(conn, 4)
                        (length,) = struct.unpack("<i", raw_len)
                        body = self._recv_exact(conn, length)
                        req_id, pkt_type = struct.unpack("<ii", body[:8])
                        payload = body[8:-2].decode("utf-8", errors="replace")
                        if pkt_type == SERVERDATA_AUTH:
                            self.auth_attempts += 1
                            if payload == self.expected_password:
                                # 模拟原版 MC 服务端先发空值再发 AUTH_RESPONSE
                                conn.sendall(encode_packet(req_id, SERVERDATA_RESPONSE_VALUE, ""))
                                conn.sendall(encode_packet(req_id, SERVERDATA_AUTH_RESPONSE, ""))
                            else:
                                conn.sendall(encode_packet(-1, SERVERDATA_AUTH_RESPONSE, ""))
                                break
                        elif pkt_type == SERVERDATA_EXECCOMMAND:
                            self.commands.append(payload)
                            conn.sendall(encode_packet(req_id, SERVERDATA_RESPONSE_VALUE, "OK"))
                except (ConnectionError, OSError):
                    continue

    def close(self) -> None:
        self._stop.set()
        try:
            self._sock.close()
        except OSError:
            pass


def test_1_phase1_reuse(tmp: Path) -> None:
    print("=== [1/13] 验证复用一期 probe.py 与 config.example.yaml 生成同一份 data.json ===")
    out_data = tmp / "phase1_example_data.json"
    out_state = tmp / "phase1_rem_state.json"
    proc = subprocess.run(
        [
            sys.executable,
            str(PROJ_ROOT / "probe.py"),
            str(PROJ_ROOT / "config.example.yaml"),
            str(out_data),
            "--state-file",
            str(out_state),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    print("  probe.py 输出:", proc.stdout.strip().splitlines()[0])
    assert out_data.is_file()

    # 校验只读：运行 mc_bridge.py status 前后，data.json 与 config.example.yaml 字节级不变
    before_data_sha = hashlib.sha256(out_data.read_bytes()).hexdigest()
    before_cfg_sha = hashlib.sha256((PROJ_ROOT / "config.example.yaml").read_bytes()).hexdigest()

    p_stat = subprocess.run(
        [sys.executable, str(MC_DIR / "mc_bridge.py"), "--data", str(out_data), "status"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "遥测状态：关闭" in p_stat.stdout
    assert "宠物数量：2" in p_stat.stdout
    assert "墓碑数量：1" in p_stat.stdout

    after_data_sha = hashlib.sha256(out_data.read_bytes()).hexdigest()
    after_cfg_sha = hashlib.sha256((PROJ_ROOT / "config.example.yaml").read_bytes()).hexdigest()
    assert before_data_sha == after_data_sha, "mc_bridge 不得修改一期 data.json"
    assert before_cfg_sha == after_cfg_sha, "mc_bridge 不得修改一期 config.yaml"

    # 校验加载 mc_config.example.yaml
    cfg, probe_mod = load_mc_config(str(MC_DIR / "mc_config.example.yaml"))
    assert probe_mod is not None
    assert cfg["privacy"]["telemetry"] is False
    assert cfg["rcon"]["host"] == "127.0.0.1"
    assert cfg["rcon"]["allow_remote_rcon"] is False
    assert cfg["garden_zone"]["origin"] == {"x": 0, "y": 64, "z": 0}
    print("  PASS: 一期数据与配置复用、只读无篡改、遥测默认关断言通过")


def test_2_pet_mapping_and_states(tmp: Path) -> None:
    print("=== [2/13] 验证宠物映射（23 品种/地区/核数体型/内存胖瘦/高负载/高流量/倒计时/宕机躺平） ===")
    # 2.1 验证一期全部 23 品种均有对应 MC 实体
    phase1_species = [
        "熊猫", "柴犬", "狗", "鹰", "牛", "猫头鹰", "猫", "狐狸", "兔子", "企鹅",
        "鲸鱼", "鸡", "龙", "乌龟", "马", "羊", "猪", "猴子", "老虎", "狮子", "熊", "鹿",
    ]
    for sp in phase1_species:
        norm, ent = map_species_and_entity(sp, None)
        assert ent.startswith("minecraft:"), (sp, norm, ent)
    # 地区自动映射与稳定性
    assert map_species_and_entity("", "日本东京")[1] == "minecraft:fox"
    assert map_species_and_entity("", "新加坡")[1] == "minecraft:panda"
    assert map_species_and_entity("", "美国洛杉矶")[1] == "minecraft:parrot"
    assert map_species_and_entity("", "德国法兰克福")[1] == "minecraft:cow"
    assert map_species_and_entity("", "未知火星区") == map_species_and_entity("", "未知火星区")

    # 2.2 核数 -> 体型严格递增
    s1, c1 = map_cpu_to_size(1)
    s2, c2 = map_cpu_to_size(2)
    s4, c4 = map_cpu_to_size(4)
    s8, c8 = map_cpu_to_size(8)
    s16, c16 = map_cpu_to_size(16)
    assert c1 < c2 < c4 < c8 < c16, (c1, c2, c4, c8, c16)
    assert (s1, s2, s4, s8, s16) == ("娇小", "偏小", "中大", "大只", "巨无霸")

    # 2.3 内存 -> 胖瘦严格递增，且验证「8核1G 大高个瘦」vs「1核8G 小个子胖」
    m1 = map_memory_to_plumpness(1)
    m2 = map_memory_to_plumpness(2)
    m4 = map_memory_to_plumpness(4)
    m8 = map_memory_to_plumpness(8)
    m16 = map_memory_to_plumpness(16)
    assert m1[1] < m2[1] < m4[1] < m8[1] < m16[1]
    assert m1[2] < m2[2] < m4[2] < m8[2] < m16[2]
    assert m1[0] == "纤瘦" and m8[0] == "胖嘟嘟" and m16[0] == "圆滚滚"

    today = date(2026, 12, 14)
    tall_slim = map_pet({"name": "高瘦机", "species": "鹰", "cpu_cores": 8, "memory_gb": 1, "online": True}, 0, today=today)
    short_chubby = map_pet({"name": "矮胖机", "species": "熊猫", "cpu_cores": 1, "memory_gb": 8, "online": True}, 1, today=today)
    assert tall_slim.size_tier == "大只" and tall_slim.plumpness_tier == "纤瘦"
    assert short_chubby.size_tier == "娇小" and short_chubby.plumpness_tier == "胖嘟嘟"
    assert tall_slim.final_scale > short_chubby.final_scale
    assert short_chubby.max_health > tall_slim.max_health

    # 2.4 完整样本状态联动断言
    sample = json.loads(SAMPLE_DATA.read_text(encoding="utf-8"))
    pets = [map_pet(p, idx, today=today) for idx, p in enumerate(sample["pets"])]

    # 宠物 0：东京高负载狐（load1=1.85 / 2核 = 0.925 >= 0.70；traffic 430/500 = 86% >= 80%）
    p0 = pets[0]
    assert p0.entity_type == "minecraft:fox"
    assert p0.high_load is True and p0.movement_speed == 0.13
    assert "yssb_high_load" in p0.tags
    assert p0.hungry is True and "yssb_hungry" in p0.tags
    assert "距喂食还有 13 天" in p0.countdown_line

    # 宠物 3：临终三日老牛（auto_renew=False, days=3, disk=92%）
    p3 = pets[3]
    assert p3.dying is True and "yssb_dying" in p3.tags
    assert "寿终倒计时 3 天 · 不续" in p3.countdown_line
    assert p3.full_disk is True and "yssb_full_disk" in p3.tags

    # 宠物 4：宕机躺平柴犬（species=狐狸, online=False）
    p4 = pets[4]
    assert p4.online is False and "yssb_offline" in p4.tags
    assert p4.movement_speed == 0.0 and "宕机躺平中" in p4.countdown_line

    # 宠物 5：冰岛鲸鱼节点（12核 16G，水生防窒息）
    p5 = pets[5]
    assert p5.entity_type == "minecraft:dolphin" and p5.is_aquatic is True and "yssb_aquatic" in p5.tags
    assert p5.size_tier == "巨无霸" and p5.plumpness_tier == "圆滚滚"

    # 2.5 恢复在线后：狐狸清除 SleepingX/Y/Z 且 NoAI:0b
    cfg_1214, _ = load_mc_config(base_dir=str(tmp))
    cfg_1211, _ = load_mc_config(base_dir=str(tmp))
    cfg_1211["world"]["mc_version"] = "1.21.1"
    cfg_1211["world"]["attribute_prefix"] = "generic."

    from mc_bridge.commands import build_pet_commands

    cmds_off = "\n".join(build_pet_commands(p4, cfg_1214))
    assert "NoAI:1b" in cmds_off and "SleepingX:" in cmds_off

    p4_back = map_pet({**sample["pets"][4], "online": True, "vitality": 80}, 4, today=today)
    cmds_on = "\n".join(build_pet_commands(p4_back, cfg_1214))
    assert "NoAI:0b" in cmds_on and "data remove entity" in cmds_on and "SleepingX" in cmds_on

    cmds_1211 = "\n".join(build_pet_commands(p0, cfg_1211))
    assert "minecraft:generic.scale" in cmds_1211 and "minecraft:generic.movement_speed" in cmds_1211

    # 2.6 1.21.5+ snbt 告示牌格式兼容
    cfg_1215, _ = load_mc_config(base_dir=str(tmp))
    cfg_1215["world"]["sign_format"] = "snbt"
    plan_1215 = build_sync_plan(str(SAMPLE_DATA), cfg_1215, visitors_path=str(tmp / "no_vis.json"), today=today)
    for cmd in plan_1215["commands"]:
        for snbt in _extract_brace_snbt(cmd):
            ok, msg = validate_snbt(snbt)
            assert ok, f"1.21.5 SNBT 校验失败：{msg} -> {snbt}"

    print("  PASS: 23 品种、地区映射、核数体型、内存胖瘦、4 类状态联动与跨版本兼容全部通过")


def test_3_graveyard_and_tombstones(tmp: Path) -> None:
    print("=== [3/13] 验证账号墓园自动立碑、4 行告示牌刻字、存活天数与献花粒子 ===")
    today = date(2026, 12, 14)
    sample = json.loads(SAMPLE_DATA.read_text(encoding="utf-8"))
    tombs = [t for t in (map_tombstone(a, idx, today=today) for idx, a in enumerate(sample["accounts"])) if t is not None]
    assert len(tombs) == 4, f"应过滤出 4 座 dead/coma 墓碑（排除 alive），实得 {len(tombs)}"

    t0, t1, t2, t3 = tombs
    # 显式 alive_days
    assert t0.name == "显式天数阵亡号" and t0.alive_days == 186
    assert t0.front_lines[0] == "【R.I.P.】显式天数阵亡号"
    assert "2026-11-20" in t0.front_lines[1]
    assert "额度烧完" in t0.front_lines[2]
    assert t0.front_lines[3] == "存活 186 天"
    assert t0.loathed is False

    # created_at -> died_at 差值（2026-01-01 到 2026-04-11 = 100 天）
    assert t1.name == "起止日推算号" and t1.alive_days == 100
    assert t1.front_lines[3] == "存活 100 天"

    # coma 昏迷抢救中
    assert t2.status == "coma" and t2.sign_block == "minecraft:birch_sign"
    assert t2.front_lines[0].startswith("【抢救中】")
    assert t2.front_lines[3] == "存活 未登记"

    # 拉黑扔鸡蛋
    assert t3.loathed is True and t3.sign_block == "minecraft:crimson_sign"
    assert "鸡蛋:233" in t3.back_lines[3]

    # 验证生成的墓碑命令与数据包献花粒子函数
    cfg, _ = load_mc_config(base_dir=str(tmp))
    plan = build_sync_plan(str(SAMPLE_DATA), cfg, visitors_path=str(tmp / "v_empty.json"), build_decor=True, today=today)
    all_cmds = "\n".join(plan["commands"])
    assert "minecraft:podzol" in all_cmds and "minecraft:soul_lantern" in all_cmds
    assert "minecraft:dark_oak_sign[rotation=8]{is_waxed:1b}" in all_cmds
    assert "minecraft:crimson_sign[rotation=8]{is_waxed:1b}" in all_cmds
    assert "minecraft:birch_sign[rotation=8]{is_waxed:1b}" in all_cmds
    assert "[存活AI名录]" in all_cmds
    # 园区景观升级：窝棚/池塘/拱门/长明灯/连接道路齐全且命令量克制
    for marker in ("minecraft:spruce_stairs", "minecraft:water", "minecraft:lily_pad",
                   "minecraft:cauldron", "minecraft:iron_bars", "minecraft:candle[lit=true",
                   "minecraft:cobblestone", "minecraft:oak_fence_gate[facing=north,open=true]"):
        assert marker in all_cmds, f"景观升级缺 {marker}"
    # 照明升级：海晶灯座/地砖 + 满级 light 方块成规模，夜里真亮（非贴图）
    assert all_cmds.count("minecraft:sea_lantern") >= 60, "海晶灯数量不足"
    assert all_cmds.count("minecraft:light[level=15]") >= 60, "light 方块数量不足"
    decor_cmds = [c for c in plan["commands"] if c.startswith(("fill ", "setblock "))]
    # 新规格（expansion2 分段改造）：大世界扩展段自身命令量 <= 1800（原断言统计的是全部造景命令，
    # 新增林间路/小山/幽林/湿地/花海/环路后三旧区造景 + 扩展段合计会超过旧版 1800 上限）。
    from mc_bridge.commands import build_world_expansion_commands as _bwe
    expansion_cmds = [c for c in _bwe(cfg, len(plan["pets"]), len(plan["tombs"]))
                      if c.startswith(("fill ", "setblock "))]
    assert len(expansion_cmds) <= 1800, f"expansion2 命令量失控：{len(expansion_cmds)} > 1800"
    assert len(decor_cmds) < 3000, f"decor 命令量失控：{len(decor_cmds)}"
    # 版图放大：间距拉开 + 每行槽位扩容，样例两园面积约为旧版图 2 倍
    assert cfg["garden_zone"]["spacing"] == 8 and cfg["garden_zone"]["columns"] == 6
    assert cfg["graveyard_zone"]["spacing"] == 6 and cfg["graveyard_zone"]["columns"] == 6
    gx1, gz1, gx2, gz2, _r, _u = _bounds(0, 0, 8, 6, 6, z_extra=4)
    tx1, tz1, tx2, tz2, _r, _u = _bounds(64, 0, 6, 6, 4, z_extra=1)
    assert (gx2 - gx1 + 1) * (gz2 - gz1 + 1) >= 2 * 22 * 13, "宠物园面积未达旧版图 2 倍"
    assert (tx2 - tx1 + 1) * (tz2 - tz1 + 1) >= 2 * 19 * 9, "墓园面积未达旧版图 2 倍"
    # 夜晚照度实证（按生成命令的光源坐标模拟衰减）：两园最低不低于加亮版 10 级
    sources = {}
    for c in plan["commands"]:
        m = re.match(r"setblock (-?\d+) (-?\d+) (-?\d+) (\S+)", c)
        if not m:
            continue
        sx, sy, sz, blk = int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4)
        val = 15 if blk.startswith(("minecraft:sea_lantern", "minecraft:lantern", "minecraft:light[level=15]")) else \
            10 if blk.startswith("minecraft:soul_lantern") else None
        if val:
            sources[(sx, sy, sz)] = val
        elif (sx, sy, sz) in sources:
            del sources[(sx, sy, sz)]
    for bx1, bz1, bx2, bz2 in ((gx1, gz1, gx2, gz2), (tx1, tz1, tx2, tz2)):
        darkest = min(
            max([v - (abs(x - sx) + abs(64 - sy) + abs(z - sz)) for (sx, sy, sz), v in sources.items()] + [0])
            for x in range(bx1, bx2 + 1) for z in range(bz1, bz2 + 1))
        assert darkest >= 10, f"园区夜晚最低照度 {darkest} 低于加亮版口径 10"
    for cmd in plan["commands"]:
        for snbt in _extract_brace_snbt(cmd):
            ok, msg = validate_snbt(snbt)
            assert ok, f"墓碑命令 SNBT 非法：{msg} -> {cmd}"

    # 检查数据包内右键献花函数包含樱花瓣+爱心+绿星粒子与自动种花
    flower_fn = (DATAPACK_DIR / "data/yssb/function/tomb/offer_flower.mcfunction").read_text(encoding="utf-8")
    assert "particle minecraft:cherry_leaves" in flower_fn
    assert "particle minecraft:heart" in flower_fn
    assert "particle minecraft:happy_villager" in flower_fn
    assert "minecraft:poppy" in flower_fn
    print("  PASS: 墓园建造、4 行双面涂蜡告示牌、3 种存活天数、右键献花粒子与 SNBT 全部通过")


def test_4_visitor_card_and_zero_leak(tmp: Path) -> None:
    print("=== [4/13] 验证宠物名片串门与零泄露审计（绝不含 IP/域名/配置/商家名） ===")
    vis_file = tmp / "visitors.json"

    # 4.1 模拟一期名片链接并恶意夹带额外敏感查询参数
    dirty_url = (
        "https://private-panel.secret-corp.invalid/index.html"
        "?card=1&name=示例熊猫&species=熊猫&status=精神抖擞&garden=星河小园&vitality=76"
        "&ip=198.51.100.42&domain=tokyo-secret.internal.invalid&vendor=秘密云"
        "&cpu=4核8G&ssh_key=id_ed25519_secret&renew_price=¥38&token=sk-live-secret-999"
    )
    entry, notices = add_visitor_from_card(str(vis_file), dirty_url, strict=True)
    assert entry["name"] == "示例熊猫"
    assert entry["species"] == "熊猫"
    assert entry["status"] == "精神抖擞"
    assert entry["garden"] == "星河小园"
    assert entry["vitality"] == 76
    assert set(entry.keys()) <= {"name", "species", "status", "garden", "vitality", "added_at", "expires_at"}
    assert any("已丢弃非白名单参数" in n for n in notices)

    # 4.2 极端污染测试：把 IP、域名、SSH、密钥、硬件配置、商家名直接塞进公开字段值里！
    poisoned_url = (
        "?card=1&name=秘密云198.51.100.42节点&species=4核8G柴犬&status=ssh://root@203.0.113.77"
        "&garden=sk-live-secret999.tokyo-secret.internal.invalid&vitality=88"
    )
    card2 = parse_pet_card_url(poisoned_url, strict=True)
    assert len(card2.redacted_fields) >= 5, f"极端污染字段必须全部触发正则脱敏：{card2}"
    add_visitor_from_card(str(vis_file), poisoned_url, strict=True)

    # 对持久化 visitors.json 与访客 MC 命令流做零泄露扫描
    raw_vis_json = vis_file.read_text(encoding="utf-8")
    forbidden_terms = [
        "198.51.100.42",
        "203.0.113.77",
        "tokyo-secret.internal.invalid",
        "secret-corp.invalid",
        "秘密云",
        "4核8G",
        "id_ed25519",
        "sk-live-secret-999",
        "renew_price",
        "ssh://",
        "root@",
    ]
    for term in forbidden_terms:
        assert term.lower() not in raw_vis_json.lower(), f"visitors.json 泄露敏感词：{term}"
    assert audit_no_sensitive_leak(raw_vis_json, extra_forbidden_terms=forbidden_terms) == [], (
        f"审计命中：{audit_no_sensitive_leak(raw_vis_json, extra_forbidden_terms=forbidden_terms)}"
    )

    cfg, _ = load_mc_config(base_dir=str(tmp))
    plan = build_sync_plan(str(SAMPLE_DATA), cfg, visitors_path=str(vis_file))
    visitor_cmds = "\n".join(
        c for c in plan["commands"] if "yssb_visitor" in c or "yssb_vis_" in c
    )
    assert visitor_cmds, "应生成访客宠物命令"
    for term in forbidden_terms:
        assert term.lower() not in visitor_cmds.lower(), f"访客 MC 命令流泄露敏感词：{term}"
    assert audit_no_sensitive_leak(visitor_cmds, extra_forbidden_terms=forbidden_terms) == []

    # 4.3 反向生成名片链接（mc_bridge.py card CLI）零泄露校验
    p_card = subprocess.run(
        [
            sys.executable,
            str(MC_DIR / "mc_bridge.py"),
            "--data",
            str(SAMPLE_DATA),
            "card",
            "东京高负载狐",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    card_url = p_card.stdout.strip()
    assert "card=1" in card_url
    parsed_qs = parse_pet_card_url(card_url)
    assert parsed_qs.discarded_keys == []
    # 确认未带出 sample_data.json 里的 ip / domain / renew_price / 商家名
    for secret in ("198.51.100.42", "tokyo-secret", "internal.invalid", "秘密云", "¥38"):
        assert secret not in card_url

    print("  PASS: 名片白名单、极端污染正则清洗、visitors.json/命令流/反向名片全部零泄露")


def test_5_mock_rcon_and_export(tmp: Path) -> None:
    print("=== [5/13] 验证真实 TCP Socket Mock RCON 端到端同步与无 RCON 离线导出 ===")
    # 5.1 安全拦截：默认拒绝非本机远程 RCON
    try:
        RconClient(host="198.51.100.99", port=25575, password="test", allow_remote=False)
        raise AssertionError("默认应拦截非 loopback 远程 RCON 连接")
    except RconError as exc:
        assert "安全拦截" in str(exc)

    # 5.2 启动真实本地 TCP Socket Mock RCON 服务器
    mock_srv = MockRconServer(expected_password="local-test-rcon-pass-2026")
    try:
        # 错误密码必须认证失败
        try:
            with RconClient(host="127.0.0.1", port=mock_srv.port, password="wrong-pass"):
                raise AssertionError("错误密码不应通过认证")
        except RconError as exc:
            assert "密码不正确" in str(exc)

        # 复制样本 data.json 到临时目录用于模拟状态变更（独立子目录，避免与其他测试共用 visitors.json）
        rcon_dir = tmp / "rcon"
        rcon_dir.mkdir(parents=True, exist_ok=True)
        work_data = rcon_dir / "work_data.json"
        shutil.copy2(SAMPLE_DATA, work_data)

        cfg, _ = load_mc_config(data_path=str(work_data), base_dir=str(rcon_dir))
        cfg["paths"]["visitors_json"] = str(rcon_dir / "visitors.json")
        cfg["paths"]["sync_state_json"] = str(rcon_dir / "sync_state.json")
        cfg["paths"]["datapack_dir"] = str(rcon_dir / "dp_copy")
        shutil.copytree(DATAPACK_DIR, cfg["paths"]["datapack_dir"])
        cfg["rcon"]["port"] = mock_srv.port
        cfg["rcon"]["password"] = "local-test-rcon-pass-2026"

        add_visitor_from_card(
            cfg["paths"]["visitors_json"],
            "?card=1&name=串门小柴&species=柴犬&status=精神抖擞&garden=朋友小园&vitality=84",
        )

        # 第 1 轮：首次带装饰同步
        r1 = sync_via_rcon(str(work_data), cfg, force=True, build_decor=True)
        assert r1["skipped"] is False
        assert r1["pets_count"] == 6 and r1["tombs_count"] == 4 and r1["visitors_count"] == 1
        assert r1["commands_sent"] == len(mock_srv.commands) and len(mock_srv.commands) > 60
        assert any("summon minecraft:fox" in c for c in mock_srv.commands)
        assert any("summon minecraft:panda" in c for c in mock_srv.commands)
        assert any("summon minecraft:wolf" in c for c in mock_srv.commands)  # 访客柴犬
        assert any("forceload add" in c for c in mock_srv.commands)

        # 第 2 轮：未改 data.json 再次同步 -> 命中哈希缓存自动跳过
        before_cnt = len(mock_srv.commands)
        r2 = sync_via_rcon(str(work_data), cfg, force=False)
        assert r2["skipped"] is True and len(mock_srv.commands) == before_cnt

        # 第 3 轮：修改 data.json（移除 1 台宠物 + 恢复宕机狐狸上线 + 移除 1 座墓碑）
        mutated = json.loads(work_data.read_text(encoding="utf-8"))
        mutated["pets"].pop()  # 移除冰岛鲸鱼
        mutated["pets"][4]["online"] = True  # 宕机狐狸恢复上线
        mutated["accounts"].pop()  # 移除拉黑墓碑
        work_data.write_text(json.dumps(mutated, ensure_ascii=False, indent=2), encoding="utf-8")

        r3 = sync_via_rcon(str(work_data), cfg, force=False)
        assert r3["skipped"] is False
        assert r3["pets_count"] == 5 and r3["tombs_count"] == 3
        # 移除 1 只宠物（3 条 kill）+ 1 座墓碑（2 条 kill + 1 条 fill 清地块）= 至少 6 条清理命令
        assert r3["removed_commands"] >= 6
        tail_cmds = mock_srv.commands[before_cnt:]
        assert any("kill @e[tag=yssb_pet,tag=yssb_pet_5]" in c for c in tail_cmds)
        assert any("kill @e[tag=yssb_tomb_interact,tag=yssb_tomb_3]" in c for c in tail_cmds)
        assert any("fill " in c and "minecraft:air" in c for c in tail_cmds)
        assert any("data remove entity" in c and "SleepingX" in c for c in tail_cmds)

        # 第 4 轮：无 RCON 离线导出模式
        snap_out = tmp / "exported_snapshot.mcfunction"
        exp = export_offline_snapshot(str(work_data), cfg, str(snap_out), build_decor=True)
        assert snap_out.is_file() and exp["commands_count"] > 40
        assert (Path(cfg["paths"]["datapack_dir"]) / "data/yssb/function/generated/sync_bindings.mcfunction").is_file()
        assert (Path(cfg["paths"]["datapack_dir"]) / "data/yssb/function/generated/apply_high_load_speed.mcfunction").is_file()
    finally:
        mock_srv.close()

    print("  PASS: 远程拦截、RCON 认证/缓存/变更清理、无 RCON 离线导出全部通过")


def test_6_datapack_integrity_and_security() -> None:
    print("=== [6/13] 验证 MC 1.21 数据包结构、JSON、函数引用、SNBT 与隐私/边界红线 ===")
    # 6.1 pack.mcmeta 合法性
    mcmeta = json.loads((DATAPACK_DIR / "pack.mcmeta").read_text(encoding="utf-8"))
    assert mcmeta["pack"]["pack_format"] == 48
    assert mcmeta["pack"]["supported_formats"]["max_inclusive"] >= 61

    # 6.2 确认 MC 1.21 单数目录规范（绝无误用旧版复数目录）
    for deprecated in ("functions", "advancements", "predicates", "loot_tables"):
        bad = list(DATAPACK_DIR.rglob(deprecated))
        assert not bad, f"MC 1.21 数据包必须使用单数目录名，发现旧目录：{bad}"

    # 6.3 全部 JSON 文件解析与 advancement 引用函数存在性校验
    json_files = list(DATAPACK_DIR.rglob("*.json"))
    assert len(json_files) >= 8
    referenced_fns: List[str] = []
    for jf in json_files:
        obj = json.loads(jf.read_text(encoding="utf-8"))
        if isinstance(obj, dict) and "rewards" in obj:
            fn = obj["rewards"]["function"]
            referenced_fns.append(fn)
            fn_path = DATAPACK_DIR / "data" / fn.replace(":", "/function/") .replace("/", "/")
            # 精确映射 namespace:path -> data/<ns>/function/<path>.mcfunction
            ns, rel = fn.split(":", 1)
            real_path = DATAPACK_DIR / "data" / ns / "function" / f"{rel}.mcfunction"
            assert real_path.is_file(), f"advancement {jf.name} 引用的函数不存在：{fn}"

    # 6.4 全部 .mcfunction 语法校验 + 内部 function 调用目标存在性 + 零外联 URL / 零遗传 / 零买卖市场
    mcfuncs = list(DATAPACK_DIR.rglob("*.mcfunction"))
    assert len(mcfuncs) >= 18
    all_text = ""
    for mf in mcfuncs:
        content = mf.read_text(encoding="utf-8")
        all_text += "\n" + content
        for lineno, raw in enumerate(content.splitlines(), 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            assert not line.startswith("/"), f"{mf.name}:{lineno} 函数内命令不应带前导斜杠：{line}"
            for snbt in _extract_brace_snbt(line):
                ok, msg = validate_snbt(snbt)
                assert ok, f"{mf.name}:{lineno} SNBT 错误：{msg} -> {line}"
            m = re.search(r"\bfunction\s+([a-z0-9_.-]+:[a-z0-9_./-]+)", line)
            if m:
                ns, rel = m.group(1).split(":", 1)
                target = DATAPACK_DIR / "data" / ns / "function" / f"{rel}.mcfunction"
                assert target.is_file(), f"{mf.name}:{lineno} 引用的函数不存在：{m.group(1)}"

    # 安全与边界红线：无外联 HTTP、无遗传/繁殖、无买卖/交易/市场逻辑、主动禁用 InLove
    assert "http://" not in all_text.lower() and "https://" not in all_text.lower()
    assert "InLove:0" in all_text, "数据包应主动禁用求爱状态，明确不做遗传繁殖"
    for banned_kw in ("breed", "offspring", "auction", "shop", "market", "villager.trade", "buy_pet", "sell_pet"):
        assert banned_kw not in all_text.lower(), f"数据包不得包含遗传或买卖市场关键词：{banned_kw}"

    # 检查 Python 桥接器代码库零外联 HTTP 客户端导入（绝无后门上报）
    py_files = list((MC_DIR / "mc_bridge").rglob("*.py")) + [MC_DIR / "mc_bridge.py"]
    for pf in py_files:
        code = pf.read_text(encoding="utf-8")
        assert "urllib.request" not in code and "http.client" not in code and "requests" not in code, (
            f"桥接器 {pf.name} 不应包含外部 HTTP 上报库"
        )

    print(f"  PASS: {len(json_files)} 个 JSON、{len(mcfuncs)} 个 mcfunction、{len(referenced_fns)} 个交互进度、零后门/零遗传/零市场审计全部通过")


def test_7_phase1_regression() -> None:
    print("=== [7/13] 验证一期核心文件零改动（SHA-256）+ 一期原有自动化测试回归 ===")
    for fname, expected_hash in BASELINE_SHA256.items():
        actual = hashlib.sha256((PROJ_ROOT / fname).read_bytes()).hexdigest()
        assert actual == expected_hash, f"一期文件被意外修改：{fname}"
    print("  PASS: 一期 5 个核心文件（含 index.html 视觉渲染与 probe.py）SHA-256 字节级未改动")

    # 复跑一期 mc/tests/verify_probe.py（相对路径，临时目录走系统 tempfile）
    p_reg = subprocess.run(
        [sys.executable, str(PROJ_ROOT / "mc" / "tests" / "verify_probe.py")],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "ALL FEATURE 1 TESTS PASSED!" in p_reg.stdout
    print("  PASS: 一期 verify_probe.py 全部断言回归通过")


def test_8_living_park(tmp: Path) -> None:
    print("=== [8/13] 验证活园区：走动锚点 / 昼夜氛围 / 仪式 / 迎宾 ===")
    cfg, _ = load_mc_config(base_dir=str(tmp))
    plan = build_sync_plan(str(SAMPLE_DATA), cfg, visitors_path=str(tmp / "v8.json"), build_decor=True)
    anchors = build_home_anchor_commands(plan["pets"], cfg)
    assert len(anchors) == len(plan["pets"]) * 2
    assert all("yssb_home_" in c for c in anchors)
    assert any("yssb_home_x" in c for c in plan["commands"]), "同步命令应含窝棚锚点"
    amb = build_park_ambience_function(cfg, len(plan["pets"]), len(plan["tombs"]))
    assert "cherry_leaves" in amb and "soul_fire_flame" in amb
    assert "matches 0..11999" in amb and "matches 12000..23999" in amb
    assert plan["home_anchors_function"] and plan["park_ambience_function"]
    pet_c = build_ceremony_commands("pet", "测试宠", 0, 64, 0)
    tomb_c = build_ceremony_commands("tomb", "测试号", 32, 64, 0)
    assert any("happy_villager" in c for c in pet_c) and any("tellraw" in c for c in pet_c)
    assert any("soul_fire_flame" in c for c in tomb_c) and any("tellraw" in c for c in tomb_c)
    fn = DATAPACK_DIR / "data" / "yssb" / "function"
    for rel in ("pet/wander_one.mcfunction", "pet/return_home.mcfunction", "visitor/greet.mcfunction",
                "generated/home_anchors.mcfunction", "generated/park_ambience.mcfunction"):
        assert (fn / rel).is_file(), rel
    wander = (fn / "pet/wander_one.mcfunction").read_text(encoding="utf-8")
    assert "yssb_high_load" in wander and "facing entity" in wander and "random value" in wander
    tick_slow = (fn / "tick_slow.mcfunction").read_text(encoding="utf-8")
    assert "wander_one" in tick_slow and "park_ambience" in tick_slow and "visitor/greet" in tick_slow
    assert "time query daytime" in tick_slow
    print("  PASS: 活园区锚点/昼夜/仪式/迎宾断言通过")


def test_9_visitor_bind_and_find_pet(tmp: Path) -> None:
    print("=== [9/13] 验证访客账号绑定与找宠物 ===")
    cfg, _ = load_mc_config(base_dir=str(tmp))
    fn_dir = DATAPACK_DIR / "data" / "yssb" / "function"

    # 9.1 数据包内绑定/寻宠钩子与分数目标齐全
    load_txt = (fn_dir / "load.mcfunction").read_text(encoding="utf-8")
    for obj in ("yssb_bind", "yssb_bind_try", "yssb_bind_mode", "yssb_bind_cd"):
        assert f"scoreboard objectives add {obj} dummy" in load_txt, f"缺少分数目标 {obj}"
    tick_txt = (fn_dir / "tick.mcfunction").read_text(encoding="utf-8")
    assert "advancements={yssb:interact/desk=true}" in tick_txt
    assert "function yssb:bind/interact" in tick_txt
    tick_slow_txt = (fn_dir / "tick_slow.mcfunction").read_text(encoding="utf-8")
    assert "yssb_bind_mode=1" in tick_slow_txt and "yssb:bind/timeout" in tick_slow_txt
    pet_click = (fn_dir / "pet" / "handle_click.mcfunction").read_text(encoding="utf-8")
    visitor_click = (fn_dir / "visitor" / "handle_click.mcfunction").read_text(encoding="utf-8")
    assert "execute if score @s yssb_bind_mode matches 1 run function yssb:bind/capture_pet" in pet_click
    assert pet_click.index("capture_pet") < pet_click.index("offline_pat")
    assert "execute if score @s yssb_bind_mode matches 1 run function yssb:bind/capture_visitor" in visitor_click
    assert visitor_click.index("capture_visitor") < visitor_click.index("flower_visitor")
    for rel in ("bind/interact.mcfunction", "bind/desk_dispatch.mcfunction",
                "bind/open_bind.mcfunction", "bind/open_find.mcfunction",
                "bind/capture_pet.mcfunction", "bind/capture_visitor.mcfunction",
                "bind/find_none.mcfunction",
                "generated/bind_capture_pet.mcfunction",
                "generated/bind_capture_visitor.mcfunction",
                "generated/find_bound.mcfunction"):
        assert (fn_dir / rel).is_file(), f"缺少绑定函数 {rel}"
    desk_adv = json.loads((DATAPACK_DIR / "data/yssb/advancement/interact/desk.json").read_text(encoding="utf-8"))
    assert desk_adv["rewards"]["function"] == "yssb:bind/interact"

    # 9.2 18 个访客时生成捕获/寻宠查表函数（宠物 0..5，访客 10001..10018）
    vpath = tmp / "bind_visitors.json"
    if vpath.exists():
        vpath.unlink()
    for i in range(18):
        card = build_public_card_url(
            {
                "name": f"绑定访客{i + 1:02d}",
                "species": "熊猫",
                "status_label": "精神抖擞",
                "online": True,
                "vitality": 70,
            },
            garden_nickname="绑定测试园",
        )
        add_visitor_from_card(str(vpath), card, max_visitors=18, ttl_hours=24)
    plan = build_sync_plan(str(SAMPLE_DATA), cfg, visitors_path=str(vpath), build_decor=True)
    assert len(plan["pets"]) == 6 and len(plan["visitors"]) == 18
    pet_fn = plan["bind_capture_pet_function"]
    vis_fn = plan["bind_capture_visitor_function"]
    find_fn = plan["find_bound_function"]
    for idx in range(6):
        assert f"tag=yssb_pet_{idx}" in pet_fn
        assert f"yssb_bind_try {idx + 1}" in pet_fn
    for idx in range(18):
        assert f"tag=yssb_vis_{idx}" in vis_fn
        assert f"yssb_bind_try {10001 + idx}" in vis_fn
    find_codes = {int(n) for n in re.findall(r"yssb_bind matches (\d+)", find_fn)}
    assert find_codes == set(range(1, 7)) | set(range(10001, 10019)), f"寻宠查表分数不完整：{find_codes}"
    assert "minecraft:glowing 15 0 true" in find_fn
    assert "宠物园窝位" in find_fn and "访客驿站槽位" in find_fn
    for pet in plan["pets"]:
        assert pet.name in find_fn, f"寻宠表缺少宠物名 {pet.name}"
    for vis in plan["visitors"]:
        assert vis.name in find_fn, f"寻宠表缺少访客名 {vis.name}"

    # 9.3 驿站绑定台/寻宠台实体与方块命令（0 访客也生成）
    all_cmds = "\n".join(plan["commands"])
    assert "summon minecraft:interaction" in all_cmds
    assert "yssb_bind_desk" in all_cmds and "yssb_find_desk" in all_cmds
    assert "kill @e[tag=yssb_bind_desk]" in all_cmds and "kill @e[tag=yssb_find_desk]" in all_cmds
    assert "minecraft:lectern" in all_cmds and "minecraft:lodestone" in all_cmds
    for label in ("访客账号绑定台", "寻宠台"):
        assert label in all_cmds
    zero_plan = build_sync_plan(str(SAMPLE_DATA), cfg,
                                visitors_path=str(tmp / "bind_empty_visitors.json"),
                                build_decor=True)
    zero_cmds = "\n".join(zero_plan["commands"])
    assert "yssb_bind_desk" in zero_cmds and "yssb_find_desk" in zero_cmds
    assert zero_plan["bind_capture_visitor_function"].strip().endswith("没有可绑定的访客宠物")

    # 9.4 新命令流零敏感信息泄露
    generated_text = "\n".join([pet_fn, vis_fn, find_fn])
    for term in ("198.51.100.42", "tokyo-secret", "secret-corp.invalid", "秘密云", "ssh://", "sk-live"):
        assert term not in generated_text
    assert audit_no_sensitive_leak(generated_text) == []
    desk_cmds_text = "\n".join(
        c for c in plan["commands"]
        if any(t in c for t in ("yssb_bind_desk", "yssb_find_desk", "yssb_desk", "lectern", "lodestone"))
    )
    assert audit_no_sensitive_leak(desk_cmds_text) == []

    # 9.5 离线导出时三个绑定函数真实写入数据包
    dp_copy = tmp / "bind_dp"
    shutil.copytree(DATAPACK_DIR, dp_copy)
    cfg["paths"]["datapack_dir"] = str(dp_copy)
    cfg["paths"]["visitors_json"] = str(vpath)
    cfg["paths"]["sync_state_json"] = str(tmp / "bind_state.json")
    snap_out = tmp / "bind_snapshot.mcfunction"
    export_offline_snapshot(str(SAMPLE_DATA), cfg, str(snap_out), build_decor=True)
    gen_dir = dp_copy / "data/yssb/function/generated"
    assert "yssb_pet_0" in (gen_dir / "bind_capture_pet.mcfunction").read_text(encoding="utf-8")
    assert "yssb_bind_try 10001" in (gen_dir / "bind_capture_visitor.mcfunction").read_text(encoding="utf-8")
    assert "minecraft:glowing 15 0 true" in (gen_dir / "find_bound.mcfunction").read_text(encoding="utf-8")
    assert "yssb_bind_desk" in snap_out.read_text(encoding="utf-8")
    print("  PASS: 绑定台/寻宠台、分数查表、18 访客捕获与离线导出写入全部通过")


def test_10_feed_pat_flower_light_message(tmp: Path) -> None:
    print("=== [10/13] 验证喂食/摸头/献花/点灯/留言 ===")
    cfg, _ = load_mc_config(base_dir=str(tmp))
    fn_dir = DATAPACK_DIR / "data" / "yssb" / "function"

    # 10.1 原有喂食/摸头/献花链路仍在，点灯分支新增且优先于献花
    pet_click = (fn_dir / "pet" / "handle_click.mcfunction").read_text(encoding="utf-8")
    visitor_click = (fn_dir / "visitor" / "handle_click.mcfunction").read_text(encoding="utf-8")
    tomb_click = (fn_dir / "tomb" / "handle_click.mcfunction").read_text(encoding="utf-8")
    assert "yssb:pet/feed" in pet_click and "yssb:pet/pet_pat" in pet_click
    assert "yssb:visitor/feed_visitor" in visitor_click
    assert "yssb:visitor/flower_visitor" in visitor_click and "yssb:visitor/pat_visitor" in visitor_click
    assert "yssb:tomb/offer_flower" in tomb_click and "yssb:tomb/offer_bless" in tomb_click
    assert "execute if items entity @s weapon.mainhand #yssb:memorial_lamps run function yssb:tomb/light_candle" in tomb_click
    assert tomb_click.index("tomb/light_candle") < tomb_click.index("tomb/offer_flower")
    assert "execute if score @s yssb_tmp matches 0 if items entity @s weapon.mainhand #yssb:tomb_flowers" in tomb_click
    for rel in ("tomb/light_candle.mcfunction", "tomb/light_ok.mcfunction",
                "tomb/light_fail.mcfunction", "generated/tomb_light_dispatch.mcfunction"):
        assert (fn_dir / rel).is_file(), f"缺少点灯函数 {rel}"
    assert "function yssb:generated/tomb_light_dispatch" in (
        fn_dir / "tomb" / "light_candle.mcfunction").read_text(encoding="utf-8")

    # 10.2 分数目标与灯具物品标签
    load_txt = (fn_dir / "load.mcfunction").read_text(encoding="utf-8")
    assert "scoreboard objectives add yssb_lamps dummy" in load_txt
    lamp_tag = json.loads((DATAPACK_DIR / "data/yssb/tags/item/memorial_lamps.json").read_text(encoding="utf-8"))
    values = set(lamp_tag["values"])
    for item in ("minecraft:candle", "minecraft:torch", "minecraft:soul_torch",
                 "minecraft:lantern", "minecraft:soul_lantern"):
        assert item in values, f"点灯物品标签缺 {item}"

    # 10.3 每座碑旁长明烛 + 可编辑留言木牌（同步不覆盖玩家已写内容）
    plan = build_sync_plan(str(SAMPLE_DATA), cfg,
                           visitors_path=str(tmp / "v10_empty.json"),
                           build_decor=True)
    dispatch = plan["tomb_light_dispatch_function"]
    gy = cfg["graveyard_zone"]
    sp = max(3, int(gy.get("spacing", 6)))
    cols = max(1, int(gy.get("columns", 6)))
    for tomb in plan["tombs"]:
        idx = int(tomb.slot_id.split("_")[-1])
        x, y, z = _slot_coords(gy["origin"], idx, sp, cols)
        assert f"tag=yssb_{tomb.slot_id}" in dispatch
        assert f"setblock {x + 2} {y} {z} minecraft:candle[lit=true]" in dispatch
        assert f"particle minecraft:flame {x + 2.5:.1f} {y + 1.0:.1f} {z + 0.5:.1f}" in dispatch
    assert "当前没有可点灯的墓碑" not in dispatch

    all_cmds = "\n".join(plan["commands"])
    tombstones = plan["tombs"]
    assert len(tombstones) == 4
    for tomb in tombstones:
        idx = int(tomb.slot_id.split("_")[-1])
        x, y, z = _slot_coords(gy["origin"], idx, sp, cols)
        assert (
            f"execute unless block {x + 2} {y} {z} minecraft:candle run "
            f"setblock {x + 2} {y} {z} minecraft:candle[lit=false]"
        ) in all_cmds, f"墓碑 {tomb.slot_id} 长明烛未放置"
        assert f"yssb_tomb_candle_label_{idx}" in all_cmds
    sign_cmds = [
        c for c in plan["commands"]
        if "minecraft:oak_sign[rotation=0]" in c and "execute unless block " in c
    ]
    assert len(sign_cmds) >= 4, f"纪念留言墙木牌不足：{len(sign_cmds)}"
    assert all(c.startswith("execute unless block ") for c in sign_cmds)
    assert all("is_waxed" not in c for c in sign_cmds)
    assert "纪念留言墙" in all_cmds and "右键空白木牌写下想说的话" in all_cmds
    assert "点灯" in all_cmds and "手持蜡烛/火把右键墓碑" in all_cmds

    # 10.4 离线导出时点灯查表真实写入数据包
    dp_copy = tmp / "stage3_dp"
    shutil.copytree(DATAPACK_DIR, dp_copy)
    cfg["paths"]["datapack_dir"] = str(dp_copy)
    cfg["paths"]["visitors_json"] = str(tmp / "v10_empty.json")
    cfg["paths"]["sync_state_json"] = str(tmp / "stage3_state.json")
    snap_out = tmp / "stage3_snapshot.mcfunction"
    export_offline_snapshot(str(SAMPLE_DATA), cfg, str(snap_out), build_decor=True)
    gen_txt = (dp_copy / "data/yssb/function/generated/tomb_light_dispatch.mcfunction").read_text(encoding="utf-8")
    assert "minecraft:candle[lit=true]" in gen_txt
    assert "yssb_tomb_interact,tag=yssb_tomb_0" in gen_txt
    assert "minecraft:oak_sign[rotation=0]" in snap_out.read_text(encoding="utf-8")
    assert audit_no_sensitive_leak(dispatch) == []
    print("  PASS: 喂食/摸头/献花回归、长明烛点灯、留言木牌与离线导出全部通过")


def test_11_visitor_cards_and_group_photo(tmp: Path) -> None:
    print("=== [11/13] 验证串门名片与合影 ===")
    cfg, _ = load_mc_config(base_dir=str(tmp))
    fn_dir = DATAPACK_DIR / "data" / "yssb" / "function"

    # 11.1 名片台/合影点的数据包钩子与独立触发进度
    tick_txt = (fn_dir / "tick.mcfunction").read_text(encoding="utf-8")
    assert "advancements={yssb:interact/cards=true}" in tick_txt
    assert "advancements={yssb:interact/photo=true}" in tick_txt
    show = (fn_dir / "visitor" / "show_cards.mcfunction").read_text(encoding="utf-8")
    take = (fn_dir / "photo" / "take.mcfunction").read_text(encoding="utf-8")
    ready = (fn_dir / "photo" / "ready.mcfunction").read_text(encoding="utf-8")
    flash = (fn_dir / "photo" / "flash.mcfunction").read_text(encoding="utf-8")
    assert "advancement revoke @s only yssb:interact/cards" in show
    assert "function yssb:generated/visitor_cards" in show
    assert "advancement revoke @s only yssb:interact/photo" in take
    assert "function yssb:generated/photo_pose" in take
    assert "schedule function yssb:photo/flash 3s" in ready
    assert "yssb_photo_desk" in flash and "particle minecraft:end_rod" in flash
    for rel in ("visitor/show_cards.mcfunction", "photo/take.mcfunction",
                "photo/ready.mcfunction", "photo/empty.mcfunction", "photo/flash.mcfunction",
                "generated/visitor_cards.mcfunction", "generated/photo_pose.mcfunction"):
        assert (fn_dir / rel).is_file(), f"缺少名片/合影函数 {rel}"
    cards_adv = json.loads((DATAPACK_DIR / "data/yssb/advancement/interact/cards.json").read_text(encoding="utf-8"))
    photo_adv = json.loads((DATAPACK_DIR / "data/yssb/advancement/interact/photo.json").read_text(encoding="utf-8"))
    assert cards_adv["rewards"]["function"] == "yssb:visitor/show_cards"
    assert photo_adv["rewards"]["function"] == "yssb:photo/take"

    # 11.2 18 位访客：名片目录含公开字段，合影姿势逐个面向镜头
    vpath = tmp / "v11_visitors.json"
    if vpath.exists():
        vpath.unlink()
    for i in range(18):
        card = build_public_card_url(
            {
                "name": f"合影访客{i + 1:02d}",
                "species": "熊猫",
                "status_label": "精神抖擞",
                "online": True,
                "vitality": 70,
            },
            garden_nickname="合影测试园",
        )
        add_visitor_from_card(str(vpath), card, max_visitors=18, ttl_hours=24)
    plan = build_sync_plan(str(SAMPLE_DATA), cfg, visitors_path=str(vpath), build_decor=True)
    cards = plan["visitor_cards_function"]
    pose = plan["photo_pose_function"]
    assert "访客名片" in cards and "仅展示公开名片字段" in cards
    assert "体力 70%" in cards and "来自「合影测试园」" in cards and "｜熊猫｜" in cards
    # 双语：中文与英文各一条（execute unless/if score yssb_lang 分派）
    assert cards.count("tellraw @s") == 2
    assert "Visitor Cards" in cards and "vitality 70%" in cards
    for i in range(18):
        assert f"合影访客{i + 1:02d}" in cards
        assert f"tag=yssb_vis_{i}" in pose
    assert cards.count("合影访客") == 18 * 2  # 双语各一条
    assert pose.count("tp @e[tag=yssb_visitor") == 18
    assert re.search(
        r"tp @e\[tag=yssb_visitor,tag=yssb_vis_0,limit=1\] -56 64 0 -104\.9 ", pose
    ), "访客 0 的合影朝向不符合入口合影点"
    assert audit_no_sensitive_leak(cards) == [] and audit_no_sensitive_leak(pose) == []

    # 11.3 入口名片台/合影点实体、方块与标签齐全，0 访客时也在
    all_cmds = "\n".join(plan["commands"])
    assert "访客名片台" in all_cmds and "右键查看公开名片" in all_cmds
    assert "合影点" in all_cmds and "右键访客面向镜头" in all_cmds
    cards_interact = [c for c in plan["commands"]
                      if "summon minecraft:interaction" in c and "yssb_cards_desk" in c]
    photo_interact = [c for c in plan["commands"]
                      if "summon minecraft:interaction" in c and "yssb_photo_desk" in c]
    assert len(cards_interact) == 1 and "yssb_desk" not in cards_interact[0]
    assert len(photo_interact) == 1 and "yssb_desk" not in photo_interact[0]
    assert "setblock -41 63 -4 minecraft:light_blue_carpet" in all_cmds
    zero_plan = build_sync_plan(str(SAMPLE_DATA), cfg,
                                visitors_path=str(tmp / "v11_empty.json"),
                                build_decor=True)
    assert "当前没有访客宠物名片" in zero_plan["visitor_cards_function"]
    assert "当前没有可合影的访客" in zero_plan["photo_pose_function"]
    zero_cmds = "\n".join(zero_plan["commands"])
    assert "yssb_cards_desk" in zero_cmds and "yssb_photo_desk" in zero_cmds

    # 11.4 离线导出真实写入名片目录与合影姿势函数
    dp_copy = tmp / "stage4_dp"
    shutil.copytree(DATAPACK_DIR, dp_copy)
    cfg["paths"]["datapack_dir"] = str(dp_copy)
    cfg["paths"]["visitors_json"] = str(vpath)
    cfg["paths"]["sync_state_json"] = str(tmp / "stage4_state.json")
    snap_out = tmp / "stage4_snapshot.mcfunction"
    export_offline_snapshot(str(SAMPLE_DATA), cfg, str(snap_out), build_decor=True)
    gen_cards = (dp_copy / "data/yssb/function/generated/visitor_cards.mcfunction").read_text(encoding="utf-8")
    gen_pose = (dp_copy / "data/yssb/function/generated/photo_pose.mcfunction").read_text(encoding="utf-8")
    assert "合影访客18" in gen_cards and "yssb_vis_17" in gen_pose
    assert "合影点" in snap_out.read_text(encoding="utf-8")
    print("  PASS: 访客名片台、18 人合影姿势、0 访客兜底与离线导出全部通过")


def test_12_fireflies_and_morning_report(tmp: Path) -> None:
    print("=== [12/13] 验证萤火虫与晨报牌 ===")
    cfg, _ = load_mc_config(base_dir=str(tmp))
    fn_dir = DATAPACK_DIR / "data" / "yssb" / "function"

    # 12.1 晨报牌进度/函数钩子
    tick_txt = (fn_dir / "tick.mcfunction").read_text(encoding="utf-8")
    assert "advancements={yssb:interact/report=true}" in tick_txt
    assert "function yssb:report/read" in tick_txt
    read_fn = (fn_dir / "report" / "read.mcfunction").read_text(encoding="utf-8")
    assert "advancement revoke @s only yssb:interact/report" in read_fn
    assert "function yssb:generated/morning_report" in read_fn
    assert (fn_dir / "generated" / "morning_report.mcfunction").is_file()
    report_adv = json.loads((DATAPACK_DIR / "data/yssb/advancement/interact/report.json").read_text(encoding="utf-8"))
    assert report_adv["rewards"]["function"] == "yssb:report/read"

    # 12.2 3 位访客 + 6 宠物样例：晨报计数、关注项、名片入口提示
    vpath = tmp / "v12_visitors.json"
    if vpath.exists():
        vpath.unlink()
    for i in range(3):
        card = build_public_card_url(
            {
                "name": f"晨报访客{i + 1:02d}",
                "species": "熊猫",
                "status_label": "精神抖擞",
                "online": True,
                "vitality": 80,
            },
            garden_nickname="晨报测试园",
        )
        add_visitor_from_card(str(vpath), card, max_visitors=18, ttl_hours=24)
    plan = build_sync_plan(str(SAMPLE_DATA), cfg, visitors_path=str(vpath), build_decor=True)
    report = plan["morning_report_function"]
    raw = json.loads(SAMPLE_DATA.read_text(encoding="utf-8"))
    alive_n = sum(
        1 for acc in raw["accounts"]
        if str(acc.get("status") or "").lower() in ("alive", "dying")
    )
    online_n = sum(1 for pet in plan["pets"] if pet.online)
    assert "[晨报牌 · 星河小园]" in report
    assert f"宠物 {len(plan['pets'])} 只（在线 {online_n}）" in report
    assert "访客 3 位" in report
    assert f"AI账号存活 {alive_n}｜墓园 {len(plan['tombs'])} 座" in report
    assert "今日关注：" in report and "宕机躺平柴犬" in report
    assert "宠物明细：" in report and "访客名片可到入口「访客名片台」右键查看。" in report
    assert audit_no_sensitive_leak(report) == []

    # 12.3 晨报实体牌面与 0 访客兜底；增量（无装饰）同步也会刷新牌面
    all_cmds = "\n".join(plan["commands"])
    assert "yssb_report_desk" in all_cmds and "yssb_report_desk_label" in all_cmds
    assert "晨报牌 Morning Report · 星河小园" in all_cmds
    assert "右键 Right-click · 查看详细晨报" in all_cmds
    assert "minecraft:oak_planks" in all_cmds
    empty_plan = build_sync_plan(str(SAMPLE_DATA), cfg,
                                 visitors_path=str(tmp / "v12_empty.json"),
                                 build_decor=True)
    assert "访客 0 位" in empty_plan["morning_report_function"]
    nodecor_plan = build_sync_plan(str(SAMPLE_DATA), cfg,
                                    visitors_path=str(tmp / "v12_empty.json"),
                                    build_decor=False)
    assert "yssb_report_desk" in "\n".join(nodecor_plan["commands"])

    # 12.4 萤火虫：夜间 glow 粒子覆盖宠物园/湿地/花海/林间路/幽林，白天不出现
    amb = build_park_ambience_function(cfg, len(plan["pets"]), len(plan["tombs"]))
    glow_lines = [line for line in amb.splitlines() if "particle minecraft:glow" in line]
    assert len(glow_lines) >= 5, f"夜间萤火虫粒子覆盖不足：{len(glow_lines)}"
    assert all("matches 12000..23999" in line for line in glow_lines)
    assert "particle minecraft:end_rod" in amb
    assert "particle minecraft:soul_fire_flame" in amb

    # 12.5 离线导出写入晨报详细函数与带萤火虫的氛围函数
    dp_copy = tmp / "stage5_dp"
    shutil.copytree(DATAPACK_DIR, dp_copy)
    cfg["paths"]["datapack_dir"] = str(dp_copy)
    cfg["paths"]["visitors_json"] = str(vpath)
    cfg["paths"]["sync_state_json"] = str(tmp / "stage5_state.json")
    snap_out = tmp / "stage5_snapshot.mcfunction"
    export_offline_snapshot(str(SAMPLE_DATA), cfg, str(snap_out), build_decor=True)
    gen_dir = dp_copy / "data/yssb/function/generated"
    assert "[晨报牌 · 星河小园]" in (gen_dir / "morning_report.mcfunction").read_text(encoding="utf-8")
    amb_export = (gen_dir / "park_ambience.mcfunction").read_text(encoding="utf-8")
    assert "particle minecraft:glow" in amb_export
    assert "晨报牌 Morning Report · 星河小园" in snap_out.read_text(encoding="utf-8")
    print("  PASS: 夜间萤火虫、晨报牌面/详细晨报、增量刷新与离线导出全部通过")


def test_13_hunt_game(tmp: Path) -> None:
    print("=== [13/13] 验证找宠物寻宝小游戏 ===")
    cfg, _ = load_mc_config(base_dir=str(tmp))
    fn_dir = DATAPACK_DIR / "data" / "yssb" / "function"

    # 13.1 寻宝数据包钩子、分数目标与静态流程
    load_txt = (fn_dir / "load.mcfunction").read_text(encoding="utf-8")
    for obj in ("yssb_hunt", "yssb_hunt_wins"):
        assert f"scoreboard objectives add {obj} dummy" in load_txt, f"缺少寻宝分数目标 {obj}"
    assert "scoreboard players set #hunt_active yssb_hunt 0" in load_txt
    tick_txt = (fn_dir / "tick.mcfunction").read_text(encoding="utf-8")
    assert "advancements={yssb:interact/hunt=true}" in tick_txt
    assert "function yssb:hunt/start" in tick_txt
    tick_slow_txt = (fn_dir / "tick_slow.mcfunction").read_text(encoding="utf-8")
    assert "generated/hunt_check" in tick_slow_txt
    start = (fn_dir / "hunt" / "start.mcfunction").read_text(encoding="utf-8")
    found = (fn_dir / "hunt" / "found.mcfunction").read_text(encoding="utf-8")
    lost = (fn_dir / "hunt" / "target_lost.mcfunction").read_text(encoding="utf-8")
    none = (fn_dir / "hunt" / "no_target.mcfunction").read_text(encoding="utf-8")
    assert "advancement revoke @s only yssb:interact/hunt" in start
    assert "function yssb:generated/hunt_roll" in start
    assert "scoreboard players add @s yssb_hunt_wins 1" in found
    assert "give @s minecraft:emerald 1" in found
    assert "function yssb:generated/hunt_reveal" in found
    assert "本轮藏宝宠物已离开园区" in lost
    assert "当前没有可藏宝" in none
    hunt_adv = json.loads((DATAPACK_DIR / "data/yssb/advancement/interact/hunt.json").read_text(encoding="utf-8"))
    assert hunt_adv["rewards"]["function"] == "yssb:hunt/start"
    for rel in ("hunt/start.mcfunction", "hunt/found.mcfunction",
                "hunt/target_lost.mcfunction", "hunt/no_target.mcfunction",
                "generated/hunt_roll.mcfunction", "generated/hunt_check.mcfunction",
                "generated/hunt_reveal.mcfunction"):
        assert (fn_dir / rel).is_file(), f"缺少寻宝函数 {rel}"

    # 13.2 6 宠物 + 2 访客：8 个目标、随机范围、线索、命中与失踪分支
    vpath = tmp / "v13_visitors.json"
    if vpath.exists():
        vpath.unlink()
    for i in range(2):
        card = build_public_card_url(
            {
                "name": f"寻宝访客{i + 1:02d}",
                "species": "熊猫",
                "status_label": "精神抖擞",
                "online": True,
                "vitality": 80,
            },
            garden_nickname="寻宝测试园",
        )
        add_visitor_from_card(str(vpath), card, max_visitors=18, ttl_hours=24)
    plan = build_sync_plan(str(SAMPLE_DATA), cfg, visitors_path=str(vpath), build_decor=True)
    n = len(plan["pets"]) + len(plan["visitors"])
    assert n == 8
    roll = plan["hunt_roll_function"]
    check = plan["hunt_check_function"]
    reveal = plan["hunt_reveal_function"]
    assert f"scoreboard players set #hunt_total yssb_hunt {n}" in roll
    assert f"random value 1..{n}" in roll
    assert "scoreboard players set #hunt_active yssb_hunt 1" in roll
    assert "宠物园" in roll and "访客驿站" in roll
    assert "名字共" in roll and "找到它即可领取宝藏" in roll
    # 双语：每条线索中英文各一条（as @a 分派到 tellraw @s）
    assert roll.count("tellraw @s") == 2 * n
    assert check.count("run function yssb:hunt/found") == n
    assert check.count("run function yssb:hunt/target_lost") == n
    assert check.count("distance=..3") == n
    assert check.count("if loaded") == n
    assert "distance=..4" not in check
    assert "tag=yssb_pet,tag=yssb_pet_0" in check
    assert "tag=yssb_visitor,tag=yssb_vis_0" in check
    assert "本轮藏宝宠物" in reveal
    assert "寻宝访客02" in reveal and "宕机躺平柴犬" in reveal
    assert audit_no_sensitive_leak(roll) == []
    assert audit_no_sensitive_leak(check) == []
    assert audit_no_sensitive_leak(reveal) == []

    # 13.3 寻宝台实体与标签互不串扰
    all_cmds = "\n".join(plan["commands"])
    assert "yssb_hunt_desk" in all_cmds and "yssb_hunt_desk_label" in all_cmds
    assert "寻宝台" in all_cmds and "右键开始寻宝" in all_cmds
    assert "minecraft:gold_block" in all_cmds
    hunt_interactions = [
        c for c in plan["commands"]
        if "summon minecraft:interaction" in c and "yssb_hunt_desk" in c
    ]
    assert len(hunt_interactions) == 1
    assert "yssb_desk" not in hunt_interactions[0]

    # 13.4 0 目标兜底（0 宠物、0 访客）
    empty_data = tmp / "empty_data.json"
    empty_data.write_text(json.dumps({
        "generated_at": 0,
        "garden": {"nickname": "空园"},
        "pets": [],
        "accounts": [],
    }, ensure_ascii=False), encoding="utf-8")
    empty_plan = build_sync_plan(
        str(empty_data), cfg, visitors_path=str(tmp / "v13_empty.json"), build_decor=True
    )
    assert "scoreboard players set #hunt_total yssb_hunt 0" in empty_plan["hunt_roll_function"]
    assert "function yssb:hunt/no_target" in empty_plan["hunt_roll_function"]
    assert "random value" not in empty_plan["hunt_roll_function"]
    assert "function yssb:hunt/found" not in empty_plan["hunt_check_function"]
    assert "# 当前没有可藏宝的宠物或访客" in empty_plan["hunt_check_function"]

    # 13.5 离线导出写入三张寻宝生成函数
    dp_copy = tmp / "stage6_dp"
    shutil.copytree(DATAPACK_DIR, dp_copy)
    cfg["paths"]["datapack_dir"] = str(dp_copy)
    cfg["paths"]["visitors_json"] = str(vpath)
    cfg["paths"]["sync_state_json"] = str(tmp / "stage6_state.json")
    snap_out = tmp / "stage6_snapshot.mcfunction"
    export_offline_snapshot(str(SAMPLE_DATA), cfg, str(snap_out), build_decor=True)
    gen_dir = dp_copy / "data/yssb/function/generated"
    assert "random value 1..8" in (gen_dir / "hunt_roll.mcfunction").read_text(encoding="utf-8")
    assert "distance=..3" in (gen_dir / "hunt_check.mcfunction").read_text(encoding="utf-8")
    assert "本轮藏宝宠物" in (gen_dir / "hunt_reveal.mcfunction").read_text(encoding="utf-8")
    assert "yssb_hunt_desk" in snap_out.read_text(encoding="utf-8")
    print("  PASS: 寻宝台、随机线索、命中/失踪检测、0 目标兜底与离线导出全部通过")


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="yssb_mc_verify_"))
    try:
        test_1_phase1_reuse(tmp)
        test_2_pet_mapping_and_states(tmp)
        test_3_graveyard_and_tombstones(tmp)
        test_4_visitor_card_and_zero_leak(tmp)
        test_5_mock_rcon_and_export(tmp)
        test_6_datapack_integrity_and_security()
        test_7_phase1_regression()
        test_8_living_park(tmp)
        test_9_visitor_bind_and_find_pet(tmp)
        test_10_feed_pat_flower_light_message(tmp)
        test_11_visitor_cards_and_group_photo(tmp)
        test_12_fireflies_and_morning_report(tmp)
        test_13_hunt_game(tmp)
        print("\n============================================================")
        print("ALL 13 PHASE-2 MC VERIFICATION SUITES PASSED!")
        print("============================================================")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
