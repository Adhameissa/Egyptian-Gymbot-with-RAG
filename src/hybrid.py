"""Local multilingual semantic retrieval with reciprocal-rank fusion.

The model is optional and loaded from the local Hugging Face cache. Download
it explicitly with `python -m src.hybrid --download` before enabling hybrid.
"""
import os
import threading

import numpy as np
from rank_bm25 import BM25Okapi
from .query_tools import normalize

MODEL = 'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
_model = None
_lock = threading.Lock()


def get_model(download=False):
    global _model
    with _lock:
        if _model is None:
            # Transformers may otherwise import an incompatible TensorFlow stack.
            os.environ.setdefault('USE_TF', '0')
            import torch
            torch.set_num_threads(min(torch.get_num_threads(), 4))
            from sentence_transformers import SentenceTransformer
            _model = SentenceTransformer(MODEL, device='cpu', local_files_only=not download)
        return _model


def tokens(text):
    import re
    return re.findall(r'\w+', normalize(text)) or ['empty']


class HybridIndex:
    """A single shared corpus for fair BM25 and hybrid evaluation."""
    def __init__(self, docs):
        self.docs = list(docs)
        self.texts = [f'{source}: {text}' for source, text in self.docs]
        self.bm25 = BM25Okapi([tokens(t) for t in self.texts])
        self.vectors = None

    def enable_semantic(self):
        if self.vectors is None:
            self.vectors = get_model().encode(self.texts, normalize_embeddings=True,
                                               show_progress_bar=False, batch_size=32)

    def rank(self, query, mode='bm25', k=5, allowed=None):
        scores = self.bm25.get_scores(tokens(query))
        lexical = [int(i) for i in np.argsort(scores)[::-1]
                   if scores[i] > 0 and (allowed is None or int(i) in allowed)]
        if mode == 'bm25':
            return lexical[:k]
        if mode != 'hybrid':
            raise ValueError('mode must be bm25 or hybrid')
        self.enable_semantic()
        vector = get_model().encode([query], normalize_embeddings=True, show_progress_bar=False)[0]
        similarity = self.vectors @ vector
        semantic = [int(i) for i in np.argsort(similarity)[::-1]
                    if allowed is None or int(i) in allowed][:max(20, k * 4)]
        # Reciprocal-rank fusion avoids mixing incompatible score scales.
        fused = {}
        for ranking in (lexical[:max(20, k * 4)], semantic):
            for rank, i in enumerate(ranking, 1):
                fused[i] = fused.get(i, 0) + 1 / (60 + rank)
        return sorted(fused, key=lambda i: (-fused[i], i))[:k]

    def search(self, query, mode='bm25', k=5, allowed=None):
        return [self.docs[i] for i in self.rank(query, mode, k, allowed)]


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--download', action='store_true')
    args = parser.parse_args()
    if args.download:
        get_model(download=True)
        print('Multilingual model is ready in the local cache.')
    else:
        parser.print_help()
