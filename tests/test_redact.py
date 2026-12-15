"""Synthetic cases from pasteark-chinese-test-cases.md (no real personal data)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pasteark.redact import redact  # noqa: E402


def kinds(text):
    return [f.kind for f in redact(text)[1]]


def test_phone_hits():
    for s in ["13812345678", "13900000000", "15012345678", "18612345678",
              "19912345678", "+86 13812345678", "+8613812345678",
              "138-1234-5678", "138 1234 5678", "联系我 13812345678，微信同号"]:
        assert "phone" in kinds(s), s
    clean, _ = redact("联系我 13812345678，微信同号")
    assert clean == "联系我 138****5678，微信同号"


def test_phone_no_false_positive():
    for s in ["12123456789", "1381234567", "138123456789"]:
        assert "phone" not in kinds(s), s


def test_id_card_checksum_gated():
    assert "id_card" in kinds("110101199003078881")
    assert "id_card" in kinds("44030519850615002X")
    assert "id_card" in kinds("110101 19900307 8881")
    assert "id_card" not in kinds("110101199003078880")   # bad check digit
    assert "id_card" not in kinds("123456789012345678")   # order-number lookalike


def test_bank_card_luhn_gated():
    assert "bank_card" in kinds("6222021234567890128")
    assert "bank_card" in kinds("621700001000123459")
    assert "bank_card" in kinds("6222 0212 3456 7890 128")
    assert "bank_card" not in kinds("6222021234567890127")  # Luhn off by one


def test_plate():
    for s in ["京A12345", "沪B67890", "粤C12345", "京AD12345", "沪AF12345",
              "车牌京A12345，停在地库"]:
        assert "plate" in kinds(s), s
    assert "plate" not in kinds("A12345")
    assert "plate" not in kinds("京A1234")


def test_email_and_secret():
    assert "email" in kinds("test@example.com")
    assert "secret" in kinds("key sk-abcdefghijklmnopqrstuvwxyz0123")
    assert "secret" in kinds("AKIAIOSFODNN7EXAMPLE")


def test_us_phone_and_ssn():
    for s in ["+1 415-555-0132", "(415) 555-0132", "415.555.0132",
              "call 415-555-0132 tonight", "+14155550132"]:
        assert "phone_us" in kinds(s), s
    clean, _ = redact("call +1 415-555-0132")
    assert clean == "call ***-***-0132"
    # bare 10-digit run = order number, not a phone
    assert "phone_us" not in kinds("order 4155550132 shipped")
    assert "ssn" in kinds("SSN 123-45-6789")
    clean, _ = redact("SSN 123-45-6789")
    assert clean == "SSN ***-**-6789"
    for s in ["000-45-6789", "666-45-6789", "900-45-6789",
              "123-00-6789", "123-45-0000", "2026-12-13"]:
        assert "ssn" not in kinds(s), s


def test_mixed_paragraph_end_to_end():
    src = ("张三，身份证 110101199003078881，电话 13812345678，"
           "银行卡 6222021234567890128，车牌京A12345，邮箱 test@example.com，"
           "请把材料发我。")
    clean, findings = redact(src)
    assert {f.kind for f in findings} == {"id_card", "phone", "bank_card", "plate", "email"}
    for raw in ["110101199003078881", "13812345678", "6222021234567890128",
                "京A12345", "test@example.com"]:
        assert raw not in clean
    assert clean.startswith("张三，") and clean.endswith("请把材料发我。")


def test_bank_card_separators_and_amex():
    for s in ["6222-0212-3456-7890-128", "4111-1111-1111-1111",
              "3782 822463 10005", "378282246310005"]:
        assert "bank_card" in kinds(s), s
    # Luhn still gates: same shapes, bad check digit
    assert "bank_card" not in kinds("6222-0212-3456-7890-127")
    assert "bank_card" not in kinds("3782 822463 10006")
    assert "bank_card" not in kinds("订单号 2026121312345678")


def test_landline():
    for s in ["座机 010-88888888", "021-12345678", "0755-12345678",
              "(010) 88888888"]:
        assert "landline" in kinds(s), s
    clean, _ = redact("座机 010-88888888")
    assert clean == "座机 010-****8888"
    for s in ["2026-12-13", "房间号 010-8888", "分机 88888888"]:
        assert "landline" not in kinds(s), s


def test_plate_separators_and_case():
    for s in ["京A·12345", "京A-12345", "京A 12345", "京a12345", "沪B·67890"]:
        assert "plate" in kinds(s), s
    assert "plate" not in kinds("型号 苏E123 型")


def test_phone_86_and_dots():
    for s in ["8613812345678", "138.1234.5678"]:
        assert "phone" in kinds(s), s
    assert "phone" not in kinds("价格 138.1234 元")


def test_more_secrets():
    assert "secret" in kinds("key AIza" + "A" * 35)
    assert "secret" in kinds("glpat-1234567890abcdefghij")
    assert "secret" in kinds(
        "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0."
        "dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U")
    assert "secret" not in kinds("version eyJ1.2.3 released")


def test_fullwidth_digits():
    clean, findings = redact("电话 １３８１２３４５６７８")
    assert [f.kind for f in findings] == ["phone"]
    assert clean == "电话 138****5678"


def test_passport():
    for s in ["护照号 E12345678 请查收", "E12345678", "G87654321",
              "passport C79403761", "Passport No. SE1234567"]:
        assert "passport" in kinds(s), s
    clean, _ = redact("护照号 E12345678 请查收")
    assert clean == "护照号 E****5678 请查收"
    # bare lookalikes without a label stay untouched (part/order codes)
    for s in ["型号 C79403761 已发货", "零件 SE1234567", "E1234567", "E123456789"]:
        assert "passport" not in kinds(s), s
