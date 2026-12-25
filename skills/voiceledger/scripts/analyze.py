#!/usr/bin/env python3
"""Analyze a draft and optionally compare it with author/target profiles."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from writing_core import analyze_text, compare_profile, diagnostics, fuse_signals, load_json, render_markdown


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="UTF-8 .txt, .md, or .tex draft")
    parser.add_argument("--author-profile", type=Path)
    parser.add_argument("--target-profile", type=Path)
    parser.add_argument("--signals", type=Path, help="Normalized external detector signals JSON")
    parser.add_argument("--json", dest="json_output", type=Path)
    parser.add_argument("--markdown", type=Path)
    args = parser.parse_args()

    text = args.input.read_text(encoding="utf-8")
    analysis = analyze_text(text, str(args.input))
    report = {
        "schema_version": analysis["schema_version"],
        "analysis": analysis,
        "author_alignment": compare_profile(analysis, load_json(args.author_profile)) if args.author_profile else None,
        "target_alignment": compare_profile(analysis, load_json(args.target_profile)) if args.target_profile else None,
        "generation_evidence": asdict(fuse_signals(load_json(args.signals), len(text))) if args.signals else None,
        "diagnostics": diagnostics(analysis),
        "limitations": [
            "Local stylometry does not estimate AI authorship probability.",
            "Distances depend on the supplied corpus and should not be compared across unrelated profiles.",
        ],
    }
    serialized = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.json_output:
        args.json_output.parent.mkdir(parents=True, exist_ok=True)
        args.json_output.write_text(serialized, encoding="utf-8")
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(render_markdown(report), encoding="utf-8")
    if not args.json_output and not args.markdown:
        print(serialized, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
