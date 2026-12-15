"""Phase 2+3 rules: OTP/pickup/password/cookie/conn/urlparam/wechat/IP/secrets.

Shared battery with the web engine (tests/battery_cases.json); model-only
cases (names/addresses) are skipped here and covered by guard/browser tests.
Synthetic data only.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pasteark.redact import redact  # noqa: E402

_CASES = json.load(open(os.path.join(os.path.dirname(__file__),
                                     "battery_cases.json"), encoding="utf-8"))


def kinds(text):
    return [f.kind for f in redact(text)[1]]


def test_shared_battery_regex_layer():
    misses, fps = [], []
    for c in _CASES:
        if c.get("model"):
            continue
        clean, findings = redact(c["text"])
        if c["expect"] == "HIT":
            want = c.get("pyKind") or c.get("kind")
            if clean == c["text"] or (want and want not in
                                      [f.kind for f in findings]):
                misses.append((c["id"], clean))
            for s in c.get("notContain", []):
                assert s not in clean, (c["id"], clean)
        else:
            if clean != c["text"]:
                fps.append((c["id"], clean))
    assert misses == [], misses
    assert fps == [], fps


def test_otp_and_pickup_exact_brief_strings():
    clean, _ = redact("【测试平台】您的登录验证码为 483926，5 分钟内有效")
    assert "483926" not in clean and "验证码为 ****" in clean
    clean, _ = redact("取件码：8-5-1234")
    assert clean == "取件码：*-*-**34"


def test_conn_masks_credentials_keeps_host():
    clean, _ = redact("mysql://root:rootpass123@192.168.1.10:3306/app")
    assert "root" not in clean and "rootpass123" not in clean
    assert clean.startswith("mysql://") and ":3306/app" in clean
    clean, _ = redact(
        "DATABASE_URL=postgres://dbuser:s3cretPass@db.example.com:5432/mydb")
    assert "dbuser" not in clean and "s3cretPass" not in clean
    assert "@db.example.com:5432/mydb" in clean


def test_url_param_masks_value_only():
    clean, _ = redact("https://example.com/reset?token=abc123def456&next=/home")
    assert "abc123def456" not in clean and "next=/home" in clean


def test_password_prose_not_masked():
    for s in ["Your password must be at least 8 characters",
              "密码不能为空，请重新输入"]:
        assert "password" not in kinds(s), s


def test_version_and_host_port_not_masked():
    for s in ["build v1.2.3.4 released", "version 1.31.1 released",
              "https://example.com:8080/@tom 看这个",
              "2026 年 12 月 15 日", "会议 12:30:45 开始"]:
        clean, findings = redact(s)
        assert clean == s, (s, clean)


def test_guard_span_validation_units():
    # Pure functions: run even without onnxruntime/tokenizers installed.
    from pasteark.guard_adapter import _propagate_entities, _validate_span
    from pasteark.redact import Finding
    assert _validate_span("2026 年 12 月 15 日", "private_date", 0, 2) is None
    assert _validate_span("会议 2026年12月15日 举行", "private_date", 3, 13) is None
    assert _validate_span("出生日期 1990年3月7日", "private_date", 5, 14) is not None
    assert _validate_span("mysql://root:x@192.168.1.10/app",
                          "ip_address", 16, 18) is None
    assert _validate_span("航班 CA183 明天", "private_address", 3, 8) is None
    text = "张三把李四的电话发给王五，李四说明天再联系张三。"
    first = [Finding("guard:private_person", 3, 5, "李四", source="guard")]
    propagated = _propagate_entities(text, first)
    assert (13, 15) in [(f.start, f.end) for f in propagated]


def test_url_userinfo_is_not_email():
    # scheme://user@host (no password) must not be mangled by the email rule;
    # a real email still masks.
    s = "postgres://dbuser@db.example.com/app"
    clean, findings = redact(s)
    assert clean == s, (s, clean)
    clean2, _ = redact("邮箱 test@example.com")
    assert "test@example.com" not in clean2
