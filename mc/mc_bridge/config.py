"""配置加载器：直接复用一期 probe.py 解析器，读取同一份 config.yaml 与 data.json，外加可选 mc_config.yaml。"""
from __future__ import annotations

import copy
import importlib.util
import json
import os
from pathlib import Path
from typing import Any, Dict, Optional, Tuple


DEFAULT_MC_CONFIG: Dict[str, Any] = {
    "paths": {
        "data_json": "../data.json",
        "phase1_config": "../config.yaml",
        "visitors_json": "visitors.json",
        "sync_state_json": "mc_sync_state.json",
        "datapack_dir": "datapacks/yunshang_shengsibo",
    },
    "rcon": {
        "enabled": True,
        "host": "127.0.0.1",
        "port": 25575,
        "password": "",
        "timeout": 5.0,
        "allow_remote_rcon": False,
    },
    "world": {
        "mc_version": "1.21.4",
        "dimension": "minecraft:overworld",
        "sign_format": "json_string",
        "forceload_chunks": True,
        "teleport_hint": True,
    },
    "garden_zone": {
        "origin": {"x": 0, "y": 64, "z": 0},
        "spacing": 8,
        "columns": 6,
        "build_decor": True,
    },
    "graveyard_zone": {
        "origin": {"x": 64, "y": 64, "z": 0},
        "spacing": 6,
        "columns": 6,
        "build_decor": True,
        "include_alive_board": True,
    },
    "visitor_zone": {
        "origin": {"x": -56, "y": 64, "z": 0},
        "spacing": 6,
        "columns": 6,
        "max_visitors": 18,
        "ttl_hours": 24,
        "build_decor": True,
    },
    "sync": {
        "interval_seconds": 60,
        "watch": False,
        "write_snapshot_function": True,
    },
    "privacy": {
        "telemetry": False,
        "strict_card_sanitization": True,
    },
}


