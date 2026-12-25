#!/usr/bin/env python3
"""Optional GPU adapter normalizing Binoculars zero-shot cross-perplexity scores.

Emits a schema-compliant `detector-signals.json` record (`score_type: "raw_score"` by default,
so `fuse_signals.py` preserves it for audit without fabricating an uncalibrated probability).

Usage:
  python adapters/binoculars_adapter.py --draft draft.md --output detector-signals.json
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--draft", required=True, type=Path)
    ap.add_argument("--observer", default="tiiuae/falcon-7b")
    ap.add_argument("--performer", default="tiiuae/falcon-7b-instruct")
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()

    try:
        from binoculars import Binoculars  # type: ignore[import-not-found]
    except ImportError:
        print("Optional adapter requires `binoculars`: pip install binoculars", file=sys.stderr)
        return 2

    bino = Binoculars(observer_name_or_path=args.observer, performer_name_or_path=args.performer)
    raw_val = float(bino.compute_score(args.draft.read_text(encoding="utf-8")))
    # Normalize raw ratio into [0, 1] audit range via logistic squash while keeping score_type="raw_score"
    squashed = round(1.0 / (1.0 + pow(2.718281828, 4.0 * (raw_val - 0.9015))), 4)
    record = {
        "signals": [
            {
                "id": f"binoculars:{args.observer}+{args.performer}",
                "value": squashed,
                "raw_criterion": round(raw_val, 6),
                "score_type": "raw_score",
                "applicable": True,
                "notes": f"Recorded {datetime.date.today().isoformat()}; raw_score is retained for audit and excluded from probability fusion until isotonic-calibrated on held-out domain text.",
            }
        ]
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote normalized Binoculars raw signal -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
