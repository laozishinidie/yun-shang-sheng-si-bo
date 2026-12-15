#!/usr/bin/env python3
"""云上生死簿探针：纯标准库。

读 config.yaml（极简 YAML 子集解析，只支持本项目配置结构），
逐台 SSH 查 CPU / 内存 / 磁盘 / 开机时长，查不到标记离线，
账号额度取配置里手动填的值，汇总写出 data.json 供静态页面读；
并按配置对 7 天 / 3 天 / 1 天内到期的服务器与 AI 账号发送提醒（默认跳过未配置项）。

用法：python3 probe.py [config.yaml] [data.json]
可选参数：
  --dry-run         仅打印提醒日志，不发送外部请求、不改写去重状态
  --reminders-only  仅检查并发送到期提醒，不执行 SSH 探测
  --state-file PATH 指定提醒去重状态文件路径（默认 reminder_state.json）
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import date

# 远程一条命令拿齐：负载、内存、磁盘、开机秒数
REMOTE_CMD = (
    "cat /proc/loadavg; "
    "grep -E '^(MemTotal|MemAvailable):' /proc/meminfo; "
    "df -Pk / | tail -1; "
    "cat /proc/uptime"
)

# 到期提醒档位：剩余 7 天、3 天、1 天各推一次
REMINDER_THRESHOLDS = (7, 3, 1)

# 识别示例配置里的占位符，避免误发
PLACEHOLDER_PREFIXES = ("YOUR_", "PLACEHOLDER", "EXAMPLE_", "CHANGE_ME", "REPLACE_", "<")


def _strip_comment(raw):
    """去掉行内 # 注释，保留引号内的 # 字符。"""
    in_single = False
    in_double = False
    for idx, ch in enumerate(raw):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            return raw[:idx]
    return raw


