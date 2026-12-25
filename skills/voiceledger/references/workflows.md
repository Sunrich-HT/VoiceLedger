# Workflows

## Contents

- Draft diagnosis
- Author profile
- Target profile
- Full report
- Revision loop
- Corpus hygiene

## Draft Diagnosis

1. Extract clean text while retaining headings, citations, and paragraph boundaries.
2. Run `scripts/analyze.py` without profiles.
3. Inspect warnings before metrics.
4. Read the passages implicated by repeated openings, concentrated transitions, lexical repetition, or missing rhetorical moves.
5. Report observations and examples; do not assign AI provenance.

## Author Profile

1. Gather text the author wrote with minimal generative assistance.
2. Separate genres into different folders and profiles.
3. Remove references, publisher boilerplate, and co-author-dominated sections consistently.
4. Build with `scripts/build_profile.py --kind author`.
5. Compare candidate sections with `scripts/analyze.py --author-profile`.
6. Treat fewer than five documents as low-confidence exploratory evidence.

## Target Profile

1. Select 5-20 papers for relevance and writing quality, not prestige alone.
2. Record why each paper belongs in the corpus.
3. Compare like sections: introductions with introductions, evaluations with evaluations.
4. Build with `scripts/build_profile.py --kind target`.
5. Interpret alignment at the rhetorical and structural level.
6. Reject wording imitation and content borrowing.

## Full Report

Present:

1. Inputs, corpus composition, and preprocessing.
2. Generation evidence, or an explicit statement that calibrated evidence is unavailable.
3. Author alignment by surface, structure, and rhetoric.
4. Target alignment by the same dimensions.
5. Passage-level scientific writing findings.
6. Data and model limitations.
7. A prioritized revision plan.

Do not collapse the dimensions into one overall grade.

## Revision Loop

1. Create a fact ledger containing claims, numbers, citations, method names, and limitations.
2. Choose one revision objective, such as improving evidence linkage.
3. Revise only the necessary passages.
4. Compare the fact ledger before and after.
5. Re-run the relevant diagnostics: targeted re-checks for narrow passage edits, then both author/target profiles when the scope materially changes.
6. Accept a change only when meaning is preserved and the scientific argument improves.
7. Stop when remaining changes are cosmetic or would imitate target phrasing.

## Corpus Hygiene

- Keep raw sources read-only and write cleaned text separately.
- Store one document or comparable section per file.
- Use UTF-8 plain text, Markdown, or LaTeX.
- Preserve paragraph breaks and headings.
- Remove reference lists consistently if citation-density comparison is not desired.
- Never upload confidential manuscripts to remote detector services without authorization.
