"""PasteArk CLI: stdin (or args) -> redacted text on stdout. Local only.

  echo "电话 13812345678" | python -m apps.cli
  python -m apps.cli --report "身份证 110101199003078881"
  python -m apps.cli --clipboard-once   # clean clipboard once (hotkey)
  python -m apps.cli --watch            # copy normally, paste clean
"""
from __future__ import annotations

import argparse
import json
import sys

from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"bindings"/"python"))
from pasteark import engine


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="pasteark", description="Local clipboard redaction")
    p.add_argument("text", nargs="*", help="text to redact (default: read stdin)")
    p.add_argument("--lang",choices=("zh","en"),default="zh")
    p.add_argument("--mode", choices=("partial","anon","full"),default="partial",help="mask mode")
    p.add_argument("--report", action="store_true", help="also print a JSON findings report to stderr")
    choices = list(engine.catalog())
    p.add_argument("--model", choices=choices, default=engine.DEFAULT)
    p.add_argument("--no-guard","--rules-only", action="store_true", help="explicitly skip inference")
    p.add_argument("--no-ark", action="store_true", help=argparse.SUPPRESS)
    admin = p.add_mutually_exclusive_group()
    admin.add_argument("--download", action="store_true")
    admin.add_argument("--import-dir", type=Path)
    admin.add_argument("--remove", action="store_true")
    admin.add_argument("--list-models", action="store_true")
    p.add_argument("--clipboard-once", action="store_true",
                   help="redact the current clipboard in place, then exit")
    p.add_argument("--watch", action="store_true",
                   help="watch the clipboard and swap in the clean version")
    args = p.parse_args(argv)

    if args.list_models:
        for key,m in engine.catalog().items():
            installed = all((engine.directory(key)/n).is_file() for n in m["files"])
            print(key,m["name"],"installed" if installed else "not installed")
        return 0
    if args.download or args.import_dir:
        engine.install(args.model,source=args.import_dir)
        return 0
    if args.remove:
        engine.remove(args.model)
        return 0
    key = None if args.no_guard else args.model
    if args.clipboard_once or args.watch:
        from .clipboard import ClipboardWatcher, clean_once, detect_backend
        backend = detect_backend()
        if backend is None:
            print("PasteArk: no clipboard tool found (need pbpaste/pbcopy, "
                  "wl-clipboard, xclip/xsel, or PowerShell)", file=sys.stderr)
            return 2
        get, set_ = backend
        if args.clipboard_once:
            n = clean_once(get, set_, key=key,mode=args.mode,lang=args.lang)
            if n < 0:
                print("PasteArk: clipboard unavailable or changed. Operation cancelled.", file=sys.stderr)
                return 2
            print(f"PasteArk: {n} 处已脱敏，粘贴即干净版" if n
                  else "PasteArk: 未发现敏感信息，剪贴板未改动",
                  file=sys.stderr)
            return 0
        watcher = ClipboardWatcher(
            get, set_, key=key,mode=args.mode,lang=args.lang,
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
    result = engine.process(text,key,mode=args.mode,lang=args.lang)
    clean = result["clean"]
    sys.stdout.write(clean if clean.endswith("\n") or not args.text else clean + "\n")
    if args.report:
        findings = [{k:h.get(k) for k in ("kind","start","end","src")} for h in result["hits"]]
        print(json.dumps({"model":key,"offsets":"utf16","findings":findings}),file=sys.stderr)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        sys.exit("PasteArk stopped. Check dependencies and model files with --list-models. Use --model NAME --download to install.")
