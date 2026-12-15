"""Offline span scanner. Never cache source text or entity tables between calls."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
RULES = []
for line in (ROOT / 'rules.txt').read_text(encoding='utf8').splitlines():
    label, pattern = line.split('\t')
    RULES.append((label, re.compile(pattern, re.I)))
WIDTH = str.maketrans({n: n-0xfee0 for n in range(0xff01, 0xff5f)})
DEFAULT = ('Ctrl+Shift+C', 'Ctrl+Shift+V')

def chord(value):
    parts = value.split('+')
    mods = {'Ctrl': 2, 'Shift': 4, 'Alt': 1}
    if (len(parts) not in (3, 4) or len(set(parts)) != len(parts)
            or not set(parts[:-1]) <= mods.keys()
            or not re.fullmatch('[A-Z0-9]', parts[-1])):
        raise ValueError('请使用两个或三个修饰键和一个字母或数字')
    return sum(mods[p] for p in parts[:-1]), ord(parts[-1])

def pair(keys):
    if len(keys) != 2 or chord(keys[0]) == chord(keys[1]):
        raise ValueError('两个快捷键不能相同')
    return tuple(keys)

def redact(source):
    if not source.strip() or len(source) > 32768 or '\0' in source:
        raise ValueError('请使用 1 至 32768 个字符的纯文本')
    view = source.translate(WIDTH)
    spans = []
    for label, pattern in RULES:
        for hit in pattern.finditer(view):
            a,b = hit.span(1)
            if label in ('手机','卡号','证件') and re.search(
                    r'(?:订单号|运单号|订单编号|order id)[ :#]*$',view[max(0,a-18):a],re.I):
                label = '编号'
            spans.append((a,-b,label))
    # Union overlapping matches: dropping the shorter span can leak its tail.
    merged = []
    for a,neg,label in sorted(spans):
        b = -neg
        if merged and a < merged[-1][1]:
            if b > merged[-1][1]:
                merged[-1][1:] = [b,'隐私']
        else:
            merged.append([a,b,label])
    pos, out, labels = 0, [], {}
    for a,b,label in merged:
        table = labels.setdefault(label,{})
        n = table.setdefault(view[a:b],len(table)+1)
        if label == "人物" and n <= 26:
            n = chr(64+n)
        out.extend((source[pos:a],f'[{label}{n}]'))
        pos = b
    return ''.join(out)+source[pos:]

def prepare(source):
    result = redact(source)
    if result == source:
        raise ValueError('未识别到敏感项，已停止。请核对原文。')
    return result

def deliver(copy, source, current, write, insert):
    result = prepare(source)
    if not current():
        raise ValueError('焦点或剪贴板已变化，已取消')
    (write if copy else insert)(result)

