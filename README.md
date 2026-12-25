<div align="center">
  <img src="assets/logo.png" alt="VoiceLedger" width="108">
  <h1>VoiceLedger</h1>
  <p>Preserve your personal scientific writing voice and deterministically lock every citation, number, and symbol during AI revision.</p>
  <p>
    <a href="https://github.com/Sunrich-HT/VoiceLedger/actions/workflows/test.yml"><img alt="Tests" src="https://img.shields.io/github/actions/workflow/status/Sunrich-HT/VoiceLedger/test.yml?label=tests&style=flat-square"></a>
    <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-MIT-4F8A7E?style=flat-square"></a>
    <a href="https://www.python.org/"><img alt="Python" src="https://img.shields.io/badge/python-3.10%2B%20%C2%B7%20zero%20deps-0D1B2A?style=flat-square"></a>
  </p>
  <p>
    <a href="#why-voiceledger">Overview</a> ·
    <a href="#install">Install</a> ·
    <a href="#quickstart">Quickstart</a> ·
    <a href="#architecture">Architecture</a> ·
    <a href="#research-boundary">Boundary</a> ·
    <a href="README.zh-CN.md">中文</a>
  </p>
</div>

---

## Why VoiceLedger

> Also searched as: *scientific paper humanizer*, *LaTeX AI writing audit*, *preserve author voice*, *academic prose stylometry*, *fact-preserving paper polish*, *arXiv voice fingerprint for Claude Code, Codex, Cursor, Gemini CLI, Windsurf & MCP*.

In peer review at top ML and science venues, *"the writing style feels like an LLM report"* is now an immediate reject trigger. Yet existing tools break down on real manuscripts:

| Draft / Tool | What happens to a scientific passage | Result |
|---|---|---|
| **Original LaTeX** | `SparseGate improves CIFAR-100 accuracy by +3.4% over DenseNet~\cite{huang2017,liu2024}, but fails under >80% pruning.` | Your voice & exact facts |
| **Generic `humanizer` prompt** | `Our framework delves into seamless scalability, boosting accuracy by ~3.5% [1] across multifaceted realms.` | **Dropped `liu2024`**, mutated `+3.4%` → `~3.5%`, erased `DenseNet` & scope limit, injected AI buzzwords |
| **VoiceLedger** | Aligns cadence to *your* arXiv papers (**Eder Cosine Δ**), strips post-2022 excess style words, and runs **`verify_revision.py`** | **`PASS`**: author voice preserved · **100%** of `\cite{}`, numbers & symbols locked |

<p align="center">
  <img src="assets/architecture.png" alt="VoiceLedger Architecture" width="92%">
</p>

| Space | Question answered | Core mechanism |
|---|---|---|
| **1. Author voice** | How close is this draft to *my own* prior papers? | **Eder's Function-Word Cosine Δ** + Leave-One-Document-Out (LODO) band |
| **2. Target mechanics** | Does its rhythm and evidence density match strong papers in my field? | Section-aware LaTeX/Markdown parser (`Introduction`, `Method`, `Experiments`) |
| **3. Homogenization** | Does it contain post-2022 LLM-report buzzwords or forgotten placeholders? | **Kobak et al. (*Science Advances*, 2025)** excess lexicon + `[Elaborate.]` / `(?)` checks |
| **4. Fact ledger** | Did editing keep every number, citation, and symbol intact? | Deterministic **`verify_revision.py`** diff gate (`EXIT 1` on any drift) |

---

## Install

Runs on **Python 3.10+ standard library only**—zero pip packages, zero API keys, 100% local privacy.

```bash
npx skills add Sunrich-HT/VoiceLedger
```

| Agent / Environment | Install or Setup |
|---|---|
| **Claude Code** | `npx skills add Sunrich-HT/VoiceLedger` or `/plugin marketplace add Sunrich-HT/VoiceLedger` |
| **Cursor / Windsurf / Cline** | `npx skills add Sunrich-HT/VoiceLedger` (auto-loads root `.mcp.json`) |
| **OpenAI Codex** | `npx skills add Sunrich-HT/VoiceLedger --global --agent codex` (`$voiceledger`) |
| **Gemini CLI / Antigravity / Copilot** | `npx skills add Sunrich-HT/VoiceLedger` |
| **Any MCP Client** | `python3 skills/voiceledger/scripts/authorship_mcp.py` |
| **GitHub Actions (LaTeX PR Guard)** | `uses: Sunrich-HT/VoiceLedger@main` |

---

## Quickstart

Build your personal voice profile directly from **arXiv LaTeX e-print tarballs** in 30 seconds, diagnose a draft, export an SVG Voice Card, and verify a revision:

