"""核心映射引擎：复用一期 data.json 数据结构，映射 MC 生物、体型、胖瘦、实时状态、墓碑与访客宠物。"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from .sanitizer import PublicPetCard, sanitize_display_text


# 一期品种 -> MC 原版生物实体 ID（全部选用安全/温顺/不破坏地形的实体）
SPECIES_TO_ENTITY: Dict[str, str] = {
    "熊猫": "minecraft:panda",
    "panda": "minecraft:panda",
    "柴犬": "minecraft:wolf",
    "狗": "minecraft:wolf",
    "犬": "minecraft:wolf",
    "狼": "minecraft:wolf",
    "dog": "minecraft:wolf",
    "shiba": "minecraft:wolf",
    "wolf": "minecraft:wolf",
    "鹰": "minecraft:parrot",
    "老鹰": "minecraft:parrot",
    "白头鹰": "minecraft:parrot",
    "鹦鹉": "minecraft:parrot",
    "eagle": "minecraft:parrot",
    "parrot": "minecraft:parrot",
    "牛": "minecraft:cow",
    "奶牛": "minecraft:cow",
    "cow": "minecraft:cow",
    "猫头鹰": "minecraft:allay",
    "owl": "minecraft:allay",
    "猫": "minecraft:cat",
    "猫咪": "minecraft:cat",
    "cat": "minecraft:cat",
    "狐狸": "minecraft:fox",
    "fox": "minecraft:fox",
    "兔子": "minecraft:rabbit",
    "兔": "minecraft:rabbit",
    "rabbit": "minecraft:rabbit",
    "bunny": "minecraft:rabbit",
    "企鹅": "minecraft:chicken",
    "penguin": "minecraft:chicken",
    "鲸鱼": "minecraft:dolphin",
    "鲸": "minecraft:dolphin",
    "海豚": "minecraft:dolphin",
    "whale": "minecraft:dolphin",
    "dolphin": "minecraft:dolphin",
    "鸡": "minecraft:chicken",
    "chicken": "minecraft:chicken",
    "龙": "minecraft:sniffer",
    "dragon": "minecraft:sniffer",
    "乌龟": "minecraft:turtle",
    "龟": "minecraft:turtle",
    "turtle": "minecraft:turtle",
    "马": "minecraft:horse",
    "horse": "minecraft:horse",
    "羊": "minecraft:sheep",
    "绵羊": "minecraft:sheep",
    "sheep": "minecraft:sheep",
    "猪": "minecraft:pig",
    "pig": "minecraft:pig",
    "猴子": "minecraft:ocelot",
    "猴": "minecraft:ocelot",
    "monkey": "minecraft:ocelot",
    "老虎": "minecraft:ocelot",
    "虎": "minecraft:ocelot",
    "tiger": "minecraft:ocelot",
    "狮子": "minecraft:ocelot",
    "lion": "minecraft:ocelot",
    "熊": "minecraft:polar_bear",
    "北极熊": "minecraft:polar_bear",
    "bear": "minecraft:polar_bear",
    "鹿": "minecraft:goat",
    "山羊": "minecraft:goat",
    "羊驼": "minecraft:llama",
    "deer": "minecraft:goat",
    "青蛙": "minecraft:frog",
    "frog": "minecraft:frog",
    "蜜蜂": "minecraft:bee",
    "bee": "minecraft:bee",
    "骆驼": "minecraft:camel",
    "camel": "minecraft:camel",
    "犰狳": "minecraft:armadillo",
    "armadillo": "minecraft:armadillo",
    "蝾螈": "minecraft:axolotl",
    "axolotl": "minecraft:axolotl",
    "神秘品种": "minecraft:allay",
}

# 地区关键词 -> 候选品种列表（species 留空时自动按地区映射）
REGION_SPECIES_RULES: List[Tuple[Tuple[str, ...], Tuple[str, ...]]] = [
    (("日本", "东京", "大阪", "樱花", "jp", "tokyo", "osaka"), ("狐狸", "柴犬", "猫")),
    (("新加坡", "东南亚", "马来", "泰国", "sg", "singapore"), ("熊猫", "老虎", "鹦鹉")),
    (("香港", "台湾", "澳门", "广东", "深圳", "hk", "tw"), ("熊猫", "猫", "柴犬")),
    (("美国", "美西", "美东", "洛杉矶", "圣何塞", "纽约", "达拉斯", "us", "la", "sjc"), ("鹰", "马", "牛")),
    (("德国", "欧洲", "荷兰", "英国", "法国", "伦敦", "法兰克福", "de", "eu", "uk", "nl"), ("牛", "羊", "鹿", "马")),
    (("澳洲", "澳大利亚", "悉尼", "墨尔本", "au", "sydney"), ("羊", "鸡", "乌龟")),
    (("韩国", "首尔", "kr", "seoul"), ("兔子", "狐狸")),
    (("俄罗斯", "北欧", "冰岛", "加拿大", "ru", "ca"), ("熊", "狼", "猫头鹰")),
    (("海洋", "海岛", "船", "ocean"), ("鲸鱼", "乌龟")),
]

FALLBACK_POOL: Tuple[str, ...] = ("熊猫", "柴犬", "狐狸", "猫", "兔子", "鹰", "牛", "羊", "企鹅", "鹿")

AQUATIC_ENTITIES = frozenset({
    "minecraft:dolphin",
    "minecraft:turtle",
    "minecraft:axolotl",
    "minecraft:glow_squid",
})

# 支持原生趴睡/躺平姿态的实体
SLEEP_CAPABLE_ENTITIES = frozenset({
    "minecraft:fox",
    "minecraft:panda",
})


def map_species_and_entity(species: Optional[str], region: Optional[str]) -> Tuple[str, str]:
    """根据宠物品种与地区映射 (规范品种名, MC 生物实体 ID)。"""
    sp_raw = sanitize_display_text(species, max_len=24, fallback="") if species else ""
    if sp_raw:
        ent = SPECIES_TO_ENTITY.get(sp_raw) or SPECIES_TO_ENTITY.get(sp_raw.lower())
        if ent:
            return sp_raw, ent
        for alias, mapped_ent in SPECIES_TO_ENTITY.items():
            if alias in sp_raw.lower() or alias in sp_raw:
                return sp_raw, mapped_ent

    reg_raw = str(region or "").strip().lower()
    if reg_raw:
        for keywords, candidates in REGION_SPECIES_RULES:
            if any(kw in reg_raw for kw in keywords):
                chosen = candidates[0]
                return chosen, SPECIES_TO_ENTITY[chosen]
        digest = hashlib.sha256(reg_raw.encode("utf-8")).digest()
        chosen = FALLBACK_POOL[digest[0] % len(FALLBACK_POOL)]
        return chosen, SPECIES_TO_ENTITY[chosen]

    return "熊猫", "minecraft:panda"


def map_cpu_to_size(cpu_cores: Any) -> Tuple[str, float]:
    """核数 -> (体型档位名称, 基础体型缩放系数 core_scale)。"""
    try:
        cores = float(cpu_cores) if cpu_cores is not None else 1.0
    except (TypeError, ValueError):
        cores = 1.0
    if cores <= 1.0:
        return "娇小", 0.72
    if cores <= 2.0:
        return "偏小", 0.92
    if cores <= 4.0:
        return "中大", 1.12
    if cores <= 8.0:
        return "大只", 1.32
    return "巨无霸", 1.55


def map_memory_to_plumpness(memory_gb: Any) -> Tuple[str, float, float, str]:
    """内存 -> (胖瘦档位名称, 胖瘦修饰系数 mem_plump_factor, max_health, 胖瘦标签)。"""
    try:
        mem = float(memory_gb) if memory_gb is not None else 2.0
    except (TypeError, ValueError):
        mem = 2.0
    if mem <= 1.0:
        return "纤瘦", 0.92, 16.0, "yssb_slim"
    if mem <= 2.0:
        return "匀称", 1.00, 24.0, "yssb_fit"
    if mem <= 4.0:
        return "微胖", 1.12, 34.0, "yssb_plump"
    if mem <= 8.0:
        return "胖嘟嘟", 1.22, 46.0, "yssb_chubby"
    return "圆滚滚", 1.32, 60.0, "yssb_hefty"


def _days_until(date_str: Any, today: Optional[date] = None) -> Optional[int]:
    if not date_str:
        return None
    try:
        parts = [int(x) for x in str(date_str).strip().split("-")]
        if len(parts) != 3:
            return None
        ref = today if today is not None else date.today()
        return (date(parts[0], parts[1], parts[2]) - ref).days
    except (ValueError, TypeError):
        return None


def _compute_alive_days(account: Dict[str, Any], today: Optional[date] = None) -> Optional[int]:
    """计算账号存活天数：优先显式 alive_days/survived_days，其次 created_at/born_at 到 died_at/今日。"""
    ref = today if today is not None else date.today()
    for explicit_key in ("alive_days", "survived_days"):
        val = account.get(explicit_key)
        if val is not None:
            try:
                n = int(val)
                if n >= 0:
                    return n
            except (TypeError, ValueError):
                pass

    start_raw = account.get("created_at") or account.get("born_at") or account.get("opened_at")
    if start_raw:
        end_raw = account.get("died_at") if account.get("status") == "dead" else ref.isoformat()
        end_date = _parse_iso_date(end_raw) or ref
        start_date = _parse_iso_date(start_raw)
        if start_date is not None:
            return max(0, (end_date - start_date).days)
    return None


def _parse_iso_date(raw: Any) -> Optional[date]:
    if not raw:
        return None
    try:
        parts = [int(x) for x in str(raw).strip().split("-")]
        if len(parts) == 3:
            return date(parts[0], parts[1], parts[2])
    except (ValueError, TypeError):
        return None
    return None


@dataclass
class MappedPet:
    slot_id: str
    name: str
    species: str
    region: str
    entity_type: str
    is_aquatic: bool
    cpu_cores: int
    memory_gb: float
    size_tier: str
    core_scale: float
    plumpness_tier: str
    mem_plump_factor: float
    final_scale: float
    max_health: float
    movement_speed: float
    online: bool
    dying: bool
    high_load: bool
    hungry: bool
    full_disk: bool
    vitality: int
    days_to_expire: Optional[int]
    expire_date: str
    auto_renew: bool
    status_tag: str
    status_color: str
    countdown_line: str
    countdown_color: str
    tags: List[str] = field(default_factory=list)
    hunger_reason: str = ""
    load_ratio: float = 0.0
    memory_used_pct: float = 0.0


@dataclass
class MappedTombstone:
    slot_id: str
    name: str
    status: str  # dead / coma
    died_at: str
    cause: str
    epitaph: str
    alive_days: Optional[int]
    alive_days_text: str
    flowers: int
    eggs: int
    loathed: bool
    sign_block: str
    stone_block: str
    base_block: str
    front_lines: List[str]
    back_lines: List[str]


@dataclass
class MappedVisitor:
    slot_id: str
    name: str
    species: str
    status: str
    garden: str
    vitality: Optional[int]
    entity_type: str
    is_aquatic: bool
    scale: float
    max_health: float
    tags: List[str] = field(default_factory=list)
    added_at: str = ""
    expires_at: str = ""


def map_pet(pet: Dict[str, Any], index: int, today: Optional[date] = None) -> MappedPet:
    """将一期 data.json 中的一台服务器宠物映射为 MC 宠物全量状态。"""
    slot_id = f"pet_{index}"
    name = sanitize_display_text(pet.get("name"), max_len=28, fallback=f"无名宠物{index + 1}")
    region = sanitize_display_text(pet.get("region"), max_len=24, fallback="")
    species, entity_type = map_species_and_entity(pet.get("species"), pet.get("region"))
    is_aquatic = entity_type in AQUATIC_ENTITIES

    try:
        cores = max(1, int(round(float(pet.get("cpu_cores") or 1))))
    except (TypeError, ValueError):
        cores = 1
    try:
        mem_gb = max(0.5, float(pet.get("memory_gb") or 2))
    except (TypeError, ValueError):
        mem_gb = 2.0

    size_tier, core_scale = map_cpu_to_size(cores)
    plumpness_tier, mem_plump, max_health, plump_tag = map_memory_to_plumpness(mem_gb)
    final_scale = round(max(0.55, min(1.85, core_scale * mem_plump)), 2)

    online = bool(pet.get("online"))
    days = pet.get("days_to_expire")
    if days is None:
        days = _days_until(pet.get("expire_date"), today=today)
    expire_date = str(pet.get("expire_date") or "未登记")
    auto_renew = pet.get("auto_renew", True) is not False

    try:
        vit = int(pet.get("vitality")) if pet.get("vitality") is not None else (0 if not online else 50)
    except (TypeError, ValueError):
        vit = 0 if not online else 50
    vit = 0 if not online else max(1, min(100, vit))

    try:
        load1 = float(pet.get("load1") or 0.0)
    except (TypeError, ValueError):
        load1 = 0.0
    load_ratio = round(load1 / max(cores, 1), 2)

    try:
        mem_pct = float(pet.get("memory_used_pct") or 0.0)
    except (TypeError, ValueError):
        mem_pct = 0.0
    try:
        disk_pct = float(pet.get("disk_used_pct") or 0.0)
    except (TypeError, ValueError):
        disk_pct = 0.0
    try:
        monthly_traffic = float(pet.get("monthly_traffic_gb") or 0.0)
    except (TypeError, ValueError):
        monthly_traffic = 0.0
    try:
        bandwidth = float(pet.get("bandwidth_mbps") or 0.0)
    except (TypeError, ValueError):
        bandwidth = 0.0

    # 1. 负载高喘气变慢
    high_load = online and (load_ratio >= 0.70 or mem_pct >= 85.0)

    # 2. 流量高喊饿（显式已用流量优先，兼容一期 probe.py 标准字段）
    hunger_reason = ""
    traffic_used_pct = pet.get("traffic_used_pct")
    traffic_used_gb = pet.get("traffic_used_gb")
    traffic_status = str(pet.get("traffic_status") or "").lower()
    if online:
        if traffic_used_pct is not None:
            try:
                tpct = float(traffic_used_pct)
                if tpct >= 80.0:
                    hunger_reason = f"流量已用 {round(tpct)}%"
            except (TypeError, ValueError):
                pass
        if not hunger_reason and traffic_used_gb is not None and monthly_traffic > 0:
            try:
                tgb = float(traffic_used_gb)
                if (tgb / monthly_traffic) >= 0.80:
                    hunger_reason = f"流量已用 {round(tgb)}/{round(monthly_traffic)}G"
            except (TypeError, ValueError):
                pass
        if not hunger_reason and (
            pet.get("hungry") is True
            or pet.get("traffic_high") is True
            or any(tok in traffic_status for tok in ("hungry", "high", "warn", "crit", "饿"))
        ):
            hunger_reason = "流量告急"
        if not hunger_reason and monthly_traffic > 0:
            # 兼容一期 probe.py 默认输出（不含已用流量字段时，综合流量上限、带宽与活力判断）
            if monthly_traffic <= 500 and (vit <= 45 or bandwidth >= 500 or (days is not None and 0 <= days <= 7)):
                hunger_reason = f"月流量上限仅 {round(monthly_traffic)}G 且状态偏紧"
            elif vit <= 35 and disk_pct < 90:
                hunger_reason = "月流量吃紧求投喂"

    hungry = bool(hunger_reason)
    full_disk = online and disk_pct >= 90.0
    dying = online and (not auto_renew) and (days is not None) and (0 <= days <= 7)

    # 状态标签与颜色（与一期 index.html 保持一致）
    if not online:
        status_tag, status_color = "离线躺平", "gray"
    elif dying:
        status_tag, status_color = "临终关怀中", "red"
    elif high_load:
        status_tag, status_color = "内存喘气中" if mem_pct >= 85.0 else "高负载喘气", "gold"
    elif hungry:
        status_tag, status_color = "流量喊饿中", "yellow"
    elif full_disk:
        status_tag, status_color = "肚子圆滚滚", "yellow"
    elif vit >= 70:
        status_tag, status_color = "精神抖擞", "green"
    elif vit >= 40:
        status_tag, status_color = "还算稳当", "gold"
    else:
        status_tag, status_color = "体力告急", "red"

    # 续费倒计时头顶文案
    if not online:
        countdown_line, countdown_color = "💤 宕机躺平中 · 喊不醒", "gray"
    elif dying:
        countdown_line, countdown_color = f"⏳ 寿终倒计时 {max(days or 0, 0)} 天 · 不续", "red"
    elif days is not None and days < 0:
        countdown_line, countdown_color = f"⚠ 已过期 {abs(days)} 天 ({expire_date})", "dark_red"
    elif days is not None and 0 <= days <= 30:
        countdown_line, countdown_color = f"🍚 距喂食还有 {days} 天 ({expire_date})", "gold"
    elif expire_date != "未登记":
        countdown_line, countdown_color = f"🗓 下次喂食：{expire_date}", "aqua"
    else:
        countdown_line, countdown_color = "🗓 到期日未登记", "gray"

    # 移动速度：高负载明显变慢（0.13），正常按胖瘦自然微调
    base_speed = {
        "yssb_slim": 0.29,
        "yssb_fit": 0.26,
        "yssb_plump": 0.24,
        "yssb_chubby": 0.22,
        "yssb_hefty": 0.20,
    }[plump_tag]
    if not online:
        movement_speed = 0.0
    elif high_load:
        movement_speed = min(0.13, base_speed)
    else:
        movement_speed = base_speed

    tags = [
        "yssb_pet",
        f"yssb_{slot_id}",
        plump_tag,
        "yssb_online" if online else "yssb_offline",
    ]
    if is_aquatic:
        tags.append("yssb_aquatic")
    if dying:
        tags.append("yssb_dying")
    if high_load:
        tags.append("yssb_high_load")
    if hungry:
        tags.append("yssb_hungry")
    if full_disk:
        tags.append("yssb_full_disk")
    if entity_type in SLEEP_CAPABLE_ENTITIES:
        tags.append("yssb_sleep_capable")

    return MappedPet(
        slot_id=slot_id,
        name=name,
        species=species,
        region=region,
        entity_type=entity_type,
        is_aquatic=is_aquatic,
        cpu_cores=cores,
        memory_gb=mem_gb,
        size_tier=size_tier,
        core_scale=core_scale,
        plumpness_tier=plumpness_tier,
        mem_plump_factor=mem_plump,
        final_scale=final_scale,
        max_health=max_health,
        movement_speed=movement_speed,
        online=online,
        dying=dying,
        high_load=high_load,
        hungry=hungry,
        full_disk=full_disk,
        vitality=vit,
        days_to_expire=days,
        expire_date=expire_date,
        auto_renew=auto_renew,
        status_tag=status_tag,
        status_color=status_color,
        countdown_line=countdown_line,
        countdown_color=countdown_color,
        tags=tags,
        hunger_reason=hunger_reason,
        load_ratio=load_ratio,
        memory_used_pct=mem_pct,
    )


def map_tombstone(account: Dict[str, Any], index: int, today: Optional[date] = None) -> Optional[MappedTombstone]:
    """将一期 data.json 中 status 为 dead / coma 的账号映射为真墓碑与 4 行告示牌。"""
    status = str(account.get("status") or "").strip().lower()
    if status not in ("dead", "coma"):
        return None

    slot_id = f"tomb_{index}"
    name = sanitize_display_text(account.get("name"), max_len=20, fallback=f"无名账号{index + 1}")
    died_at = sanitize_display_text(account.get("died_at"), max_len=16, fallback="")
    cause = sanitize_display_text(account.get("cause"), max_len=24, fallback="不明")
    epitaph = sanitize_display_text(account.get("epitaph"), max_len=36, fallback="它曾经很能干")

    try:
        flowers = int(account.get("flowers") or 0)
    except (TypeError, ValueError):
        flowers = 0
    try:
        eggs = int(account.get("eggs") or 0)
    except (TypeError, ValueError):
        eggs = 0
    loathed = eggs > 0 or flowers < 0
    flower_count = abs(eggs) if loathed else max(0, flowers)

    alive_days = _compute_alive_days(account, today=today)
    alive_days_text = f"{alive_days} 天" if alive_days is not None else "未登记"

    if status == "coma":
        sign_block = "minecraft:birch_sign"
        stone_block = "minecraft:mossy_stone_brick_wall"
        base_block = "minecraft:cracked_stone_bricks"
        front_lines = [
            f"【抢救中】{name[:10]}",
            "状态: 昏迷抢救中",
            f"因:{cause[:12]}",
            f"存活 {alive_days_text}",
        ]
    elif loathed:
        sign_block = "minecraft:crimson_sign"
        stone_block = "minecraft:blackstone_wall"
        base_block = "minecraft:polished_blackstone"
        front_lines = [
            f"【R.I.P.】{name[:10]}",
            f"卒 {died_at}" if died_at else "卒日未详",
            f"因:{cause[:12]}",
            f"存活 {alive_days_text}",
        ]
    else:
        sign_block = "minecraft:dark_oak_sign"
        stone_block = "minecraft:polished_deepslate_wall"
        base_block = "minecraft:polished_deepslate"
        front_lines = [
            f"【R.I.P.】{name[:10]}",
            f"卒 {died_at}" if died_at else "卒日未详",
            f"因:{cause[:12]}",
            f"存活 {alive_days_text}",
        ]

    ep1 = f"「{epitaph[:14]}"
    ep2 = f"{epitaph[14:28]}」" if len(epitaph) > 14 else ("" if len(epitaph) <= 14 else "」")
    if not ep1.endswith("」") and len(epitaph) <= 14:
        ep1 = f"「{epitaph}」"
        ep2 = ""
    count_line = f"鸡蛋:{flower_count}" if loathed else f"献花:{flower_count}"
    back_lines = [
        "— 墓志铭 —",
        ep1,
        ep2 or "安息于云上墓园",
        count_line,
    ]

    return MappedTombstone(
        slot_id=slot_id,
        name=name,
        status=status,
        died_at=died_at or "未登记",
        cause=cause,
        epitaph=epitaph,
        alive_days=alive_days,
        alive_days_text=alive_days_text,
        flowers=flower_count,
        eggs=abs(eggs),
        loathed=loathed,
        sign_block=sign_block,
        stone_block=stone_block,
        base_block=base_block,
        front_lines=front_lines,
        back_lines=back_lines,
    )


def map_visitor(card: PublicPetCard, index: int, added_at: str = "", expires_at: str = "") -> MappedVisitor:
    """将一期公开宠物名片（严格 5 字段）映射为 MC 串门访客宠物（绝不包含任何私密配置）。"""
    slot_id = f"vis_{index}"
    species, entity_type = map_species_and_entity(card.species, region=None)
    is_aquatic = entity_type in AQUATIC_ENTITIES

    # 访客没有硬件配置，仅按公开 vitality 温和映射体型与活力（0.85 ~ 1.15）
    vit = card.vitality if card.vitality is not None else 70
    scale = round(0.85 + (max(0, min(100, vit)) / 100.0) * 0.30, 2)
    max_health = round(16.0 + (max(0, min(100, vit)) / 100.0) * 20.0, 1)

    tags = ["yssb_visitor", f"yssb_{slot_id}"]
    if is_aquatic:
        tags.append("yssb_aquatic")
    if "离线" in card.status or "躺平" in card.status:
        tags.append("yssb_offline")
    else:
        tags.append("yssb_online")
    if "临终" in card.status or "告急" in card.status:
        tags.append("yssb_dying")
    if "喘气" in card.status:
        tags.append("yssb_high_load")
    if entity_type in SLEEP_CAPABLE_ENTITIES:
        tags.append("yssb_sleep_capable")

    return MappedVisitor(
        slot_id=slot_id,
        name=card.name,
        species=species,
        status=card.status,
        garden=card.garden,
        vitality=card.vitality,
        entity_type=entity_type,
        is_aquatic=is_aquatic,
        scale=scale,
        max_health=max_health,
        tags=tags,
        added_at=added_at,
        expires_at=expires_at,
    )
