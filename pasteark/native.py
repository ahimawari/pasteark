"""Owned buffers for the Rust core. No request text in arguments or on disk."""
import ctypes as c
import json
import sys
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def library():
    name = {"win32": "pasteark_core.dll", "darwin": "libpasteark_core.dylib"}.get(
        sys.platform, "libpasteark_core.so")
    base = Path(__file__).resolve().parent.parent
    root = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else base / "target" / "release"
    try:
        lib = c.CDLL(str(root / name))
    except OSError as exc:
        raise RuntimeError("PasteArk Core unavailable. Run cargo build --locked --release.") from exc
    lib.pa_run.argtypes = (c.c_char_p, c.c_size_t)
    lib.pa_run.restype = c.c_void_p
    lib.pa_free.argtypes = (c.c_void_p, c.c_size_t)
    lib.pa_free.restype = None
    return lib


def invoke(**payload):
    lib = library()
    buf = json.dumps(payload, ensure_ascii=False).encode()
    if len(buf) > 16_777_216:
        raise ValueError("Input too large")
    ptr = lib.pa_run(buf, len(buf))
    if not ptr:
        raise RuntimeError("No response from PasteArk Core")
    size = int.from_bytes(c.string_at(ptr, 4), "little")
    try:
        result = json.loads(c.string_at(ptr + 4, size))
    finally:
        lib.pa_free(ptr, size + 4)
    if "error" in result:
        raise ValueError(result["error"])
    return result


def restore(text, aliases):
    return invoke(op="restore", text=text, aliases=aliases)

