"""Optional AstrLink Guard layer (QuantumNous/astrlink-guard, Apache-2.0).

int8 ONNX token classifier (~39 MB) for Chinese+English PII: names,
addresses, accounts, credentials, IPs, URLs — the contextual entities the
regex layer cannot see. Regex stays primary for structured CN entities
(phone/ID/bank/plate, checksum-gated); Guard spans merge in as extras and
lose overlaps to regex. If onnxruntime/tokenizers or the model files are
absent, PasteArk still works regex-only.

Model dir resolution: $PASTEARK_GUARD_DIR, else <project>/models/
astrlink-guard-int8 relative to this package.
"""
from __future__ import annotations

import json
import os
import re

from .redact import Finding

MIN_SPAN_SCORE = 0.8   # model card's recommended minimum span score
_WINDOW = 510          # content tokens per pass (512 incl. specials)
_STRIDE = 382          # 510 - 128 overlap, per astrlink-model.json

_session = None
_tokenizer = None
_id2label: dict[int, str] = {}
_tried = False


def _model_dir() -> str | None:
    env = os.environ.get("PASTEARK_GUARD_DIR")
    candidates = [env] if env else []
    here = os.path.dirname(os.path.abspath(__file__))
    candidates += [
        os.path.join(here, "..", "models", "astrlink-guard-int8"),
        os.path.join(os.getcwd(), "models", "astrlink-guard-int8"),
    ]
    for c in candidates:
        if c and os.path.isfile(os.path.join(c, "model_int8.onnx")):
            return os.path.normpath(c)
    return None


