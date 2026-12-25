#!/usr/bin/env python3
"""Generate a shareable Nature-editorial HTML/SVG Scientific Voice Fingerprint Card.

Renders the four orthogonal evidence spaces (Author Alignment, Target-Style Mechanics,
Calibrated Generation Evidence, and Scientific Argument & Fact-Ledger Hygiene) plus
Eder's Function-Word Cosine Delta, LODO self-consistency band, and author signature traits
into a standalone, zero-external-asset HTML card ready for screenshot or archival.

Usage:
  python voice_card.py report.json --output voice-card.html [--author-profile author-profile.json] [--fact-check diff.json]
"""

from __future__ import annotations

import argparse
import html
import math
from pathlib import Path
from typing import Any

from writing_core import load_json


def _radar_svg(axes: list[tuple[str, float]]) -> str:
    cx, cy, r_max = 150.0, 145.0, 96.0
    n = len(axes)
    rings = []
    for frac in (0.25, 0.5, 0.75, 1.0):
        pts = []
        for i in range(n):
            ang = -math.pi / 2 + 2 * math.pi * i / n
            pts.append(f"{cx + r_max * frac * math.cos(ang):.1f},{cy + r_max * frac * math.sin(ang):.1f}")
        rings.append(f'<polygon points="{" ".join(pts)}" fill="none" stroke="#314658" stroke-width="1"/>')

    spokes = []
    labels = []
    poly_pts = []
    dots = []
    for i, (label, val) in enumerate(axes):
        ang = -math.pi / 2 + 2 * math.pi * i / n
        x_end = cx + r_max * math.cos(ang)
        y_end = cy + r_max * math.sin(ang)
        spokes.append(f'<line x1="{cx}" y1="{cy}" x2="{x_end:.1f}" y2="{y_end:.1f}" stroke="#314658" stroke-width="1"/>')
        lx = cx + (r_max + 24) * math.cos(ang)
        ly = cy + (r_max + 18) * math.sin(ang)
        anchor = "middle" if abs(math.cos(ang)) < 0.25 else ("start" if math.cos(ang) > 0 else "end")
        labels.append(
            f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" fill="#d7e3e1" font-family="system-ui,sans-serif" font-size="11">{html.escape(label)} ({int(round(val))})</text>'
        )
        frac = max(0.05, min(1.0, val / 100.0))
        px = cx + r_max * frac * math.cos(ang)
        py = cy + r_max * frac * math.sin(ang)
        poly_pts.append(f"{px:.1f},{py:.1f}")
        dots.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4" fill="#e8cf9a"/>')

    poly = f'<polygon points="{" ".join(poly_pts)}" fill="rgba(111,160,149,0.38)" stroke="#e8cf9a" stroke-width="2"/>'
    return (
        '<svg viewBox="0 0 300 290" width="100%" height="270" role="img" aria-label="Voice space radar">'
        + "".join(rings + spokes)
        + poly
        + "".join(dots + labels)
        + "</svg>"
    )


def render_voice_card_html(
    report: dict[str, Any],
    author_profile: dict[str, Any] | None = None,
    fact_check: dict[str, Any] | None = None,
) -> str:
    an = report["analysis"]
    auth = report.get("author_alignment") or {}
    targ = report.get("target_alignment") or {}
    gen = report.get("generation_evidence") or {}
    homog = an.get("homogenization", {})

    auth_score = auth.get("overall_alignment")
    targ_score = targ.get("overall_alignment")
    groups = auth.get("groups") or targ.get("groups") or {}

    surf_v = float((groups.get("surface") or {}).get("alignment") or 70)
    struc_v = float((groups.get("structure") or {}).get("alignment") or 70)
    rhet_v = float((groups.get("rhetoric") or {}).get("alignment") or 70)
    stylo_v = float(auth.get("stylometry_cosine_delta") or auth_score or 72)
    hygiene_v = max(0.0, 100.0 - min(80.0, homog.get("excess_style_words_per_1k_tokens", 0.0) * 10.0) - len(homog.get("submission_red_flags", [])) * 25.0)

    svg = _radar_svg([
        ("Surface", surf_v),
        ("Structure", struc_v),
        ("Rhetoric", rhet_v),
        ("Cosine Delta", stylo_v),
        ("Anti-Slop", hygiene_v),
    ])

    traits = (author_profile or {}).get("signature_traits") or []
    if not traits:
        r = an["rhetoric"]
        s = an["surface"]
        traits = [
            f"Mean sentence: {s['mean_sentence_tokens']:.1f} tok (CV {s['sentence_length_cv']:.2f}, B {s.get('sentence_burstiness', 0.0):.2f})",
            f"Active 'we' density: {r['first_person_per_100_tokens']:.2f} / 100 tokens",
            f"Hedge density: {r['hedge_markers_per_sentence']:.2f} / sentence",
            f"Evidence vs claim ratio: {r['evidence_markers_per_sentence']:.2f} vs {r['claim_markers_per_sentence']:.2f} / sent",
        ]

    lodo = auth.get("lodo_reference") or (author_profile or {}).get("lodo_self_consistency")
    lodo_str = f"{lodo['mean_alignment']} ± {lodo['std_alignment']}" if lodo else "N/A"

    fact_badge = "Not Run"
    fact_color = "#75818a"
    if fact_check:
        if fact_check.get("passed"):
            fact_badge = "100% VERIFIED"
            fact_color = "#6fa095"
        else:
            fact_badge = f"BLOCKED ({len(fact_check.get('violations', []))})"
            fact_color = "#d96b52"

    gen_str = (
        f"{round(gen['generation_affinity'] * 100)} / 100 ({gen['confidence']})"
        if gen.get("generation_affinity") is not None
        else "Uncalibrated (Refused)"
    )

    traits_html = "".join(f"<li>{html.escape(t)}</li>" for t in traits)
    diags_html = "".join(
        f"<li><strong>{html.escape(d['area'].title())}:</strong> {html.escape(d['observation'])}</li>"
        for d in report.get("diagnostics", [])[:4]
    )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Scientific Voice Fingerprint — Authorship-Aware Writing</title>
