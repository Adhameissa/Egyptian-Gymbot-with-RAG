"""Local multilingual retrieval using a quantized ONNX encoder and BM25.

Download the encoder with `python -m src.hybrid --download`. The download
only caches files and never loads model weights into PyTorch.
"""
import atexit
import json
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi
from .query_tools import normalize

MODEL = 'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
MODEL_FILE = 'onnx/model_quint8_avx2.onnx'
MODEL_FILES = [MODEL_FILE, 'tokenizer.json', 'tokenizer_config.json',
               'config.json', 'sentence_bert_config.json', '1_Pooling/config.json']
_model = None
_lock = threading.Lock()


def download_model():
    """Download only the quantized encoder and tokenizer files."""
    from huggingface_hub import snapshot_download
    return snapshot_download(MODEL, allow_patterns=MODEL_FILES)


class OnnxEncoder:
    """Mean-pool the quantized model's token embeddings on the CPU."""

    def __init__(self):
        import json
        from pathlib import Path
        from huggingface_hub import hf_hub_download
        import onnxruntime as ort
        from tokenizers import Tokenizer

        def cached(name):
            return hf_hub_download(MODEL, name, local_files_only=True)

        model_path = cached(MODEL_FILE)
        self.tokenizer = Tokenizer.from_file(cached('tokenizer.json'))
        config = json.loads(Path(cached('config.json')).read_text(encoding='utf-8'))
        limits = json.loads(Path(cached('sentence_bert_config.json')).read_text(encoding='utf-8'))
        self.tokenizer.enable_truncation(max_length=int(limits.get('max_seq_length', 128)))
        pad_id = int(config.get('pad_token_id', 1))
        self.tokenizer.enable_padding(pad_id=pad_id, pad_token=self.tokenizer.id_to_token(pad_id) or '<pad>')
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        options.inter_op_num_threads = 1
        options.enable_cpu_mem_arena = False
        self.session = ort.InferenceSession(model_path, sess_options=options,
                                            providers=['CPUExecutionProvider'])

    def encode(self, texts, normalize_embeddings=True, show_progress_bar=False, batch_size=8):
        batches = []
        # Small batches keep peak memory bounded on Windows.
        batch_size = min(batch_size, 8)
        for start in range(0, len(texts), batch_size):
            encoded = self.tokenizer.encode_batch(list(texts[start:start + batch_size]))
            ids = np.asarray([x.ids for x in encoded], dtype=np.int64)
            mask = np.asarray([x.attention_mask for x in encoded], dtype=np.int64)
            types = np.asarray([x.type_ids for x in encoded], dtype=np.int64)
            inputs = {'input_ids': ids, 'attention_mask': mask, 'token_type_ids': types}
            feed = {x.name: inputs[x.name] for x in self.session.get_inputs()}
            hidden = self.session.run(None, feed)[0]
            weights = mask[..., None].astype(np.float32)
            pooled = (hidden * weights).sum(axis=1) / np.maximum(weights.sum(axis=1), 1)
            if normalize_embeddings:
                pooled = pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12)
            batches.append(pooled)
        return np.concatenate(batches, axis=0)


class EncoderWorker:
    """Keep ONNX native libraries separate from Streamlit's pandas process."""

    def __init__(self):
        flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        self.process = subprocess.Popen(
            [sys.executable, '-u', '-m', 'src.onnx_worker'],
            cwd=str(Path(__file__).resolve().parent.parent),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding='utf-8', creationflags=flags,
        )
        self.lock = threading.Lock()
        atexit.register(self.close)
        try:
            ready = self._read()
            if not ready.get('ready'):
                raise RuntimeError(ready.get('error', 'Encoder worker failed to start'))
        except Exception:
            self.close()
            raise

    def _read(self):
        line = self.process.stdout.readline()
        if not line:
            raise RuntimeError('Encoder worker exited unexpectedly')
        return json.loads(line)

    def encode(self, texts, normalize_embeddings=True, show_progress_bar=False, batch_size=8):
        batches = []
        size = min(max(1, batch_size), 8)
        with self.lock:
            for start in range(0, len(texts), size):
                request = {'texts': list(texts[start:start + size]),
                           'normalize': normalize_embeddings}
                self.process.stdin.write(json.dumps(request) + '\n')
                self.process.stdin.flush()
                response = self._read()
                if 'error' in response:
                    raise RuntimeError(response['error'])
                batches.append(np.asarray(response['vectors'], dtype=np.float32))
        return np.concatenate(batches, axis=0)

    def close(self):
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        for stream in (self.process.stdin, self.process.stdout):
            if stream:
                stream.close()


def get_model(download=False):
    global _model
    if download:
        return download_model()
    with _lock:
        if _model is None:
            _model = EncoderWorker()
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
        download_model()
        print('Quantized multilingual model is cached. No model weights were loaded.')
    else:
        parser.print_help()
