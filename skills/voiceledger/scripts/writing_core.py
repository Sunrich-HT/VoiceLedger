#!/usr/bin/env python3
"""Dependency-free authorship-aware scientific writing diagnostics.

Stands on established computational stylometry and empirical academic prose research:
- LaTeX-aware & section-aware prose extraction (strips math/tables/preamble noise)
- Abbreviation-safe academic sentence segmentation (et al., Fig., Eq., Sec., i.e., e.g.)
- Eder's Cosine Delta over content-independent function words + Leave-One-Document-Out (LODO) CI
- Kobak et al. (Science Advances, 2025) post-2022 excess academic style vocabulary diagnostics
- Chakrabarty et al. (LAMP) rhetorical homogenization & significance-inflation diagnostics
- Submission red-line hygiene (unfilled template brackets, unresolved (?) citations/refs)
"""

from __future__ import annotations

import json
import math
import re
import statistics
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

SCHEMA_VERSION = "1.1.0"
TEXT_SUFFIXES = {".txt", ".md", ".tex"}
REQUIRED_CALIBRATION_FIELDS = {"dataset", "method", "language", "domain"}

MARKERS = {
    "claim": (
        "we show", "we demonstrate", "we find", "we prove", "we establish",
        "our results", "this work", "we propose", "we introduce",
        "本文", "我们发现", "结果表明", "我们提出", "我们证明",
    ),
    "evidence": (
        "because", "evidence", "experiment", "table", "figure", "fig.", "eq.",
        "theorem", "proposition", "ablation", "results", "p <", "ci",
        "由于", "证据", "实验", "表明", "图", "表", "消融", "定理",
    ),
    "contrast": (
        "however", "although", "whereas", "in contrast", "unlike", "yet", "but", "while",
        "然而", "但是", "相比之下", "尽管", "不同于",
    ),
    "limitation": (
        "limitation", "limited by", "future work", "does not", "cannot", "boundary", "caveat", "fails when",
        "局限", "限制", "未来工作", "无法", "边界",
    ),
    "hedge": (
        "may", "might", "could", "suggest", "likely", "possibly", "arguably", "seemingly", "appear to",
        "可能", "或许", "似乎", "推测", "大概",
    ),
    "transition": (
        "furthermore", "moreover", "therefore", "thus", "however", "in addition",
        "consequently", "additionally", "nevertheless", "nonetheless",
        "此外", "因此", "然而", "同时", "综上所述", "进一步地",
    ),
}

# Content-independent function words for Eder's Cosine Delta stylometry
FUNCTION_WORDS_EN = (
    "the", "of", "and", "in", "to", "a", "is", "that", "for", "on", "with", "as", "by", "at", "from",
    "this", "we", "are", "be", "an", "which", "or", "can", "our", "not", "it", "have", "has", "but",
    "also", "more", "than", "when", "where", "while", "into", "between", "such", "these", "those",
    "their", "its", "each", "only", "both", "through", "over", "under", "after", "before", "without",
    "within", "across", "because", "although", "however", "therefore", "thus", "hence", "whereas",
    "whether", "if", "then", "how", "why", "what", "all", "any", "some", "no", "nor", "so", "yet",
)

FUNCTION_WORDS_ZH = (
    "的", "了", "在", "是", "和", "与", "对", "中", "为", "上", "下", "而", "及", "或", "但", "然而",
    "因此", "由于", "通过", "基于", "对于", "我们", "本文", "该", "其", "这", "那", "将", "被", "从",
    "向", "以", "并", "且", "则", "若", "虽", "尽管", "不仅", "而且", "同时", "此外",
)

# Kobak et al. (Science Advances 2025) post-2022 excess academic style words
EXCESS_STYLE_WORDS_EN = (
    "delve", "delves", "delving", "underscore", "underscores", "underscoring", "underscored",
    "pivotal", "intricate", "intricacies", "showcase", "showcases", "showcasing", "showcased",
    "realm", "realms", "tapestry", "testament", "paramount", "multifaceted", "meticulous",
    "meticulously", "bolster", "bolsters", "bolstering", "garner", "garnered", "interplay",
    "commendable", "groundbreaking", "unprecedented", "seamless", "seamlessly", "foster",
    "fostering", "revolutionize", "revolutionizing", "beacon", "poised", "unveil", "unveils",
)

SIGNIFICANCE_INFLATION_PHRASES = (
    "paradigm shift", "paves the way", "paving the way", "stands as a testament",
    "bridges the critical gap", "sheds new light", "marks a significant milestone",
    "of utmost importance", "game-changing", "transformative potential",
    "填补了关键空白", "具有里程碑意义", "范式转移", "颠覆性",
)

FORMULAIC_SCAFFOLD_PHRASES = (
    "it is worth noting that", "it should be noted that", "importantly, we note that",
    "in conclusion, this paper has", "to summarize, our main contributions",
    "not only does this", "in the rapidly evolving landscape", "in recent years, large",
    "值得注意的是", "需要指出的是", "总而言之，本文",
)

ACADEMIC_ABBREVS = (
    "et al", "fig", "figs", "tab", "tabs", "eq", "eqs", "sec", "secs", "app",
    "thm", "prop", "lem", "cor", "def", "assump", "rem", "cf", "i.e", "e.g",
    "vs", "v.s", "resp", "dr", "prof", "no", "vol", "pp", "approx", "wrt", "w.r.t",
)

