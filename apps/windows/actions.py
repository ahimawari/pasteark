"""Explicit hotkey policy. All detection and masking belongs to PasteArk Core."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
import sys
if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(ROOT.parents[1]/"bindings"/"python"))
from pasteark import engine
selected = engine.DEFAULT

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
    try:
        return engine.process(source,selected,lang="zh",mode="anon")["clean"]
    except Exception as exc:
        raise ValueError("检测失败，请在托盘菜单中重新选择模型。") from exc

def prepare(source):
    result = redact(source)
    if result == source:
        raise ValueError('未识别到敏感项，本次操作已取消。剪贴板仍是之前的内容。')
    return result

def deliver(copy, source, current, write, insert):
    result = prepare(source)
    if not current():
        raise ValueError('焦点或剪贴板已变化，已取消')
    (write if copy else insert)(result)

