# PasteArk 粘贴方舟

**Copy anything, paste it masked.** PasteArk detects sensitive information in
text and masks it **locally, on your own device**, before you paste it into an
AI chat, a group chat, a support ticket, or anywhere else. No backend, no
account — your text is never uploaded.

**Live demo:** https://ahimawari.github.io/pasteark/

Built for the **Merry Shipmas** hackathon (Open Build track).

## Why

Chat logs, error traces, contracts, delivery notices and support tickets
quietly carry ID numbers, phone numbers, bank cards, license plates, emails,
verification codes and API keys. Deleting them by hand is slow and leaky.
PasteArk scans the text before the paste goes out, so sharing stays one
copy-paste — just a safe one.

## How it works

Two detection layers, both running locally:

1. **Rules engine (instant).** Structured entities with checksum/context
   gating, so look-alikes survive: Chinese ID numbers (GB 11643 check digit),
   bank cards (Luhn), mobile/landline/HK/TW/international phones, license
   plates (incl. new-energy), emails, verification & pickup codes,
   WeChat/QQ handles, passwords / cookies / session IDs / database connection
   strings / sensitive URL parameters (context-gated), IP/MAC addresses, and
   common API-key/token shapes. An 18-digit order number is not masked just
   for looking like an ID number.
2. **Local model (contextual).** [AstrLink Guard](https://huggingface.co/QuantumNous/astrlink-guard)
   by QuantumNous (Apache-2.0), an int8 ONNX token classifier (~39 MB) for
   Chinese + English names, addresses, accounts and other contextual PII that
   rules cannot see. In the web app it runs in your browser via
   onnxruntime-web (WASM); the weights are downloaded from Hugging Face on
   first load (~54 MB total including the runtime) and cached afterwards.
   The weights are intentionally **not** committed to this repo.

### No intermediate-result leak

Detection is a state machine (`idle → detecting → complete / partial /
failed`). The rules result can preview instantly, but **nothing is
auto-copied until every detection layer has finished** — during detection the
UI explicitly says not to paste yet. Auto-copy happens at most once per
completed task, stale tasks never overwrite newer input or a clipboard you
changed in the meantime, and if the model fails to load the app says
detection is limited instead of pretending it is complete.

### Mask modes & manual control

- **Partial** — `13812345678 → 138****5678` (format preserved, stays readable)
- **Full hide** — `13812345678 → [Phone]`
- **AI anonymization** — consistent codes per entity, so relationships
  survive: `张三把李四的电话发给王五` → `[人物A]把[人物B]的电话发给[人物C]`,
  and an AI reply can be restored locally from the session-only mapping.

You stay in control: click a masked span to unmask it or change its type,
select any text to mask it manually, undo/redo, re-detect, toggle auto-copy,
custom sensitive words, per-category toggles, session ignore list, custom
replacement text, one-click clear. The copied text always matches the
preview you confirmed.

## Repository structure

```
index.html            Live demo (GitHub Pages entry, single file)
web/index.html        Same single-file web app (source copy)
pasteark/             Python package: rules, model adapters, CLI, clipboard
  redact.py           Rules engine (Chinese-first, checksum-gated)
  guard_adapter.py    AstrLink Guard layer (optional)
  ark_adapter.py      Patronus Ark layer (optional, English/German)
  clipboard.py        Copy-normally-paste-clean clipboard flow
  cli.py              Command-line interface
tests/                Python tests + web engine/browser tests + case battery
requirements.txt      Optional Python dependencies
SUBMISSION.md         Hackathon submission copy & disclosures
```

## Run it

### Web

Open `index.html` in a browser, or serve the folder with any static server:

```bash
python3 -m http.server 8000   # then open http://localhost:8000
```

First load downloads the model runtime (jsdelivr) and weights (Hugging Face);
after that it works from cache. Your text is processed in the page and never
sent anywhere.

### Python CLI / clipboard

The Python version works rules-only with zero dependencies; the model layers
are optional:

```bash
pip install -r requirements.txt   # optional: AstrLink Guard + Patronus Ark layers

echo "电话 13812345678，邮箱 test@example.com" | python -m pasteark.cli --report
python -m pasteark.cli --clipboard-once  # clean current clipboard once (bind to a hotkey)
python -m pasteark.cli --watch           # copy normally, paste clean (Ctrl+C to stop)
```

Clipboard mode uses system tools (`pbcopy`/`pbpaste`, `wl-clipboard`,
`xclip`/`xsel`, or PowerShell). Originals stay in memory only — never written
to disk, never printed. Flags: `--no-guard`, `--no-ark` skip the optional
model layers. For the Python Guard layer, download the int8 model files from
[QuantumNous/astrlink-guard](https://huggingface.co/QuantumNous/astrlink-guard)
into `models/astrlink-guard-int8/` (or set `$PASTEARK_GUARD_DIR`); without
them PasteArk simply runs rules-only.

### Tests

```bash
python -m pytest tests/ -q        # Python rules + Guard + clipboard
node tests/web/engine.test.mjs    # web detection engine, extracted from index.html
node tests/web/browser.test.mjs   # state machine / clipboard sequencing
                                  # (needs playwright-core + Chromium; skips if absent)
```

All test data is synthetic.

## Privacy & honest limits

- Text is processed locally (browser or your machine). Nothing you paste is
  uploaded, logged, or sent to analytics/error services. Processed text is
  not persisted by default; only non-sensitive UI preferences (language,
  theme) are stored, and settings persistence is opt-in with a warning.
- On first load, jsdelivr and Hugging Face see your IP address and browser —
  not your text. After caching, the web app works offline.
- PasteArk is an assistive tool, not a compliance guarantee. Detection can
  miss things (especially unusual name/address formats) and can over-mask;
  glance at the highlighted result before sharing. Very long texts are
  slower, and beyond roughly 9,000 characters model inference can exceed the
  auto-copy window, in which case you copy manually.

## Licences & attribution

- **AstrLink Guard** model — QuantumNous, Apache-2.0
  (https://huggingface.co/QuantumNous/astrlink-guard), weights fetched at
  runtime, not redistributed here.
- **patronus-ark-core** `==0.1.20` — MIT OR Apache-2.0; optional Python
  English/German layer (the full Ark product is GPL-3.0 and is not used).
- **onnxruntime-web** — MIT. **@huggingface/tokenizers** — Apache-2.0.
  Both loaded from jsdelivr at pinned versions.

## 中文简介

PasteArk（粘贴方舟）：复制任何文字，粘贴前在本机自动脱敏，再粘贴出去。
规则引擎即时识别身份证、手机号、银行卡、车牌、验证码、密钥等结构化信息
（带校验位把关，订单号不误杀）；AstrLink Guard 本地模型（约 39MB int8，
首次从 Hugging Face 下载、之后缓存）在浏览器内补抓人名、地址等上下文隐私。
检测全部完成前绝不自动复制中间结果，原文不上传、不落盘。三种遮盖模式
（部分遮挡 / 完全隐藏 / AI 匿名代号）、手动纠正、自定义敏感词，另有
Python CLI 与"复制即脱敏"剪贴板流程。在线演示：
https://ahimawari.github.io/pasteark/