SECTION_PATTERNS = (
    ("abstract", r"(?i)\babstract\b|摘\s*要"),
    ("introduction", r"(?i)\bintroduction\b|引\s*言|绪\s*论"),
    ("related_work", r"(?i)\b(?:related\s+work|background|preliminar(?:y|ies)|prior\s+work)\b|相关工作|背景"),
    ("method", r"(?i)\b(?:method(?:s|ology)?|approach|framework|formulation|architecture|model)\b|方\s*法|模型"),
    ("experiments", r"(?i)\b(?:experiment(?:s|al)?|evaluation|empirical|results|benchmark(?:s|ing)?)\b|实\s*验|评估"),
    ("discussion", r"(?i)\b(?:discussion|analysis|ablation(?:s)?|limitation(?:s)?)\b|讨\s*论|消融|局限"),
    ("conclusion", r"(?i)\b(?:conclusion(?:s)?|concluding|future\s+work)\b|结\s*论|总结"),
)

GROUP_FEATURES = {
    "surface": (
        "surface.mean_sentence_tokens", "surface.sentence_length_cv", "surface.sentence_burstiness",
        "surface.type_token_ratio", "surface.hapax_ratio",
        "surface.punctuation_density", "surface.citation_density",
    ),
    "structure": (
        "structure.mean_paragraph_sentences", "structure.paragraph_length_cv",
        "structure.sentence_opener_repetition", "structure.transition_repetition",
        "structure.mean_adjacent_paragraph_similarity", "structure.section_density",
    ),
    "rhetoric": (
        "rhetoric.claim_markers_per_sentence", "rhetoric.evidence_markers_per_sentence",
        "rhetoric.contrast_markers_per_sentence", "rhetoric.limitation_markers_per_sentence",
        "rhetoric.hedge_markers_per_sentence", "rhetoric.first_person_per_100_tokens",
    ),
}


def _round(value: float) -> float:
    return round(float(value), 6)


def mean(values: Iterable[float]) -> float:
    items = list(values)
    return statistics.fmean(items) if items else 0.0


def cv(values: Iterable[float]) -> float:
    items = list(values)
    avg = mean(items)
    return statistics.pstdev(items) / avg if len(items) > 1 and avg else 0.0


def burstiness(values: Iterable[float]) -> float:
    """Goh-Barabasi burstiness parameter B = (sigma - mu) / (sigma + mu) in [-1, 1].

    Metronomic LLM-like sentence lengths push B toward -1; varied human cadence raises B.
    """
    items = list(values)
    if len(items) < 2:
        return 0.0
    mu = mean(items)
    sd = statistics.pstdev(items)
    return (sd - mu) / (sd + mu) if (sd + mu) > 0 else 0.0


def detect_submission_red_flags(raw_text: str) -> list[dict[str, str]]:
    """Scan raw manuscript text (before stripping) for hard submission hygiene red lines."""
    flags: list[dict[str, str]] = []
    placeholder_patterns = [
        (r"\[(?:TODO|TBD|FIXME|INSERT|ELABORATE|FILL)[^\]]*\]", "unfilled_placeholder"),
        (r"\[tasks with required disclosure\]|\[Elaborate\.\]", "unfilled_ai_disclosure_template"),
        (r"\b(?:metrics|results|numbers)\s+are\s+being\s+computed\b", "unfinished_experiment_table"),
        (r"\\cite\w*\{\s*\}", "empty_latex_citation"),
        (r"\(\?\)|\?\?(?=[,.;:\s\])])", "unresolved_reference_or_citation"),
    ]
    for pat, kind in placeholder_patterns:
        for m in re.finditer(pat, raw_text, flags=re.IGNORECASE):
            start = max(0, m.start() - 40)
            end = min(len(raw_text), m.end() + 40)
            snippet = re.sub(r"\s+", " ", raw_text[start:end]).strip()
            flags.append({"kind": kind, "match": m.group(0), "context": snippet})
            if len(flags) >= 15:
                return flags
    return flags


