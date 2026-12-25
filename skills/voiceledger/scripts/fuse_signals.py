#!/usr/bin/env python3
"""Fuse only explicitly calibrated external AI-generation probabilities."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from writing_core import SCHEMA_VERSION, fuse_signals, load_json


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--text-characters", type=int, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    result = fuse_signals(load_json(args.input), args.text_characters)
    output = {
        "schema_version": SCHEMA_VERSION,
        **asdict(result),
        "interpretation": "Similarity to calibrated generation distributions under the recorded conditions; not a percentage of AI-written content.",
    }
    serialized = json.dumps(output, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(serialized, encoding="utf-8")
    else:
        print(serialized, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
