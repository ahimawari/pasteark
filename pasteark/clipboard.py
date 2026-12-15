"""PasteArk clipboard flow: copy normally, paste clean.

Two modes, stdlib only, no GUI dependency:

- ``clean_once()``  -- read the clipboard once, replace it with the redacted
  version. Bind this to an OS hotkey (see README) for "copy, hotkey, paste".
- ``ClipboardWatcher`` -- poll the clipboard; whenever new text appears and
  contains sensitive spans, swap in the clean version in place, so the next
  Ctrl+V pastes clean with no extra step. The original is kept in memory
  only (never written to disk, never printed) and can be put back with
  ``restore()`` -- the "paste the original anyway" escape hatch.

Backends shell out to the platform clipboard tool: pbpaste/pbcopy (macOS),
wl-paste/wl-copy (Wayland), xclip or xsel (X11), PowerShell
Get-Clipboard/Set-Clipboard (Windows). Text only; non-text clipboard
content is left untouched.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import time
from typing import Callable, Optional

from .ark_adapter import find_ark
from .guard_adapter import find_guard
from .redact import redact

GetFn = Callable[[], Optional[str]]
SetFn = Callable[[str], bool]


def _run(cmd: list[str], stdin: str | None = None) -> Optional[str]:
    try:
        r = subprocess.run(cmd, input=stdin, capture_output=True,
                           text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def detect_backend() -> tuple[GetFn, SetFn] | None:
    """Return (get, set) for this platform, or None if no tool is present."""
    if sys.platform == "darwin" and shutil.which("pbpaste"):
        return (lambda: _run(["pbpaste"]),
                lambda t: _run(["pbcopy"], t) is not None)
    if sys.platform.startswith("win"):
        ps = shutil.which("powershell") or shutil.which("pwsh")
        if ps:
            return (lambda: _run([ps, "-NoProfile", "-Command",
                                   "Get-Clipboard -Raw"]),
                    lambda t: _run([ps, "-NoProfile", "-Command",
                                    "$input | Set-Clipboard"], t) is not None)
        return None
    if shutil.which("wl-paste") and shutil.which("wl-copy"):
        return (lambda: _run(["wl-paste", "--no-newline"]),
                lambda t: _run(["wl-copy"], t) is not None)
    if shutil.which("xclip"):
        return (lambda: _run(["xclip", "-selection", "clipboard", "-o"]),
                lambda t: _run(["xclip", "-selection", "clipboard", "-i"],
                               t) is not None)
    if shutil.which("xsel"):
        return (lambda: _run(["xsel", "--clipboard", "--output"]),
                lambda t: _run(["xsel", "--clipboard", "--input"],
                               t) is not None)
    return None


def clean_text(text: str, use_ark: bool = True,
               use_guard: bool = True) -> tuple[str, int]:
    """Redact text; return (clean, number of findings)."""
    extra = (find_guard(text) if use_guard else []) + \
        (find_ark(text) if use_ark else [])
    clean, findings = redact(text, extra)
    return clean, len(findings)


def clean_once(get: GetFn, set_: SetFn, use_ark: bool = True,
               use_guard: bool = True) -> int:
    """Clean the current clipboard in place. Returns findings count,
    0 if nothing sensitive (clipboard untouched), -1 if unreadable."""
    text = get()
    if text is None:
        return -1
    if not text:
        return 0
    clean, n = clean_text(text, use_ark, use_guard)
    if n and clean != text:
        set_(clean)
    return n


class ClipboardWatcher:
    """Poll-and-swap watcher. Own writes are recognised and skipped, so a
    cleaned clipboard is never re-processed. Counts only are reported via
    ``on_clean`` -- the original text never leaves memory."""

    def __init__(self, get: GetFn, set_: SetFn, use_ark: bool = True,
                 use_guard: bool = True,
                 on_clean: Callable[[int], None] | None = None):
        self._get, self._set = get, set_
        self._use_ark = use_ark
        self._use_guard = use_guard
        self._on_clean = on_clean or (lambda n: None)
        self._last_seen: Optional[str] = None
        self._own_write: Optional[str] = None
        self._original: Optional[str] = None  # memory only, for restore()

    def poll_once(self) -> int:
        """One poll. Returns findings cleaned this poll (0 = no action)."""
        text = self._get()
        if text is None or text == self._last_seen or text == self._own_write:
            return 0
        self._last_seen = text
        if not text:
            return 0
        clean, n = clean_text(text, self._use_ark, self._use_guard)
        if n and clean != text:
            self._original = text
            if self._set(clean):
                self._own_write = clean
                self._last_seen = clean
                self._on_clean(n)
                return n
        return 0

    def restore(self) -> bool:
        """Put the last original back on the clipboard (explicit opt-in)."""
        if self._original is None:
            return False
        ok = self._set(self._original)
        if ok:
            self._own_write = self._original
            self._last_seen = self._original
            self._original = None
        return ok

    def run(self, interval: float = 0.4) -> None:  # pragma: no cover - loop
        while True:
            self.poll_once()
            time.sleep(interval)
