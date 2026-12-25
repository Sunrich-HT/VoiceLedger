#!/usr/bin/env python3
"""Build a corpus-relative author or target-style profile."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from writing_core import build_profile, collect_text_files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", required=True, choices=("author", "target"))
    parser.add_argument("--input-dir", required=True, type=Path)
    parser.add_argument("--name")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    paths = collect_text_files(args.input_dir)
    profile = build_profile(paths, args.kind, args.name)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Built {args.kind} profile from {len(paths)} documents: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
