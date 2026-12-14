#!/usr/bin/env python3
"""云上生死簿 · 二期 MC 大世界同步桥接器 CLI（纯 Python 标准库）。

功能子命令：
  sync    读取一期 data.json（与可选 config.yaml）并通过 RCON 同步到 MC 服务端（支持 --watch 轮询）
  export  无 RCON 模式：将当前 data.json 渲染为离线 .mcfunction 快照函数
  visit   管理访客宠物（add / list / remove / clear），严格从一期宠物名片链接提取公开 5 字段
  card    按一期名片白名单为指定服务器宠物生成脱敏名片链接（绝不含 IP/域名/配置/商家名）
  status  本地查看当前 data.json 的宠物/墓园/访客映射结果（无需连接 MC 服务端）
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import List, Optional

from mc_bridge.config import load_data_json, load_mc_config
from mc_bridge.mapper import map_pet, map_tombstone
from mc_bridge.sanitizer import (
    audit_no_sensitive_leak,
    build_public_card_url,
    check_telemetry_transparent,
)
from mc_bridge.syncer import (
    add_visitor_from_card,
    export_offline_snapshot,
    load_visitors,
    save_visitors,
    sync_via_rcon,
)


def _cmd_status(args: argparse.Namespace) -> int:
    cfg, _ = load_mc_config(args.mc_config, data_path=args.data, phase1_config_path=args.config)
    print(check_telemetry_transparent(cfg))
    plan_data = load_data_json(cfg["paths"]["data_json"])
    garden_nick = str((plan_data.get("garden") or {}).get("nickname") or "示例园子")
    pets = [map_pet(p, idx) for idx, p in enumerate(plan_data.get("pets") or [])]
    tombs = [t for t in (map_tombstone(a, idx) for idx, a in enumerate(plan_data.get("accounts") or [])) if t is not None]
    visitors = load_visitors(cfg["paths"]["visitors_json"])

    print(f"数据源：{cfg['paths']['data_json']}（园子：{garden_nick}）")
    print(f"宠物数量：{len(pets)} | 墓碑数量：{len(tombs)} | 当前访客：{len(visitors)}")
    for p in pets:
        flags = [
            f"实体={p.entity_type}",
            f"体型={p.size_tier}({p.cpu_cores}核)",
            f"胖瘦={p.plumpness_tier}({p.memory_gb:g}G)",
            f"scale={p.final_scale}",
            f"速度={p.movement_speed}",
            f"状态={p.status_tag}",
        ]
        if p.high_load:
            flags.append("喘气变慢")
        if p.hungry:
            flags.append(f"喊饿:{p.hunger_reason}")
        print(f"  - {p.name}: " + " | ".join(flags))
    for t in tombs:
        print(f"  - [墓碑] {t.name} ({t.status}) | 告示牌正面：{' / '.join(t.front_lines)}")
    return 0


def _cmd_sync(args: argparse.Namespace) -> int:
    cfg, _ = load_mc_config(args.mc_config, data_path=args.data, phase1_config_path=args.config)
    print(check_telemetry_transparent(cfg))
    if not cfg["rcon"].get("enabled", True):
        print("当前配置关闭了 RCON（rcon.enabled=false），请改用 `export` 子命令导出离线同步函数。", file=sys.stderr)
        return 2

    def _run_once(force: bool, decor: bool) -> None:
        res = sync_via_rcon(cfg["paths"]["data_json"], cfg, force=force, build_decor=decor)
        if res.get("skipped"):
            print(f"[SKIP] {res['reason']}")
        else:
            print(
                f"[OK] 同步完成：宠物 {res['pets_count']} 只，墓碑 {res['tombs_count']} 座，"
                f"访客 {res['visitors_count']} 只，发送命令 {res['commands_sent']} 条。"
            )

    if args.watch:
        interval = max(10, int(args.interval or cfg["sync"].get("interval_seconds", 60)))
        print(f"进入持续同步模式（每 {interval} 秒检测一次 data.json 变化，Ctrl+C 退出）…")
        first = True
        try:
            while True:
                _run_once(force=(args.force or first), decor=(args.build_decor and first))
                first = False
                time.sleep(interval)
        except KeyboardInterrupt:
            print("已退出持续同步。")
            return 0
    else:
        _run_once(force=args.force, decor=args.build_decor)
        return 0


def _cmd_export(args: argparse.Namespace) -> int:
    cfg, _ = load_mc_config(args.mc_config, data_path=args.data, phase1_config_path=args.config)
    print(check_telemetry_transparent(cfg))
    default_out = Path(cfg["paths"]["datapack_dir"]) / "data" / "yssb" / "function" / "generated" / "snapshot.mcfunction"
    out_path = args.out or str(default_out)
    res = export_offline_snapshot(
        cfg["paths"]["data_json"],
        cfg,
        out_mcfunction=out_path,
        build_decor=not args.no_decor,
        update_datapack=True,
    )
    print(
        f"[OK] 离线同步函数已写入：{res['output']}（共 {res['commands_count']} 条命令："
        f"宠物 {res['pets_count']}、墓碑 {res['tombs_count']}、访客 {res['visitors_count']}）"
    )
    return 0


def _cmd_visit(args: argparse.Namespace) -> int:
    cfg, _ = load_mc_config(args.mc_config, data_path=args.data, phase1_config_path=args.config)
    v_path = cfg["paths"]["visitors_json"]
    action = args.visit_action

    if action == "add":
        if not args.card:
            print("错误：请传入一期宠物名片链接或查询串，例如：visit add \"http://localhost:8080/?card=1&name=...\"", file=sys.stderr)
            return 2
        try:
            entry, notices = add_visitor_from_card(
                v_path,
                args.card,
                max_visitors=int(cfg["visitor_zone"].get("max_visitors", 12)),
                ttl_hours=int(cfg["visitor_zone"].get("ttl_hours", 24)),
                strict=bool(cfg["privacy"].get("strict_card_sanitization", True)),
            )
        except ValueError as exc:
            print(f"[拦截] {exc}", file=sys.stderr)
            return 1
        for n in notices:
            print(f"[安全清洗] {n}")
        print(f"[OK] 访客宠物已登记：{entry['name']}（{entry['species']} · {entry['status']} · 来自「{entry['garden']}」）")
        if args.sync:
            return _cmd_sync(argparse.Namespace(
                mc_config=args.mc_config,
                data=args.data,
                config=args.config,
                watch=False,
                interval=None,
                force=True,
                build_decor=False,
            ))
        print("提示：执行 `python3 mc_bridge.py sync` 或 `export` 后即可在 MC 访客驿站看到该访客宠物。")
        return 0

    if action == "list":
        visitors = load_visitors(v_path)
        if not visitors:
            print("当前暂无访客宠物。")
            return 0
        for i, v in enumerate(visitors, 1):
            print(f"{i}. {v.get('name')} | 品种:{v.get('species')} | 状态:{v.get('status')} | 来自:{v.get('garden')} | 体力:{v.get('vitality')}")
        return 0

    if action == "remove":
        if not args.name:
            print("错误：请提供要移除的访客名字", file=sys.stderr)
            return 2
        visitors = load_visitors(v_path)
        kept = [v for v in visitors if v.get("name") != args.name]
        save_visitors(v_path, kept)
        print(f"[OK] 已移除 {len(visitors) - len(kept)} 条访客记录。")
        return 0

    if action == "clear":
        save_visitors(v_path, [])
        print("[OK] 已清空所有访客宠物记录。")
        return 0

    return 2


def _cmd_card(args: argparse.Namespace) -> int:
    cfg, _ = load_mc_config(args.mc_config, data_path=args.data, phase1_config_path=args.config)
    data = load_data_json(cfg["paths"]["data_json"])
    garden = str((data.get("garden") or {}).get("nickname") or "匿名园子")
    pets = data.get("pets") or []
    target = None
    for idx, p in enumerate(pets):
        mapped = map_pet(p, idx)
        if mapped.name == args.pet_name or str(p.get("name") or "") == args.pet_name:
            target = mapped
            break
    if target is None:
        print(f"找不到宠物：{args.pet_name}", file=sys.stderr)
        return 1

    url = build_public_card_url(
        {
            "name": target.name,
            "species": target.species,
            "status_label": target.status_tag,
            "online": target.online,
            "vitality": target.vitality,
        },
        garden_nickname=garden,
        base_url=args.base_url,
    )
    # 审计只针对业务字段内容（解码后的查询参数），不扫描部署方自选的名片页基础域名
    query = url.split("?", 1)[1] if "?" in url else ""
    from urllib.parse import unquote_plus

    leaks = audit_no_sensitive_leak(unquote_plus(query))
    if leaks:
        print(f"[安全拦截] 名片链接触发敏感词审计：{leaks}", file=sys.stderr)
        return 1
    print(url)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="云上生死簿 · 二期 MC 大世界同步桥接器（纯标准库）")
    parser.add_argument("--mc-config", default=None, help="可选 mc_config.yaml 路径")
    parser.add_argument("--data", default=None, help="一期 data.json 路径（默认读取 ../data.json）")
    parser.add_argument("--config", default=None, help="一期 config.yaml 路径（默认读取 ../config.yaml）")

    sub = parser.add_subparsers(dest="command", required=True)

    p_sync = sub.add_parser("sync", help="通过本地 RCON 同步一期 data.json 到 MC 服务端")
    p_sync.add_argument("--force", action="store_true", help="忽略哈希缓存强制同步")
    p_sync.add_argument("--build-decor", action="store_true", help="同步前自动铺设宠物园/墓园/访客区地面与路灯")
    p_sync.add_argument("--watch", action="store_true", help="持续定时监听 data.json 变化并同步")
    p_sync.add_argument("--interval", type=int, default=None, help="监听间隔秒数（默认 60）")
    p_sync.set_defaults(func=_cmd_sync)

    p_exp = sub.add_parser("export", help="无 RCON 模式：导出离线 .mcfunction 快照函数")
    p_exp.add_argument("--out", default=None, help="输出 .mcfunction 文件路径")
    p_exp.add_argument("--no-decor", action="store_true", help="不包含园区地面装饰命令")
    p_exp.set_defaults(func=_cmd_export)

    p_vis = sub.add_parser("visit", help="管理一期宠物名片串门访客宠物")
    vis_sub = p_vis.add_subparsers(dest="visit_action", required=True)
    p_va = vis_sub.add_parser("add", help="通过一期名片链接添加访客宠物")
    p_va.add_argument("card", help="一期宠物名片 URL 或查询参数串")
    p_va.add_argument("--sync", action="store_true", help="添加后立即通过 RCON 同步进服")
    p_va.set_defaults(func=_cmd_visit)
    vis_sub.add_parser("list", help="列出当前所有访客宠物").set_defaults(func=_cmd_visit)
    p_vr = vis_sub.add_parser("remove", help="按名字移除访客宠物")
    p_vr.add_argument("name", help="访客宠物名字")
    p_vr.set_defaults(func=_cmd_visit)
    vis_sub.add_parser("clear", help="清空所有访客宠物").set_defaults(func=_cmd_visit)

    p_card = sub.add_parser("card", help="从一期 data.json 生成脱敏宠物名片链接")
    p_card.add_argument("pet_name", help="服务器宠物名字")
    p_card.add_argument("--base-url", default="https://card.example.invalid/", help="名片展示基础链接前缀")
    p_card.set_defaults(func=_cmd_card)

    p_st = sub.add_parser("status", help="本地离线预览 data.json 的宠物/墓园映射结果")
    p_st.set_defaults(func=_cmd_status)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
