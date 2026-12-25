---
name: voiceledger
description: >-
  Scientific writing voice preservation, LaTeX/Markdown paper polishing without
  AI slop, Eder function-word Cosine Delta stylometry, Kobak post-2022 excess AI
  vocabulary audit, and deterministic fact-ledger verification. Use whenever
  editing, humanizing, diagnosing, or reviewing academic papers, arXiv preprints,
  rebuttals, or technical drafts so every citation (\cite{}), experimental number,
  unit, and symbol stays 100% locked while matching the author's real voice.
  Never use to evade Turnitin/GPTZero or conceal prohibited AI assistance.
---

# VoiceLedger

Separate scientific prose into four orthogonal, inspectable spaces—**Author Voice**, **Target-Venue Mechanics**, **Homogenization Diagnostics**, and **Deterministic Fact-Ledger Lock**. Never output an uncalibrated "percentage written by AI."

## Route The Request

1. **Draft diagnosis**: profile a `.tex`, `.md`, or `.txt` manuscript (LaTeX equations/tables stripped automatically) for sentence cadence burstiness, Kobak post-2022 excess academic buzzwords, claim-to-evidence grounding, and unfinished placeholders (`[Elaborate.]`, `(?)`).
2. **Author voice alignment**: build an author profile from prior papers (or arXiv IDs via `import_arxiv.py`), compute Eder's function-word Cosine Delta + Leave-One-Document-Out (LODO) self-consistency interval, and measure drift.
3. **Target-venue mechanics**: build a section-matched profile from 5–20 strong papers (`Introduction`, `Method`, `Experiments`) to compare rhetorical structure without copying wording.
4. **Voice Fingerprint Card**: export a shareable standalone HTML/SVG card via `voice_card.py`.
5. **Fact-locked revision loop**: revise prose, then run `verify_revision.py` to enforce zero dropped citations, zero mutated numbers, zero lost symbols, and zero injected AI puffery (`EXIT 1` on any drift).

References: [references/workflows.md](references/workflows.md) · [references/methodology.md](references/methodology.md) · [references/integrity.md](references/integrity.md) · [references/adapters.md](references/adapters.md).

## Zero-Dependency CLI Commands

All core scripts require **Python 3.10+ standard library only**. Set `SKILL_DIR` to this `skills/voiceledger` folder.

```bash
# 1. Build profile directly from arXiv LaTeX e-print tarballs (or use build_profile.py on a folder)
python3 "$SKILL_DIR/scripts/import_arxiv.py" \
  --ids 1706.03762 1512.03385 2005.14165 --kind author --name my-voice \
  --corpus-dir build/my-papers --output author-profile.json

# 2. Diagnose a LaTeX or Markdown manuscript
python3 "$SKILL_DIR/scripts/analyze.py" main.tex \
  --author-profile author-profile.json \
  --target-profile target-profile.json \
  --json report.json --markdown report.md

# 3. Render standalone SVG Voice Fingerprint Card
python3 "$SKILL_DIR/scripts/voice_card.py" report.json \
  --author-profile author-profile.json --output voice-card.html

# 4. Deterministically verify zero citation, number, or symbol drift after editing
python3 "$SKILL_DIR/scripts/verify_revision.py" \
  --before main_before.tex --after main_after.tex \
  --author-profile author-profile.json
```
