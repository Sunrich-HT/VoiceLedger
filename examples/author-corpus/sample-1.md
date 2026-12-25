# Evaluation Note

We evaluate calibration separately from prediction accuracy because the two quantities answer different questions. The experiment uses a held-out split and reports uncertainty across five seeds. Table 1 contains the primary comparison. Although the estimator improves average calibration, it remains sensitive to rare classes. This limitation motivates a stratified follow-up analysis.
