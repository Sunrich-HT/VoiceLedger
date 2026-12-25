#!/usr/bin/env python3
"""Optional heavy neural adapter for LUAR (Learning Universal Authorship Representations).

Requires optional dependencies (`pip install torch transformers`) and stays completely
outside the zero-dependency core. Computes corpus-relative cosine similarity between
a draft and an author corpus using `rrivera1849/LUAR-MUD` or `rrivera1849/LUAR-CRUD`,
reporting empirical leave-one-out distance quantiles rather than uncalibrated identity claims.

Usage:
  python adapters/luar_adapter.py --draft draft.md --author-dir path/to/my-papers --output luar-report.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--draft", required=True, type=Path)
    ap.add_argument("--author-dir", required=True, type=Path)
    ap.add_argument("--model", default="rrivera1849/LUAR-MUD")
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()

    try:
        import torch
        import torch.nn.functional as F
        from transformers import AutoModel, AutoTokenizer
    except ImportError:
        print("Optional adapter requires `torch` and `transformers`: pip install torch transformers", file=sys.stderr)
        return 2

    scripts_dir = Path(__file__).resolve().parents[1] / "skills" / "voiceledger" / "scripts"
    sys.path.insert(0, str(scripts_dir))
    from writing_core import clean_academic_text, collect_text_files  # noqa: E402

    tokenizer = AutoTokenizer.from_pretrained(args.model, trust_remote_code=True)
    model = AutoModel.from_pretrained(args.model, trust_remote_code=True)
    model.eval()

    def embed(text: str):
        cleaned = clean_academic_text(text)
        chunks = [cleaned[i : i + 1800] for i in range(0, max(1, len(cleaned)), 1800)][:8]
        tok = tokenizer(chunks, padding=True, truncation=True, max_length=512, return_tensors="pt")
        ids = tok["input_ids"].unsqueeze(0)
        mask = tok["attention_mask"].unsqueeze(0)
        with torch.no_grad():
            vec = model(input_ids=ids, attention_mask=mask)
        return F.normalize(vec, p=2, dim=-1).squeeze(0)

    author_files = collect_text_files(args.author_dir)
    if len(author_files) < 2:
        print("Need at least 2 author documents for LUAR comparison.", file=sys.stderr)
        return 1

    author_vecs = [embed(p.read_text(encoding="utf-8")) for p in author_files]
    centroid = F.normalize(torch.stack(author_vecs).mean(dim=0, keepdim=True), p=2, dim=-1).squeeze(0)
    draft_vec = embed(args.draft.read_text(encoding="utf-8"))
    draft_cos = float(torch.dot(draft_vec, centroid).item())

    lodo = []
    for idx in range(len(author_vecs)):
        others = author_vecs[:idx] + author_vecs[idx + 1 :]
        sub_c = F.normalize(torch.stack(others).mean(dim=0, keepdim=True), p=2, dim=-1).squeeze(0)
        lodo.append(float(torch.dot(author_vecs[idx], sub_c).item()))

    payload = {
        "adapter": "luar",
        "model": args.model,
        "author_documents": len(author_files),
        "draft_to_centroid_cosine": round(draft_cos, 4),
        "author_lodo_cosine_mean": round(sum(lodo) / len(lodo), 4),
        "author_lodo_cosine_min": round(min(lodo), 4),
        "note": "Raw representation cosine similarity; do not interpret as an authorship probability without held-out calibration.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote LUAR representation comparison -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
