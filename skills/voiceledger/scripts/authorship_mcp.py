#!/usr/bin/env python3
"""Zero-dependency stdio MCP server for Authorship-Aware Writing.

Speaks standard MCP JSON-RPC 2.0 over stdio (supports both newline-delimited JSON
and Content-Length headers) with zero third-party packages required.

Tools exposed:
  - authorship_analyze_draft
  - authorship_build_profile
  - authorship_verify_revision
  - authorship_render_voice_card
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from verify_revision import verify_pair  # noqa: E402
from voice_card import render_voice_card_html  # noqa: E402
from writing_core import (  # noqa: E402
    analyze_text,
    build_profile,
    collect_text_files,
    compare_profile,
    diagnostics,
    load_json,
)

TOOLS = [
    {
        "name": "authorship_analyze_draft",
        "description": "Analyze a scientific draft (.tex/.md/.txt) across four orthogonal spaces: author alignment (with Eder Cosine Delta & LODO band), target-style mechanics, Kobak post-2022 excess style vocabulary, and scientific argument diagnostics.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Draft text (or omit if draft_path is provided)."},
                "draft_path": {"type": "string", "description": "Optional path to .tex, .md, or .txt file."},
                "author_profile_path": {"type": "string", "description": "Optional path to author-profile.json."},
                "target_profile_path": {"type": "string", "description": "Optional path to target-profile.json."},
            },
        },
    },
    {
        "name": "authorship_build_profile",
        "description": "Build a corpus-relative author or target-style profile (including Eder function-word distribution, LODO self-consistency CI, and signature voice traits) from a folder of papers.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "input_dir": {"type": "string", "description": "Directory containing .tex, .md, or .txt documents."},
                "kind": {"type": "string", "enum": ["author", "target"]},
                "name": {"type": "string"},
                "output_path": {"type": "string"},
            },
            "required": ["input_dir", "kind", "output_path"],
        },
    },
    {
        "name": "authorship_verify_revision",
        "description": "Deterministically verify that a prose revision preserved all citations, numerical values, technical identifiers, claim modality, and author voice without injecting post-2022 LLM-excess style words.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "before_text": {"type": "string"},
                "after_text": {"type": "string"},
                "before_path": {"type": "string"},
                "after_path": {"type": "string"},
                "author_profile_path": {"type": "string"},
                "max_expansion": {"type": "number", "default": 0.10},
                "allow_claim_reframe": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "authorship_render_voice_card",
        "description": "Generate a standalone Nature-editorial HTML/SVG Scientific Voice Fingerprint Card from a draft and optional author/target profiles.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "draft_path": {"type": "string"},
                "output_html_path": {"type": "string"},
                "author_profile_path": {"type": "string"},
                "target_profile_path": {"type": "string"},
            },
            "required": ["draft_path", "output_html_path"],
        },
    },
]


def _call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "authorship_analyze_draft":
        if args.get("draft_path"):
            p = Path(args["draft_path"])
            txt = p.read_text(encoding="utf-8")
            src = str(p)
        else:
            txt = str(args.get("text", ""))
            src = "inline"
        an = analyze_text(txt, src)
        auth = compare_profile(an, load_json(Path(args["author_profile_path"]))) if args.get("author_profile_path") else None
        targ = compare_profile(an, load_json(Path(args["target_profile_path"]))) if args.get("target_profile_path") else None
        return {
            "analysis": an,
            "author_alignment": auth,
            "target_alignment": targ,
            "diagnostics": diagnostics(an),
        }

    if name == "authorship_build_profile":
        paths = collect_text_files(Path(args["input_dir"]))
        prof = build_profile(paths, args["kind"], args.get("name"))
        out = Path(args["output_path"])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(prof, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return {"output_path": str(out), "document_count": len(paths), "signature_traits": prof.get("signature_traits"), "lodo_self_consistency": prof.get("lodo_self_consistency")}

    if name == "authorship_verify_revision":
        b_txt = Path(args["before_path"]).read_text(encoding="utf-8") if args.get("before_path") else str(args.get("before_text", ""))
        a_txt = Path(args["after_path"]).read_text(encoding="utf-8") if args.get("after_path") else str(args.get("after_text", ""))
        prof = load_json(Path(args["author_profile_path"])) if args.get("author_profile_path") else None
        return verify_pair(
            b_txt,
            a_txt,
            author_profile=prof,
            max_expansion=float(args.get("max_expansion", 0.10)),
            allow_claim_reframe=bool(args.get("allow_claim_reframe", False)),
        )

    if name == "authorship_render_voice_card":
        dp = Path(args["draft_path"])
        an = analyze_text(dp.read_text(encoding="utf-8"), str(dp))
        ap = load_json(Path(args["author_profile_path"])) if args.get("author_profile_path") else None
        tp = load_json(Path(args["target_profile_path"])) if args.get("target_profile_path") else None
        rep = {
            "analysis": an,
            "author_alignment": compare_profile(an, ap) if ap else None,
            "target_alignment": compare_profile(an, tp) if tp else None,
            "diagnostics": diagnostics(an),
        }
        html_str = render_voice_card_html(rep, author_profile=ap)
        out = Path(args["output_html_path"])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html_str, encoding="utf-8")
        return {"output_html_path": str(out), "bytes": len(html_str)}

    raise ValueError(f"Unknown tool: {name}")


def handle_rpc(msg: dict[str, Any]) -> dict[str, Any] | None:
    method = msg.get("method")
    msg_id = msg.get("id")
    params = msg.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": params.get("protocolVersion", "2024-11-05"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "authorship-aware-writing", "version": "1.0.0"},
            },
        }
    if method in ("notifications/initialized", "initialized"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        try:
            payload = _call_tool(params.get("name", ""), params.get("arguments") or {})
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}],
                    "isError": False,
                },
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "content": [{"type": "text", "text": f"Error: {exc}"}],
                    "isError": True,
                },
            }
    if msg_id is not None:
        return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return None


def main() -> int:
    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer
    while True:
        line = stdin.readline()
        if not line:
            break
        stripped = line.strip()
        if not stripped:
            continue
        use_headers = False
        if stripped.lower().startswith(b"content-length:"):
            use_headers = True
            length = int(stripped.split(b":", 1)[1].strip())
            while True:
                hdr = stdin.readline()
                if not hdr or hdr in (b"\r\n", b"\n"):
                    break
            body = stdin.read(length)
        else:
            body = stripped
        msg = json.loads(body.decode("utf-8"))
        resp = handle_rpc(msg)
        if resp is not None:
            out_bytes = json.dumps(resp, ensure_ascii=False).encode("utf-8")
            if use_headers:
                stdout.write(f"Content-Length: {len(out_bytes)}\r\n\r\n".encode("ascii") + out_bytes)
            else:
                stdout.write(out_bytes + b"\n")
            stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
