# Retrieval evaluation

The pilot has 40 retrieval questions, 20 English and 20 Egyptian Arabic, plus
16 separate behavior cases. Each retrieval row names acceptable source labels.
Several book questions accept multiple relevant pages. The behavior cases check
answers and safety routing rather than retrieval rank.

Run the comparison from the project root after downloading the model.

```bash
python -m src.hybrid --download
python evaluate_retrieval.py
python evaluate_retrieval.py --expanded
python test_reported_cases.py
```

Both modes rank the same combined corpus. BM25 scores lexical matches.
Hybrid combines BM25 and quantized ONNX multilingual MiniLM ranks using
reciprocal-rank fusion. The encoder runs in a separate process to avoid
native-library import conflicts on Windows.
Hit@5 is the fraction of questions with at least one accepted source in the
first five results. MRR@5 averages the reciprocal rank of the first accepted
source, using zero when none appears.

| Query form | Retriever | English Hit@5 | Arabic Hit@5 | Overall Hit@5 |
| --- | --- | --- | --- | --- |
| Raw | BM25 | 19/20 | 0/20 | 19/40 |
| Raw | Hybrid | 19/20 | 5/20 | 24/40 |
| Expanded | BM25 | 19/20 | 19/20 | 38/40 |
| Expanded | Hybrid | 19/20 | 19/20 | 38/40 |

The raw and expanded result files contain rankings for every question. This is
a small, hand-authored development set. The Arabic glossary was developed
against these topics, so expanded results are optimistic. They do not measure
answer correctness, clinical accuracy or performance on unseen questions.
The production chat also uses intent routing and direct handlers, which this
isolated retrieval benchmark does not measure.

Next steps include independent held-out questions, broader Arabic dialects,
human review of answer grounding and separate unsupported-query evaluation.
