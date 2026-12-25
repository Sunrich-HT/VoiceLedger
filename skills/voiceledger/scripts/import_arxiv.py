#!/usr/bin/env python3
"""Zero-dependency arXiv e-print LaTeX importer & 30-second profile builder.

Downloads official arXiv e-print source tarballs (.tar.gz or single .tex) for a list
of arXiv IDs (e.g. 2401.12345 or https://arxiv.org/abs/2401.12345), extracts and merges
each paper's main .tex body cleanly, optionally filters to a specific section
(e.g. --section introduction), saves the cleaned corpus, and builds an author or
target profile in one command.

Usage:
  python import_arxiv.py --ids 1706.03762 1512.03385 2005.14165 \
      --kind target --name ml-classics \
      --corpus-dir build/corpora/ml-classics \
      --output build/ml-classics-profile.json
"""

from __future__ import annotations

import argparse
import gzip
import io
import json
import re
import ssl
import tarfile
import urllib.request
from pathlib import Path

from writing_core import build_profile, clean_academic_text, split_academic_sections


def normalize_arxiv_id(raw: str) -> str:
    s = raw.strip()
    m = re.search(r"(\d{4}\.\d{4,5}(?:v\d+)?|[a-z\-]+/\d{7}(?:v\d+)?)", s, flags=re.IGNORECASE)
    if not m:
        raise ValueError(f"Unrecognized arXiv identifier: {raw}")
    return m.group(1)


def extract_tex_from_eprint_bytes(payload: bytes) -> str:
    # Try tar.gz / tar archive first
    try:
        with tarfile.open(fileobj=io.BytesIO(payload), mode="r:*") as tf:
            tex_files: dict[str, str] = {}
            for member in tf.getmembers():
                if member.isfile() and member.name.lower().endswith(".tex"):
                    raw_bytes = tf.extractfile(member)
                    if raw_bytes:
                        tex_files[member.name] = raw_bytes.read().decode("utf-8", errors="ignore")
            if not tex_files:
                raise ValueError("No .tex files found in arXiv tarball.")
            # Pick main file containing \begin{document} (or largest .tex)
            mains = [k for k, v in tex_files.items() if "\\begin{document}" in v]
            main_key = max(mains, key=lambda k: len(tex_files[k])) if mains else max(tex_files, key=lambda k: len(tex_files[k]))
            main_tex = tex_files[main_key]
            base_dir = Path(main_key).parent

            # Inline \input{...} / \include{...} one level deep
            def _inline(match: re.Match[str]) -> str:
                ref = match.group(1).strip()
                candidates = [ref, f"{ref}.tex", str(base_dir / ref), str(base_dir / f"{ref}.tex")]
                for cand in candidates:
                    cand_norm = cand.lstrip("./")
                    for k, content in tex_files.items():
                        if k.lstrip("./") == cand_norm or Path(k).name == Path(cand_norm).name:
                            return "\n" + content + "\n"
                return ""

            merged = re.sub(r"\\(?:input|include)\{([^}]+)\}", _inline, main_tex)
            return merged
    except tarfile.ReadError:
        pass

    # Fallback: single gzipped .tex file
    try:
        return gzip.decompress(payload).decode("utf-8", errors="ignore")
    except OSError:
        return payload.decode("utf-8", errors="ignore")


def fetch_arxiv_tex(arxiv_id: str, insecure_ssl: bool = False) -> str:
    url = f"https://arxiv.org/e-print/{arxiv_id}"
    ctx = ssl._create_unverified_context() if insecure_ssl else ssl.create_default_context()
    req = urllib.request.Request(url, headers={"User-Agent": "authorship-aware-writing/1.0 (academic research tool)"})
    with urllib.request.urlopen(req, context=ctx, timeout=45) as resp:
        data = resp.read()
    if data.startswith(b"%PDF"):
        raise ValueError(f"arXiv {arxiv_id} only provides PDF (no LaTeX e-print source available).")
    return extract_tex_from_eprint_bytes(data)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ids", nargs="+", required=True, help="arXiv IDs or URLs")
    ap.add_argument("--kind", required=True, choices=("author", "target"))
    ap.add_argument("--name", help="Profile display name")
    ap.add_argument("--section", choices=("full", "abstract", "introduction", "related_work", "method", "experiments", "discussion", "conclusion"), default="full")
    ap.add_argument("--corpus-dir", required=True, type=Path, help="Directory to store cleaned markdown/text files")
    ap.add_argument("--output", required=True, type=Path, help="Output profile JSON path")
    ap.add_argument("--insecure-ssl", action="store_true", help="Disable TLS verification if local clock/proxy requires it")
    args = ap.parse_args()

    args.corpus_dir.mkdir(parents=True, exist_ok=True)
    saved_paths: list[Path] = []
    for raw_id in args.ids:
        aid = normalize_arxiv_id(raw_id)
        tex = fetch_arxiv_tex(aid, insecure_ssl=args.insecure_ssl)
        if args.section == "full":
            content = clean_academic_text(tex, is_latex=True)
        else:
            secs = split_academic_sections(tex)
            content = secs.get(args.section, "")
            if not content:
                print(f"[WARN] Section '{args.section}' not found in {aid}; falling back to cleaned full text.")
                content = clean_academic_text(tex, is_latex=True)
        safe_id = aid.replace("/", "_")
        dest = args.corpus_dir / f"{safe_id}_{args.section}.md"
        dest.write_text(content.strip() + "\n", encoding="utf-8")
        saved_paths.append(dest)
        print(f"Imported arXiv:{aid} ({len(content)} chars) -> {dest}")

    profile = build_profile(saved_paths, args.kind, args.name)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Built {args.kind} profile ({len(saved_paths)} papers) -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