<style>
:root{{--ink:#0d1b2a;--ink2:#16283b;--paper:#fbfaf6;--gold:#e8cf9a;--teal:#6fa095;--muted:#9fb0b5;--serif:Georgia,serif;--sans:system-ui,-apple-system,sans-serif;--mono:ui-monospace,SFMono-Regular,monospace}}
*{{box-sizing:border-box}}body{{margin:0;padding:32px 16px;background:var(--paper);color:#fff;font:14px/1.6 var(--sans);display:flex;justify-content:center}}
.card{{width:min(880px,100%);background:var(--ink);border-radius:10px;overflow:hidden;box-shadow:0 24px 60px rgba(13,27,42,.22);border:1px solid #253a4e}}
.top{{padding:28px 32px 22px;border-bottom:1px solid #253a4e;display:flex;justify-content:space-between;align-items:end;gap:16px;flex-wrap:wrap}}
.eyebrow{{color:var(--gold);font:11px var(--mono);letter-spacing:.15em;text-transform:uppercase}}
h1{{margin:6px 0 0;font:600 30px/1.1 var(--serif);color:#fff}}
.badge{{padding:6px 12px;border-radius:4px;font:700 11px var(--mono);letter-spacing:.08em;background:{fact_color};color:#0d1b2a}}
.metrics{{display:grid;grid-template-columns:repeat(4,1fr);border-bottom:1px solid #253a4e;background:var(--ink2)}}
.m{{padding:16px 20px;border-right:1px solid #253a4e}}.m:last-child{{border-right:0}}
.m small{{display:block;color:var(--muted);font:10px var(--mono);text-transform:uppercase;letter-spacing:.1em}}
.m strong{{display:block;margin-top:4px;font:700 22px var(--serif);color:var(--gold)}}
.m span{{color:var(--muted);font-size:11px}}
.body{{display:grid;grid-template-columns:320px 1fr;gap:0}}
.radar{{padding:20px;border-right:1px solid #253a4e;display:flex;flex-direction:column;align-items:center;justify-content:center}}
.details{{padding:24px 28px}}
h2{{margin:0 0 10px;font:600 16px var(--serif);color:var(--gold)}}
ul{{margin:0 0 18px;padding-left:18px;color:#dbe7e5;font-size:13px}}li{{margin-bottom:5px}}
.foot{{padding:14px 32px;background:#09131e;color:var(--muted);font:11px var(--mono);display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px}}
@media(max-width:700px){{.metrics{{grid-template-columns:repeat(2,1fr)}}.body{{grid-template-columns:1fr}}.radar{{border-right:0;border-bottom:1px solid #253a4e}}}}
</style>
</head>
<body>
<article class="card">
  <header class="top">
    <div>
      <div class="eyebrow">VoiceLedger · 4-Space Fingerprint</div>
      <h1>{html.escape(Path(str(an.get("source", "Draft"))).name)}</h1>
    </div>
    <div class="badge">FACT LEDGER: {html.escape(fact_badge)}</div>
  </header>
  <section class="metrics">
    <div class="m"><small>01 / Author Space</small><strong>{auth_score if auth_score is not None else "—"}{"/100" if auth_score is not None else ""}</strong><span>LODO band: {html.escape(lodo_str)}</span></div>
    <div class="m"><small>02 / Target Style</small><strong>{targ_score if targ_score is not None else "—"}{"/100" if targ_score is not None else ""}</strong><span>Rhetorical mechanics</span></div>
    <div class="m"><small>03 / Excess Style Words</small><strong>{homog.get("excess_style_words_per_1k_tokens", 0.0):.1f}/1k</strong><span>Kobak et al. lexicon ({homog.get("excess_style_word_count", 0)} hits)</span></div>
    <div class="m"><small>04 / Gen Affinity</small><strong>{html.escape(gen_str)}</strong><span>Never an "AI %" claim</span></div>
  </section>
  <section class="body">
    <div class="radar">{svg}</div>
    <div class="details">
      <h2>Signature Voice &amp; Cadence Traits</h2>
      <ul>{traits_html}</ul>
      <h2>Scientific Argument &amp; Hygiene Audit</h2>
      <ul>{diags_html}</ul>
    </div>
  </section>
  <footer class="foot">
    <span>Tokens: {an["counts"]["tokens"]} · Sentences: {an["counts"]["sentences"]} · Sections: {", ".join(an.get("sections_detected", ["full"]))}</span>
    <span>github.com/Sunrich-HT/VoiceLedger</span>
  </footer>
</article>
</body>
</html>
"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("report_json", type=Path)
    ap.add_argument("--author-profile", type=Path)
    ap.add_argument("--fact-check", type=Path)
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()

    report = load_json(args.report_json)
    prof = load_json(args.author_profile) if args.author_profile else None
    fc = load_json(args.fact_check) if args.fact_check else None
    html_str = render_voice_card_html(report, author_profile=prof, fact_check=fc)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(html_str, encoding="utf-8")
    print(f"Wrote Scientific Voice Fingerprint Card -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
