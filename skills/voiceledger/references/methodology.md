# Methodology

## Contents

- Evidence spaces
- Local baseline
- Corpus profiles
- External detectors
- Validation design
- Research basis

## Evidence Spaces

Keep four outputs separate:

1. **Generation evidence** asks whether calibrated detector evidence resembles a known AI-generation distribution.
2. **Author alignment** asks how close observable style is to the supplied author corpus.
3. **Target-style alignment** asks how close high-level style and rhetoric are to the supplied target corpus.
4. **Scientific writing diagnosis** checks claims, evidence, limitations, clarity, and preservation constraints.

No algebra makes these interchangeable. In particular, low author alignment is not evidence of AI use, and high target alignment is not proof of quality.

## Local Baseline

The bundled scripts measure interpretable proxies:

- surface: sentence length variation, vocabulary distribution, punctuation, citations;
- structure: paragraph rhythm, repeated sentence openings, transition concentration, adjacent-paragraph lexical similarity;
- rhetoric: claim, evidence, contrast, limitation, hedge, and first-person markers.

These proxies are descriptive. Marker dictionaries are incomplete, tokenization is heuristic, and lexical similarity is not semantic understanding. Use the output to locate passages for close reading.

## Corpus Profiles

Build author and target profiles independently. Prefer at least 5 documents; 10-20 is better for a stable exploratory profile. Match language, field, document genre, section type, and career period where possible.

The bundled alignment converts average standardized deviations into a bounded 0-100 display value. It is a convenience for within-profile comparison, not a calibrated probability. Never compare an 80 from one profile to an 80 from another as if they share a population scale.

For research-grade work, replace diagonal standardized distance with a held-out, regularized metric and report confidence intervals. Split by document or author before fitting. Never leak sections from the same paper across train and test.

## External Detectors

Detector outputs are valid only under documented conditions. Record model version, language, domain, text length, preprocessing, calibration dataset, threshold policy, date, and raw output. A raw criterion, logit, label, or percentile is not a probability.

At minimum, evaluate:

- held-out source models;
- held-out domains and venues;
- short and long sections;
- non-native and multilingual writing;
- human editing, AI polishing, mixed spans, and full generation;
- paraphrase and formatting perturbations;
- false-positive rate at an operational threshold.

## Validation Design

Construct related variants from the same source content:

- original human text;
- AI-generated from outline;
- AI-polished human draft;
- human-edited AI draft;
- section-level mixed document;
- paraphrased variants.

Store provenance: document ID, author, domain, venue, section, source model/version, prompt, decoding settings, collaboration mode, edit history, and annotator notes. Split by source document and author. Report AUROC, AUPRC, calibration error, Brier score, FPR at fixed TPR, TPR at fixed FPR, and subgroup results. Use RAID as an external stress test, not as the only evaluation distribution.

## Research Basis

- [LUAR](https://github.com/llnl/luar) learns transferable authorship representations across domains. Treat it as an optional representation adapter, not an identity oracle.
- [Ghostbuster](https://github.com/vivek3141/ghostbuster) combines features from weaker language models and explicitly warns against punitive use and out-of-domain interpretation.
- [Binoculars](https://proceedings.mlr.press/v235/hans24a.html) contrasts two related language models for zero-shot detection.
- [Fast-DetectGPT](https://github.com/baoguangsheng/fast-detect-gpt) uses conditional probability curvature and requires substantial model resources for local use.
- [RAID](https://github.com/liamdugan/raid) provides cross-model, cross-domain, decoding, and adversarial evaluation data.
- [PAN 2025 Voight-Kampff](https://pan.webis.de/clef25/pan25-web/generated-content-analysis.html) includes both human-vs-AI sensitivity and human-AI collaborative text classification.