def _unquote(val):
    val = val.strip()
    if len(val) >= 2 and ((val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")):
        return val[1:-1]
    return val.strip('"').strip("'")


def parse_config(path):
    """极简解析：支持顶层配置段（garden / notifications）与列表段（servers / accounts）及两级缩进键值。

    不支持锚点、多行字符串等完整 YAML 特性；配置结构见 config.example.yaml。
    """
    cfg = {"garden": {}, "notifications": {}, "servers": [], "accounts": []}
    section = None
    item = None
    sub = None
    sec_sub = None
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = _strip_comment(raw).rstrip()
            if not line.strip():
                continue
            indent = len(line) - len(line.lstrip())
            text = line.strip()
            if indent == 0:
                section = text.rstrip(":")
                if section not in cfg:
                    cfg[section] = [] if section in ("servers", "accounts") else {}
                item = sub = sec_sub = None
                continue
            if text.startswith("- "):
                if not isinstance(cfg.get(section), list):
                    cfg[section] = []
                item = {}
                sub = None
                sec_sub = None
                cfg[section].append(item)
                text = text[2:].strip()
                if not text:
                    continue
            if ":" not in text:
                continue
            key, _, val = text.partition(":")
            key = key.strip()
            val = _unquote(val)
            if isinstance(cfg.get(section), dict):
                if val == "" and indent == 2:
                    sec_sub = {}
                    cfg[section][key] = sec_sub
                elif sec_sub is not None and indent >= 4:
                    sec_sub[key] = _scalar(val)
                else:
                    sec_sub = None
                    cfg[section][key] = _scalar(val)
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


def days_until(datestr, today=None):
    try:
        y, m, d = (int(x) for x in str(datestr).split("-"))
        ref = today if today is not None else date.today()
        return (date(y, m, d) - ref).days
    except (ValueError, TypeError):
        return None


def _is_placeholder(value):
    s = str(value or "").strip()
    if not s:
        return True
    upper = s.upper()
    return any(upper.startswith(prefix) for prefix in PLACEHOLDER_PREFIXES)


class Notifier:
    """提醒通道统一接口，便于后续扩展邮件等通知方式。"""

    name = "base"

    def is_configured(self):
        return False

    def send(self, title, message):
        raise NotImplementedError


class TelegramNotifier(Notifier):
    """Telegram Bot 提醒（纯标准库 urllib.request，不引入额外依赖）。"""

    name = "telegram"

    def __init__(self, tg_cfg, api_base=None):
        cfg = tg_cfg if isinstance(tg_cfg, dict) else {}
        self.enabled = cfg.get("enabled", True)
        self.bot_token = str(cfg.get("bot_token") or "").strip()
        self.chat_id = str(cfg.get("chat_id") or "").strip()
        self.api_base = str(api_base or cfg.get("api_base") or "https://api.telegram.org").rstrip("/")

    def status_reason(self):
        if self.enabled is False:
            return "Telegram 提醒未启用（notifications.telegram.enabled=false）"
        if _is_placeholder(self.bot_token) or _is_placeholder(self.chat_id):
            return "Telegram 未配置有效 bot_token 或 chat_id（留空或仍为占位符）"
        return ""

    def is_configured(self):
        if self.enabled is False:
            return False
        if _is_placeholder(self.bot_token) or _is_placeholder(self.chat_id):
            return False
        return True

    def send(self, title, message):
        if not self.is_configured():
            return False
        url = f"{self.api_base}/bot{self.bot_token}/sendMessage"
        payload = json.dumps(
            {"chat_id": str(self.chat_id), "text": f"{title}\n{message}"},
            ensure_ascii=False,
        ).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                body = resp.read().decode("utf-8", errors="replace")
                data = json.loads(body) if body else {}
                if data.get("ok") is True:
                    return True
                # 仅打印脱敏错误描述，绝不输出 bot_token
                desc = data.get("description") or f"HTTP {resp.status}"
                print(f"[提醒] Telegram 返回失败：{desc}", file=sys.stderr)
                return False
        except urllib.error.HTTPError as e:
            print(f"[提醒] Telegram 推送 HTTP 错误：{e.code}", file=sys.stderr)
            return False
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
            print(f"[提醒] Telegram 推送异常：{e.__class__.__name__}", file=sys.stderr)
            return False


class EmailNotifier(Notifier):
    """邮件提醒接口预留位：暂未实现，后续可在此接入 SMTP 发送逻辑。"""

    name = "email"

    def __init__(self, email_cfg):
        cfg = email_cfg if isinstance(email_cfg, dict) else {}
        self.enabled = bool(cfg.get("enabled", False))
        self.smtp_host = str(cfg.get("smtp_host") or "").strip()
        self.smtp_port = cfg.get("smtp_port", 465)
        self.username = str(cfg.get("username") or "").strip()
        self.password = str(cfg.get("password") or "").strip()
        self.to = str(cfg.get("to") or "").strip()

    def is_configured(self):
        return False

    def send(self, title, message):
        raise NotImplementedError("邮件提醒接口已预留，暂未实现")


def build_notifiers(cfg):
    notif_cfg = cfg.get("notifications") if isinstance(cfg.get("notifications"), dict) else {}
    return [
        TelegramNotifier(notif_cfg.get("telegram")),
        EmailNotifier(notif_cfg.get("email")),
    ]


def collect_expiry_targets(cfg, today=None):
    """收集所有配置了到期日的服务器与 AI 账号（已阵亡账号不再提醒）。"""
    targets = []
    for srv in cfg.get("servers", []) or []:
        exp = srv.get("expire_date")
        days = days_until(exp, today=today)
        if days is None:
            continue
        targets.append({
            "kind": "server",
            "kind_label": "服务器（宠物）",
            "name": str(srv.get("name") or "未命名服务器"),
            "expire_date": str(exp),
            "days": days,
        })
    for acc in cfg.get("accounts", []) or []:
        if acc.get("status") == "dead":
            continue
        exp = acc.get("expire_date")
        days = days_until(exp, today=today)
        if days is None:
            continue
        targets.append({
            "kind": "account",
            "kind_label": "AI 账号",
            "name": str(acc.get("name") or "未命名账号"),
            "expire_date": str(exp),
            "days": days,
        })
    return targets


def _load_reminder_state(path):
    if not path or not os.path.exists(path):
        return {"sent": {}}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("sent"), dict):
            return data
    except (OSError, ValueError):
        pass
    return {"sent": {}}


def _save_reminder_state(path, state):
    if not path:
        return
    parent = os.path.dirname(os.path.abspath(path))
    if parent and not os.path.exists(parent):
        os.makedirs(parent, exist_ok=True)
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def format_expiry_message(target):
    title = "⏰ 【云上生死簿 · 到期提醒】"
    action_hint = "请及时续费或做好数据备份迁移。" if target["kind"] == "server" else "请及时续费或处理账号额度。"
    body = (
        f"类型：{target['kind_label']}\n"
        f"名字：{target['name']}\n"
        f"剩余天数：{target['days']} 天\n"
        f"到期日期：{target['expire_date']}\n"
        f"{action_hint}"
    )
    return title, body


def check_expiry_reminders(cfg, state_path=None, dry_run=False, today=None, notifiers=None):
    """检查到期目标并发送提醒，返回 summary 结构"""
    # ---------- 日期归一化 ----------
    if isinstance(today, date):
        today_date = today
    else:
        today_date = _history_date(today) or date.today()

    # ---------- 状态文件路径 ----------
    if state_path is None and isinstance(cfg, dict):
        state_path = cfg.get("reminder_state_path") or cfg.get("state_path")
    if not state_path:
        state_path = "expiry_reminder_state.json"

    summary = {
        "date": today_date.isoformat(),
        "dry_run": bool(dry_run),
        "notifiers_skipped": False,
        "triggered": [],
        "skipped_dedup": [],
        "failed": [],
    }

    # ---------- 通知渠道准备 ----------
    if notifiers is None:
        try:
            all_notifiers = list(build_notifiers(cfg) or [])
        except Exception as exc:
            print("[提醒] 通知渠道初始化失败: %s" % (exc,))
            all_notifiers = []
    else:
        all_notifiers = list(notifiers or [])

    usable = []
    for n in all_notifiers:
        try:
            configured = bool(n.is_configured())
        except Exception:
            configured = False
        if configured:
            usable.append(n)
        else:
            summary["notifiers_skipped"] = True
            reason = ""
            try:
                reason = n.status_reason()
            except Exception:
                reason = ""
            print("[提醒] 渠道跳过 %s: %s" % (getattr(n, "__class__").__name__, reason))

    if not usable:
        # 无可用渠道至少记一次跳过
        summary["notifiers_skipped"] = True
        if not dry_run:
            print("[提醒] 无可用通知渠道，跳过本次提醒")
            return summary
        print("[提醒] 无可用通知渠道，DRY-RUN 预览模式继续")

    # ---------- 目标收集 ----------
    try:
        targets = collect_expiry_targets(cfg, today_date) or []
    except Exception as exc:
        print("[提醒] 到期目标收集失败: %s" % (exc,))
        targets = []

    # ---------- 读取去重状态 ----------
    try:
        state = _load_reminder_state(state_path)
    except Exception:
        state = {"sent": {}}
    if not isinstance(state, dict):
        state = {"sent": {}}
    sent = state.get("sent")
    if not isinstance(sent, dict):
        sent = {}
        state["sent"] = sent

    thresholds = sorted(REMINDER_THRESHOLDS)

    # ---------- 逐条处理 ----------
    for target in targets:
        if not isinstance(target, dict):
            continue

        days = target.get("days")
        if days is None:
            continue
        try:
            days = int(days)
        except (TypeError, ValueError):
            continue

        # 已过期不提醒
        if days < 0:
            continue

        # 已进入区间的档位：days <= 档位（例如 days=2 时进入 7/3 两个档位）
        reached = [t for t in thresholds if days <= t]
        if not reached:
            continue

        base_key = "%s:%s:%s" % (
            target.get("kind"),
            target.get("name"),
            target.get("expire_date"),
        )

        # 还没提醒过的档位
        pending = [t for t in reached if ("%s:%s" % (base_key, t)) not in sent]
        if not pending:
            summary["skipped_dedup"].append(base_key)
            continue

        # 取最紧迫（最小）的一个档位作为本次发送档位
        level = min(pending)

        try:
            title, body = format_expiry_message(target)
        except Exception:
            title, body = "到期提醒: %s" % (target.get("name"),), ""

        # ---------- dry-run：只打印预览，不真发、不写状态 ----------
        if dry_run:
            tag = "DRY-RUN 预览" if usable else "DRY-RUN 预览/未配置渠道"
            print("[提醒] %s 档位=%d天 标题=%s" % (tag, level, title))
            body_lines = str(body).splitlines() or [""]
            for line in body_lines:
                print("[提醒]   %s" % (line,))
            summary["triggered"].append({"key": "%s:%s" % (base_key, level), "target": target, "dry_run": True})
            continue

        # ---------- 真实发送 ----------
        sent_ok = False
        for n in usable:
            ch_name = getattr(n, "__class__").__name__
            try:
                ret = n.send(title, body)
            except Exception as exc:
                print("[提醒] 发送失败 %s: %s" % (ch_name, exc))
                continue
            if ret is False:
                reason = ""
                try:
                    reason = n.status_reason()
                except Exception:
                    reason = ""
                print("[提醒] 发送失败 %s: %s" % (ch_name, reason))
                continue
            sent_ok = True

        if sent_ok:
            summary["triggered"].append({"key": "%s:%s" % (base_key, level), "target": target, "dry_run": False})
            # 发送成功后，把已进入区间的所有档位一并记入 sent，避免补发刷屏
            now_ts = int(time.time())
            for t in reached:
                sent["%s:%s" % (base_key, t)] = today_date.isoformat()
            print("[提醒] 已发送 档位=%d天 标题=%s 去重档位=%s" % (level, title, reached))
        else:
            # 发送失败不记 sent，下次重试
            summary["failed"].append("%s:%s" % (base_key, level))
            print("[提醒] 发送失败 档位=%d天 标题=%s 下次重试" % (level, title))

    # ---------- 状态落盘（dry-run 不写） ----------
    if not dry_run:
        try:
            _save_reminder_state(state_path, state)
        except Exception as exc:
            print("[提醒] 状态保存失败: %s" % (exc,))

    return summary


# ===== 历史快照：晨报数据源（白名单字段，保留 90 天） =====
HISTORY_KEEP_DAYS = 90

# 历史快照字段白名单：只取这些字段，ssh/host/密钥等敏感字段永不落盘
_PET_HISTORY_FIELDS = (
    "name",
    "online",
    "load1",
    "memory_used_pct",
    "disk_used_pct",
    "vitality",
    "days_to_expire",
)
_ACCOUNT_HISTORY_FIELDS = ("name", "status", "quota_left")


def _history_date(value):
    """把 'YYYY-MM-DD' / date 归一化为 date，失败返回 None"""
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value.strip()[:10])
    except (ValueError, TypeError):
        return None


