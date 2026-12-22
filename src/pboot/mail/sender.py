"""**邮件构建与发送** ✓（I01~I20 ✓）。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

from .rules import (
    CODE_ATTACHMENT_TOO_LARGE,
    CODE_BODY_TOO_LARGE,
    CODE_DUPLICATED,
    CODE_HEADER_INJECTION,
    CODE_INVALID_ADDRESS,
    CODE_INVALID_CONTENT,
    CODE_INVALID_IDEMPOTENT_KEY,
    CODE_OK,
    CODE_RATE_LIMITED,
    CODE_TOO_MANY_ATTACHMENTS,
    CODE_TOO_MANY_RECIPIENTS,
    CONTENT_HTML,
    CONTENT_TEXT,
    MAX_ATTACHMENTS,
    MAX_ATTACHMENT_BYTES,
    MAX_BODY_BYTES,
    MAX_IDEMPOTENT_KEY_LENGTH,
    MAX_RECIPIENTS,
    STATUS_FAILED,
    STATUS_SKIPPED,
    STATUS_SUCCESS,
    has_injection,
    is_valid_address,
    map_transport_error,
    normalize_addresses,
    normalize_rate,
    normalize_retries,
    truncate_subject,
)


@dataclass
class Attachment:
    """**附件** ✓（I06/I07 ✓）。"""

    filename: str = ""
    size: int = 0


@dataclass
class Mail:
    """**邮件** ✓（I01 ✓）。"""

    from_addr: str = ""
    to: List[str] = field(default_factory=list)
    cc: List[str] = field(default_factory=list)
    bcc: List[str] = field(default_factory=list)
    reply_to: str = ""
    subject: str = ""
    text: str = ""
    html: str = ""
    attachments: List[Attachment] = field(default_factory=list)
    idempotent_key: str = ""
    retries: int = 0
    params: Dict[str, str] = field(default_factory=dict)


@dataclass
class Result:
    """**发送结果** ✓（I13/I15 ✓）。"""

    status: str = ""
    code: str = ""
    message: str = ""


def build(mail: Mail) -> Tuple[Optional[Mail], str]:
    """校验并**构建邮件** ✓（I01~I09/I12/I15 ✓）。"""
    if len(mail.idempotent_key) > MAX_IDEMPOTENT_KEY_LENGTH:
        return None, CODE_INVALID_IDEMPOTENT_KEY
    if has_injection(mail.subject) or has_injection(mail.from_addr) or has_injection(mail.reply_to):
        return None, CODE_HEADER_INJECTION
    for item in list(mail.to) + list(mail.cc) + list(mail.bcc):
        if has_injection(item):
            return None, CODE_HEADER_INJECTION
    mail.from_addr = mail.from_addr.strip()
    mail.subject = mail.subject.strip()
    mail.reply_to = mail.reply_to.strip()
    mail.to = normalize_addresses(mail.to)
    mail.cc = normalize_addresses(mail.cc)
    mail.bcc = normalize_addresses(mail.bcc)
    if not is_valid_address(mail.from_addr):
        return None, CODE_INVALID_ADDRESS
    for group in (mail.to, mail.cc, mail.bcc):
        if len(group) > MAX_RECIPIENTS:
            return None, CODE_TOO_MANY_RECIPIENTS
        for item in group:
            if not is_valid_address(item):
                return None, CODE_INVALID_ADDRESS
    if not mail.to and not mail.cc and not mail.bcc:
        return None, CODE_INVALID_ADDRESS
    if not mail.text and not mail.html:
        return None, CODE_INVALID_CONTENT
    if len(mail.text.encode("utf-8")) + len(mail.html.encode("utf-8")) > MAX_BODY_BYTES:
        return None, CODE_BODY_TOO_LARGE
    if len(mail.attachments) > MAX_ATTACHMENTS:
        return None, CODE_TOO_MANY_ATTACHMENTS
    for item in mail.attachments:
        if item.size > MAX_ATTACHMENT_BYTES:
            return None, CODE_ATTACHMENT_TOO_LARGE
    mail.subject = truncate_subject(mail.subject)
    mail.retries = normalize_retries(mail.retries)
    return mail, CODE_OK


def content_type(mail: Optional[Mail]) -> str:
    """判 **内容类型** ✓（I08 ✓）。"""
    if mail is not None and mail.html:
        return CONTENT_HTML
    return CONTENT_TEXT


def merged_recipients(mail: Optional[Mail]) -> List[str]:
    """合并 **收件人** ✓（I12 ✓ —— 顺序 to→cc→bcc ✓）。"""
    if mail is None:
        return []
    return list(mail.to) + list(mail.cc) + list(mail.bcc)


class Sender:
    """**发送器** ✓（I13/I15/I17/I18 ✓ —— 核心只管状态判定 ✓）。"""

    def __init__(self, rate_limit: int = 0) -> None:
        self._seen: set[str] = set()
        self._sent_count = 0
        self._rate_limit = normalize_rate(rate_limit)

    def send(
        self,
        mail: Mail,
        transport: Optional[Callable[[Mail], str]] = None,
    ) -> Result:
        """发送 **一封**邮件 ✓（I13/I15/I17 ✓）。"""
        if mail.idempotent_key:
            if mail.idempotent_key in self._seen:
                return Result(status=STATUS_SKIPPED, code=CODE_DUPLICATED, message="幂等命中")
            self._seen.add(mail.idempotent_key)
        if self._rate_limit > 0 and self._sent_count >= self._rate_limit:
            return Result(status=STATUS_FAILED, code=CODE_RATE_LIMITED, message="超出频率限制")
        self._sent_count += 1
        if transport is not None:
            error = transport(mail) or ""
            if error:
                return Result(
                    status=STATUS_FAILED,
                    code=map_transport_error(error),
                    message=error,
                )
        return Result(status=STATUS_SUCCESS, code=CODE_OK)

    def batch_send(
        self,
        mails: List[Mail],
        transport: Optional[Callable[[Mail], str]] = None,
    ) -> List[Result]:
        """批量 **发送** ✓（I18 ✓）。"""
        return [self.send(item, transport) for item in mails]


def batch_status(results: List[Result]) -> str:
    """汇总 **批量状态** ✓（I18 ✓ —— 有失败则 `FAILED` ✓）。"""
    for item in results:
        if item.status == STATUS_FAILED:
            return STATUS_FAILED
    if not results:
        return STATUS_SUCCESS
    for item in results:
        if item.status == STATUS_SKIPPED:
            return STATUS_SKIPPED
    return STATUS_SUCCESS