def clean_academic_text(text: str, is_latex: bool | None = None) -> str:
    """Clean LaTeX or Markdown academic source so equations/tables do not corrupt prose stylometry."""
    if is_latex is None:
        is_latex = bool(re.search(r"\\(?:documentclass|begin\{document\}|section\*?\{|cite\w*\{)", text))
    if not is_latex:
        # Strip fenced code blocks in Markdown while keeping prose & headings
        cleaned = re.sub(r"```[\s\S]*?```", " ", text)
        return cleaned

    s = text
    # Strip unescaped LaTeX comments
    s = re.sub(r"(?<!\\)%[^\n]*", "", s)
    # Extract document body if \begin{document} exists
    m_doc = re.search(r"\\begin\{document\}([\s\S]*?)(?:\\end\{document\}|$)", s)
    if m_doc:
        s = m_doc.group(1)
    # Remove bibliography environments
    s = re.sub(r"\\begin\{thebibliography\}[\s\S]*?\\end\{thebibliography\}", "", s)
    # Extract captions from floats before removing tabular/figure bodies
    captions = re.findall(r"\\caption(?:\[[^\]]*\])?\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}", s)
    s = re.sub(
        r"\\begin\{(?:table|tabular|tabularx|longtable|figure|algorithm|algorithmic|lstlisting|minted|tikzpicture)\*?\}[\s\S]*?\\end\{(?:table|tabular|tabularx|longtable|figure|algorithm|algorithmic|lstlisting|minted|tikzpicture)\*?\}",
        "\n\n",
        s,
    )
    # Mask display and inline math
    s = re.sub(r"\\begin\{(?:equation|align|gather|multline|eqnarray|math)\*?\}[\s\S]*?\\end\{(?:equation|align|gather|multline|eqnarray|math)\*?\}", " equation ", s)
    s = re.sub(r"\$\$[\s\S]*?\$\$|\\\[[\s\S]*?\\\]", " equation ", s)
    s = re.sub(r"(?<!\\)\$[^$\n]+?(?<!\\)\$|\\\([^\n]+?\\\)", " math ", s)
    # Preserve citations as canonical [1] marker so citation_density stays exact
    s = re.sub(r"~?\\cite\w*(?:\[[^\]]*\])*\{[^}]+\}", " [1] ", s)
    s = re.sub(r"~?\\(?:C|c)?ref\{[^}]+\}|~?\\eqref\{[^}]+\}", " Fig. 1 ", s)
    # Convert section headers to Markdown headings so section_count works uniformly
    s = re.sub(r"\\section\*?(?:\[[^\]]*\])?\{([^}]+)\}", r"\n\n# \1\n\n", s)
    s = re.sub(r"\\subsection\*?(?:\[[^\]]*\])?\{([^}]+)\}", r"\n\n## \1\n\n", s)
    s = re.sub(r"\\subsubsection\*?(?:\[[^\]]*\])?\{([^}]+)\}", r"\n\n### \1\n\n", s)
    s = re.sub(r"\\paragraph\*?\{([^}]+)\}", r"\n\n\1. ", s)
    # Unwrap inline formatting commands (\textbf{...}, \emph{...}, \textit{...})
    for _ in range(3):
        s = re.sub(r"\\(?:textbf|textit|emph|texttt|textrm|underline|textsc)\{([^{}]*)\}", r"\1", s)
    # Remove remaining stray LaTeX commands (\label, \vspace, \noindent, etc.)
    s = re.sub(r"\\(?:label|vspace|hspace|centering|noindent|maketitle|input|include|bibliographystyle|bibliography)(?:\[[^\]]*\])?(?:\{[^}]*\})?", " ", s)
    s = re.sub(r"\\item\b", "\n- ", s)
    s = re.sub(r"\\[a-zA-Z@]+\*?", " ", s)
    s = re.sub(r"[{}]", " ", s)
    if captions:
        s = s + "\n\n" + "\n\n".join(captions)
    return s


def split_academic_sections(text: str) -> dict[str, str]:
    """Split cleaned Markdown/LaTeX academic text into canonical section buckets."""
    cleaned = clean_academic_text(text)
    heading_re = re.compile(r"(?m)^(?:#{1,4}\s+(.+)|\s*\d+(?:\.\d+)*[.)]?\s+([A-Z][^\n]{1,70}))$")
    matches = list(heading_re.finditer(cleaned))
    if not matches:
        return {"full": cleaned}
    sections: dict[str, list[str]] = {}
    preamble = cleaned[: matches[0].start()].strip()
    if len(preamble) > 120:
        sections.setdefault("abstract", []).append(preamble)
    for idx, m in enumerate(matches):
        title = (m.group(1) or m.group(2) or "").strip()
        body_start = m.end()
        body_end = matches[idx + 1].start() if idx + 1 < len(matches) else len(cleaned)
        body = cleaned[body_start:body_end].strip()
        if not body:
            continue
        bucket = "other"
        for canonical, pat in SECTION_PATTERNS:
            if re.search(pat, title):
                bucket = canonical
                break
        sections.setdefault(bucket, []).append(body)
    return {k: "\n\n".join(v) for k, v in sections.items() if "\n\n".join(v).strip()}


