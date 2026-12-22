# PasteArk 粘贴方舟

**Copy anything, paste it masked.** PasteArk detects sensitive information in
text and masks it **locally, on your own device**, before you paste it into an
AI chat, a group chat, a support ticket, or anywhere else. No backend, no
account — your text is never uploaded.

[Web demo](https://ahimawari.github.io/pasteark/) · [Windows x64 preview](https://github.com/ahimawari/pasteark/releases/download/v0.1.0-beta.2/PasteArk-Windows-x64.zip) · [CLI quick start](https://ahimawari.github.io/pasteark/download.html#cli)

Windows 10/11 x64 用户请完整解压 ZIP，然后运行 PasteArk.exe。预览版未签名。[查看发布说明及 SHA-256](https://github.com/ahimawari/pasteark/releases/tag/v0.1.0-beta.2)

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

### One workspace

Paste text to review a masked preview. When typing, choose **Review**.
Choose **Edit source** to change text or mask a selection. Clipboard writes
are explicit. While the model is running, copy is disabled. Rules-only
results require confirmation. A failed scan cannot be copied.

For AI chats choose anonymous codes and copy the result. Open **Restore AI
reply** and paste a reply containing bracketed aliases. The reply is
restored in place. Edit the reply to inspect the original codes. Unmatched
and ambiguous codes stay intact. The last copied mapping belongs to one
draft only. Changing the source, clearing the draft or reloading discards
it. Never share a restored reply without reviewing it.

### Mask modes & manual control

- **Partial** — `13812345678 → 138****5678` (format preserved, stays readable)
- **Full hide** — `13812345678 → [Phone]`
- **AI anonymization** — consistent codes per entity, so relationships
  survive: `张三把李四的电话发给王五` → `[人物A]把[人物B]的电话发给[人物C]`,
  and an AI reply can be restored locally from the session-only mapping.

You stay in control: click a masked span to unmask it or change its type,
select any text to mask it manually, undo/redo, re-detect,
custom sensitive words, per-category toggles, session ignore list, custom
replacement text, one-click clear. The copied text always matches the
preview you confirmed.

## Shared engine

| Directory | Responsibility |
| --- | --- |
| `core/` | Rust rules, model profiles and hashes, BIO or constrained BIOES decoding, span validation, merging, masking and restoration |
| `bindings/wasm/` | Browser tokenizer and ONNX Runtime Web adapter, generated WASM |
| `bindings/python/pasteark/` | Native Rust API and ONNX Runtime adapter shared by Windows and CLI |
| `apps/web/` | Browser UI logic, with the Pages entry and styles in `index.html` |
| `apps/windows/` | [Windows tray preview and build guide](apps/windows/README.md) |
| `apps/cli/` | Command line and explicit clipboard tools |
| `scripts/` | Web build |

Each scan combines the Rust rules with one selected local model. The model manifest pins a revision, SHA-256 hashes, label order and window sizes. Model runtimes submit logits and UTF-16 offsets to Rust. Different tokenizers or numeric runtimes can still disagree on boundaries. Aliases are scoped to the local session.

- **AstrLink Guard INT8** (~39 MB) is the default on all three clients.
- **[OpenAI Privacy Filter Q4](https://huggingface.co/openai/privacy-filter)** (~945 MB including tokenizer) is an optional native download. Its default BIOES transition biases are zero. The binding uses overlapping 512-token windows. Browser loading is disabled because the larger model crashed a test tab. Allow additional RAM for inference.
- Local imports must match a known profile. Arbitrary ONNX graphs and model-supplied scripts are not executed.

## Build and try

Install stable Rust and Python 3.12. From the repository root:

```bash
cargo build --release --locked
python -m pip install -r requirements.txt
python -m apps.cli --download
python -m apps.cli --list-models
echo "电话 13812345678" | python -m apps.cli --mode anon --report
```

Optional native model management:

```bash
python -m apps.cli --model privacy-filter --download
echo "Contact Jane Smith" | python -m apps.cli --model privacy-filter --mode anon
python -m apps.cli --model privacy-filter --remove
python -m apps.cli --model privacy-filter --import-dir /path/to/local/snapshot
```

The CLI requires an installed model unless you explicitly choose `--rules-only`. Reports use UTF-16 offsets. Replace the old `python -m pasteark.cli` entry with `python -m apps.cli`. The previous optional Ark add-on is no longer run by the CLI. Explicit `--clipboard-once` and `--watch` replace clipboard text. The tray does neither automatically.

### Web

Serve the repository with `python -m http.server 8000` and visit http://localhost:8000. Opening the HTML directly cannot load WASM reliably. Rebuild both targets after changing Rust source or profiles. Commit the generated WASM with the source for GitHub Pages.

```bash
cargo build --release --locked
rustup target add wasm32-unknown-unknown
python scripts/package.py
```

## Privacy & honest limits

- Text is processed locally (browser or your machine). Nothing you paste is
  uploaded, logged, or sent to analytics/error services. Processed text is
  not persisted by default; only non-sensitive UI preferences (language,
  theme) are stored, and settings persistence is opt-in with a warning.
- On first load, jsdelivr and Hugging Face see your IP address and browser —
  not your text. Browser caching depends on available space. If the model fails, review the rules-only warning before copying.
- PasteArk is an assistive tool, not a compliance guarantee. Detection can
  miss things (especially unusual name/address formats) and can over-mask;
  glance at the highlighted result before sharing. Long inputs may take longer to process.

## Licences & attribution

- **PasteArk itself** — MIT + NO CLAUDE License (MITNC-1.0,
  `LicenseRef-MITNC-1.0`): MIT-style terms for everyone except Anthropic,
  PBC and its affiliates, personnel acting on its behalf, crawlers, and
  training/evaluation pipelines. See [LICENSE](LICENSE). This is
  source-available, not OSI open source. Third-party components below keep
  their own licences.

- **AstrLink Guard** model — QuantumNous, Apache-2.0
  (https://huggingface.co/QuantumNous/astrlink-guard), weights fetched at
  runtime or Windows build time.
- **OpenAI Privacy Filter** — optional native ONNX Q4 download from the official repository.
- **onnxruntime-web** — MIT. **@huggingface/tokenizers** — Apache-2.0.
  Both loaded from jsdelivr at pinned versions.

## 中文简介

网页、Windows 托盘和 CLI 共用 Rust 规则、模型配置、解码、脱敏与还原逻辑。默认使用 AstrLink Guard。Windows 和 CLI 可按需下载 OpenAI Privacy Filter Q4（含分词器约 945 MB）。模型下载与文本推理分离，文本在本机处理。网页版暂不加载大模型。详情见 [Windows 说明](apps/windows/README.md)。

## Windows releases

Push a version tag such as `v1.2.3` to build, test and publish a Windows ZIP with SHA256SUMS.txt. Tags with a suffix such as `v1.2.3-beta.1` create pre-releases. Running the workflow manually only builds and tests. The public download page pins a verified version. Update its version in apps/web/download.js and the README after verification.
