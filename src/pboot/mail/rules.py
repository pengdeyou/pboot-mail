"""**纯规则函数** ✓ —— 五语言必须逐字一致 ✓。"""

from __future__ import annotations

from typing import Dict, List

# **统一结果码** ✓（I14/I20 ✓ —— 字符串值跨语言完全一致 ✓）。
CODE_OK = "OK"
CODE_INVALID_ADDRESS = "INVALID_ADDRESS"
CODE_INVALID_CONTENT = "INVALID_CONTENT"
CODE_HEADER_INJECTION = "HEADER_INJECTION"
CODE_TOO_MANY_RECIPIENTS = "TOO_MANY_RECIPIENTS"
CODE_TOO_MANY_ATTACHMENTS = "TOO_MANY_ATTACHMENTS"
CODE_ATTACHMENT_TOO_LARGE = "ATTACHMENT_TOO_LARGE"
CODE_BODY_TOO_LARGE = "BODY_TOO_LARGE"
CODE_SMTP_REJECTED = "SMTP_REJECTED"
CODE_SMTP_UNAVAILABLE = "SMTP_UNAVAILABLE"
CODE_DUPLICATED = "DUPLICATED"
CODE_INVALID_IDEMPOTENT_KEY = "INVALID_IDEMPOTENT_KEY"
CODE_RATE_LIMITED = "RATE_LIMITED"
CODE_INTERNAL = "INTERNAL"

# 各类上限与常量 ✓（I03~I08/I15~I17/I19 ✓）。
MAX_RECIPIENTS = 100
MAX_SUBJECT_LENGTH = 255
MAX_BODY_BYTES = 1048576
MAX_ATTACHMENTS = 10
MAX_ATTACHMENT_BYTES = 10485760
MAX_IDEMPOTENT_KEY_LENGTH = 128
MAX_RETRIES = 5
MAX_RATE_PER_MINUTE = 10000
DEFAULT_RETRIES = 0

STATUS_SUCCESS = "SUCCESS"
STATUS_FAILED = "FAILED"
STATUS_SKIPPED = "SKIPPED"
CONTENT_TEXT = "TEXT"
CONTENT_HTML = "HTML"

# 敏感键集合 ✓（I19 ✓）。
SENSITIVE_KEYS = ("password", "secret", "token", "apikey", "api_key")


def is_sensitive_key(key: str) -> bool:
    """判 **键是否敏感** ✓（I19 ✓）。"""
    if not key:
        return False
    return key.strip().lower() in SENSITIVE_KEYS


def render_params(params: Dict[str, str]) -> str:
    """渲染 **键值对** ✓（I19 ✓ —— 按**名字典序** ✓）。"""
    parts = []
    for key in sorted(params.keys()):
        value = params[key]
        if is_sensitive_key(key):
            value = "***"
        parts.append(key + "=" + value)
    return ", ".join(parts)


def is_valid_address(address: str) -> bool:
    """判 **地址是否合法** ✓（I02 ✓ —— 恰好一个 `@` ✓ —— 域名含点 ✓）。"""
    trimmed = address.strip() if address else ""
    if not trimmed:
        return False
    parts = trimmed.split("@")
    if len(parts) != 2:
        return False
    if not parts[0] or not parts[1]:
        return False
    return "." in parts[1]


def has_injection(value: str) -> bool:
    """判 **是否含换行** ✓（I09 ✓）。"""
    return "\r" in value or "\n" in value


def truncate_subject(subject: str) -> str:
    """截断 **主题** ✓（I04 ✓ —— 按**字符数** ✓）。"""
    if len(subject) <= MAX_SUBJECT_LENGTH:
        return subject
    return subject[:MAX_SUBJECT_LENGTH]


def render_template(template: str, params: Dict[str, str]) -> str:
    """渲染 **模板** ✓（I10 ✓ —— 缺失占位符**原样保留** ✓）。"""
    out = template or ""
    for key, value in (params or {}).items():
        out = out.replace("{" + key + "}", value if value is not None else "")
    return out


def escape_html(raw: str) -> str:
    """转义 **HTML** ✓（I11 ✓ —— **先转义 `&`** ✓）。"""
    out = (raw or "").replace("&", "&amp;")
    out = out.replace("<", "&lt;")
    out = out.replace(">", "&gt;")
    out = out.replace('"', "&quot;")
    out = out.replace("'", "&#39;")
    return out


def normalize_retries(retries: int) -> int:
    """归一 **重试次数** ✓（I16 ✓）。"""
    if retries < 0:
        return 0
    return min(retries, MAX_RETRIES)


def normalize_rate(rate: int) -> int:
    """归一 **频率上限** ✓（I17 ✓ —— 0 表示不限制 ✓）。"""
    if rate < 0:
        return 0
    return min(rate, MAX_RATE_PER_MINUTE)


def normalize_addresses(items: List[str]) -> List[str]:
    """归一 **地址列表** ✓（I01 ✓ —— 去空白 ✓ —— 忽略空项 ✓）。"""
    out: List[str] = []
    for item in items or []:
        trimmed = (item or "").strip()
        if trimmed:
            out.append(trimmed)
    return out


def map_transport_error(message: str) -> str:
    """把 **传输层错误**映射成统一码 ✓（I14 ✓）。"""
    lower = (message or "").lower()
    if "reject" in lower or "550" in lower:
        return CODE_SMTP_REJECTED
    return CODE_SMTP_UNAVAILABLE
