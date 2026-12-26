"""Compare BM25 and multilingual hybrid on the same labeled corpus.

Run `python -m src.hybrid --download` first. Reports Hit@5 and mean
reciprocal rank on retrieval cases. Behavior cases are checked separately.
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

from src.hybrid import HybridIndex
from src.query_tools import expand_query
from src.smart import SmartEngine


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--expanded', action='store_true', help='Evaluate bilingual query expansion')
    parser.add_argument('--output')
    args = parser.parse_args()
    engine = SmartEngine()
    index = HybridIndex(engine.food_docs + engine.ex_docs + engine.guide_docs + engine.book_docs)
    available = {source for source, _ in index.docs}
    with open('eval/retrieval_questions.csv', encoding='utf-8', newline='') as f:
        questions = list(csv.DictReader(f))
    output = args.output or ('eval/retrieval_expanded.csv' if args.expanded else 'eval/retrieval_results.csv')
    results = []
    counts = defaultdict(list)
    for row in questions:
        gold = set(row['expected_sources'].split('|'))
        if not gold <= available:
            raise ValueError(f"Unknown sources for {row['id']}: {gold - available}")
        for mode in ('bm25', 'hybrid'):
            query = expand_query(row['query']) if args.expanded else row['query']
            sources = [s for s, _ in index.search(query, mode, 5)]
            rank = next((i for i, s in enumerate(sources, 1) if s in gold), 0)
            counts[(mode, row['language'])].append(rank)
            counts[(mode, 'all')].append(rank)
            results.append({**row, 'mode': mode, 'hit_at_5': int(rank > 0),
                            'first_relevant_rank': rank, 'top_sources': '|'.join(sources)})
    with open(output, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    for (mode, lang), ranks in sorted(counts.items()):
        hits = sum(r > 0 for r in ranks)
        mrr = sum(1 / r for r in ranks if r) / len(ranks)
        print(f'{mode:6} {lang:3} Hit@5 {hits}/{len(ranks)} = {hits/len(ranks):.1%}  MRR@5 {mrr:.3f}')
    print('Saved', Path(output))


if __name__ == '__main__':
    main()
