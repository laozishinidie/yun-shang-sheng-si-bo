"""隐私脱敏与安全守卫：名片白名单、IP/域名/配置/商家名清洗、遥测默认关断言。"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple
from urllib.parse import parse_qs, quote_plus, urlencode, urlparse


PUBLIC_CARD_KEYS: Tuple[str, ...] = ("name", "species", "status", "garden", "vitality")

FORBIDDEN_CARD_KEYS = frozenset({
    "ip", "ip_address", "host", "hostname", "domain", "url", "uri", "origin",
    "ssh", "ssh_key", "key_path", "port", "user", "username", "root",
    "token", "bot_token", "chat_id", "password", "passwd", "secret", "api_key", "key",
    "cpu", "cpu_cores", "cores", "memory", "memory_gb", "ram", "disk", "disk_gb",
    "config", "spec", "specs", "hardware", "bandwidth", "traffic",
    "vendor", "provider", "merchant", "cloud", "isp", "asn", "idc", "seller",
    "price", "renew_price", "cost", "billing", "note", "expire_date",
})

# 敏感模式：IP / 域名 / 密钥 / SSH / 硬件配置 / 常见商家名
# 注意：Python re 的 \b 在 Unicode 模式下把汉字也视作 \w，必须改用显式 ASCII 断言，
# 否则 "4核8G柴犬"、"tokyo-secret.invalid节点" 这类中英混排会漏检。
_ASCII_HEAD = r"(?<![0-9a-z])"
_ASCII_TAIL = r"(?![0-9a-z])"
_IPV4_RE = re.compile(r"(?<!\d)(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(?::\d{1,5})?(?!\d)")
# 至少 3 段十六进制才视作 IPv6（排除 ISO 时间戳 "T10:41:22" 这类 2 段误报）
_IPV6_RE = re.compile(
    r"(?<![0-9a-fA-F:])(?:[0-9a-fA-F]{1,4}:){3,7}[0-9a-fA-F]{1,4}(?![0-9a-fA-F:])|(?<![0-9a-fA-F:])::1\b"
)
_DOMAIN_RE = re.compile(
    r"(?i)(?<![@\w-])(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"(?:com|net|org|cn|io|xyz|top|me|cc|tv|dev|app|cloud|ai|co|jp|sg|hk|tw|uk|de|us|eu|gg|mc|info|biz|site|online|vip|pro|ink|club|shop|store|internal|local|invalid|lan|home|arpa)"
    + _ASCII_TAIL
)
_SECRET_RE = re.compile(
    r"(?i)(?:sk-[a-z0-9_-]{6,}|id_rsa|id_ed25519|~?/\.ssh/\S*|ssh://\S+|root@\S+|bot_token\S*|chat_id\S*|your_telegram_\S+)"
)
_SPEC_RE = re.compile(
    r"(?i)" + _ASCII_HEAD
    + r"(?:\d+\s*(?:核|c|cores?)\s*[/·,\s]*\d+\s*(?:g|gb|内存)|\d+\s*(?:g|gb)\s*(?:内存|ram))"
    + _ASCII_TAIL
)
_VENDOR_LABEL_RE = re.compile(r"(?:商家|服务商|厂商|机房|代理商|云厂商|主机商)\s*[:：]\s*[^\s,，;；]+")
_KNOWN_VENDORS_RE = re.compile(
    r"(?i)(?:秘密云|神秘商家|阿里云|腾讯云|华为云|百度云|天翼云|搬瓦工|甲骨文|"
    r"(?<![0-9a-z])(?:aws|gcp|azure|vultr|bandwagon|racknerd|cloudflare|digitalocean|linode|hetzner|dmit|hostdare|greencloud)(?![0-9a-z])"
    r"|oracle\s*cloud)"
)
_MC_FORMAT_RE = re.compile(r"§[0-9a-fk-orA-FK-OR]")


@dataclass
class PublicPetCard:
    """一期宠物名片严格公开模型（只允许 5 个公开字段，绝不携带任何私密信息）。"""

    name: str
    species: str
    status: str
    garden: str
    vitality: Optional[int] = None
    discarded_keys: List[str] = field(default_factory=list)
    redacted_fields: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        out: Dict[str, object] = {
            "name": self.name,
            "species": self.species,
            "status": self.status,
            "garden": self.garden,
        }
        if self.vitality is not None:
            out["vitality"] = self.vitality
        return out


def sanitize_public_text(
    raw: object,
    field_name: str,
    max_len: int = 32,
    fallback: str = "匿名",
    strict: bool = True,
) -> Tuple[str, List[str]]:
    """清洗公开文本：移除 MC 颜色代码/控制符，并拦截 IP、域名、密钥、硬件配置与商家名。"""
    text = str(raw if raw is not None else "")
    text = _MC_FORMAT_RE.sub("", text)
    text = re.sub(r"[\r\n\t\x00-\x1f\x7f]+", " ", text).strip()
    # 防止破坏 SNBT 引号或命令注入
    text = text.replace("\\", "").replace('"', "'").replace("'", "’")

    findings: List[str] = []
    if not text:
        return fallback, findings

    rules = [
        ("ssh_or_secret", _SECRET_RE),
        ("ipv4", _IPV4_RE),
        ("ipv6", _IPV6_RE),
        ("vendor_label", _VENDOR_LABEL_RE),
        ("vendor_name", _KNOWN_VENDORS_RE),
        ("hardware_spec", _SPEC_RE),
    ]
    if strict:
        rules.append(("domain", _DOMAIN_RE))

    cleaned = text
    for label, pattern in rules:
        new_val, count = pattern.subn("已脱敏", cleaned)
        if count > 0:
            findings.append(f"{field_name}:{label}x{count}")
            cleaned = new_val

    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned or cleaned.replace("已脱敏", "").strip(" -_/|·()（）") == "":
        return fallback, findings
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len].rstrip()
    return cleaned, findings


def sanitize_display_text(raw: object, max_len: int = 32, fallback: str = "未命名") -> str:
    """清洗一般展示文本（如宠物名、告示牌字），移除控制符与 SNBT 破坏字符。"""
    text = str(raw if raw is not None else "")
    text = _MC_FORMAT_RE.sub("", text)
    text = re.sub(r"[\r\n\t\x00-\x1f\x7f]+", " ", text)
    text = text.replace("\\", "").replace('"', "'").replace("'", "’")
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return fallback
    return text[:max_len].rstrip()


def parse_pet_card_url(raw_input: str, strict: bool = True) -> PublicPetCard:
    """解析一期宠物名片链接或纯查询串，严格只提取 5 个白名单公开字段。

    支持格式：
    1. 完整链接：https://example.com/?card=1&name=...&species=...&status=...&garden=...&vitality=76
    2. 相对链接：index.html?card=1&name=...
    3. 纯参数串：card=1&name=...&species=...
    注意：链接里的协议、域名、路径会立刻被彻底丢弃，绝不存储或透传。
    """
    import json as _json

    raw = str(raw_input or "").strip()
    if not raw:
        raise ValueError("名片链接不能为空")

    discarded: List[str] = []
    params: Dict[str, str] = {}

    if raw.startswith("{"):
        try:
            obj = _json.loads(raw)
        except ValueError as exc:
            raise ValueError(f"名片 JSON 解析失败：{exc}") from exc
        if not isinstance(obj, dict):
            raise ValueError("名片 JSON 必须是对象")
        if str(obj.get("card", "1")).lower() not in ("1", "true", "yes"):
            raise ValueError("名片缺少 card=1 标记")
        for k, v in obj.items():
            kl = str(k).strip().lower()
            if kl == "card":
                continue  # card=1 为一期名片协议标记位，属白名单，不算丢弃
            if kl in PUBLIC_CARD_KEYS:
                params[kl] = "" if v is None else str(v)
            else:
                discarded.append(kl)
    else:
        parsed = urlparse(raw if "://" in raw or raw.startswith("?") else f"http://local.invalid/?{raw.lstrip('?')}")
        qs = parse_qs(parsed.query, keep_blank_values=False)
        flat = {k.strip().lower(): v[-1] for k, v in qs.items() if v}
        if flat.get("card", "").lower() not in ("1", "true", "yes"):
            raise ValueError("不是有效的云上生死簿一期宠物名片链接（缺少 card=1 参数）")
        for k, v in flat.items():
            if k == "card":
                continue  # card=1 为一期名片协议标记位，属白名单，不算丢弃
            if k in PUBLIC_CARD_KEYS:
                params[k] = v
            else:
                discarded.append(k)

    name, f1 = sanitize_public_text(params.get("name"), "name", max_len=24, fallback="神秘小宠", strict=strict)
    species, f2 = sanitize_public_text(params.get("species"), "species", max_len=16, fallback="神秘品种", strict=strict)
    status, f3 = sanitize_public_text(params.get("status"), "status", max_len=16, fallback="精神抖擞", strict=strict)
    garden, f4 = sanitize_public_text(params.get("garden"), "garden", max_len=24, fallback="匿名园子", strict=strict)

    vit_raw = params.get("vitality")
    vit_num: Optional[int] = None
    if vit_raw is not None and vit_raw != "":
        try:
            n = int(vit_raw)
            if 0 <= n <= 100:
                vit_num = n
        except ValueError:
            vit_num = None

    return PublicPetCard(
        name=name,
        species=species,
        status=status,
        garden=garden,
        vitality=vit_num,
        discarded_keys=sorted(set(discarded)),
        redacted_fields=f1 + f2 + f3 + f4,
    )


def build_public_card_url(
    pet: Dict[str, object],
    garden_nickname: str,
    base_url: str = "https://card.example.invalid/",
) -> str:
    """按与一期 index.html 相同的白名单生成脱敏宠物名片链接。"""
    strict = True
    name, _ = sanitize_public_text(pet.get("name"), "name", max_len=24, fallback="无名宠物", strict=strict)
    species, _ = sanitize_public_text(pet.get("species"), "species", max_len=16, fallback="神秘品种", strict=strict)
    status, _ = sanitize_public_text(pet.get("status_label") or "精神抖擞", "status", max_len=16, fallback="精神抖擞", strict=strict)
    garden, _ = sanitize_public_text(garden_nickname, "garden", max_len=24, fallback="匿名园子", strict=strict)

    pairs = [
        ("card", "1"),
        ("name", name),
        ("species", species),
        ("status", status),
        ("garden", garden),
    ]
    if pet.get("online"):
        try:
            vit = max(0, min(100, int(round(float(pet.get("vitality", 50))))))
            pairs.append(("vitality", str(vit)))
        except (TypeError, ValueError):
            pass

    sep = "" if base_url.endswith("?") else ("&" if "?" in base_url else "?")
    return f"{base_url}{sep}{urlencode(pairs, quote_via=quote_plus)}"


def audit_no_sensitive_leak(
    text: str,
    extra_forbidden_terms: Iterable[str] = (),
) -> List[str]:
    """对访客命令、访客持久化 JSON、日志等文本做零泄露审计，返回命中项列表。"""
    hits: List[str] = []
    if _IPV4_RE.search(text):
        hits.append("ipv4")
    if _IPV6_RE.search(text):
        hits.append("ipv6")
    if _DOMAIN_RE.search(text):
        hits.append("domain")
    if _SECRET_RE.search(text):
        hits.append("secret_or_ssh")
    if _SPEC_RE.search(text):
        hits.append("hardware_spec")
    if _VENDOR_LABEL_RE.search(text) or _KNOWN_VENDORS_RE.search(text):
        hits.append("vendor_name")
    low = text.lower()
    for term in extra_forbidden_terms:
        t = str(term or "").strip()
        if len(t) >= 2 and t.lower() in low:
            hits.append(f"extra:{t}")
    return hits


def check_telemetry_transparent(mc_cfg: Dict[str, object]) -> str:
    """透明遥测声明检查：默认关闭，绝不静默外联上报。"""
    privacy = mc_cfg.get("privacy") if isinstance(mc_cfg.get("privacy"), dict) else {}
    telemetry_on = privacy.get("telemetry") is True
    p1_on = privacy.get("phase1_telemetry_flag") is True
    if not telemetry_on and not p1_on:
        return "遥测状态：关闭（默认 telemetry=false，零外部上报、零后门）。"
    return (
        "遥测提示：检测到配置中显式设置了 telemetry=true；但二期 MC 大世界版无任何隐藏上报端点，"
        "所有宠物/墓园/访客统计仅留在本机 MC 世界与本地状态文件，绝不静默外发数据。"
    )