def _history_sort_key(row):
    """快照排序键：先按日期，再按 ts"""
    d = _history_date(row.get("date"))
    try:
        ts = float(row.get("ts") or 0)
    except (TypeError, ValueError):
        ts = 0.0
    return (d or date.min, ts)


def _pick_history_fields(item, fields):
    """按白名单提取字段，缺失/非标量统一填 None"""
    src = item if isinstance(item, dict) else {}
    out = {}
    for f in fields:
        v = src.get(f)
        if isinstance(v, bool):
            out[f] = v
        elif isinstance(v, (int, float, str)):
            out[f] = v
        else:
            out[f] = None
    return out


def _build_history_snapshot(base_date, pets, accounts):
    """构造当天快照对象（只含白名单字段）"""
    return {
        "date": base_date.isoformat(),
        "ts": int(time.time()),
        "pets": [_pick_history_fields(p, _PET_HISTORY_FIELDS) for p in (pets or [])],
        "accounts": [_pick_history_fields(a, _ACCOUNT_HISTORY_FIELDS) for a in (accounts or [])],
    }


def _read_history_rows(history_path):
    """逐行读取 JSONL，损坏行/空行直接跳过，文件不存在返回空列表"""
    rows = []
    try:
        with open(history_path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except (ValueError, TypeError):
                    continue
                if isinstance(obj, dict) and _history_date(obj.get("date")) is not None:
                    rows.append(obj)
    except (OSError, IOError):
        return []
    except Exception:
        return []
    return rows


def append_history(history_path, pets, accounts, today=None):
    """把当天快照追加进 history_path，同一天只保留最后一次，清理超期行，返回保留列表（日期升序）"""
    # 日期归一化
    if isinstance(today, date):
        base_date = today
    else:
        base_date = _history_date(today) or date.today()

    try:
        rows = _read_history_rows(history_path)
    except Exception:
        rows = []

    today_iso = base_date.isoformat()

    # 同一天多次运行只保留最后一次：先剔除当天旧行
    rows = [r for r in rows if str(r.get("date"))[:10] != today_iso]

    try:
        snapshot = _build_history_snapshot(base_date, pets, accounts)
    except Exception:
        snapshot = {"date": today_iso, "ts": int(time.time()), "pets": [], "accounts": []}
    rows.append(snapshot)

    # 清理超过保留天数的行
    cutoff_ord = base_date.toordinal() - HISTORY_KEEP_DAYS
    kept = []
    for r in rows:
        d = _history_date(r.get("date"))
        if d is None:
            continue
        if d.toordinal() < cutoff_ord:
            continue
        kept.append(r)
    kept.sort(key=_history_sort_key)

    # 重写文件：先写临时文件再原子替换，任何异常都不抛出
    tmp_path = None
    try:
        tmp_path = "%s.tmp.%d" % (history_path, os.getpid())
        with open(tmp_path, "w", encoding="utf-8") as fh:
            for r in kept:
                fh.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")))
                fh.write("\n")
        os.replace(tmp_path, history_path)
    except Exception:
        try:
            if tmp_path and os.path.exists(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass

    return kept


def load_history(history_path):
    """读取全部快照列表（日期升序），损坏行跳过，不抛异常"""
    try:
        rows = _read_history_rows(history_path)
        rows.sort(key=_history_sort_key)
    except Exception:
        return []
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description="云上生死簿探针与到期提醒")
    parser.add_argument("config", nargs="?", default="config.yaml", help="配置文件路径（默认 config.yaml）")
    parser.add_argument("output", nargs="?", default="data.json", help="输出数据路径（默认 data.json）")
    parser.add_argument("--state-file", default=None, help="提醒去重状态文件路径（默认与输出文件同目录 reminder_state.json）")
    parser.add_argument("--history-file", default=None, help="历史快照文件路径（默认与输出文件同目录 history.jsonl，保留 90 天）")
    parser.add_argument("--dry-run", action="store_true", help="仅打印提醒触发日志，不发送外部请求、不写状态文件")
    parser.add_argument("--reminders-only", action="store_true", help="仅执行到期提醒检查，不进行 SSH 探测")
    args = parser.parse_args(argv)

    cfg = parse_config(args.config)
    state_path = (
        args.state_file
        or os.environ.get("REMINDER_STATE_FILE")
        or (cfg.get("notifications", {}).get("state_file") if isinstance(cfg.get("notifications"), dict) else None)
        or os.path.join(os.path.dirname(os.path.abspath(args.output)), "reminder_state.json")
    )

    if args.reminders_only:
        check_expiry_reminders(cfg, state_path=state_path, dry_run=args.dry_run)
        return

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

    accounts = []
    for acc in cfg.get("accounts", []):
        item = dict(acc)
        if "expire_date" in item:
            item["days_to_expire"] = days_until(item.get("expire_date"))
        accounts.append(item)

    # 历史快照：追加当天（同日只留最后一次），近 14 天随 data.json 给页面做晨报
    history_path = (
        args.history_file
        or os.environ.get("HISTORY_FILE")
        or os.path.join(os.path.dirname(os.path.abspath(args.output)), "history.jsonl")
    )
    history = append_history(history_path, pets, accounts)

    # 只写出展示所需数据，绝不透传 notifications / ssh 等敏感配置
    data = {
        "generated_at": int(time.time()),
        "garden": cfg.get("garden", {}),
        "pets": pets,
        "accounts": accounts,
        "history": history[-14:],
    }
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    online = sum(1 for p in pets if p.get("online"))
    print(f"探针完成：宠物 {len(pets)} 只，在线 {online}，已写 {args.output}")

    check_expiry_reminders(cfg, state_path=state_path, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
