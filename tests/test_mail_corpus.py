"""**MAIL 语料对照** ✓（I01~I20 ✓）。"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List

import pytest

from pboot.mail import (
    CODE_ATTACHMENT_TOO_LARGE,
    CODE_BODY_TOO_LARGE,
    CODE_DUPLICATED,
    CODE_HEADER_INJECTION,
    CODE_INTERNAL,
    CODE_INVALID_ADDRESS,
    CODE_INVALID_CONTENT,
    CODE_INVALID_IDEMPOTENT_KEY,
    CODE_OK,
    CODE_RATE_LIMITED,
    CODE_SMTP_REJECTED,
    CODE_SMTP_UNAVAILABLE,
    CODE_TOO_MANY_ATTACHMENTS,
    CODE_TOO_MANY_RECIPIENTS,
    CONTENT_HTML,
    CONTENT_TEXT,
    DEFAULT_RETRIES,
    MAX_ATTACHMENTS,
    MAX_ATTACHMENT_BYTES,
    MAX_BODY_BYTES,
    MAX_IDEMPOTENT_KEY_LENGTH,
    MAX_RATE_PER_MINUTE,
    MAX_RECIPIENTS,
    MAX_RETRIES,
    MAX_SUBJECT_LENGTH,
    SENSITIVE_KEYS,
    STATUS_FAILED,
    STATUS_SKIPPED,
    STATUS_SUCCESS,
    Attachment,
    Mail,
    Sender,
    batch_status,
    build,
    content_type,
    escape_html,
    is_sensitive_key,
    is_valid_address,
    merged_recipients,
    normalize_retries,
    render_params,
    render_template,
)

CORPUS = os.path.join(os.path.dirname(__file__), "..", "testdata", "mail_corpus.json")


def corpus() -> Dict[str, Any]:
    """读语料 ✓。"""
    with open(CORPUS, "r", encoding="utf-8") as handle:
        return json.load(handle)


def items(section: str) -> List[Dict[str, Any]]:
    """取段落 ✓。"""
    return corpus().get(section, [])


def build_mail(item: Dict[str, Any]) -> Mail:
    """按语料造**邮件** ✓。"""
    mail = Mail(
        from_addr=item.get("from", ""),
        to=list(item.get("to", [])),
        cc=list(item.get("cc", [])),
        bcc=list(item.get("bcc", [])),
        subject=item.get("subject", ""),
        text=item.get("text", ""),
        html=item.get("html", ""),
        idempotent_key=item.get("idempotent_key", ""),
    )
    if "subject_count" in item:
        mail.subject = item["subject_repeat"] * int(item["subject_count"])
    if "text_count" in item:
        mail.text = item["text_repeat"] * int(item["text_count"])
    for _ in range(int(item.get("attachment_count", 0))):
        mail.attachments.append(
            Attachment(filename="a.txt", size=int(item.get("attachment_size", 0)))
        )
    return mail


def valid_mail(item: Dict[str, Any]) -> Mail:
    """造一封**合法邮件** ✓。"""
    return Mail(
        from_addr="a@example.com",
        to=["b@example.com"],
        subject="s",
        text="t",
        idempotent_key=item.get("idempotent_key", ""),
    )


def test_corpus_address() -> None:
    """核对**地址校验** ✓（I02 ✓）。"""
    for item in items("address_cases"):
        assert is_valid_address(item["address"]) == item["expect_valid"], item["id"]


def test_corpus_build() -> None:
    """核对**邮件构建** ✓（I01/I03~I09/I12/I15 ✓）。"""
    for item in items("build_cases"):
        item_id = item["id"]
        mail, code = build(build_mail(item))
        assert code == item["expect_code"], item_id
        if code != CODE_OK:
            continue
        assert mail is not None, item_id
        if "expect_content_type" in item:
            assert content_type(mail) == item["expect_content_type"], item_id
        if "expect_merged" in item:
            assert merged_recipients(mail) == item["expect_merged"], item_id
        if "expect_subject_length" in item:
            assert len(mail.subject) == int(item["expect_subject_length"]), item_id


def test_corpus_template() -> None:
    """核对**模板与转义** ✓（I10/I11 ✓）。"""
    for item in items("template_cases"):
        item_id = item["id"]
        if "template" in item:
            params = {str(k): str(v) for k, v in (item.get("params") or {}).items()}
            assert render_template(item["template"], params) == item["expect"], item_id
            continue
        assert escape_html(item["raw"]) == item["expect"], item_id


def test_corpus_result() -> None:
    """核对**发送结果与错误映射** ✓（I13~I15/I17/I18 ✓）。"""
    for item in items("result_cases"):
        item_id = item["id"]
        sender = Sender(0)
        action = item["action"]
        if action == "build":
            _, code = build(build_mail(item))
            assert code == item["expect_code"], item_id
        elif action == "success":
            result = sender.send(valid_mail(item), lambda mail: "")
            assert result.status == item["expect_status"], item_id
        elif action == "failed":
            result = sender.send(valid_mail(item), lambda mail: "boom")
            assert result.status == item["expect_status"], item_id
        elif action == "duplicated":
            mail = valid_mail(item)
            sender.send(mail, lambda other: "")
            result = sender.send(mail, lambda other: "")
            assert result.status == item["expect_status"], item_id
            assert result.code == item["expect_code"], item_id
        elif action == "smtp_rejected":
            result = sender.send(valid_mail(item), lambda mail: "550 rejected")
            assert result.code == item["expect_code"], item_id
        elif action == "smtp_unavailable":
            result = sender.send(valid_mail(item), lambda mail: "connection refused")
            assert result.code == item["expect_code"], item_id
        elif action == "rate_limited":
            limited = Sender(1)
            limited.send(valid_mail(item), lambda mail: "")
            result = limited.send(valid_mail(item), lambda mail: "")
            assert result.code == item["expect_code"], item_id
        elif action == "batch_partial":
            good = valid_mail(item)
            bad = valid_mail(item)
            results = sender.batch_send(
                [good, bad], lambda mail: "" if mail is good else "boom"
            )
            assert batch_status(results) == item["expect_status"], item_id
            success = sum(1 for r in results if r.status == STATUS_SUCCESS)
            failed = sum(1 for r in results if r.status == STATUS_FAILED)
            assert success == int(item["expect_success_count"]), item_id
            assert failed == int(item["expect_failed_count"]), item_id
        elif action == "batch_all":
            good = valid_mail(item)
            results = sender.batch_send([good, good], lambda mail: "")
            assert batch_status(results) == item["expect_status"], item_id


def test_corpus_render() -> None:
    """核对**敏感信息脱敏** ✓（I19 ✓）。"""
    for item in items("render_cases"):
        params = {str(k): str(v) for k, v in (item.get("params") or {}).items()}
        assert render_params(params) == item["expect_render"], item["id"]


def test_corpus_retry() -> None:
    """核对**重试次数** ✓（I16 ✓）。"""
    for item in items("retry_cases"):
        assert normalize_retries(int(item["retries"])) == int(item["expect_retries"]), item["id"]


def test_corpus_defaults() -> None:
    """核对**默认值与常量** ✓（I03~I07/I15~I17/I19/I20 ✓）。"""
    node = corpus()["defaults_case"]
    assert node["max_recipients"] == MAX_RECIPIENTS, "收件人上限"
    assert node["max_subject_length"] == MAX_SUBJECT_LENGTH, "主题上限"
    assert node["max_body_bytes"] == MAX_BODY_BYTES, "正文上限"
    assert node["max_attachments"] == MAX_ATTACHMENTS, "附件数上限"
    assert node["max_attachment_bytes"] == MAX_ATTACHMENT_BYTES, "附件大小上限"
    assert node["max_idempotent_key_length"] == MAX_IDEMPOTENT_KEY_LENGTH, "幂等键上限"
    assert node["max_retries"] == MAX_RETRIES, "重试上限"
    assert node["max_rate_per_minute"] == MAX_RATE_PER_MINUTE, "频率上限"
    assert node["default_retries"] == DEFAULT_RETRIES, "默认重试数"
    for key in node["sensitive_keys"]:
        assert is_sensitive_key(key), "应判为敏感"
    codes = [
        CODE_INVALID_ADDRESS,
        CODE_INVALID_CONTENT,
        CODE_HEADER_INJECTION,
        CODE_TOO_MANY_RECIPIENTS,
        CODE_TOO_MANY_ATTACHMENTS,
        CODE_ATTACHMENT_TOO_LARGE,
        CODE_BODY_TOO_LARGE,
        CODE_SMTP_REJECTED,
        CODE_SMTP_UNAVAILABLE,
        CODE_DUPLICATED,
        CODE_INTERNAL,
        CODE_INVALID_IDEMPOTENT_KEY,
        CODE_RATE_LIMITED,
    ]
    for code in node["expect_codes"]:
        assert code in codes, "缺错误码"
    statuses = [STATUS_SUCCESS, STATUS_FAILED, STATUS_SKIPPED]
    for status in node["expect_statuses"]:
        assert status in statuses, "缺状态"
    content_types = [CONTENT_TEXT, CONTENT_HTML]
    for content in node["expect_content_types"]:
        assert content in content_types, "缺内容类型"
