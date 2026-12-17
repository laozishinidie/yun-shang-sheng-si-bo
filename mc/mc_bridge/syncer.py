"""同步编排器：把一期 data.json 与访客列表同步到 MC 服务端（RCON 或离线函数导出）。"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .commands import (
    build_alive_board_commands,
    build_apply_high_load_speed_function,
    build_bind_capture_pet_function,
    build_bind_capture_visitor_function,
    build_bind_desks_commands,
    build_ceremony_commands,
    build_find_bound_function,
    build_home_anchor_commands,
    build_home_anchors_function,
    build_hunt_check_function,
    build_hunt_reveal_function,
    build_hunt_roll_function,
    build_morning_report_commands,
    build_morning_report_function,
    build_park_ambience_function,
    build_photo_pose_function,
    build_forceload_commands,
    build_garden_decor_commands,
    build_graveyard_message_board_commands,
    build_graveyard_decor_commands,
    build_link_road_commands,
    build_entrance_plaza_commands,
    build_park_head_light_commands,
    build_pet_commands,
    build_spawn_entry_function,
    build_species_sound_function,
    build_sync_bindings_function,
    build_tombstone_commands,
    build_tomb_light_dispatch_function,
    build_visitor_commands,
    build_visitor_cards_function,
    build_visitor_decor_commands,
    build_world_expansion_commands,
)
from .config import load_data_json
from .mapper import MappedPet, MappedTombstone, MappedVisitor, map_pet, map_tombstone, map_visitor
from .rcon import RconClient
from .sanitizer import (
    check_telemetry_transparent,
    parse_pet_card_url,
)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_json_safe(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _save_json_atomic(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def load_visitors(visitors_path: str) -> List[Dict[str, Any]]:
    p = Path(visitors_path)
    raw = _load_json_safe(p, [])
    return raw if isinstance(raw, list) else []


def save_visitors(visitors_path: str, visitors: List[Dict[str, Any]]) -> None:
    _save_json_atomic(Path(visitors_path), visitors)


def prune_expired_visitors(visitors: List[Dict[str, Any]], now: Optional[datetime] = None) -> List[Dict[str, Any]]:
    ref = now if now is not None else datetime.now(timezone.utc)
    kept: List[Dict[str, Any]] = []
    for item in visitors:
        exp = item.get("expires_at")
        if exp:
            try:
                dt = datetime.fromisoformat(str(exp))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                if dt < ref:
                    continue
            except ValueError:
                pass
        kept.append(item)
    return kept


def add_visitor_from_card(
    visitors_path: str,
    card_url_or_json: str,
    max_visitors: int = 12,
    ttl_hours: int = 24,
    strict: bool = True,
) -> Tuple[Dict[str, Any], List[str]]:
    """解析一期名片链接并登记为访客（仅存白名单 5 公开字段，绝不存 IP/域名/配置/商家名）。"""
    card = parse_pet_card_url(card_url_or_json, strict=strict)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(hours=max(1, int(ttl_hours)))

    visitors = prune_expired_visitors(load_visitors(visitors_path), now=now)
    # 同名同园更新，避免重复堆积
    visitors = [
        v for v in visitors
        if not (v.get("name") == card.name and v.get("garden") == card.garden)
    ]
    entry = {
        **card.to_dict(),
        "added_at": now.isoformat(timespec="seconds"),
        "expires_at": expires.isoformat(timespec="seconds"),
    }
    visitors.append(entry)
    if len(visitors) > max_visitors:
        visitors = visitors[-max_visitors:]
    save_visitors(visitors_path, visitors)

    notices: List[str] = []
    if card.discarded_keys:
        notices.append(f"已丢弃非白名单参数：{', '.join(card.discarded_keys)}")
    if card.redacted_fields:
        notices.append(f"已自动脱敏敏感内容：{', '.join(card.redacted_fields)}")
    return entry, notices


def build_sync_plan(
    data_json_path: str,
    mc_cfg: Dict[str, Any],
    visitors_path: Optional[str] = None,
    build_decor: bool = False,
    today=None,
) -> Dict[str, Any]:
    """读取一期 data.json 与访客列表，产出完整的 MC 命令计划与结构化视图。"""
    data = load_data_json(data_json_path)
    raw_pets = data.get("pets") or []
    raw_accounts = data.get("accounts") or []

    pets: List[MappedPet] = [map_pet(p, idx, today=today) for idx, p in enumerate(raw_pets)]
    tombs: List[MappedTombstone] = []
    for acc in raw_accounts:
        mapped = map_tombstone(acc, len(tombs), today=today)
        if mapped is not None:
            tombs.append(mapped)

    v_path = visitors_path or mc_cfg["paths"]["visitors_json"]
    visitors_raw = prune_expired_visitors(load_visitors(v_path))
    max_vis = int(mc_cfg.get("visitor_zone", {}).get("max_visitors", 12))
    visitors_raw = visitors_raw[-max_vis:]
    visitors: List[MappedVisitor] = [
        map_visitor(parse_pet_card_url(json.dumps(v, ensure_ascii=False), strict=True), idx, v.get("added_at", ""), v.get("expires_at", ""))
        for idx, v in enumerate(visitors_raw)
    ]

    commands: List[str] = []
    commands.extend(build_forceload_commands(mc_cfg))
    if build_decor:
        commands.extend(build_garden_decor_commands(mc_cfg, len(pets)))
        commands.extend(build_graveyard_decor_commands(mc_cfg, len(tombs)))
        commands.extend(build_graveyard_message_board_commands(mc_cfg, len(tombs)))
        commands.extend(build_visitor_decor_commands(mc_cfg, len(visitors)))
        commands.extend(build_bind_desks_commands(mc_cfg))
        commands.extend(build_link_road_commands(mc_cfg, len(pets), len(tombs)))
        commands.extend(build_world_expansion_commands(mc_cfg, len(pets), len(tombs)))
        commands.extend(build_entrance_plaza_commands(mc_cfg))
    # 晨报牌每次同步都按当前数据刷新（即使在无装饰的增量同步里也更新牌面）
    commands.extend(build_morning_report_commands(
        mc_cfg, pets, tombs, visitors, raw_accounts, data.get("garden") or {}))
    for pet in pets:
        commands.extend(build_pet_commands(pet, mc_cfg))
    for tomb in tombs:
        commands.extend(build_tombstone_commands(tomb, mc_cfg))
    commands.extend(build_alive_board_commands(raw_accounts, mc_cfg))
    for vis in visitors:
        commands.extend(build_visitor_commands(vis, mc_cfg))
    # 夜间照度兜底：树冠/屋檐下按头部层补满级光方块线，只替换空气
    # （light 方块无碰撞、可穿过；y=oy+1 位于树冠下，保证树下夜间照度 ≥10 级）
    commands.extend(build_park_head_light_commands(mc_cfg, len(pets), len(tombs), len(visitors)))
    commands.extend(build_home_anchor_commands(pets, mc_cfg))

    return {
        "data": data,
        "pets": pets,
        "tombs": tombs,
        "visitors": visitors,
        "commands": commands,
        "bindings_function": build_sync_bindings_function(pets, visitors),
        "home_anchors_function": build_home_anchors_function(pets, mc_cfg),
        "park_ambience_function": build_park_ambience_function(mc_cfg, len(pets), len(tombs)),
        "spawn_entry_function": build_spawn_entry_function(mc_cfg),
        "species_ambient_function": build_species_sound_function(pets, visitors, "ambient"),
        "species_pat_sound_function": build_species_sound_function(pets, visitors, "pat"),
        "species_eat_sound_function": build_species_sound_function(pets, visitors, "eat"),
        "high_load_function": build_apply_high_load_speed_function(mc_cfg),
        "bind_capture_pet_function": build_bind_capture_pet_function(pets),
        "bind_capture_visitor_function": build_bind_capture_visitor_function(visitors),
        "find_bound_function": build_find_bound_function(pets, visitors, mc_cfg),
        "tomb_light_dispatch_function": build_tomb_light_dispatch_function(tombs, mc_cfg),
        "visitor_cards_function": build_visitor_cards_function(visitors),
        "photo_pose_function": build_photo_pose_function(visitors, mc_cfg),
        "morning_report_function": build_morning_report_function(
            pets, tombs, visitors, raw_accounts, data.get("garden") or {}),
        "hunt_roll_function": build_hunt_roll_function(pets, visitors),
        "hunt_check_function": build_hunt_check_function(pets, visitors, mc_cfg),
        "hunt_reveal_function": build_hunt_reveal_function(pets, visitors),
        "telemetry_notice": check_telemetry_transparent(mc_cfg),
    }


def _write_generated_datapack_functions(
    datapack_dir: str,
    bindings_code: str,
    high_load_code: str,
    snapshot_commands: Optional[List[str]] = None,
    home_anchors_code: Optional[str] = None,
    park_ambience_code: Optional[str] = None,
    spawn_entry_code: Optional[str] = None,
    species_ambient_code: Optional[str] = None,
    species_pat_sound_code: Optional[str] = None,
    species_eat_sound_code: Optional[str] = None,
    bind_capture_pet_code: Optional[str] = None,
    bind_capture_visitor_code: Optional[str] = None,
    find_bound_code: Optional[str] = None,
    tomb_light_dispatch_code: Optional[str] = None,
    visitor_cards_code: Optional[str] = None,
    photo_pose_code: Optional[str] = None,
    morning_report_code: Optional[str] = None,
    hunt_roll_code: Optional[str] = None,
    hunt_check_code: Optional[str] = None,
    hunt_reveal_code: Optional[str] = None,
) -> None:
    gen_dir = Path(datapack_dir) / "data" / "yssb" / "function" / "generated"
    gen_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / "sync_bindings.mcfunction").write_text(bindings_code, encoding="utf-8")
    (gen_dir / "apply_high_load_speed.mcfunction").write_text(high_load_code, encoding="utf-8")
    if home_anchors_code is not None:
        (gen_dir / "home_anchors.mcfunction").write_text(home_anchors_code, encoding="utf-8")
    if park_ambience_code is not None:
        (gen_dir / "park_ambience.mcfunction").write_text(park_ambience_code, encoding="utf-8")
    if spawn_entry_code is not None:
        (gen_dir / "spawn_entry.mcfunction").write_text(spawn_entry_code, encoding="utf-8")
    if species_ambient_code is not None:
        (gen_dir / "species_ambient.mcfunction").write_text(species_ambient_code, encoding="utf-8")
    if species_pat_sound_code is not None:
        (gen_dir / "species_pat_sound.mcfunction").write_text(species_pat_sound_code, encoding="utf-8")
    if species_eat_sound_code is not None:
        (gen_dir / "species_eat_sound.mcfunction").write_text(species_eat_sound_code, encoding="utf-8")
    if bind_capture_pet_code is not None:
        (gen_dir / "bind_capture_pet.mcfunction").write_text(bind_capture_pet_code, encoding="utf-8")
    if bind_capture_visitor_code is not None:
        (gen_dir / "bind_capture_visitor.mcfunction").write_text(
            bind_capture_visitor_code, encoding="utf-8")
    if find_bound_code is not None:
        (gen_dir / "find_bound.mcfunction").write_text(find_bound_code, encoding="utf-8")
    if tomb_light_dispatch_code is not None:
        (gen_dir / "tomb_light_dispatch.mcfunction").write_text(
            tomb_light_dispatch_code, encoding="utf-8")
    if visitor_cards_code is not None:
        (gen_dir / "visitor_cards.mcfunction").write_text(visitor_cards_code, encoding="utf-8")
    if photo_pose_code is not None:
        (gen_dir / "photo_pose.mcfunction").write_text(photo_pose_code, encoding="utf-8")
    if morning_report_code is not None:
        (gen_dir / "morning_report.mcfunction").write_text(morning_report_code, encoding="utf-8")
    if hunt_roll_code is not None:
        (gen_dir / "hunt_roll.mcfunction").write_text(hunt_roll_code, encoding="utf-8")
    if hunt_check_code is not None:
        (gen_dir / "hunt_check.mcfunction").write_text(hunt_check_code, encoding="utf-8")
    if hunt_reveal_code is not None:
        (gen_dir / "hunt_reveal.mcfunction").write_text(hunt_reveal_code, encoding="utf-8")
    if snapshot_commands is not None:
        snap_body = "# 由 mc_bridge 自动生成的离线全量同步函数（无 RCON 模式可直接 /function yssb:generated/snapshot）\n"
        snap_body += "\n".join(snapshot_commands) + "\n"
        (gen_dir / "snapshot.mcfunction").write_text(snap_body, encoding="utf-8")


def _cleanup_removed_slots(
    execute_fn,
    prev_state: Dict[str, Any],
    cur_pet_ids: List[str],
    cur_tomb_ids: List[str],
    cur_vis_ids: List[str],
    mc_cfg: Optional[Dict[str, Any]] = None,
) -> List[str]:
    removed_cmds: List[str] = []
    for old_id in prev_state.get("pet_ids", []):
        if old_id not in cur_pet_ids:
            cmds = [
                f"kill @e[tag=yssb_pet,tag=yssb_{old_id}]",
                f"kill @e[tag=yssb_pet_label,tag=yssb_{old_id}]",
                f"kill @e[tag=yssb_pet_interact,tag=yssb_{old_id}]",
            ]
            removed_cmds.extend(cmds)
            for c in cmds:
                execute_fn(c)

    gy = (mc_cfg or {}).get("graveyard_zone", {})
    spacing = max(3, int(gy.get("spacing", 6)))
    cols = max(1, int(gy.get("columns", 6)))
    origin = gy.get("origin", {"x": 64, "y": 64, "z": 0})
    for old_id in prev_state.get("tomb_ids", []):
        if old_id not in cur_tomb_ids:
            idx = int(old_id.split("_")[-1])
            tx = int(origin["x"]) + (idx % cols) * spacing
            ty = int(origin["y"])
            tz = int(origin["z"]) + (idx // cols) * spacing
            cmds = [
                f"kill @e[tag=yssb_tomb_label,tag=yssb_{old_id}]",
                f"kill @e[tag=yssb_tomb_interact,tag=yssb_{old_id}]",
                f"kill @e[tag=yssb_tomb_candle_label,tag=yssb_{old_id}]",
                f"fill {tx} {ty} {tz} {tx} {ty + 1} {tz + 1} minecraft:air",
                f"execute if block {tx + 2} {ty} {tz} minecraft:candle run "
                f"setblock {tx + 2} {ty} {tz} minecraft:air",
            ]
            removed_cmds.extend(cmds)
            for c in cmds:
                execute_fn(c)

    for old_id in prev_state.get("visitor_ids", []):
        if old_id not in cur_vis_ids:
            cmds = [
                f"kill @e[tag=yssb_visitor,tag=yssb_{old_id}]",
                f"kill @e[tag=yssb_visitor_label,tag=yssb_{old_id}]",
                f"kill @e[tag=yssb_visitor_interact,tag=yssb_{old_id}]",
            ]
            removed_cmds.extend(cmds)
            for c in cmds:
                execute_fn(c)
    return removed_cmds


def sync_via_rcon(
    data_json_path: str,
    mc_cfg: Dict[str, Any],
    force: bool = False,
    build_decor: bool = False,
) -> Dict[str, Any]:
    """通过 RCON 将一期 data.json 实时同步到 MC 服务端。"""
    data_p = Path(data_json_path)
    state_p = Path(mc_cfg["paths"]["sync_state_json"])
    prev_state = _load_json_safe(state_p, {})

    data_hash = _sha256_file(data_p)
    vis_p = Path(mc_cfg["paths"]["visitors_json"])
    vis_hash = _sha256_file(vis_p) if vis_p.is_file() else "empty"
    combined_hash = f"{data_hash}:{vis_hash}"

    if not force and prev_state.get("combined_hash") == combined_hash:
        return {
            "skipped": True,
            "reason": "data.json 与 visitors.json 均无变化（使用 --force 可强制同步）",
            "commands_sent": 0,
        }

    plan = build_sync_plan(str(data_p), mc_cfg, visitors_path=str(vis_p), build_decor=build_decor)
    rcon_cfg = mc_cfg.get("rcon", {})
    sent_commands: List[str] = []

    with RconClient(
        host=str(rcon_cfg.get("host", "127.0.0.1")),
        port=int(rcon_cfg.get("port", 25575)),
        password=str(rcon_cfg.get("password", "")),
        timeout=float(rcon_cfg.get("timeout", 5.0)),
        allow_remote=bool(rcon_cfg.get("allow_remote_rcon", False)),
    ) as client:
        removed_cmds = _cleanup_removed_slots(
            lambda c: (client.command(c), sent_commands.append(c)),
            prev_state,
            [p.slot_id for p in plan["pets"]],
            [t.slot_id for t in plan["tombs"]],
            [v.slot_id for v in plan["visitors"]],
            mc_cfg=mc_cfg,
        )
        for cmd in plan["commands"]:
            client.command(cmd)
            sent_commands.append(cmd)
        # 活园区仪式：只对相对上轮新增的宠物/墓碑办，首次同步不刷屏
        if prev_state.get("pet_ids") or prev_state.get("tomb_ids"):
            gz = mc_cfg.get("garden_zone", {})
            gy = mc_cfg.get("graveyard_zone", {})
            for pet in plan["pets"]:
                if pet.slot_id not in prev_state.get("pet_ids", []):
                    idx = int(pet.slot_id.split("_")[-1])
                    sp = max(3, int(gz.get("spacing", 8))); cols = max(1, int(gz.get("columns", 6)))
                    og = gz["origin"]
                    cx = int(og["x"]) + (idx % cols) * sp; cz = int(og["z"]) + (idx // cols) * sp
                    for cmd in build_ceremony_commands("pet", pet.name, cx, int(og["y"]), cz):
                        client.command(cmd); sent_commands.append(cmd)
            for tomb in plan["tombs"]:
                if tomb.slot_id not in prev_state.get("tomb_ids", []):
                    idx = int(tomb.slot_id.split("_")[-1])
                    sp = max(3, int(gy.get("spacing", 6))); cols = max(1, int(gy.get("columns", 6)))
                    og = gy["origin"]
                    cx = int(og["x"]) + (idx % cols) * sp; cz = int(og["z"]) + (idx // cols) * sp
                    for cmd in build_ceremony_commands("tomb", tomb.name, cx, int(og["y"]), cz):
                        client.command(cmd); sent_commands.append(cmd)

    # 同时更新数据包生成辅助函数（如存在）
    dp_dir = mc_cfg["paths"].get("datapack_dir")
    if dp_dir and Path(dp_dir).is_dir():
        snap = plan["commands"] if mc_cfg.get("sync", {}).get("write_snapshot_function", True) else None
        _write_generated_datapack_functions(dp_dir, plan["bindings_function"], plan["high_load_function"], snap,
                                            plan.get("home_anchors_function"), plan.get("park_ambience_function"),
                                            plan.get("spawn_entry_function"),
                                            plan.get("species_ambient_function"),
                                            plan.get("species_pat_sound_function"),
                                            plan.get("species_eat_sound_function"),
                                            plan.get("bind_capture_pet_function"),
                                            plan.get("bind_capture_visitor_function"),
                                            plan.get("find_bound_function"),
                                            plan.get("tomb_light_dispatch_function"),
                                            plan.get("visitor_cards_function"),
                                            plan.get("photo_pose_function"),
                                            plan.get("morning_report_function"),
                                            plan.get("hunt_roll_function"),
                                            plan.get("hunt_check_function"),
                                            plan.get("hunt_reveal_function"))

    new_state = {
        "synced_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "combined_hash": combined_hash,
        "data_hash": data_hash,
        "visitors_hash": vis_hash,
        "pet_ids": [p.slot_id for p in plan["pets"]],
        "tomb_ids": [t.slot_id for t in plan["tombs"]],
        "visitor_ids": [v.slot_id for v in plan["visitors"]],
        "telemetry": False,
    }
    _save_json_atomic(state_p, new_state)

    return {
        "skipped": False,
        "pets_count": len(plan["pets"]),
        "tombs_count": len(plan["tombs"]),
        "visitors_count": len(plan["visitors"]),
        "commands_sent": len(sent_commands),
        "removed_commands": len(removed_cmds),
        "telemetry_notice": plan["telemetry_notice"],
    }


def export_offline_snapshot(
    data_json_path: str,
    mc_cfg: Dict[str, Any],
    out_mcfunction: str,
    build_decor: bool = True,
    update_datapack: bool = True,
) -> Dict[str, Any]:
    """离线导出完整 .mcfunction 快照（无需开启 RCON 端口即可运行）。"""
    plan = build_sync_plan(data_json_path, mc_cfg, build_decor=build_decor)
    out_p = Path(out_mcfunction)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    header = "# 云上生死簿二期离线同步函数（无需开放 RCON，直接 /function 运行）\n"
    out_p.write_text(header + "\n".join(plan["commands"]) + "\n", encoding="utf-8")

    if update_datapack and mc_cfg["paths"].get("datapack_dir"):
        _write_generated_datapack_functions(
            mc_cfg["paths"]["datapack_dir"],
            plan["bindings_function"],
            plan["high_load_function"],
            plan["commands"],
            plan.get("home_anchors_function"),
            plan.get("park_ambience_function"),
            plan.get("spawn_entry_function"),
            plan.get("species_ambient_function"),
            plan.get("species_pat_sound_function"),
            plan.get("species_eat_sound_function"),
            plan.get("bind_capture_pet_function"),
            plan.get("bind_capture_visitor_function"),
            plan.get("find_bound_function"),
            plan.get("tomb_light_dispatch_function"),
            plan.get("visitor_cards_function"),
            plan.get("photo_pose_function"),
            plan.get("morning_report_function"),
            plan.get("hunt_roll_function"),
            plan.get("hunt_check_function"),
            plan.get("hunt_reveal_function"),
        )

    return {
        "output": str(out_p),
        "pets_count": len(plan["pets"]),
        "tombs_count": len(plan["tombs"]),
        "visitors_count": len(plan["visitors"]),
        "commands_count": len(plan["commands"]),
        "telemetry_notice": plan["telemetry_notice"],
    }