def detect_language(text: str) -> str:
    cjk = len(re.findall(r"[\u3400-\u9fff]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    if cjk > latin * 0.35:
        return "zh"
    return "en" if latin else "unknown"


def tokenize(text: str, language: str) -> list[str]:
    latin = [token.lower() for token in re.findall(r"[A-Za-z]+(?:[-'][A-Za-z]+)*", text)]
    cjk_tokens: list[str] = []
    for run in re.findall(r"[\u3400-\u9fff]+", text):
        cjk_tokens.extend(run[i : i + 2] for i in range(max(1, len(run) - 1)))
    return cjk_tokens + latin if language == "zh" else latin + cjk_tokens


def split_sentences(text: str) -> list[str]:
    # Protect academic abbreviations before sentence splitting
    cleaned = re.sub(r"(?m)^#{1,6}\s+[^\n]+$", "", text)
    cleaned = re.sub(r"\s+", " ", cleaned.strip())
    if not cleaned:
        return []
    abbr_pat = r"\b(?:" + "|".join(re.escape(a) for a in ACADEMIC_ABBREVS) + r")\."
    protected = re.sub(abbr_pat, lambda m: m.group(0)[:-1] + "<DOT>", cleaned, flags=re.IGNORECASE)
    # Also protect single initials (e.g. "A. Einstein") and decimal numbers
    protected = re.sub(r"\b([A-Z])\.(?=\s+[A-Z])", r"\1<DOT>", protected)
    pieces = re.split(r"(?<=[.!?。！？])\s+|(?<=[。！？])", protected)
    return [piece.replace("<DOT>", ".").strip() for piece in pieces if piece.replace("<DOT>", ".").strip()]


def split_paragraphs(text: str) -> list[str]:
    blocks = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    return [b for b in blocks if not re.match(r"^#{1,6}\s+\S+$", b)]


def marker_count(text: str, phrases: Iterable[str]) -> int:
    lowered = text.lower()
    return sum(
        len(re.findall(rf"(?<!\w){re.escape(phrase)}(?!\w)", lowered))
        if phrase.isascii() else lowered.count(phrase)
        for phrase in phrases
    )


def cosine(counter_a: Counter[str], counter_b: Counter[str]) -> float:
    if not counter_a or not counter_b:
        return 0.0
    numerator = sum(counter_a[key] * counter_b[key] for key in set(counter_a) & set(counter_b))
    denominator = math.sqrt(sum(v * v for v in counter_a.values()) * sum(v * v for v in counter_b.values()))
    return numerator / denominator if denominator else 0.0


def section_count(text: str) -> int:
    markdown = re.findall(r"(?m)^#{1,6}\s+\S", text)
    latex = re.findall(r"\\(?:sub)*section\*?\s*\{", text)
    numbered = re.findall(r"(?m)^\s*\d+(?:\.\d+)*[.)]?\s+[A-Z][^\n]{1,80}$", text)
    return len(markdown) + len(latex) + len(numbered)


def compute_function_word_freqs(tokens: list[str], language: str) -> dict[str, float]:
    vocab = FUNCTION_WORDS_ZH if language == "zh" else FUNCTION_WORDS_EN
    total = max(1, len(tokens))
    counts = Counter(tokens)
    return {w: _round(counts.get(w, 0) * 1000.0 / total) for w in vocab}


def analyze_homogenization(cleaned_text: str, raw_text: str, tokens: list[str], sentences: list[str]) -> dict[str, Any]:
    """Interpretable Kobak/Chakrabarty academic homogenization & hygiene signals (NEVER an AI probability)."""
    total_tok = max(1, len(tokens))
    tok_counts = Counter(tokens)
    excess_hits = {w: tok_counts[w] for w in EXCESS_STYLE_WORDS_EN if tok_counts.get(w, 0) > 0}
    excess_total = sum(excess_hits.values())
    excess_per_1k = _round(excess_total * 1000.0 / total_tok)

    low = cleaned_text.lower()
    inflation_hits = [p for p in SIGNIFICANCE_INFLATION_PHRASES if p in low]
    scaffold_hits = [p for p in FORMULAIC_SCAFFOLD_PHRASES if p in low]
    not_only_count = len(re.findall(r"\bnot only\b[\s\S]{1,120}?\bbut also\b", low))
    em_dash_per_1k = _round((raw_text.count("—") + raw_text.count("---")) * 1000.0 / total_tok)

    # Locate up to 6 concrete sentences containing excess style words or inflation phrases
    flagged_passages: list[dict[str, Any]] = []
    watch_terms = list(excess_hits.keys()) + inflation_hits + scaffold_hits
    if watch_terms:
        for idx, sent in enumerate(sentences, 1):
            s_low = sent.lower()
            matched = [t for t in watch_terms if re.search(rf"(?<!\w){re.escape(t)}(?!\w)" if t.isascii() else re.escape(t), s_low)]
            if matched:
                flagged_passages.append({
                    "sentence_index": idx,
                    "triggers": matched[:4],
                    "excerpt": sent[:220],
                })
            if len(flagged_passages) >= 6:
                break

    red_flags = detect_submission_red_flags(raw_text)
    return {
        "excess_style_word_count": excess_total,
        "excess_style_words_per_1k_tokens": excess_per_1k,
        "excess_style_word_hits": dict(sorted(excess_hits.items(), key=lambda kv: -kv[1])[:15]),
        "significance_inflation_hits": inflation_hits,
        "formulaic_scaffold_hits": scaffold_hits,
        "not_only_but_also_count": not_only_count,
        "em_dash_per_1k_tokens": em_dash_per_1k,
        "submission_red_flags": red_flags,
        "flagged_passages": flagged_passages,
    }


def flatten_numeric(data: dict[str, Any], prefix: str = "") -> dict[str, float]:
    result: dict[str, float] = {}
    for key, value in data.items():
        if key in {"function_words", "homogenization", "sections_detected"}:
            continue
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            result.update(flatten_numeric(value, path))
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            result[path] = float(value)
    return result


def analyze_text(text: str, source: str = "inline") -> dict[str, Any]:
    raw_sections = section_count(text)
    cleaned = clean_academic_text(text)
    language = detect_language(cleaned)
    tokens = tokenize(cleaned, language)
    sentences = split_sentences(cleaned)
    paragraphs = split_paragraphs(cleaned)
    sentence_lengths = [len(tokenize(sentence, language)) for sentence in sentences]
    paragraph_sentence_counts = [len(split_sentences(paragraph)) for paragraph in paragraphs]
    counts = Counter(tokens)
    unique = len(counts)
    hapax = sum(1 for value in counts.values() if value == 1)

    openers = []
    for sentence in sentences:
        sentence_tokens = tokenize(sentence, language)
        if sentence_tokens:
            openers.append(" ".join(sentence_tokens[: min(2, len(sentence_tokens))]))
    opener_repetition = 1 - len(set(openers)) / len(openers) if openers else 0.0

    transition_counts = [marker_count(cleaned, (phrase,)) for phrase in MARKERS["transition"]]
    used_transitions = sum(transition_counts)
    transition_repetition = max(transition_counts) / used_transitions if used_transitions else 0.0

    paragraph_vectors = [Counter(tokenize(paragraph, language)) for paragraph in paragraphs]
    adjacent_similarity = [cosine(a, b) for a, b in zip(paragraph_vectors, paragraph_vectors[1:])]
    sections = max(raw_sections, section_count(cleaned))
    citations = len(re.findall(r"\[[0-9,\-\s]+\]|\([^)]*(?:19|20)\d{2}[a-z]?[^)]*\)|\\cite\w*\{", text))
    punctuation = len(re.findall(r"[,.;:!?，。；：！？、]", cleaned))
    digits = len(re.findall(r"\d", cleaned))
    first_person = marker_count(cleaned, ("we", "our", "ours", "我们", "本文"))

    rhetoric = {}
    denominator = max(1, len(sentences))
    for name in ("claim", "evidence", "contrast", "limitation", "hedge"):
        rhetoric[f"{name}_markers_per_sentence"] = _round(marker_count(cleaned, MARKERS[name]) / denominator)
    rhetoric["first_person_per_100_tokens"] = _round(first_person * 100 / max(1, len(tokens)))

    sec_map = split_academic_sections(text)
    fw_freqs = compute_function_word_freqs(tokens, language)
    homog = analyze_homogenization(cleaned, text, tokens, sentences)

    warnings = []
    if len(tokens) < 200:
        warnings.append("Short text: style estimates are unstable below roughly 200 tokens.")
    if len(paragraphs) < 3:
        warnings.append("Fewer than three paragraphs: structural comparisons are weak.")
    if language != "en":
        warnings.append("Non-English tokenization is heuristic; do not compare directly with English profiles.")

    return {
        "schema_version": SCHEMA_VERSION,
        "source": source,
        "language": language,
        "sections_detected": sorted(sec_map.keys()),
        "counts": {
            "characters": len(cleaned), "raw_characters": len(text), "tokens": len(tokens),
            "sentences": len(sentences), "paragraphs": len(paragraphs), "sections": sections,
        },
        "surface": {
            "mean_sentence_tokens": _round(mean(sentence_lengths)),
            "sentence_length_cv": _round(cv(sentence_lengths)),
            "sentence_burstiness": _round(burstiness(sentence_lengths)),
            "type_token_ratio": _round(unique / max(1, len(tokens))),
            "hapax_ratio": _round(hapax / max(1, unique)),
            "punctuation_density": _round(punctuation / max(1, len(cleaned))),
            "digit_density": _round(digits / max(1, len(cleaned))),
            "citation_density": _round(citations / max(1, len(sentences))),
        },
        "structure": {
            "mean_paragraph_sentences": _round(mean(paragraph_sentence_counts)),
            "paragraph_length_cv": _round(cv(paragraph_sentence_counts)),
            "sentence_opener_repetition": _round(opener_repetition),
            "transition_repetition": _round(transition_repetition),
            "mean_adjacent_paragraph_similarity": _round(mean(adjacent_similarity)),
            "max_adjacent_paragraph_similarity": _round(max(adjacent_similarity, default=0.0)),
            "section_density": _round(sections / max(1, len(paragraphs))),
        },
        "rhetoric": rhetoric,
        "function_words": fw_freqs,
        "homogenization": homog,
        "warnings": warnings,
    }


def collect_text_files(input_dir: Path) -> list[Path]:
    return sorted(path for path in input_dir.rglob("*") if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES)


def _compute_eder_cosine_delta(candidate_fw: dict[str, float], profile_fw: dict[str, dict[str, float]]) -> float | None:
    """Eder's z-scored Cosine Similarity over top function words, mapped to [0, 100]."""
    if not candidate_fw or not profile_fw:
        return None
    common = [w for w in profile_fw if w in candidate_fw]
    if len(common) < 10:
        return None
    # Rank by corpus mean frequency (top 50 most frequent function words)
    common.sort(key=lambda w: -float(profile_fw[w].get("mean", 0.0)))
    top_words = common[:50]

    # Z-score candidate vs corpus center; compute mean standardized distance (Burrows Classic Delta)
    # and Cosine similarity on standardized rates (Eder's Cosine Delta)
    z_diffs = []
    vec_c = []
    vec_p = []
    for w in top_words:
        mu = float(profile_fw[w].get("mean", 0.0))
        sd = max(float(profile_fw[w].get("std", 0.0)), mu * 0.20, 0.25)
        val = float(candidate_fw.get(w, 0.0))
        z_diffs.append(min(abs(val - mu) / sd, 4.0))
        vec_c.append(val / sd)
        vec_p.append(mu / sd)
    dot = sum(a * b for a, b in zip(vec_c, vec_p))
    na = math.sqrt(sum(a * a for a in vec_c))
    nb = math.sqrt(sum(b * b for b in vec_p))
    cos_sim = (dot / (na * nb)) if (na > 0 and nb > 0) else 0.0
    burrows_score = 100.0 * math.exp(-0.50 * mean(z_diffs))
    cosine_score = max(0.0, min(100.0, 100.0 * (cos_sim ** 2)))
    return round(0.55 * cosine_score + 0.45 * burrows_score, 1)


def _extract_signature_traits(features: dict[str, dict[str, float]]) -> list[str]:
    traits: list[str] = []
    hedge = features.get("rhetoric.hedge_markers_per_sentence", {}).get("mean", 0.0)
    fp = features.get("rhetoric.first_person_per_100_tokens", {}).get("mean", 0.0)
    sent_len = features.get("surface.mean_sentence_tokens", {}).get("mean", 0.0)
    sent_cv = features.get("surface.sentence_length_cv", {}).get("mean", 0.0)
    contrast = features.get("rhetoric.contrast_markers_per_sentence", {}).get("mean", 0.0)
    evidence = features.get("rhetoric.evidence_markers_per_sentence", {}).get("mean", 0.0)

    if hedge <= 0.03:
        traits.append(f"Direct Unhedged Modality (hedge={hedge:.2f}/sent)")
    elif hedge >= 0.15:
        traits.append(f"Cautious Epistemic Hedging (hedge={hedge:.2f}/sent)")
    if fp >= 0.80:
        traits.append(f"Strong Active Authorial 'We' ({fp:.2f}/100 tok)")
    elif fp <= 0.25:
        traits.append(f"Impersonal Passive Voice ({fp:.2f}/100 tok)")
    if sent_cv >= 0.42:
        traits.append(f"High Syntactic Cadence Variation (CV={sent_cv:.2f}, mean={sent_len:.1f} tok)")
    else:
        traits.append(f"Controlled Sentence Cadence (CV={sent_cv:.2f}, mean={sent_len:.1f} tok)")
    if contrast >= 0.18:
        traits.append(f"Contrast-Driven Argumentation ({contrast:.2f}/sent)")
    if evidence >= 0.22:
        traits.append(f"High Explicit Evidence Anchoring ({evidence:.2f}/sent)")
    return traits[:4]


def _build_profile_from_analyses(analyses: list[dict[str, Any]], kind: str, name: str | None = None) -> dict[str, Any]:
    languages = Counter(item["language"] for item in analyses)
    flattened = [flatten_numeric(item) for item in analyses]
    feature_names = sorted(set.intersection(*(set(item) for item in flattened)))
    features: dict[str, dict[str, float]] = {}
    for feature in feature_names:
        if feature.startswith("counts."):
            continue
        values = [item[feature] for item in flattened]
        features[feature] = {
            "mean": _round(mean(values)),
            "std": _round(statistics.pstdev(values) if len(values) > 1 else 0.0),
            "min": _round(min(values)),
            "max": _round(max(values)),
        }

    # Aggregate function-word distributions for Eder's Cosine Delta
    fw_keys = sorted(set().union(*(item.get("function_words", {}).keys() for item in analyses)))
    fw_stats: dict[str, dict[str, float]] = {}
    for w in fw_keys:
        vals = [float(item.get("function_words", {}).get(w, 0.0)) for item in analyses]
        fw_stats[w] = {
            "mean": _round(mean(vals)),
            "std": _round(statistics.pstdev(vals) if len(vals) > 1 else 0.0),
        }

    return {
        "schema_version": SCHEMA_VERSION,
        "profile_kind": kind,
        "name": name or f"{kind}-profile",
        "corpus": {
            "document_count": len(analyses),
            "languages": dict(languages),
            "sources": [str(item.get("source", "")) for item in analyses],
        },
        "signature_traits": _extract_signature_traits(features),
        "features": features,
        "function_words": fw_stats,
        "limitations": [
            "This profile describes the supplied corpus, not an author's identity or a venue's universal standard.",
            "Alignment is less reliable with fewer than five documents or mismatched genres/languages.",
        ],
    }


def build_profile(paths: list[Path], kind: str, name: str | None = None) -> dict[str, Any]:
    if kind not in {"author", "target"}:
        raise ValueError("Profile kind must be 'author' or 'target'.")
    if not paths:
        raise ValueError("No supported text files found.")
    analyses = [analyze_text(path.read_text(encoding="utf-8"), str(path)) for path in paths]
    profile = _build_profile_from_analyses(analyses, kind, name)

    # Leave-One-Document-Out (LODO) self-consistency baseline when >= 3 docs share a language
    if len(analyses) >= 3:
        lodo_scores: list[float] = []
        for idx in range(len(analyses)):
            rest = analyses[:idx] + analyses[idx + 1 :]
            sub_prof = _build_profile_from_analyses(rest, kind, name)
            comp = compare_profile(analyses[idx], sub_prof)
            if comp.get("applicable") and comp.get("overall_alignment") is not None:
                lodo_scores.append(float(comp["overall_alignment"]))
        if len(lodo_scores) >= 3:
            sd = statistics.pstdev(lodo_scores)
            se = sd / math.sqrt(len(lodo_scores))
            profile["lodo_self_consistency"] = {
                "mean_alignment": round(mean(lodo_scores), 1),
                "std_alignment": round(sd, 1),
                "ci95_low": round(max(0.0, mean(lodo_scores) - 1.96 * se), 1),
                "ci95_high": round(min(100.0, mean(lodo_scores) + 1.96 * se), 1),
                "min_alignment": round(min(lodo_scores), 1),
                "max_alignment": round(max(lodo_scores), 1),
            }
    return profile


def load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def compare_profile(analysis: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    candidate = flatten_numeric(analysis)
    document_count = int(profile.get("corpus", {}).get("document_count", 0))
    profile_languages = profile.get("corpus", {}).get("languages", {})
    if analysis.get("language") not in profile_languages:
        return {
            "profile_name": profile.get("name"),
            "profile_kind": profile.get("profile_kind"),
            "applicable": False,
            "overall_alignment": None,
            "stylometry_cosine_delta": None,
            "confidence": "low",
            "groups": {},
            "interpretation": "Not computed because the candidate language is absent from the profile corpus.",
        }
    groups: dict[str, Any] = {}
    for group, names in GROUP_FEATURES.items():
        deviations = []
        details = []
        for name in names:
            stats = profile.get("features", {}).get(name)
            if not stats or name not in candidate:
                continue
            center = float(stats["mean"])
            scale = max(float(stats.get("std", 0.0)), abs(center) * 0.10, 0.025)
            z_score = abs(candidate[name] - center) / scale
            deviations.append(min(z_score, 4.0))
            details.append({
                "feature": name, "candidate": _round(candidate[name]),
                "corpus_mean": _round(center), "standardized_deviation": _round(z_score),
            })
        avg_deviation = mean(deviations)
        groups[group] = {
            "alignment": round(100 * math.exp(-0.55 * avg_deviation)) if deviations else None,
            "features_compared": len(deviations),
            "largest_deviations": sorted(details, key=lambda item: item["standardized_deviation"], reverse=True)[:3],
        }

    stylo_delta = _compute_eder_cosine_delta(
        analysis.get("function_words", {}),
        profile.get("function_words", {}),
    )
    if stylo_delta is not None and profile.get("profile_kind") == "author":
        groups["stylometry"] = {
            "alignment": round(stylo_delta),
            "features_compared": min(50, len(profile.get("function_words", {}))),
            "largest_deviations": [],
        }

    valid = [value["alignment"] for value in groups.values() if value["alignment"] is not None]
    token_count = int(analysis.get("counts", {}).get("tokens", 0))
    confidence = "low" if document_count < 5 or token_count < 200 else "moderate" if document_count < 10 else "higher"
    overall = round(mean(valid)) if valid else None

    lodo = profile.get("lodo_self_consistency")
    within_band = None
    if lodo and overall is not None:
        floor = lodo["mean_alignment"] - max(1.5 * lodo["std_alignment"], 6.0)
        within_band = overall >= floor

    return {
        "profile_name": profile.get("name"),
        "profile_kind": profile.get("profile_kind"),
        "applicable": True,
        "overall_alignment": overall,
        "stylometry_cosine_delta": stylo_delta,
        "within_lodo_band": within_band,
        "lodo_reference": lodo,
        "confidence": confidence,
        "groups": groups,
        "interpretation": "Corpus-relative similarity (surface/structure/rhetoric + Eder function-word Cosine Delta), not authorship proof or quality assessment.",
    }


def diagnostics(analysis: dict[str, Any]) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    surface = analysis["surface"]
    structure = analysis["structure"]
    rhetoric = analysis["rhetoric"]
    homog = analysis.get("homogenization", {})

    if homog.get("submission_red_flags"):
        kinds = ", ".join(sorted({f["kind"] for f in homog["submission_red_flags"]}))
        findings.append({
            "area": "submission hygiene red-line",
            "severity": "high",
            "observation": f"Detected {len(homog['submission_red_flags'])} unfinished placeholder or unresolved citation/ref markers ({kinds}).",
            "action": "Resolve every placeholder bracket, '(?)', and unfinished table note before submission.",
        })
    if homog.get("excess_style_words_per_1k_tokens", 0.0) >= 3.0 or homog.get("excess_style_word_count", 0) >= 4:
        top_w = ", ".join(f"{w}({c})" for w, c in list(homog.get("excess_style_word_hits", {}).items())[:6])
        findings.append({
            "area": "post-2022 excess style vocabulary",
            "severity": "medium",
            "observation": f"High density of post-2022 homogenized style words ({homog['excess_style_words_per_1k_tokens']:.1f}/1k tok: {top_w}; per Kobak et al. Science Advances).",
            "action": "Replace generic stylistic intensifiers with domain-specific mechanisms and concrete quantities.",
        })
    if homog.get("significance_inflation_hits") or homog.get("formulaic_scaffold_hits"):
        hits = (homog.get("significance_inflation_hits", []) + homog.get("formulaic_scaffold_hits", []))[:4]
        findings.append({
            "area": "rhetorical homogenization",
            "severity": "medium",
            "observation": f"Detected promotional inflation or chatbot scaffolding phrases ({', '.join(hits)}).",
            "action": "Cut meta-commentary and significance puffery; let controlled experimental deltas carry the emphasis.",
        })
    if analysis["counts"]["sentences"] >= 8 and surface.get("sentence_burstiness", 0.0) < -0.72:
        findings.append({
            "area": "metronomic sentence cadence",
            "severity": "low",
            "observation": f"Uniform sentence lengths (burstiness={surface['sentence_burstiness']:.2f}, CV={surface['sentence_length_cv']:.2f}) produce a flat report-like rhythm.",
            "action": "Alternate compact thesis/transition sentences with denser evidence-bearing clauses.",
        })
    if structure["sentence_opener_repetition"] > 0.35:
        findings.append({"area": "sentence rhythm", "severity": "low", "observation": "Many sentences share the same two-token opening.", "action": "Vary the logical role and construction of repeated openings where the argument permits."})
    if structure["transition_repetition"] > 0.55:
        findings.append({"area": "transitions", "severity": "low", "observation": "One explicit transition dominates the transition inventory.", "action": "Replace mechanical connectors with explicit claim-to-evidence relationships."})
    if structure["mean_adjacent_paragraph_similarity"] > 0.65:
        findings.append({"area": "semantic progression", "severity": "medium", "observation": "Adjacent paragraphs reuse unusually similar vocabulary.", "action": "Check whether each paragraph advances a distinct argumentative step."})
    if rhetoric["claim_markers_per_sentence"] > 0.08 and rhetoric["evidence_markers_per_sentence"] < rhetoric["claim_markers_per_sentence"]:
        findings.append({"area": "claim-evidence linkage", "severity": "high", "observation": "Explicit claim markers outnumber evidence markers.", "action": "Attach each central claim to a result, citation, derivation, or clearly scoped rationale."})
    if analysis["counts"]["sentences"] >= 10 and rhetoric["limitation_markers_per_sentence"] == 0:
        findings.append({"area": "limitations", "severity": "low", "observation": "No explicit limitation language was detected.", "action": "State the most consequential boundary condition without weakening supported conclusions."})
    if surface["citation_density"] == 0 and analysis["counts"]["sentences"] >= 12:
        findings.append({"area": "scholarly grounding", "severity": "medium", "observation": "No citation pattern was detected.", "action": "Verify that background and comparative claims are attributed where required."})
    if not findings:
        findings.append({"area": "manual review", "severity": "info", "observation": "No high-threshold heuristic was triggered.", "action": "Review claims, evidence, and section purpose manually; absence of a flag is not a quality judgment."})
    return findings


def render_markdown(report: dict[str, Any]) -> str:
    lines = ["# Authorship-Aware Writing Report", "", "## Scope", "", "This is a corpus-relative writing diagnosis across four orthogonal spaces, not proof of AI use or misconduct.", ""]
    analysis = report["analysis"]
    lines += [
        "## Draft Profile", "",
        f"- Language: `{analysis['language']}` · Sections detected: `{', '.join(analysis.get('sections_detected', ['full']))}`",
        f"- Tokens / sentences / paragraphs: {analysis['counts']['tokens']} / {analysis['counts']['sentences']} / {analysis['counts']['paragraphs']}",
        f"- Sentence cadence: mean `{analysis['surface']['mean_sentence_tokens']:.1f}` tok · CV `{analysis['surface']['sentence_length_cv']:.2f}` · burstiness `{analysis['surface'].get('sentence_burstiness', 0.0):.2f}`",
        "",
    ]
    generation = report.get("generation_evidence")
    lines += ["## 1. Generation Evidence", ""]
    if generation and generation["generation_affinity"] is not None:
        display = round(generation["generation_affinity"] * 100)
        lines += [f"Calibrated distribution affinity: **{display} / 100** ({generation['confidence']} confidence).", "", "This is not the percentage of text written by AI.", ""]
    else:
        lines += ["Unavailable. Local stylometry is never translated into an uncalibrated AI-authorship percentage.", ""]
    for idx, (key, label) in enumerate((("author_alignment", "Author Alignment"), ("target_alignment", "Target-Style Alignment")), 2):
        comparison = report.get(key)
        if comparison:
            lines += [f"## {idx}. {label}", ""]
            if not comparison.get("applicable", True):
                lines += [comparison["interpretation"], ""]
                continue
            lodo = comparison.get("lodo_reference")
            lodo_note = f" (corpus LODO self-consistency: `{lodo['mean_alignment']} ± {lodo['std_alignment']}`)" if lodo else ""
            lines += [f"Overall corpus-relative alignment: **{comparison['overall_alignment']} / 100** ({comparison['confidence']} confidence){lodo_note}", ""]
            for group, value in comparison["groups"].items():
                lines.append(f"- {group.title()}: {value['alignment']} / 100")
            lines.append("")

    homog = analysis.get("homogenization", {})
    lines += ["## 4. Scientific Argument & Homogenization Diagnostics", ""]
    lines.append(
        f"- **Post-2022 Excess Style Vocabulary (Kobak et al. lexicon)**: `{homog.get('excess_style_word_count', 0)}` hits "
        f"(`{homog.get('excess_style_words_per_1k_tokens', 0.0):.2f}` / 1k tokens)"
    )
    if homog.get("submission_red_flags"):
        lines.append(f"- **Submission Hygiene Red Flags**: **{len(homog['submission_red_flags'])}** unresolved placeholder/citation issue(s)!")
    lines.append("")
    for finding in report["diagnostics"]:
        lines.append(f"- **{finding['area'].title()}**: {finding['observation']} {finding['action']}")
    if homog.get("flagged_passages"):
        lines += ["", "### Passage-Level Homogenization Anchors", ""]
        for p in homog["flagged_passages"]:
            lines.append(f"- Sentence {p['sentence_index']} (`{', '.join(p['triggers'])}`): \"{p['excerpt']}\"")
    lines += ["", "## Limitations", ""]
    for item in analysis["warnings"] + report["limitations"]:
        lines.append(f"- {item}")
    return "\n".join(lines) + "\n"


@dataclass(frozen=True)
class SignalResult:
    generation_affinity: float | None
    confidence: str
    calibrated_count: int
    ignored_count: int
    evidence: list[dict[str, Any]]


def fuse_signals(payload: dict[str, Any], text_characters: int) -> SignalResult:
    calibrated = []
    evidence = []
    ignored = 0
    for signal in payload.get("signals", []):
        value = signal.get("value")
        if not isinstance(value, (int, float)) or not 0 <= value <= 1:
            raise ValueError(f"Signal {signal.get('id', '<unknown>')} must have value in [0, 1].")
        applicable = signal.get("applicable", True)
        calibration = signal.get("calibration")
        is_calibrated = (
            signal.get("score_type") == "calibrated_probability"
            and isinstance(calibration, dict)
            and REQUIRED_CALIBRATION_FIELDS.issubset(calibration)
        )
        evidence.append({**signal, "used_in_fusion": bool(applicable and is_calibrated)})
        if applicable and is_calibrated:
            calibrated.append((float(value), max(0.0, float(signal.get("weight", 1.0)))))
        else:
            ignored += 1
    total_weight = sum(weight for _, weight in calibrated)
    affinity = sum(value * weight for value, weight in calibrated) / total_weight if total_weight else None
    if not calibrated or text_characters < 800:
        confidence = "low"
    elif len(calibrated) >= 3 and text_characters >= 3000:
        confidence = "moderate"
    else:
        confidence = "limited"
    return SignalResult(_round(affinity) if affinity is not None else None, confidence, len(calibrated), ignored, evidence)
