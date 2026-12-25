# External Adapter Contract

## Input Schema

Normalize detector results to this shape:

```json
{
  "signals": [
    {
      "id": "detector-name-and-version",
      "value": 0.71,
      "score_type": "calibrated_probability",
      "weight": 1.0,
      "applicable": true,
      "calibration": {
        "dataset": "held-out-scientific-sections-v1",
        "method": "isotonic",
        "language": "en",
        "domain": "machine-learning-paper",
        "evaluated_at": "2026-08-18"
      },
      "notes": "Model and preprocessing details"
    }
  ]
}
```

Allowed `score_type` values:

- `calibrated_probability`: eligible for fusion when calibration metadata exists.
- `raw_score`: retained as evidence but not fused.
- `binary_label`: retained as evidence but not fused.

Set `applicable` to false for language, domain, length, or model-version mismatch. Preserve each detector's raw response outside this normalized record for auditability.

## Adapter Guidance

### LUAR

Use LUAR embeddings for author-space experiments. Aggregate multiple known samples, normalize embeddings consistently, and estimate distance thresholds on held-out documents. Do not interpret cosine similarity as an authorship probability without calibration.

### Binoculars And Fast-DetectGPT

Treat their native criteria as `raw_score` until calibrated on a matching validation corpus. Record the exact scoring and observer model revisions. GPU memory and model licensing are deployment concerns, so keep these adapters optional.

### Ghostbuster

Record whether the text is sent to an external API. Its published training domains do not establish validity for scientific manuscripts, multilingual text, or heavily edited hybrid writing.

### RAID

Use RAID for robustness evaluation. Do not train and test on overlapping generators, source documents, or perturbation families. Report subgroup performance and false positives, not only aggregate accuracy.

## Fusion Rule

The bundled fusion command computes a weighted mean of eligible calibrated probabilities. It is deliberately conservative and not a substitute for stacking or Bayesian model combination learned on held-out data. Correlated detectors can create false confidence; down-weight or exclude redundant signals based on validation evidence.
