<div align="center">
  <img src="assets/logo.png" alt="VoiceLedger" width="108">
  <h1>VoiceLedger</h1>
  <p>在 AI 辅助改稿中守住个人学术文风，并用确定性代码锁死每一处引用、实验数字与专有符号。</p>
  <p>
    <a href="https://github.com/Sunrich-HT/VoiceLedger/actions/workflows/test.yml"><img alt="Tests" src="https://img.shields.io/github/actions/workflow/status/Sunrich-HT/VoiceLedger/test.yml?label=tests&style=flat-square"></a>
    <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-MIT-4F8A7E?style=flat-square"></a>
    <a href="https://www.python.org/"><img alt="Python" src="https://img.shields.io/badge/python-3.10%2B%20%C2%B7%20零依赖-0D1B2A?style=flat-square"></a>
  </p>
  <p>
    <a href="#为什么需要-voiceledger">概述</a> ·
    <a href="#安装">安装</a> ·
    <a href="#快速上手">快速上手</a> ·
    <a href="#系统架构">系统架构</a> ·
    <a href="#研究边界">研究边界</a> ·
    <a href="README.md">English</a>
  </p>
</div>

---

## 为什么需要 VoiceLedger

> 常见检索场景：*科研论文去 AI 腔（Scientific Humanizer）* · *LaTeX 润色防丢引用* · *个人学术文风指纹（arXiv Stylometry）* · *适配 Claude Code / Codex / Cursor / Gemini CLI / Windsurf / MCP 的学术写作与事实锁工具*。

在顶会审稿中，*“writing style feels like an LLM report（行文像大模型报告）”* 已成为高频直接拒稿诱因。而拿通用工具改论文往往适得其反：

| 稿件 / 工具 | 真实学术段落改写对比 | 结果 |
|---|---|---|
| **原始 LaTeX 稿** | `SparseGate improves CIFAR-100 accuracy by +3.4% over DenseNet~\cite{huang2017,liu2024}, but fails under >80% pruning.` | 作者原声与精确事实 |
| **通用 `humanizer` 提示词** | `Our framework delves into seamless scalability, boosting accuracy by ~3.5% [1] across multifaceted realms.` | **吞掉引用 `liu2024`**、篡改 `+3.4%` → `~3.5%`、丢失 `DenseNet` 与边界条件、注入套话词 |
| **VoiceLedger** | 对齐你本人的 arXiv 文体指纹（**Eder Cosine Δ**），剔除 Post-2022 超额套话词，并运行 **`verify_revision.py`** | **`PASS`**：保留个人学术文风 · **100%** 锁死所有 `\cite{}`、实验数字与符号 |

<p align="center">
  <img src="assets/architecture.png" alt="VoiceLedger 架构示意图" width="92%">
</p>

| 空间 | 回答的问题 | 核心机制 |
|---|---|---|
| **1. 作者文风** | 草稿在多大程度上贴合**我自己过往论文**的文体指纹？ | **Eder 功能词 Cosine Δ** + 留一交叉验证（LODO）自洽区间 |
| **2. 目标机制** | 章节节奏与证据密度是否接近同领域代表作？ | **LaTeX 分节解析器**（自动剥离公式与表格噪声，绝不模仿措辞） |
| **3. 同质化诊断** | 是否存在 Post-2022 报告腔超额词或遗留占位符？ | **Kobak et al. (*Science Advances*, 2025)** 词表 + `[Elaborate.]` / `(?)` 红线扫描 |
| **4. 事实账本** | 改稿后所有引用、实验数字与符号名是否 100% 原样保留？ | 确定性校验器 **`verify_revision.py`**（发生任何漂移立即 `EXIT 1` 拦截） |

---

## 安装

基于 **Python 3.10+ 标准库**，零第三方依赖，未发表手稿 100% 本地运行。

```bash
npx skills add Sunrich-HT/VoiceLedger
```

| 支持的 Agent / 环境 | 一行安装或配置方式 |
|---|---|
| **Claude Code** | `npx skills add Sunrich-HT/VoiceLedger` 或 `/plugin marketplace add Sunrich-HT/VoiceLedger` |
| **Cursor / Windsurf / Cline** | `npx skills add Sunrich-HT/VoiceLedger`（自动识别根目录 `.mcp.json`） |
| **OpenAI Codex** | `npx skills add Sunrich-HT/VoiceLedger --global --agent codex`（`$voiceledger`） |
| **Gemini CLI / Antigravity / Copilot** | `npx skills add Sunrich-HT/VoiceLedger` |
| **任意 MCP 客户端** | `python3 skills/voiceledger/scripts/authorship_mcp.py` |
| **GitHub Actions（LaTeX PR 门禁）** | `uses: Sunrich-HT/VoiceLedger@main` |

---

## 快速上手

```bash
SKILL="skills/voiceledger/scripts"

# 1. 从 arXiv 官方 LaTeX 源码包 30 秒构建个人文风画像
python3 "$SKILL/import_arxiv.py" \
  --ids 1706.03762 1512.03385 2005.14165 \
  --kind author --name my-voice \
  --corpus-dir build/my-corpus --output build/author-profile.json

# 2. 对 LaTeX 或 Markdown 草稿执行四空间诊断
python3 "$SKILL/analyze.py" examples/draft.md \
  --author-profile build/author-profile.json \
  --json build/report.json --markdown build/report.md

# 3. 导出单文件 SVG 科研文风指纹卡
python3 "$SKILL/voice_card.py" build/report.json \
  --author-profile build/author-profile.json --output build/voice-card.html

# 4. 改稿后确定性核验：零丢引用、零数字漂移、零符号丢失
python3 "$SKILL/verify_revision.py" \
  --before draft_v1.tex --after draft_v2.tex \
  --author-profile build/author-profile.json
```

运行离线测试与示例：`make test && make demo`

---

## 系统架构

### 子图 A · 四空间解耦诊断

```mermaid
flowchart TD
    M["论文手稿 (.tex / .md)"] --> C["LaTeX 清洗分节"]
    C --> A["作者 Cosine Δ"]
    C --> T["目标章节节奏"]
    C --> E["超额风格词诊断"]
    C --> H["投稿红线扫描"]
```

### 子图 B · 确定性事实账本门禁

```mermaid
flowchart TD
    D["原稿与改稿"] --> V{"verify_revision.py"}
    V -- "事实与引用完好" --> P["放行通过"]
    V -- "数字或引用漂移" --> B["阻断报错 (Exit 1)"]
```

---

## 研究边界

- **坚持做**：带 LODO 置信带的语料相对比较；将原始检测分数与已校准概率严格隔离；用确定性脚本锁死引用、数字与符号；100% 本地运行保护手稿隐私。
- **明确拒绝**：宣称某篇文档“73% 由 AI 撰写”；从通用文体学反推具体生成模型；针对 Turnitin / GPTZero 做对抗洗稿；模仿目标论文的措辞、公式或实验设计。

## License

MIT。第三方模型、数据集与可选适配器遵循各自许可证。
