#!/usr/bin/env python3
"""Deterministic Fact-Ledger & Voice-Preservation Verifier for Scientific Revisions.

Solves the core failure mode of generic 'humanizer' tools on peer-reviewed manuscripts:
rewriting prose while silently dropping citations, mutating numerical values/units,
renaming technical identifiers, weakening supported claims into hedges, or injecting
post-2022 LLM-excess vocabulary.

Usage:
  python verify_revision.py --before draft.tex --after revised.tex \
      [--author-profile author-profile.json] [--max-expansion 0.08] \
      [--allow-claim-reframe] [--json diff-report.json] [--markdown diff-report.md]

Exit codes:
  0 = All fact-preservation and hygiene invariants passed
  1 = Fact-ledger or anti-homogenization invariant violated
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from writing_core import analyze_text, compare_profile, load_json


def extract_citations(raw: str) -> set[str]:
    keys: set[str] = set()
    # LaTeX \cite{a,b}
    for m in re.finditer(r"\\cite\w*(?:\[[^\]]*\])*\{([^}]+)\}", raw):
        for k in m.group(1).split(","):
            if k.strip():
                keys.add(k.strip())
    # Bracketed numeric [1], [1, 2], [3-5]
    for m in re.finditer(r"\[(\d+(?:\s*[,–\-]\s*\d+)*)\]", raw):
        for part in re.split(r"[,]", m.group(1)):
            if part.strip():
                keys.add(f"[{part.strip()}]")
    # Author-year (Smith et al., 2024)
    for m in re.finditer(r"\(([A-Z][A-Za-z\-]+(?:\s+et\s+al\.)?,?\s*(?:19|20)\d{2}[a-z]?)\)", raw):
        keys.add(re.sub(r"\s+", " ", m.group(1).strip()))
    return keys


def extract_numbers(raw: str) -> Counter[str]:
    # Strip LaTeX comments first
    s = re.sub(r"(?<!\\)%[^\n]*", "", raw)
    # Remove citation brackets/keys so [1] isn't counted as an experimental metric
    s = re.sub(r"\\cite\w*(?:\[[^\]]*\])*\{[^}]+\}", " ", s)
    s = re.sub(r"\[\d+(?:\s*[,–\-]\s*\d+)*\]", " ", s)
    # Remove section headers like "# 1. Introduction" or "Section 3.2"
    s = re.sub(r"(?i)\b(?:section|sec\.|figure|fig\.|table|tab\.|equation|eq\.|algorithm|appendix)\s+\d+(?:\.\d+)*", " ", s)
    nums = re.findall(r"(?<![A-Za-z0-9_])[+\-]?\d+(?:\.\d+)?%?(?![A-Za-z0-9_])", s)
    return Counter(nums)


def extract_technical_identifiers(raw: str) -> set[str]:
    """Extract CamelCase / ALLCAPS-digit technical method, model, and dataset identifiers."""
    s = re.sub(r"\\[a-zA-Z@]+", " ", raw)
    camel = set(re.findall(r"\b(?:[A-Z][a-z0-9]+){2,}[A-Z0-9]*\b", s))
    acronyms = set(re.findall(r"\b[A-Z]{2,}(?:-[A-Z0-9]+)+\b|\b[A-Z]{3,}[0-9]*\b", s))
    stop = {"THE", "AND", "FOR", "WITH", "TODO", "TBD", "NOTE", "PDF", "URL", "API"}
    return (camel | acronyms) - stop


def verify_pair(
    before_text: str,
    after_text: str,
    author_profile: dict[str, Any] | None = None,
    max_expansion: float = 0.10,
    allow_claim_reframe: bool = False,
) -> dict[str, Any]:
    an_before = analyze_text(before_text, "before")
    an_after = analyze_text(after_text, "after")

    cites_before = extract_citations(before_text)
    cites_after = extract_citations(after_text)
    missing_cites = sorted(cites_before - cites_after)
    added_cites = sorted(cites_after - cites_before)

    nums_before = extract_numbers(before_text)
    nums_after = extract_numbers(after_text)
    missing_nums: list[str] = []
    for num, cnt in nums_before.items():
        if nums_after[num] < cnt:
            missing_nums.append(f"{num} (x{cnt - nums_after[num]})")
    added_nums: list[str] = []
    for num, cnt in nums_after.items():
        if nums_before[num] < cnt:
            added_nums.append(f"{num} (x{cnt - nums_before[num]})")

    ids_before = extract_technical_identifiers(before_text)
    ids_after = extract_technical_identifiers(after_text)
    missing_ids = sorted(ids_before - ids_after)

    tok_before = max(1, an_before["counts"]["tokens"])
    tok_after = an_after["counts"]["tokens"]
    expansion = round((tok_after - tok_before) / tok_before, 4)

    hedge_delta = round(
        an_after["rhetoric"]["hedge_markers_per_sentence"] - an_before["rhetoric"]["hedge_markers_per_sentence"], 4
    )
    excess_before = an_before["homogenization"]["excess_style_word_count"]
    excess_after = an_after["homogenization"]["excess_style_word_count"]
    red_flags_after = an_after["homogenization"]["submission_red_flags"]

    violations: list[dict[str, Any]] = []
    warnings: list[str] = []

    if missing_cites:
        violations.append({
            "rule": "CITATION_DROPPED",
            "detail": f"Revision dropped {len(missing_cites)} citation(s): {', '.join(missing_cites[:10])}",
        })
    if added_cites:
        violations.append({
            "rule": "UNVERIFIED_NEW_CITATION",
            "detail": f"Revision introduced {len(added_cites)} new citation(s) not in source ledger: {', '.join(added_cites[:10])}",
        })
    if missing_nums or added_nums:
        violations.append({
            "rule": "NUMERIC_LEDGER_DRIFT",
            "detail": f"Quantitative values changed during prose revision (missing: {missing_nums[:8]}; added: {added_nums[:8]}).",
        })
    if missing_ids:
        violations.append({
            "rule": "TECHNICAL_IDENTIFIER_LOST",
            "detail": f"Technical/method/dataset identifier(s) disappeared: {', '.join(missing_ids[:10])}",
        })
    if expansion > max_expansion and (tok_after - tok_before) >= 12:
        violations.append({
            "rule": "PROSE_BLOAT_EXCEEDED",
            "detail": f"Token count expanded by {expansion * 100:.1f}% (+{tok_after - tok_before} tokens, limit {max_expansion * 100:.1f}%) without new evidence.",
        })
    if not allow_claim_reframe and hedge_delta > 0.08:
        violations.append({
            "rule": "UNAUTHORIZED_CLAIM_HEDGING",
            "detail": f"Hedge marker density surged by +{hedge_delta:.2f}/sentence without --allow-claim-reframe.",
        })
    if excess_after > excess_before:
        violations.append({
            "rule": "EXCESS_AI_VOCAB_INJECTED",
            "detail": f"Post-2022 homogenized style words increased from {excess_before} to {excess_after} ({an_after['homogenization']['excess_style_word_hits']}).",
        })
    if red_flags_after:
        violations.append({
            "rule": "SUBMISSION_RED_FLAG",
            "detail": f"Revised draft contains {len(red_flags_after)} unresolved template placeholder or '(?)' citation flag(s).",
        })

    voice_delta = None
    if author_profile:
        comp_b = compare_profile(an_before, author_profile)
        comp_a = compare_profile(an_after, author_profile)
        if comp_b.get("applicable") and comp_a.get("applicable"):
            voice_delta = {
                "before_alignment": comp_b["overall_alignment"],
                "after_alignment": comp_a["overall_alignment"],
                "delta": (comp_a["overall_alignment"] or 0) - (comp_b["overall_alignment"] or 0),
            }
            if voice_delta["delta"] < -8:
                violations.append({
                    "rule": "AUTHOR_VOICE_EROSION",
                    "detail": f"Author alignment dropped from {voice_delta['before_alignment']} to {voice_delta['after_alignment']}/100.",
                })

    return {
        "passed": len(violations) == 0,
        "verdict": "PASS" if len(violations) == 0 else "BLOCK",
        "metrics": {
            "tokens_before": tok_before,
            "tokens_after": tok_after,
            "token_expansion_ratio": expansion,
            "citations_before": len(cites_before),
            "citations_after": len(cites_after),
            "hedge_delta_per_sentence": hedge_delta,
            "excess_vocab_before": excess_before,
            "excess_vocab_after": excess_after,
            "author_voice": voice_delta,
        },
        "ledger_diff": {
            "missing_citations": missing_cites,
            "added_citations": added_cites,
            "missing_numbers": missing_nums,
            "added_numbers": added_nums,
            "missing_identifiers": missing_ids,
        },
        "violations": violations,
        "warnings": warnings,
    }


def render_diff_markdown(res: dict[str, Any]) -> str:
    badge = "PASS (Fact Ledger & Voice Invariants Preserved)" if res["passed"] else "BLOCK (Invariant Violation Detected)"
    m = res["metrics"]
    lines = [
        f"# Fact-Ledger & Voice Preservation Audit: {badge}",
        "",
        f"- Tokens: `{m['tokens_before']}` -> `{m['tokens_after']}` (`{m['token_expansion_ratio'] * 100:+.1f}%`)",
        f"- Citations: `{m['citations_before']}` -> `{m['citations_after']}`",
        f"- Hedge density delta: `{m['hedge_delta_per_sentence']:+.3f}` / sentence",
        f"- Post-2022 excess style words: `{m['excess_vocab_before']}` -> `{m['excess_vocab_after']}`",
    ]
    if m.get("author_voice"):
        av = m["author_voice"]
        lines.append(f"- Author voice alignment: `{av['before_alignment']}` -> `{av['after_alignment']}` / 100 (`{av['delta']:+d}`)")
    lines.append("")
    if res["violations"]:
        lines += ["## Blocking Violations", ""]
        for v in res["violations"]:
            lines.append(f"- **`{v['rule']}`**: {v['detail']}")
    else:
        lines += ["## Verified Invariants", "", "- Zero dropped or fabricated citations, numbers, or technical identifiers.", "- Zero excess style vocabulary injection or unauthorized claim hedging."]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--before", required=True, type=Path)
    ap.add_argument("--after", required=True, type=Path)
    ap.add_argument("--author-profile", type=Path)
    ap.add_argument("--max-expansion", type=float, default=0.10)
    ap.add_argument("--allow-claim-reframe", action="store_true")
    ap.add_argument("--json", dest="json_out", type=Path)
    ap.add_argument("--markdown", dest="md_out", type=Path)
    args = ap.parse_args()

    prof = load_json(args.author_profile) if args.author_profile else None
    result = verify_pair(
        args.before.read_text(encoding="utf-8"),
        args.after.read_text(encoding="utf-8"),
        author_profile=prof,
        max_expansion=args.max_expansion,
        allow_claim_reframe=args.allow_claim_reframe,
    )
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md = render_diff_markdown(result)
    if args.md_out:
        args.md_out.parent.mkdir(parents=True, exist_ok=True)
        args.md_out.write_text(md, encoding="utf-8")
    if not args.json_out and not args.md_out:
        print(md, end="")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
