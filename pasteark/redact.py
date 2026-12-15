"""PasteArk local redaction: regex layer + optional model spans.

Everything runs on-device. No network, no account. Format-preserving masks so
the pasted text stays readable: 138****5678, 京A***45, te***@example.com.

The rules mirror the web engine in web/index.html (same kinds where the
Python names predate them: phone/id_card/bank_card/phone_us). Context-gated
rules (OTP, pickup codes, password=, cookies, connection strings, URL
tokens, WeChat/QQ) require their label so ordinary numbers stay clean.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict


@dataclass
class Finding:
    kind: str          # phone / id_card / otp / conn / guard:<label> / ...
    start: int         # char offset
    end: int
    text: str
    source: str = "regex"   # regex | guard | ark | custom | manual
    confidence: float = 1.0
    prio: int = 0      # merge priority bonus (see _dedupe)

    def to_dict(self):
        d = asdict(self)
        d.pop("text")  # never echo the original in reports
        d.pop("prio", None)
        return d


# ---------- checksum helpers ----------
_ID_WEIGHTS = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
_ID_CHECK = "10X98765432"


def id_card_valid(s: str) -> bool:
    s = s.replace(" ", "").upper()
    if len(s) != 18 or not s[:17].isdigit():
        return False
    y, m, d = int(s[6:10]), int(s[10:12]), int(s[12:14])
    if not (1900 <= y <= 2099 and 1 <= m <= 12 and 1 <= d <= 31):
        return False
    total = sum(int(s[i]) * _ID_WEIGHTS[i] for i in range(17))
    return _ID_CHECK[total % 11] == s[17]


def luhn_valid(s: str) -> bool:
    digits = [int(c) for c in s if c.isdigit()]
    if not (15 <= len(digits) <= 19):  # 15 = Amex
        return False
    total, alt = 0, False
    for d in reversed(digits):
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


# Full-width -> half-width, strictly 1 char -> 1 char (length-preserving,
# so spans stay valid against the original text).
_FULLWIDTH = {}
for _i in range(10):
    _FULLWIDTH[chr(0xFF10 + _i)] = str(_i)
for _i in range(26):
    _FULLWIDTH[chr(0xFF21 + _i)] = chr(ord("A") + _i)
    _FULLWIDTH[chr(0xFF41 + _i)] = chr(ord("a") + _i)
_FULLWIDTH.update({"＋": "+", "：": ":", "＝": "=", "－": "-", "＿": "_",
                   "．": ".", "＠": "@", "／": "/", "？": "?", "＆": "&",
                   "＃": "#", "；": ";", "，": ","})
_TRANSLATE = str.maketrans(_FULLWIDTH)

_PRIO = {"conn": 24, "urlparam": 16, "cookie": 16, "password": 16,
         "secret": 12, "otp": 12, "pickup": 12, "wechat": 8, "qq": 8,
         "account": 8, "id_card": 6, "bank_card": 6, "phone": 6,
         "landline": 6, "phone_us": 6, "intlphone": 6, "plate": 6,
         "passport": 6, "ssn": 6, "email": 0, "ip": 0, "mac": 0}
_PLACEHOLDER = re.compile(
    r"^(?:x+|\*+|your[_-].*|<[^>]*>|\$\{[^}]*\}|\{\{[^}]*\}\}|null|undefined"
    r"|none|true|false|example.*|placeholder|changeme|redacted)$", re.I)


def _is_placeholder(v: str) -> bool:
    return bool(_PLACEHOLDER.match(v)) or bool(re.fullmatch(r"\.+", v))


def find_regex(text: str) -> list[Finding]:
    norm = text.translate(_TRANSLATE)
    out: list[Finding] = []

    def add(kind, start, end):
        if end > start:
            out.append(Finding(kind, start, end, norm[start:end],
                               prio=_PRIO.get(kind, 0)))

    def scan(kind, pattern, gate=None, flags=0):
        for m in re.finditer(pattern, norm, flags):
            if gate is not None and not gate(m.group(), m):
                continue
            add(kind, m.start(), m.end())

    def ctx(kind, pattern, gate=None, flags=0):
        """Capture group 1 is the sensitive value; the label stays."""
        for m in re.finditer(pattern, norm, flags):
            if m.group(1) is None:
                continue
            if gate is not None and not gate(m.group(1), m):
                continue
            add(kind, m.start(1), m.end(1))

    I = re.IGNORECASE
    # --- whole-span structured rules (checksum-gated where possible) ---
    scan("secret", r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
         flags=re.S)
    scan("secret", r"https://hooks\.slack\.com/services/[A-Za-z0-9/_-]{10,}")
    scan("secret", r"https://(?:discord\.com|discordapp\.com)/api/webhooks/\d+/[A-Za-z0-9_-]{10,}")
    scan("id_card", r"(?<!\d)\d{6} ?\d{8} ?\d{3}[\dXx](?!\d)",
         gate=lambda s, m: id_card_valid(s))
    scan("bank_card",
         r"(?<!\d)(?:(?:\d{4}[ -]){3}\d{4}(?:[ -]\d{3})?"
         r"|\d{4}[ -]\d{6}[ -]\d{5}|3[47]\d{13}|\d{16,19})(?!\d)",
         gate=lambda s, m: luhn_valid(s))
    scan("secret",
         r"(?<![A-Za-z0-9_])(?:sk-ant-[A-Za-z0-9_-]{16,}|sk-(?:proj-)?[A-Za-z0-9_-]{16,}"
         r"|hf_[A-Za-z0-9]{20,}|npm_[A-Za-z0-9]{20,}|pypi-[A-Za-z0-9_-]{20,}"
         r"|(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}"
         r"|SG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}"
         r"|(?:AKIA|ASIA)[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{20,}"
         r"|github_pat_[A-Za-z0-9_]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}"
         r"|xapp-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{35}"
         r"|glpat-[A-Za-z0-9_-]{20,}"
         r"|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,})"
         r"(?![A-Za-z0-9_-])")
    scan("wechat", r"(?<![A-Za-z0-9_])wxid_[A-Za-z0-9_-]{4,}")
    scan("email", r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
         gate=lambda s, m: not re.search(
             r"://[^\s/]*$", norm[max(0, m.start() - 64):m.start()]))
    scan("phone", r"(?<!\d)(?:(?:\+?86|0086)[ .-]?)?1[3-9]\d(?:[ .-]?\d{4}){2}(?!\d)")
    scan("landline", r"(?<!\d)(?:\+?86[ -]?)?(?:\(0\d{2,3}\)[ -]?|0\d{2,3}[- ])\d{7,8}(?!\d)")
    scan("ssn", r"(?<!\d)(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}(?!\d)")
    scan("phone_us",
         r"(?<!\d)(?:\+1[ .-]?[2-9]\d{9}"
         r"|(?:\+1[ .-]?)?(?:\([2-9]\d{2}\)[ .-]?|[2-9]\d{2}[ .-])[2-9]\d{2}[ .-]\d{4})(?!\d)")
    # HK / TW / generic international phones
    scan("intlphone", r"(?<!\d)\+852[ .-]?[569]\d{3}[ .-]?\d{4}(?!\d)")
    scan("intlphone", r"(?<!\d)\+886[ .-]?9\d{2}[ .-]?\d{3}[ .-]?\d{3}(?!\d)")
    scan("intlphone", r"(?<!\d)09\d{2}[- ]\d{3}[- ]\d{3}(?!\d)")
    ctx("intlphone", r"(?:香港|Hong Kong|HK)(?:电话|手機|手机|phone|tel)?\s*[:：]?\s*([569]\d{3}[ .-]?\d{4})(?!\d)", flags=I)
    ctx("intlphone", r"(?:台湾|台灣|Taiwan)(?:手机|手機|电话|phone)?\s*[:：]?\s*(09\d{8})(?!\d)", flags=I)

    def _intl_gate(s, m):
        d = re.sub(r"\D", "", s)
        return 8 <= len(d) <= 15 and not re.match(r"(?:86|852|886|1)", d)
    scan("intlphone", r"\+\d{1,3}(?:[ .-]?\(?\d{2,4}\)?)(?:[ .-]\d{3,4}){1,3}(?!\d)",
         gate=_intl_gate)
    scan("plate", r"[京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘晋蒙陕吉闽贵粤青藏川宁琼使领][A-Za-z][·\- ]?[A-Za-z0-9]{5,6}(?![A-Za-z0-9])")
    scan("passport", r"(?<![A-Za-z0-9])[EG]\d{8}(?!\d)")
    ctx("passport",
        r"(?:护照(?:号|号码)?|passport(?:\s*(?:no\.?|number|#))?)"
        r"\s*[:：]?\s*([A-Za-z]{1,2}\d{6,9})(?![A-Za-z0-9])", flags=I)

    # --- IPs / MAC (version numbers guarded) ---
    def _ipv4_gate(s, m):
        octets = s.split(".")
        if not all(int(o) <= 255 and not (len(o) > 1 and o[0] == "0")
                   for o in octets):
            return False
        before = norm[max(0, m.start() - 12):m.start()]
        return not re.search(r"(?:^|[\s(=:])(?:v|ver\.?|version|版本)\s*$",
                             before, re.I)
    scan("ip", r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])", gate=_ipv4_gate)
    scan("ip",
         r"(?<![0-9A-Fa-f:])(?:(?:[0-9A-Fa-f]{1,4}:){7}[0-9A-Fa-f]{1,4}"
         r"|(?:[0-9A-Fa-f]{1,4}:){1,7}:"
         r"|(?:[0-9A-Fa-f]{1,4}:){1,6}:[0-9A-Fa-f]{1,4}"
         r"|(?:[0-9A-Fa-f]{1,4}:){1,5}(?::[0-9A-Fa-f]{1,4}){1,2}"
         r"|(?:[0-9A-Fa-f]{1,4}:){1,4}(?::[0-9A-Fa-f]{1,4}){1,3}"
         r"|(?:[0-9A-Fa-f]{1,4}:){1,3}(?::[0-9A-Fa-f]{1,4}){1,4}"
         r"|(?:[0-9A-Fa-f]{1,4}:){1,2}(?::[0-9A-Fa-f]{1,4}){1,5}"
         r"|[0-9A-Fa-f]{1,4}:(?:(?::[0-9A-Fa-f]{1,4}){1,6})"
         r"|:(?:(?::[0-9A-Fa-f]{1,4}){1,7}|:)"
         r"|fe80:(?::[0-9A-Fa-f]{0,4}){0,4}%[A-Za-z0-9]+)(?![0-9A-Fa-f:])",
         gate=lambda s, m: "::" in s or len(s.split(":")) >= 6)
    scan("mac", r"(?<![0-9A-Fa-f])(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f])",
         gate=lambda s, m: bool(re.search(r"[A-Fa-f]", s)))

    # --- connection strings: mask user:pass, keep scheme/host visible ---
    for m in re.finditer(
            r"(?<![A-Za-z0-9_])(?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?"
            r"|redis|rediss|amqp|mssql|sqlserver|oracle|cockroachdb)"
            r"://([^\s/@:]+):([^\s/@]+)@", norm, I):
        add("conn", m.start(1), m.end(2))
    ctx("conn", r"(?<![A-Za-z0-9_])(?:redis|rediss|amqp)://:([^\s/@]+)@", flags=I)
    for m in re.finditer(r"(?<![A-Za-z0-9_])(?:https?|ftp)://([^\s/@:]+):([^\s/@]+)@",
                         norm, I):
        if m.group(2).isdigit():
            continue  # host:port/@path lookalike
        if "." in m.group(1) and not re.search(r"[@%]", m.group(1)) \
                and len(m.group(2)) < 4:
            continue
        add("conn", m.start(1), m.end(2))

    # --- URL sensitive query/fragment params: mask value only ---
    ctx("urlparam",
        r"[?&#](?:token|access_token|refresh_token|id_token|api_key|apikey"
        r"|api-key|secret|password|passwd|pwd|auth|signature|sig|session"
        r"|session_id|sessionid)=([^&#\s\"'<>]+)",
        gate=lambda v, m: len(v) >= 3 and not _is_placeholder(v), flags=I)

    # --- Authorization / Bearer ---
    ctx("secret",
        r"(?<![A-Za-z0-9_])Authorization\s*:\s*(?:Bearer|Basic|Token)\s+"
        r"([A-Za-z0-9._~+/=-]{8,})",
        gate=lambda v, m: not _is_placeholder(v), flags=I)
    ctx("secret", r"(?<![A-Za-z0-9_])Bearer\s+([A-Za-z0-9._~+/=-]{10,})",
        gate=lambda v, m: not _is_placeholder(v))

    # --- Cookie / session ---
    for m in re.finditer(r"(?<![A-Za-z0-9_])(Set-Cookie|Cookie)\s*:\s*([^\n\r]+)",
                         norm, I):
        base, header = m.start(2), m.group(2)
        pairs = list(re.finditer(r"([A-Za-z0-9_.-]+)=([^;\s]*)", header))
        for i, p in enumerate(pairs):
            name, value = p.group(1), p.group(2)
            if not value or _is_placeholder(value):
                continue
            sensitive = bool(re.search(
                r"(?:session|sid|auth|token|jwt|csrf|remember|login|secret|credential)",
                name, re.I))
            first_of_set = (m.group(1).lower() == "set-cookie" and i == 0
                            and len(value) >= 8)
            if not sensitive and not first_of_set and len(pairs) > 1:
                continue
            if not sensitive and not first_of_set and len(value) < 12:
                continue
            at = base + p.start() + len(p.group()) - len(value)
            add("cookie", at, at + len(value))
    ctx("cookie",
        r"(?<![A-Za-z0-9_])(?:session_id|sessionid|sessionId|connect\.sid"
        r"|PHPSESSID|JSESSIONID|sid)\s*[:=]\s*[\"']?([A-Za-z0-9._~%+/=-]{6,})",
        gate=lambda v, m: not _is_placeholder(v))

    # --- password / secret / account context ---
    pw_stop = re.compile(
        r"^(?:(?:must|should|is|the|a|an|required|reset|change|changed|field"
        r"|policy|expired|incorrect|wrong|empty)(?![A-Za-z])"
        r"|不能为空|错误|已重置|已过期|不正确|为空|太短|太长)", re.I)

    def _pw_gate(v, m):
        return not _is_placeholder(v) and not pw_stop.match(v)
    ctx("password", r"(?:password|passwd|pwd|密码|口令)[\"']?\s*[:=]\s*[\"']([^\s\"']{3,})[\"']",
        gate=_pw_gate, flags=I)
    ctx("password", r"(?:password|passwd|pwd|密码|口令)[\"']?\s*[:=]\s*((?:[^\s\"',;，。；}\]&]|&(?![A-Za-z0-9_.-]+=)){3,})",
        gate=_pw_gate, flags=I)
    ctx("password", r"(?:密码|口令)(?:是|为)\s*[:：]?\s*([^\s，。；,;]{3,})", gate=_pw_gate)
    ctx("password", r"(?<![A-Za-z0-9_])(?:password|passwd|pwd)\s+is\s+[\"']?([^\s\"',;]{3,})",
        gate=_pw_gate, flags=I)
    ctx("password", r"(?:登录密码|登陆密码|密码|口令)\s+([A-Za-z0-9][A-Za-z0-9._~!@#$%^&*+-]{3,})",
        gate=lambda v, m: _pw_gate(v, m) and any(c.isdigit() for c in v))
    ctx("secret",
        r"(?<![A-Za-z0-9_])(?:[A-Za-z0-9]+[_-])*(?:api[_-]?key|apikey"
        r"|access[_-]?token|refresh[_-]?token|auth[_-]?token|id[_-]?token"
        r"|client[_-]?secret|secret[_-]?access[_-]?key|secret[_-]?key"
        r"|access[_-]?key|private[_-]?key|secret|token)"
        r"[\"']?\s*[:=]\s*[\"']?([A-Za-z0-9._~+/=-]{8,})",
        gate=lambda v, m: not _is_placeholder(v) and not v.isdigit(), flags=I)
    ctx("account",
        r"(?:(?<![A-Za-z0-9_])(?:username|user_name|account|user)|账号|帐号)"
        r"\s*[:=]\s*[\"']?([A-Za-z0-9._@-]{3,})",
        gate=lambda v, m: not _is_placeholder(v)
        and v.lower() not in ("true", "false", "null", "none"), flags=I)

    # --- OTP / verification codes (context-gated) ---
    otp_label = (r"(?:验证码|校验码|动态码|短信码|一次性密码|verification code"
                 r"|verify code|security code|confirmation code|login code"
                 r"|authentication code|auth code|one[- ]time (?:code|password)"
                 r"|passcode|OTP)")

    def _otp_gate(v, m):
        d = re.sub(r"\D", "", v)
        if re.fullmatch(r"\d[\d -]*\d|\d+", v):
            return 4 <= len(d) <= 8
        return (any(c.isalpha() for c in v) and any(c.isdigit() for c in v)
                and 4 <= len(v) <= 8)
    ctx("otp",
        otp_label + r"\s*(?:是|为|is|:|=)?\s*[:：]?\s*"
        r"(\d(?:[ -]?\d){3,7}|[A-Za-z0-9]{4,8})(?![A-Za-z0-9])",
        gate=_otp_gate, flags=I)
    ctx("otp", r"(?:your code is|code is)\s*[:：]?\s*(\d(?:[ -]?\d){3,7})(?!\d)",
        gate=_otp_gate, flags=I)
    ctx("otp", r"(?<![\dA-Za-z])(\d{4,8})\s*(?:是|为)?\s*(?:您的|你的)?\s*(?:验证码|校验码|动态码)",
        gate=_otp_gate)
    ctx("otp", r"(?<![\dA-Za-z])(\d{4,8})\s+is your\s+(?:verification code|security code|one[- ]time code)",
        gate=_otp_gate, flags=I)

    # --- pickup codes ---
    ctx("pickup",
        r"(?:取件码|取货码|提货码|自提码|快递码|驿站码)\s*(?:是|为|:|=)?\s*[:：]?\s*"
        r"([A-Za-z0-9]+(?:-[A-Za-z0-9]+){0,3})(?![A-Za-z0-9-])",
        gate=lambda v, m: any(c.isdigit() for c in v)
        and len(v.replace("-", "")) >= 4)

    # --- WeChat / QQ ---
    ctx("wechat",
        r"(?:微信号|WeChat\s*ID|wx号)\s*(?:是|为|:|=)?\s*[:：]?\s*"
        r"([A-Za-z0-9][A-Za-z0-9_-]{4,19})(?![A-Za-z0-9_-])",
        gate=lambda v, m: not _is_placeholder(v), flags=I)
    ctx("wechat",
        r"(?:微信|WeChat)\s*(?:是|为|:|=)\s*[:：]?\s*"
        r"([A-Za-z][A-Za-z0-9_-]{5,19})(?![A-Za-z0-9_-])",
        gate=lambda v, m: bool(re.search(r"[\d_]", v))
        and not _is_placeholder(v), flags=I)
    ctx("wechat",
        r"(?:加(?:我)?微信|微信加我)\s*[:：]?\s*([A-Za-z][A-Za-z0-9_-]{5,19})(?![A-Za-z0-9_-])",
        gate=lambda v, m: bool(re.search(r"[\d_]", v)))
    ctx("qq", r"(?:QQ号|QQ|qq)\s*(?:是|为|:|=)?\s*[:：]?\s*(\d{5,12})(?!\d)")

    return _dedupe(out)


_SRC_RANK = {"manual": 0, "custom": 1, "regex": 2, "guard": 3, "ark": 3}


def _dedupe(findings: list[Finding]) -> list[Finding]:
    """Overlap resolution by score = span length + rule priority: a
    containing span normally wins (model address over a phone inside it),
    but a high-priority context span beats a longer generic one crossing
    its boundary (conn user:pass vs the email-shaped pass@host)."""
    ordered = sorted(findings, key=lambda f: (
        0 if f.source == "manual" else 1,
        -((f.end - f.start) + f.prio),
        _SRC_RANK.get(f.source, 9),
        f.start))
    kept: list[Finding] = []
    for f in ordered:
        if any(f.start < k.end and k.start < f.end for k in kept):
            continue
        kept.append(f)
    return sorted(kept, key=lambda f: f.start)


_LABELS_ZH = {
    "person": "人名", "address": "地址", "date": "出生日期", "account": "账号",
    "secret": "密钥", "password": "密码", "cookie": "Cookie/会话",
    "conn": "连接凭据", "urlparam": "链接令牌", "otp": "验证码",
    "pickup": "取件码", "custom": "自定义", "manual": "手动标记",
    "private_person": "人名", "private_address": "地址",
    "private_date": "出生日期", "common_secret": "密钥",
    "email": "邮箱", "phone": "电话", "payment_card": "银行卡",
    "ip_address": "IP", "url": "链接",
}


def mask(f: Finding) -> str:
    t = f.text
    kind = f.kind
    digits = re.sub(r"\D", "", t)
    if kind == "phone":
        core = digits[-11:]
        return core[:3] + "****" + core[-4:]
    if kind == "landline":
        m = re.match(r"\(?(0\d{2,3})\)?", t)
        return (m.group(1) if m else "0**") + "-****" + digits[-4:]
    if kind in ("phone_us", "guard:phone"):
        return "***-***-" + digits[-4:]
    if kind == "intlphone":
        m = re.match(r"\+\d{1,3}", t)
        return ((m.group() + " ") if m else "") + "****" + digits[-4:]
    if kind == "ssn":
        return "***-**-" + digits[-4:]
    if kind == "id_card":
        s = t.replace(" ", "")
        return s[:6] + "********" + s[-4:]
    if kind in ("bank_card", "guard:payment_card"):
        return digits[:4] + " **** **** " + digits[-4:]
    if kind == "plate":
        return t[:2] + "***" + t[-2:]
    if kind == "passport":
        return t[:1] + "****" + t[-4:]
    if kind in ("email", "guard:email"):
        local, _, domain = t.partition("@")
        if not domain:
            return "[邮箱 已脱敏]"
        return (local[:2] + "***@" + domain) if len(local) > 2 else "***@" + domain
    if kind == "otp":
        return "****"
    if kind == "pickup":
        total = len(re.findall(r"[A-Za-z0-9]", t))
        seen = [0]

        def _rep(m):
            seen[0] += 1
            return m.group() if seen[0] > total - 2 else "*"
        return re.sub(r"[A-Za-z0-9]", _rep, t)
    if kind == "wechat":
        return t[:2] + "***" + t[-2:] if len(t) > 5 else "[微信号 已脱敏]"
    if kind == "qq":
        return "***" + digits[-3:]
    if kind in ("ip", "guard:ip_address"):
        if re.fullmatch(r"(?:\d{1,3}\.){3}\d{1,3}", t):
            o = t.split(".")
            return o[0] + "." + o[1] + ".*.*"
        return t.split(":")[0] + ":****"
    if kind == "mac":
        return t[:5] + ":**:**:**"
    # secret / password / cookie / conn / urlparam / model spans:
    # full mask, keep only the kind visible
    label = _LABELS_ZH.get(kind.split(":", 1)[-1])
    if label is None:
        label = kind.split(":", 1)[-1].replace("private_", "").upper()
    return f"[{label} 已脱敏]"


def redact(text: str, extra_findings: list[Finding] | None = None) -> tuple[str, list[Finding]]:
    findings = _dedupe(find_regex(text) + list(extra_findings or []))
    if not findings:
        return text, []
    parts, pos = [], 0
    for f in findings:
        parts.append(text[pos:f.start])
        parts.append(mask(f))
        pos = f.end
    parts.append(text[pos:])
    return "".join(parts), findings
