"""PasteArk CLI: stdin (or args) -> redacted text on stdout. Local only.

  echo "电话 13812345678" | python -m pasteark.cli
  python -m pasteark.cli --report "身份证 110101199003078881"
  python -m pasteark.cli --clipboard-once   # clean clipboard once (hotkey)
  python -m pasteark.cli --watch            # copy normally, paste clean
"""
from __future__ import annotations

import argparse
import json
import sys

from .ark_adapter import ark_available, find_ark
from .guard_adapter import find_guard, guard_available
from .redact import redact


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="pasteark", description="Local clipboard redaction")
    p.add_argument("text", nargs="*", help="text to redact (default: read stdin)")
    p.add_argument("--mode", choices=("partial","anon","full"),default="partial",help="mask mode for stdin or positional text")
    p.add_argument("--report", action="store_true", help="also print a JSON findings report to stderr")
    p.add_argument("--no-ark", action="store_true", help="skip Ark layer")
    p.add_argument("--no-guard", action="store_true", help="skip AstrLink Guard layer")
    p.add_argument("--clipboard-once", action="store_true",
                   help="redact the current clipboard in place, then exit")
    p.add_argument("--watch", action="store_true",
                   help="watch the clipboard and swap in the clean version")
    args = p.parse_args(argv)

    if args.clipboard_once or args.watch:
        if args.mode != "partial":
            p.error("--mode only applies to stdin or positional text")
        from .clipboard import ClipboardWatcher, clean_once, detect_backend
        backend = detect_backend()
        if backend is None:
            print("PasteArk: no clipboard tool found (need pbpaste/pbcopy, "
                  "wl-clipboard, xclip/xsel, or PowerShell)", file=sys.stderr)
            return 2
        get, set_ = backend
        if args.clipboard_once:
            n = clean_once(get, set_, use_ark=not args.no_ark,
                           use_guard=not args.no_guard)
            if n < 0:
                print("PasteArk: clipboard unreadable", file=sys.stderr)
                return 2
            print(f"PasteArk: {n} 处已脱敏，粘贴即干净版" if n
                  else "PasteArk: 未发现敏感信息，剪贴板未改动",
                  file=sys.stderr)
            return 0
        watcher = ClipboardWatcher(
            get, set_, use_ark=not args.no_ark, use_guard=not args.no_guard,
            on_clean=lambda n: print(f"PasteArk: {n} 处已脱敏，Ctrl+V 即干净版",
                                     file=sys.stderr))
        print("PasteArk watching clipboard (Ctrl+C to stop). "
              "Originals stay in memory only.", file=sys.stderr)
        try:
            watcher.run()
        except KeyboardInterrupt:
            pass
        return 0

    text = " ".join(args.text) if args.text else sys.stdin.read()
    extra = ([] if args.no_guard else find_guard(text)) + \
        ([] if args.no_ark else find_ark(text))
    clean, findings = redact(text, extra, mode=args.mode)
    sys.stdout.write(clean if clean.endswith("\n") or not args.text else clean + "\n")
    if args.report:
        print(json.dumps({
            "ark": (not args.no_ark) and ark_available(),
            "guard": (not args.no_guard) and guard_available(),
            "findings": [f.to_dict() for f in findings],
        }, ensure_ascii=False), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