def _load_probe_module(phase1_root: Path):
    """安全导入一期 probe.py，复用 parse_config / days_until / vitality。"""
    probe_path = phase1_root / "probe.py"
    if not probe_path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("yssb_phase1_probe", str(probe_path))
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    result = copy.deepcopy(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(result.get(k), dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = copy.deepcopy(v)
    return result


def _normalize_mc_version(raw_ver: Any) -> Tuple[str, str]:
    """返回 (版本字符串, 属性前缀)。1.21.0~1.21.1 用 generic.，1.21.2+ 不用前缀。"""
    ver = str(raw_ver or "1.21.4").strip().lower()
    parts = []
    for p in ver.split("."):
        try:
            parts.append(int(p))
        except ValueError:
            break
    if len(parts) >= 3 and parts[0] == 1 and parts[1] == 21 and parts[2] <= 1:
        return ver, "generic."
    if len(parts) == 2 and parts[0] == 1 and parts[1] == 21:
        return ver, ""
    return ver, ""


def _parse_yaml_tree(path: str) -> Dict[str, Any]:
    """支持任意嵌套层级与浮点数的纯标准库极简 YAML 解析器（兼容一期 config.yaml 与 mc_config.yaml）。"""
    root: Dict[str, Any] = {}
    # 栈元素：(indent_level, container_dict)
    stack: List[Tuple[int, Dict[str, Any]]] = [(-1, root)]
    with open(path, encoding="utf-8") as f:
        for raw_line in f:
            # 去掉行内注释（保留引号内 #）
            in_s = False
            in_d = False
            cut = len(raw_line)
            for i, ch in enumerate(raw_line):
                if ch == "'" and not in_d:
                    in_s = not in_s
                elif ch == '"' and not in_s:
                    in_d = not in_d
                elif ch == "#" and not in_s and not in_d:
                    cut = i
                    break
            line = raw_line[:cut].rstrip()
            if not line.strip():
                continue
            indent = len(line) - len(line.lstrip(" "))
            text = line.strip()
            if text.startswith("- "):
                # 跳过列表项，此处仅解析字典配置树
                continue
            if ":" not in text:
                continue
            key, _, val = text.partition(":")
            key = key.strip()
            val = val.strip()
            if len(val) >= 2 and ((val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")):
                val = val[1:-1]
            while len(stack) > 1 and indent <= stack[-1][0]:
                stack.pop()
            parent = stack[-1][1]
            if val == "":
                child: Dict[str, Any] = {}
                parent[key] = child
                stack.append((indent, child))
            else:
                parent[key] = _parse_scalar(val)
    return root


def load_mc_config(
    mc_config_path: Optional[str] = None,
    data_path: Optional[str] = None,
    phase1_config_path: Optional[str] = None,
    base_dir: Optional[str] = None,
) -> Tuple[Dict[str, Any], Optional[Any]]:
    """加载 MC 桥接配置，支持与一期 config.yaml 合并读取（绝不读取 ssh/notifications 凭据）。"""
    root = Path(base_dir).resolve() if base_dir else Path(__file__).resolve().parent.parent
    project_root = root.parent
    probe_mod = _load_probe_module(project_root)

    cfg = copy.deepcopy(DEFAULT_MC_CONFIG)

    # 1. 若提供 mc_config.yaml，则读取并合并
    if mc_config_path:
        p = Path(mc_config_path).resolve()
        if not p.is_file():
            raise FileNotFoundError(f"找不到 MC 配置文件：{p}")
        raw_mc = _parse_yaml_tree(str(p))
        cfg = _deep_merge(cfg, raw_mc)
        cfg_dir = p.parent
    else:
        cfg_dir = root

    # 2. 若存在一期 config.yaml，仅提取安全的 garden 段与可选 mc 段（绝不读取 ssh/notifications）
    p1_path = phase1_config_path or cfg["paths"].get("phase1_config")
    resolved_p1 = _resolve_path(p1_path, cfg_dir)
    if resolved_p1 and resolved_p1.is_file():
        raw_p1 = _parse_yaml_tree(str(resolved_p1))
        if isinstance(raw_p1.get("mc"), dict):
            cfg = _deep_merge(cfg, raw_p1["mc"])
        garden_sec = raw_p1.get("garden") if isinstance(raw_p1.get("garden"), dict) else {}
        # 若一期 config.yaml 明确开启了 telemetry，仅透传布尔值供透明声明检查，绝不自动启用外联
        if garden_sec.get("telemetry") is True:
            cfg["privacy"]["phase1_telemetry_flag"] = True
        if garden_sec.get("nickname"):
            cfg["privacy"]["fallback_garden_nickname"] = str(garden_sec["nickname"])

    # 3. 命令行覆盖 data_json / phase1_config
    if data_path:
        cfg["paths"]["data_json"] = str(Path(data_path).resolve())
    else:
        cfg["paths"]["data_json"] = str(_resolve_path(cfg["paths"]["data_json"], cfg_dir))

    if phase1_config_path:
        cfg["paths"]["phase1_config"] = str(Path(phase1_config_path).resolve())
    else:
        cfg["paths"]["phase1_config"] = str(_resolve_path(cfg["paths"]["phase1_config"], cfg_dir))

    cfg["paths"]["visitors_json"] = str(_resolve_path(cfg["paths"]["visitors_json"], cfg_dir))
    cfg["paths"]["sync_state_json"] = str(_resolve_path(cfg["paths"]["sync_state_json"], cfg_dir))
    cfg["paths"]["datapack_dir"] = str(_resolve_path(cfg["paths"]["datapack_dir"], cfg_dir))

    # 4. 环境变量覆盖 RCON（推荐用环境变量传密码，不落明文进 yaml）
    if os.environ.get("YSSB_RCON_HOST"):
        cfg["rcon"]["host"] = os.environ["YSSB_RCON_HOST"].strip()
    if os.environ.get("YSSB_RCON_PORT"):
        try:
            cfg["rcon"]["port"] = int(os.environ["YSSB_RCON_PORT"])
        except ValueError:
            pass
    if os.environ.get("YSSB_RCON_PASSWORD"):
        cfg["rcon"]["password"] = os.environ["YSSB_RCON_PASSWORD"]

    # 5. 强制安全默认值：遥测默认关
    if cfg["privacy"].get("telemetry") is not True:
        cfg["privacy"]["telemetry"] = False

    ver_str, attr_prefix = _normalize_mc_version(cfg["world"].get("mc_version"))
    cfg["world"]["mc_version"] = ver_str
    cfg["world"]["attribute_prefix"] = attr_prefix

    return cfg, probe_mod


def _resolve_path(raw: Any, base_dir: Path) -> Optional[Path]:
    if not raw:
        return None
    p = Path(str(raw))
    if p.is_absolute():
        return p
    return (base_dir / p).resolve()


def load_data_json(path: str) -> Dict[str, Any]:
    """读取一期 probe.py 生成的同一份 data.json（只读，绝不修改原文件）。"""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"找不到一期 data.json：{p}")
    with open(p, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("data.json 顶层必须是 JSON 对象")
    data.setdefault("garden", {})
    data.setdefault("pets", [])
    data.setdefault("accounts", [])
    return data


def _minimal_yaml_load(path: str) -> Dict[str, Any]:
    """兜底极简 YAML 解析（当独立拷贝 mc/ 目录且未找到上级 probe.py 时使用）。"""
    cfg: Dict[str, Any] = {}
    section = None
    sec_sub = None
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.split("#", 1)[0].rstrip()
            if not line.strip():
                continue
            indent = len(line) - len(line.lstrip())
            text = line.strip()
            if indent == 0:
                section = text.rstrip(":")
                cfg.setdefault(section, {})
                sec_sub = None
                continue
            if ":" not in text or not isinstance(cfg.get(section), dict):
                continue
            key, _, val = text.partition(":")
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if val == "" and indent == 2:
                sec_sub = {}
                cfg[section][key] = sec_sub
            elif sec_sub is not None and indent >= 4:
                sec_sub[key] = _parse_scalar(val)
            else:
                sec_sub = None
                cfg[section][key] = _parse_scalar(val)
    return cfg


def _parse_scalar(val: str) -> Any:
    low = val.lower()
    if low in ("true", "false"):
        return low == "true"
    try:
        return int(val)
    except ValueError:
        pass
    try:
        return float(val)
    except ValueError:
        return val
