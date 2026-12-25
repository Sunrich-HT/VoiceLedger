import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).parents[1] / "skills" / "voiceledger" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from authorship_mcp import handle_rpc  # noqa: E402
from import_arxiv import extract_tex_from_eprint_bytes, normalize_arxiv_id  # noqa: E402
from verify_revision import verify_pair  # noqa: E402
from voice_card import render_voice_card_html  # noqa: E402
from writing_core import (  # noqa: E402
    analyze_text,
    build_profile,
    clean_academic_text,
    compare_profile,
    diagnostics,
    fuse_signals,
    split_academic_sections,
    split_sentences,
)


SAMPLE = """# Introduction

We study a calibration problem for scientific classifiers. Prior work reports strong average accuracy, but it does not explain failure under domain shift [1]. We therefore separate prediction quality from calibration quality. This distinction determines which evidence is needed.

Our experiment compares three models on two held-out datasets. Table 1 shows that the proposed estimator reduces calibration error by 12 percent while preserving accuracy. However, the gain is smaller for rare classes, which suggests that sample coverage remains important.

The analysis is limited by the dataset size and does not establish performance in clinical settings. Future work should test the estimator under temporal shift and independent annotation.
"""

LATEX_SAMPLE = r"""
\documentclass{article}
\usepackage{amsmath}
\begin{document}
\section{Introduction}
Prior methods by Smith et al. fail on sparse graphs~\cite{smith2024graph,lee2025ot}, as shown in Fig. 1 and Eq. (2).
\begin{equation}
\mathcal{L}(\theta) = \sum_{i=1}^{N} \|x_i - y_i\|_2^2 + 0.001 \|\theta\|_1
\end{equation}
\begin{table}[t]
\begin{tabular}{lcc}
Model & Acc & F1 \\
Ours & 91.4 & 88.2 \\
\end{tabular}
\caption{Controlled comparison across 3 seeds.}
\end{table}
We propose GraphBridge to close this gap. Unlike baseline heuristics, GraphBridge preserves exact marginals across all 24 benchmark arms.

\section{Experiments}
We evaluate GraphBridge on NCI1 and PROTEINS. Our analysis does not establish convergence for non-convex objectives.
\end{document}
"""