def _load() -> bool:
    global _session, _tokenizer, _id2label, _tried
    if _tried:
        return _session is not None
    _tried = True
    model_dir = _model_dir()
    if model_dir is None:
        return False
    try:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = max(1, (os.cpu_count() or 2) // 2)
        _session = ort.InferenceSession(
            os.path.join(model_dir, "model_int8.onnx"),
            sess_options=opts,
            providers=["CPUExecutionProvider"],
        )
        _tokenizer = Tokenizer.from_file(os.path.join(model_dir, "tokenizer.json"))
        with open(os.path.join(model_dir, "labels.json"), encoding="utf-8") as fh:
            _id2label = {int(k): v for k, v in json.load(fh)["id2label"].items()}
    except Exception:
        _session = None
        _tokenizer = None
    return _session is not None


def guard_available() -> bool:
    return _load()


# Flight designators (CA183, MU5101) are public itinerary data, not PII;
# the model sometimes tags them as addresses. Exact-shape spans are dropped.
_FLIGHT_CODE = re.compile(r"^[A-Z]{2}\d{3,4}[A-Z]?$")


def _is_flight_code(span_text: str) -> bool:
    return bool(_FLIGHT_CODE.match(span_text.strip()))


def _softmax_row(row) -> list[float]:
    import math

    m = max(row)
    exps = [math.exp(float(x) - m) for x in row]
    total = sum(exps)
    return [e / total for e in exps]


def _decode_window(ids, offsets, logits) -> list[Finding]:
    """BIO-decode one window; offsets are char spans into the original text."""
    spans: list[Finding] = []
    cur_label, cur_start, cur_end, cur_scores = None, 0, 0, []

    def flush():
        if cur_label and cur_scores:
            score = sum(cur_scores) / len(cur_scores)
            if score >= MIN_SPAN_SCORE and cur_end > cur_start:
                spans.append(Finding(f"guard:{cur_label}", cur_start, cur_end,
                                     "", source="guard", confidence=score))

    for (_tid, (start, end), row) in zip(ids, offsets, logits):
        if start == end:  # special token
            continue
        probs = _softmax_row(row)
        best = max(range(len(probs)), key=lambda i: probs[i])
        label = _id2label.get(best, "O")
        if label == "O":
            flush()
            cur_label, cur_scores = None, []
            continue
        prefix, _, kind = label.partition("-")
        if prefix == "B" or kind != cur_label:
            flush()
            cur_label, cur_start, cur_scores = kind, start, []
        cur_end = end
        cur_scores.append(probs[best])
    flush()
    return spans


# --- span validation (mirrors validateModelSpan in web/index.html) ---
# A span whose text does not plausibly match its kind is dropped, never
# emitted corrupt: partial IPs, date fragments, plain calendar dates
# without birth context, flight codes, mid-token fragments.
_TRIM_CHARS = " \t\r\n，。；：、,.!?\'\"()[]{}<>《》“”‘’"


def _validate_span(text, label, start, end):
    """Return adjusted (start, end) or None to drop the span."""
    if not (0 <= start < end <= len(text)):
        return None
    while start < end and text[start] in _TRIM_CHARS:
        start += 1
    while end > start and text[end - 1] in _TRIM_CHARS:
        end -= 1
    if end <= start:
        return None
    raw = text[start:end]
    trimmed = raw.strip()
    if not trimmed or not re.search(r"[^\W_]", trimmed, re.UNICODE):
        return None
    if _is_flight_code(trimmed):
        return None
    before = text[start - 1] if start > 0 else ""
    after = text[end] if end < len(text) else ""
    mid_token = (before.isalnum() and raw[0].isascii() and raw[0].isalnum()) or \
        (after.isalnum() and raw[-1].isascii() and raw[-1].isalnum())
    digits = re.sub(r"\D", "", trimmed)
    if label == "ip_address":
        v4 = bool(re.fullmatch(r"(?:\d{1,3}\.){3}\d{1,3}", trimmed)) and \
            all(int(o) <= 255 for o in trimmed.split("."))
        v6 = ":" in trimmed and bool(re.fullmatch(r"[0-9A-Fa-f:]+", trimmed)) \
            and ("::" in trimmed or len(trimmed.split(":")) >= 6)
        return (start, end) if (v4 or v6) and not mid_token else None
    if label == "email":
        ok = bool(re.fullmatch(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
                               trimmed)) and not mid_token
        return (start, end) if ok else None
    if label == "phone":
        ok = 7 <= len(digits) <= 15 and \
            bool(re.fullmatch(r"[+\d][\d\s().-]*", trimmed)) and not mid_token
        return (start, end) if ok else None
    if label == "payment_card":
        ok = 13 <= len(digits) <= 19 and not mid_token
        return (start, end) if ok else None
    if label == "private_date":
        date_shape = re.search(r"\d{4}\s*[-/年]\s*\d{1,2}\s*[-/月]\s*\d{1,2}\s*日?",
                               trimmed) or \
            re.search(r"\d{1,2}[-/]\d{1,2}[-/]\d{2,4}", trimmed)
        if not date_shape:
            return None
        ctx = text[max(0, start - 14):start] + text[end:end + 8]
        if not re.search(r"(?:生日|出生|DOB|date of birth|born)", ctx, re.I):
            return None
        return (start, end)
    if label == "private_person":
        if any(c.isdigit() for c in trimmed) or not (2 <= len(trimmed) <= 40):
            return None
        if trimmed in ("微信", "支付宝", "银行", "中国", "北京", "上海",
                       "先生", "女士", "老师", "客服"):
            return None
        return (start, end)
    if label == "private_address":
        if not (4 <= len(trimmed) <= 120) or trimmed.isdigit():
            return None
        if re.match(r"\d{4}\s*[-/年]", trimmed):
            return None
        return (start, end)
    if label in ("common_secret", "account"):
        if re.search(r"\s", trimmed) or len(trimmed) < 3:
            return None
        s, e = start, end
        while s > 0 and re.match(r"[A-Za-z0-9._~+/-]", text[s - 1]):
            s -= 1
        while e < len(text) and re.match(r"[A-Za-z0-9._~+/-]", text[e]):
            e += 1
        while e < len(text) and text[e] == "=" and e < end + 2:
            e += 1  # base64 padding
        return (s, e)
    return (start, end) if len(trimmed) <= 120 else None


def _propagate_entities(text, findings):
    """Mask every exact repeat of a tagged name/address: the model often
    scores a repeat below threshold (e.g. the second 李四)."""
    out = list(findings)
    for f in findings:
        label = f.kind.split(":", 1)[-1]
        if label not in ("private_person", "private_address"):
            continue
        entity = text[f.start:f.end].strip()
        if len(entity) < (2 if label == "private_person" else 4):
            continue
        at = 0
        while True:
            i = text.find(entity, at)
            if i < 0:
                break
            at = i + 1
            if i == f.start:
                continue
            if entity[0].isascii() and entity[0].isalpha() and i > 0 \
                    and text[i - 1].isascii() and text[i - 1].isalpha():
                continue
            j = i + len(entity)
            if entity[-1].isascii() and entity[-1].isalpha() and j < len(text) \
                    and text[j].isascii() and text[j].isalpha():
                continue
            out.append(Finding(f.kind, i, j, entity, source="guard",
                               confidence=f.confidence))
    return out


def find_guard(text: str) -> list[Finding]:
    if not text.strip() or not _load():
        return []
    try:
        import numpy as np

        enc = _tokenizer.encode(text)
        ids, offsets = enc.ids, enc.offsets
        # tokenizer.json already adds [CLS]/[SEP]; strip specials for windowing
        if offsets and offsets[0] == (0, 0):
            ids, offsets = ids[1:], offsets[1:]
        if offsets and offsets[-1] == (0, 0):
            ids, offsets = ids[:-1], offsets[:-1]
        cls_id = _tokenizer.token_to_id("[CLS]") or 0
        sep_id = _tokenizer.token_to_id("[SEP]") or 0

        found: list[Finding] = []
        starts = list(range(0, max(1, len(ids)), _STRIDE)) or [0]
        for s in starts:
            chunk_ids = ids[s:s + _WINDOW]
            if not chunk_ids:
                break
            chunk_off = offsets[s:s + _WINDOW]
            input_ids = np.array([[cls_id] + chunk_ids + [sep_id]], dtype=np.int64)
            feeds = {
                "input_ids": input_ids,
                "attention_mask": np.ones_like(input_ids),
                "token_type_ids": np.zeros_like(input_ids),
            }
            logits = _session.run(["logits"], feeds)[0][0][1:-1]
            found.extend(_decode_window(chunk_ids, chunk_off, logits))
            if s + _WINDOW >= len(ids):
                break

        # Public URLs are not private; masking them would break normal
        # pasting. Secrets inside URLs are still caught by regex rules.
        # Every span is validated against its kind before it can mask.
        validated = []
        for f in found:
            if f.kind == "guard:url":
                continue
            span = _validate_span(text, f.kind.split(":", 1)[-1],
                                  f.start, f.end)
            if span is None:
                continue
            f.start, f.end = span
            validated.append(f)
        found = _propagate_entities(text, validated)
        # dedupe identical/overlapping spans from window overlap, keep best score
        found.sort(key=lambda f: -f.confidence)
        kept: list[Finding] = []
        for f in found:
            if any(f.start < k.end and k.start < f.end for k in kept):
                continue
            f.text = text[f.start:f.end]
            kept.append(f)
        return sorted(kept, key=lambda f: f.start)
    except Exception:
        return []