```bash
SKILL="skills/voiceledger/scripts"

# 1. Build your author profile directly from arXiv LaTeX sources
python3 "$SKILL/import_arxiv.py" \
  --ids 1706.03762 1512.03385 2005.14165 \
  --kind author --name my-voice \
  --corpus-dir build/my-corpus --output build/author-profile.json

# 2. Diagnose a LaTeX or Markdown draft across all 4 spaces
python3 "$SKILL/analyze.py" examples/draft.md \
  --author-profile build/author-profile.json \
  --json build/report.json --markdown build/report.md

# 3. Export a standalone SVG Voice Fingerprint Card
python3 "$SKILL/voice_card.py" build/report.json \
  --author-profile build/author-profile.json --output build/voice-card.html

# 4. Deterministically verify zero citation, number, or symbol drift after editing
python3 "$SKILL/verify_revision.py" \
  --before draft_v1.tex --after draft_v2.tex \
  --author-profile build/author-profile.json
```

Offline test and demo suite:

```bash
make test
make demo
```

---

## Architecture

### Pipeline A · Four-Space Diagnosis

Equations, tables, and LaTeX preambles are stripped before computing prose stylometry and excess-vocabulary rates.

```mermaid
flowchart TD
    M["Manuscript (.tex / .md)"] --> C["LaTeX Cleaner"]
    C --> A["Author Cosine Δ"]
    C --> T["Venue Rhythm"]
    C --> E["Excess Lexicon"]
    C --> H["Hygiene Flags"]
```

### Pipeline B · Fact-Locked Revision Gate

Every prose edit is mechanically diffed against the source draft before acceptance.

```mermaid
flowchart TD
    D["Before & After"] --> V{"verify_revision.py"}
    V -- "All Facts Intact" --> P["Pass"]
    V -- "Citation / Number Drift" --> B["Block (Exit 1)"]
```

---

## Modules

| Module | Role | Entrypoint |
|---|---|---|
| **Core Stylometry** | LaTeX cleaning, Eder Cosine Δ, sentence burstiness, Kobak excess lexicon | [`writing_core.py`](skills/voiceledger/scripts/writing_core.py) |
| **4-Space Analyzer** | JSON + Markdown diagnostic reports against author & target corpora | [`analyze.py`](skills/voiceledger/scripts/analyze.py) |
| **arXiv Importer** | 30s profile builder from official arXiv `.tar.gz` LaTeX sources | [`import_arxiv.py`](skills/voiceledger/scripts/import_arxiv.py) |
| **Revision Verifier** | Hard gate blocking dropped citations, number drift, symbol loss & puffery | [`verify_revision.py`](skills/voiceledger/scripts/verify_revision.py) |
| **Voice Card** | Single-file HTML/SVG voice radar & signature trait card | [`voice_card.py`](skills/voiceledger/scripts/voice_card.py) |
| **MCP Server** | Zero-dependency JSON-RPC 2.0 stdio server (`server.json` + `.mcp.json`) | [`authorship_mcp.py`](skills/voiceledger/scripts/authorship_mcp.py) |
| **Optional Adapters** | Heavy GPU embeddings ([LUAR](https://github.com/llnl/luar)) & cross-perplexity ([Binoculars](https://proceedings.mlr.press/v235/hans24a.html)) | [`adapters/`](adapters/) |

---

## Foundations

- **Post-2022 Excess Academic Vocabulary**: [Kobak et al., *Science Advances* 2025](https://github.com/berenslab/llm-excess-vocab) & [Liang et al.](https://arxiv.org/abs/2403.07183).
- **Computational Stylometry**: Burrows' Delta, Eder's Cosine Delta over content-independent function words, and Goh–Barabási sentence burstiness.
- **LLM Idiosyncrasy Taxonomy**: [Chakrabarty et al. (LAMP)](https://arxiv.org/abs/2409.14509).
- **Optional External Adapters**: [LUAR](https://github.com/llnl/luar), [Ghostbuster](https://github.com/vivek3141/ghostbuster), [Binoculars](https://proceedings.mlr.press/v235/hans24a.html), [Fast-DetectGPT](https://github.com/baoguangsheng/fast-detect-gpt), [RAID](https://github.com/liamdugan/raid), and [PAN Voight-Kampff](https://pan.webis.de/clef25/pan25-web/generated-content-analysis.html).

---

## Research boundary

- **Will do**: report corpus-relative similarity with LODO intervals; keep raw detector outputs separate from calibrated probabilities; deterministically verify that citations, numbers, and technical identifiers survive revision unchanged; run 100% locally.
- **Will not do**: claim a document is *"73% written by AI"*; infer a source model from generic stylometry; optimize prose to evade Turnitin, GPTZero, or institutional review; imitate distinctive phrasing or ideas from target papers.

## License

MIT. Third-party models, datasets, and optional adapters follow their respective licenses.
