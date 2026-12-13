# PasteArk 粘贴方舟

复制任何文字，本地脱敏后，再粘贴出去。原文不出设备。
Merry Shipmas（2026-12-12–19）参赛项目，Open build 赛道。

## 为什么

把聊天记录、报错日志、合同片段粘给 AI / 同事 / 群聊之前，里面常混着
身份证、手机号、银行卡、车牌、邮箱、密钥。手动删又慢又漏。
PasteArk 在粘贴前本地扫一遍：**快**（毫秒级、无后端无账号）、
**准**（中文规则 + 校验位双重把关，模型层补英文 PII 与密钥）、
**狠**（默认全遮，不留"可能没事"的口子），且不增加复制粘贴的负担。

## 架构（双层，实测驱动）

- **中文正则层（主力）** `pasteark/redact.py`：身份证（GB 11643 校验位）、
  银行卡（Luhn）、手机号（+86/分隔符）、车牌（含新能源）、邮箱、常见密钥格式。
  格式保留脱敏：`138****5678`、`京A***45`。
- **Patronus Ark 层（可选）** `pasteark/ark_adapter.py`：
  `patronus-ark-core==0.1.20`（MIT OR Apache-2.0），本地规则引擎扫英文/德文
  PII、密钥、注入。2026-12-10/12 实测：英文邮箱毫秒命中，中文手机号/车牌漏报
  ——所以中文靠正则层，Ark 是补强不是主力。没装 Ark 时正则层独立工作。
- **网页演示版** `index.html`：纯静态、零后端，同一套中文规则的 JS 版，
  打开即试，输入不上传。
- **剪贴板流程** `pasteark/clipboard.py`：`--watch` 常驻监听，复制后自动把
  剪贴板换成干净版，Ctrl+V 即干净；`--clipboard-once` 单次清理，绑系统
  快捷键用。原文只留内存（可 restore），不落盘、不打印。跨平台走系统
  剪贴板工具（pbcopy / wl-copy / xclip / PowerShell），零新依赖。
  托盘 GUI 未做——等同行反馈（SUBMISSION.md 问题 3）再定要不要。

## 跑起来

```bash
pip install patronus-ark-core==0.1.20   # 可选，装了多一层英文/密钥检测
echo "电话 13812345678，邮箱 test@example.com" | python -m pasteark.cli --report
python -m pasteark.cli --watch           # 复制即脱敏，Ctrl+V 粘干净版（Ctrl+C 停）
python -m pasteark.cli --clipboard-once  # 单次清理当前剪贴板，可绑系统快捷键
python -m pytest tests/ -q              # 或直接跑 tests/test_*.py
# 网页版：浏览器打开 index.html；上线步骤见 DEPLOY.md
```

快捷键绑法：macOS「快捷指令」/ Automator 服务、Windows AutoHotkey、
Linux 桌面键盘设置里新建一条，命令填
`python -m pasteark.cli --clipboard-once`（工作目录指到本仓库）。

## 排期

- 12/12 骨架 + Ark 接通 + 中文规则 + 网页演示（本版）
- 12/13–14 剪贴板流程（--watch / --clipboard-once 已落地，托盘 GUI 待反馈定）、演示版上线拿同行反馈（Feedback 2/2/1）
- 12/15–16 漏报测试 + 按反馈改版
- 12/17–18 演示视频 + 提交材料；12/19 收尾提交（截止北京时间 12/20 15:59）

## 边界

辅助工具，不是合规背书：脱敏后请肉眼扫一遍高亮再发。
脱敏映射只存本地，绝不上传。