class PipelineTests(unittest.TestCase):
    def test_analysis_is_descriptive(self):
        result = analyze_text(SAMPLE)
        self.assertEqual(result["language"], "en")
        self.assertGreater(result["counts"]["sentences"], 5)
        self.assertIn("sentence_length_cv", result["surface"])
        self.assertIn("sentence_burstiness", result["surface"])
        self.assertNotIn("ai_probability", json.dumps(result).lower())

    def test_academic_abbreviations_do_not_break_sentences(self):
        txt = "Smith et al. report strong gains in Fig. 1 and Sec. 3.2 (i.e., +4.2 points vs. prior baselines). However, variance remains high."
        sents = split_sentences(txt)
        self.assertEqual(len(sents), 2)

    def test_latex_cleaning_and_section_splitting(self):
        cleaned = clean_academic_text(LATEX_SAMPLE, is_latex=True)
        self.assertNotIn("\\documentclass", cleaned)
        self.assertNotIn("\\begin{tabular}", cleaned)
        secs = split_academic_sections(LATEX_SAMPLE)
        self.assertIn("introduction", secs)
        self.assertIn("experiments", secs)
        an = analyze_text(LATEX_SAMPLE)
        self.assertGreater(an["surface"]["citation_density"], 0.0)

    def test_profile_lodo_and_eder_cosine_delta(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = []
            for index in range(5):
                path = Path(directory) / f"sample-{index}.md"
                path.write_text(
                    SAMPLE + "\n\n" + (SAMPLE.replace("12 percent", f"{10 + index} percent")),
                    encoding="utf-8",
                )
                paths.append(path)
            profile = build_profile(paths, "author", "test-author")
            self.assertEqual(profile["corpus"]["document_count"], 5)
            self.assertIn("lodo_self_consistency", profile)
            self.assertTrue(len(profile["signature_traits"]) >= 1)
            comparison = compare_profile(analyze_text(SAMPLE + "\n\n" + SAMPLE), profile)
            self.assertEqual(comparison["confidence"], "moderate")
            self.assertTrue(0 <= comparison["overall_alignment"] <= 100)
            self.assertIsNotNone(comparison["stylometry_cosine_delta"])

    def test_short_text_confidence_remains_low(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = []
            for index in range(5):
                p = Path(directory) / f"s-{index}.md"
                p.write_text(SAMPLE + f"\n\nReplication {index} preserves the same evaluation protocol.", encoding="utf-8")
                paths.append(p)
            profile = build_profile(paths, "author", "test-author")
            comparison = compare_profile(analyze_text(SAMPLE), profile)
            self.assertEqual(comparison["confidence"], "low")
            self.assertTrue(0 <= comparison["overall_alignment"] <= 100)

    def test_homogenization_and_submission_red_flags(self):
        slop = (
            "In this paper, we delve into the intricate tapestry of multifaceted realms to underscore a pivotal paradigm shift (? ). "
            "It is worth noting that metrics are being computed. AI Use: [tasks with required disclosure]. [Elaborate.]"
        )
        an = analyze_text(slop)
        hom = an["homogenization"]
        self.assertGreaterEqual(hom["excess_style_word_count"], 5)
        self.assertGreaterEqual(len(hom["submission_red_flags"]), 2)
        diags = diagnostics(an)
        areas = {d["area"] for d in diags}
        self.assertIn("submission hygiene red-line", areas)
        self.assertIn("post-2022 excess style vocabulary", areas)

    def test_verify_revision_passes_clean_polish_and_blocks_fact_drift(self):
        before = (
            "We evaluate SparseGate on CIFAR-100 [1, 2]. Table 1 shows SparseGate improves accuracy by 3.4% "
            "over DenseNet while cutting latency by 28%."
        )
        clean_after = (
            "On CIFAR-100 [1, 2], we evaluate SparseGate against DenseNet. As shown in Table 1, SparseGate "
            "raises accuracy by 3.4% and reduces latency by 28%."
        )
        res_ok = verify_pair(before, clean_after)
        self.assertTrue(res_ok["passed"], res_ok["violations"])

        corrupted = (
            "On CIFAR-100 [1], we delve into how our method might possibly improve accuracy by 3.9% "
            "while showcasing seamless scalability."
        )
        res_bad = verify_pair(before, corrupted)
        self.assertFalse(res_bad["passed"])
        rules = {v["rule"] for v in res_bad["violations"]}
        self.assertIn("CITATION_DROPPED", rules)
        self.assertIn("NUMERIC_LEDGER_DRIFT", rules)
        self.assertIn("TECHNICAL_IDENTIFIER_LOST", rules)
        self.assertIn("EXCESS_AI_VOCAB_INJECTED", rules)

    def test_voice_card_html_generation(self):
        an = analyze_text(SAMPLE)
        html_out = render_voice_card_html({"analysis": an, "diagnostics": diagnostics(an)}, fact_check={"passed": True})
        self.assertIn("<svg", html_out)
        self.assertIn("100% VERIFIED", html_out)

    def test_arxiv_helpers(self):
        self.assertEqual(normalize_arxiv_id("https://arxiv.org/abs/1706.03762v5"), "1706.03762v5")
        raw_tex = b"\\documentclass{article}\\begin{document}Hello world.\\end{document}"
        self.assertIn("Hello world", extract_tex_from_eprint_bytes(raw_tex))

    def test_mcp_server_jsonrpc(self):
        init = handle_rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(init["result"]["serverInfo"]["name"], "authorship-aware-writing")
        tools = handle_rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = {t["name"] for t in tools["result"]["tools"]}
        self.assertIn("authorship_analyze_draft", names)
        self.assertIn("authorship_verify_revision", names)
        call = handle_rpc({
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "authorship_analyze_draft", "arguments": {"text": SAMPLE}},
        })
        self.assertFalse(call["result"]["isError"])

    def test_fusion_ignores_raw_scores(self):
        payload = {
            "signals": [
                {"id": "raw", "value": 0.99, "score_type": "raw_score"},
                {
                    "id": "calibrated", "value": 0.4,
                    "score_type": "calibrated_probability",
                    "calibration": {"dataset": "held-out", "method": "isotonic", "language": "en", "domain": "papers"},
                },
            ]
        }
        result = fuse_signals(payload, 4000)
        self.assertEqual(result.generation_affinity, 0.4)
        self.assertEqual(result.calibrated_count, 1)
        self.assertEqual(result.ignored_count, 1)

    def test_fusion_without_calibration_returns_none(self):
        result = fuse_signals({"signals": [{"id": "raw", "value": 0.8, "score_type": "raw_score"}]}, 4000)
        self.assertIsNone(result.generation_affinity)
        self.assertEqual(result.confidence, "low")

    def test_language_mismatch_disables_alignment(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "english.md"
            path.write_text(SAMPLE, encoding="utf-8")
            profile = build_profile([path], "author")
            comparison = compare_profile(analyze_text("本文研究一个校准问题。结果表明该方法仍有局限。"), profile)
            self.assertFalse(comparison["applicable"])
            self.assertIsNone(comparison["overall_alignment"])


if __name__ == "__main__":
    unittest.main()
