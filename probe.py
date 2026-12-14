#!/usr/bin/env python3
"""云上生死簿探针：纯标准库。

读 config.yaml（极简 YAML 子集解析，只支持本项目配置结构），
逐台 SSH 查 CPU / 内存 / 磁盘 / 开机时长，查不到标记离线，
账号额度取配置里手动填的值，汇总写出 data.json 供静态页面读。

用法：python3 probe.py [config.yaml] [data.json]
定时跑：cron 或 docker-compose 里的 probe 服务循环执行。
"""
import json
import re
import subprocess
import sys
import time
from datetime import date

# 远程一条命令拿齐：负载、内存、磁盘、开机秒数
REMOTE_CMD = (
    "cat /proc/loadavg; "
    "grep -E '^(MemTotal|MemAvailable):' /proc/meminfo; "
    "df -Pk / | tail -1; "
    "cat /proc/uptime"
)


def parse_config(path):
    """极简解析：只认 garden / servers / accounts 三段与两级缩进键值。

    不支持锚点、多行字符串等完整 YAML 特性；配置结构见 config.example.yaml。
    """
    cfg = {"garden": {}, "servers": [], "accounts": []}
    section = None
    item = None
    sub = None
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.split("#", 1)[0].rstrip()
            if not line.strip():
                continue
            indent = len(line) - len(line.lstrip())
            text = line.strip()
            if indent == 0:
                section = text.rstrip(":")
                item = sub = None
                continue
            if text.startswith("- "):
                item = {}
                sub = None
                cfg.setdefault(section, []).append(item)
                text = text[2:].strip()
                if not text:
                    continue
            if ":" not in text:
                continue
            key, _, val = text.partition(":")
            key, val = key.strip(), val.strip().strip('"').strip("'")
            if section == "garden":
                cfg["garden"][key] = _scalar(val)
            elif item is not None:
                if val == "" and indent >= 4:
                    sub = {}
                    item[key] = sub
                elif sub is not None and indent >= 6:
                    sub[key] = _scalar(val)
                else:
                    sub = None
                    item[key] = _scalar(val)
    return cfg


def _scalar(val):
    if val in ("true", "false"):
        return val == "true"
    try:
        return int(val)
    except ValueError:
        return val


def probe_server(srv):
    """SSH 查一台，失败返回 online=False，不抛异常。"""
    ssh = srv.get("ssh") or {}
    host = ssh.get("host", "")
    if not host or host.endswith(".invalid"):
        return {"online": False, "reason": "未配置 SSH 主机"}
    cmd = [
        "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8",
        "-o", "StrictHostKeyChecking=accept-new",
        "-p", str(ssh.get("port", 22)),
    ]
    if ssh.get("key_path"):
        cmd += ["-i", str(ssh["key_path"]).replace("~", "$HOME", 1)]
    cmd += [f"{ssh.get('user', 'root')}@{host}", REMOTE_CMD]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    except (subprocess.TimeoutExpired, OSError) as e:
        return {"online": False, "reason": f"连接失败: {e.__class__.__name__}"}
    if out.returncode != 0:
        return {"online": False, "reason": "SSH 非零退出"}
    return _parse_remote(out.stdout)


def _parse_remote(text):
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    result = {"online": True}
    try:
        result["load1"] = float(lines[0].split()[0])
        mem = {}
        for ln in lines:
            m = re.match(r"(MemTotal|MemAvailable):\s+(\d+)", ln)
            if m:
                mem[m.group(1)] = int(m.group(2))
        if mem.get("MemTotal"):
            used = mem["MemTotal"] - mem.get("MemAvailable", 0)
            result["memory_used_pct"] = round(used * 100 / mem["MemTotal"], 1)
        for ln in lines:
            parts = ln.split()
            if len(parts) >= 5 and parts[4].endswith("%"):
                result["disk_used_pct"] = int(parts[4].rstrip("%"))
        result["uptime_seconds"] = int(float(lines[-1].split()[0]))
    except (IndexError, ValueError):
        result["parse_warning"] = "部分字段解析失败"
    return result


def vitality(srv, stat):
    """体力 0-100：离线为 0，在线按内存/磁盘/负载扣分，到期临近再扣。"""
    if not stat.get("online"):
        return 0
    score = 100.0
    score -= max(0, stat.get("memory_used_pct", 0) - 50) * 0.6
    score -= max(0, stat.get("disk_used_pct", 0) - 70) * 0.8
    cores = srv.get("cpu_cores") or 1
    score -= max(0, stat.get("load1", 0) / cores - 0.7) * 30
    days = days_until(srv.get("expire_date"))
    if days is not None and days < 7:
        score -= (7 - max(days, 0)) * 4
    return max(1, min(100, round(score)))


def days_until(datestr):
    try:
        y, m, d = (int(x) for x in str(datestr).split("-"))
        return (date(y, m, d) - date.today()).days
    except (ValueError, TypeError):
        return None


def main():
    cfg_path = sys.argv[1] if len(sys.argv) > 1 else "config.yaml"
    out_path = sys.argv[2] if len(sys.argv) > 2 else "data.json"
    cfg = parse_config(cfg_path)
    pets = []
    for srv in cfg.get("servers", []):
        stat = probe_server(srv)
        pets.append({
            "name": srv.get("name"), "region": srv.get("region"),
            "species": srv.get("species"),
            "cpu_cores": srv.get("cpu_cores"),
            "memory_gb": srv.get("memory_gb"), "disk_gb": srv.get("disk_gb"),
            "expire_date": srv.get("expire_date"),
            "days_to_expire": days_until(srv.get("expire_date")),
            "renew_price": srv.get("renew_price"),
            "bandwidth_mbps": srv.get("bandwidth_mbps"),
            "monthly_traffic_gb": srv.get("monthly_traffic_gb"),
            "auto_renew": srv.get("auto_renew", True),
            "vitality": vitality(srv, stat), **stat,
        })
    data = {
        "generated_at": int(time.time()),
        "garden": cfg.get("garden", {}),
        "pets": pets,
        "accounts": cfg.get("accounts", []),  # 额度手动填，原样透传
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    online = sum(1 for p in pets if p.get("online"))
    print(f"探针完成：宠物 {len(pets)} 只，在线 {online}，已写 {out_path}")


if __name__ == "__main__":
    main()
