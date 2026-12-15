"""AstrLink Guard adapter tests; skip gracefully without model/runtime."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pasteark.guard_adapter import find_guard, guard_available  # noqa: E402
from pasteark.redact import redact  # noqa: E402


def _skip():
    return not guard_available()


def test_guard_catches_name_and_address():
    if _skip():
        return
    text = "收件人李小明，地址北京市海淀区中关村大街27号院3号楼502室，麻烦快递放前台。"
    kinds = {f.kind for f in find_guard(text)}
    assert "guard:private_person" in kinds, kinds
    assert "guard:private_address" in kinds, kinds
    clean, _ = redact(text, find_guard(text))
    assert "李小明" not in clean and "中关村大街27号" not in clean


def test_guard_catches_account_and_secret_context():
    if _skip():
        return
    kinds = {f.kind for f in find_guard(
        "My name is Sarah Johnson. Account number AC-88412093.")}
    assert "guard:private_person" in kinds and "guard:account" in kinds, kinds
    kinds = {f.kind for f in find_guard("密码是 hunter2 别告诉别人")}
    assert "guard:common_secret" in kinds, kinds


def test_guard_no_false_positive_on_ordinary_text():
    if _skip():
        return
    for s in ["订单号 2026121312345678 已发货，预计 2026-12-16 送达，金额 1299.00 元。",
              "今天天气不错，我们下午三点在会议室讨论新版本的发布计划。",
              "def calculate_total(items): return sum(i.price for i in items)"]:
        assert find_guard(s) == [], (s, find_guard(s))


def test_guard_keeps_public_urls():
    if _skip():
        return
    text = "日志见 https://github.com/ahimawari/pasteark 请查收"
    assert all(f.kind != "guard:url" for f in find_guard(text))
    clean, _ = redact(text, find_guard(text))
    assert "https://github.com/ahimawari/pasteark" in clean


def test_regex_still_primary_on_overlap():
    if _skip():
        return
    clean, findings = redact("联系我 13812345678，微信同号",
                             find_guard("联系我 13812345678，微信同号"))
    assert clean == "联系我 138****5678，微信同号"
    assert [f.kind for f in findings] == ["phone"]


def test_flight_code_not_pii():
    from pasteark.guard_adapter import _is_flight_code
    for s in ["CA183", "MU5101", "HU7605A"]:
        assert _is_flight_code(s), s
    for s in ["北京市海淀区", "CA1832号楼", "E12345678", "AC-88412093"]:
        assert not _is_flight_code(s), s
