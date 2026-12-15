"""Optional Patronus Ark layer (patronus-ark-core==0.1.20, MIT OR Apache-2.0).

Verified 2026-12-12 on this machine: Scanner({"categories":[...]}) .scan(text)
returns a dict; result["native"][i]["evidence_spans"] carry
{label, text, score, start_char, end_char}. Ark covers en/de PII + secrets;
Chinese entities are the regex layer's job (Ark 0.1.20 misses CN phone/plate).
If the package is absent, PasteArk still works regex-only.
"""
from __future__ import annotations

from .redact import Finding

_scanner = None
_tried = False


def _get_scanner():
    global _scanner, _tried
    if _tried:
        return _scanner
    _tried = True
    try:
        from patronus_ark_core import Scanner
        _scanner = Scanner({"categories": ["pii", "dlp", "injection"]})
    except Exception:
        _scanner = None
    return _scanner


def ark_available() -> bool:
    return _get_scanner() is not None


def find_ark(text: str) -> list[Finding]:
    scanner = _get_scanner()
    if scanner is None or not text.strip():
        return []
    try:
        result = scanner.scan(text)
    except Exception:
        return []
    out: list[Finding] = []
    for entry in (result or {}).get("native", []) or []:
        for span in entry.get("evidence_spans", []) or []:
            start, end = span.get("start_char"), span.get("end_char")
            if start is None or end is None or not (0 <= start < end <= len(text)):
                continue
            label = str(span.get("label") or entry.get("class_name") or "pii").lower()
            if label == "safe":
                continue
            out.append(Finding(f"ark:{label}", int(start), int(end),
                               text[int(start):int(end)], source="ark",
                               confidence=float(span.get("score") or 1.0)))
    return out
