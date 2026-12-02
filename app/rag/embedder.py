"""Create embeddings locally with fastembed (no API key needed)."""
import os
from functools import lru_cache

import numpy as np
from fastembed import TextEmbedding

MODEL_NAME = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIM = 384
CACHE_DIR = os.path.expanduser("~/.cache/fastembed")


@lru_cache(maxsize=1)
def _get_model() -> TextEmbedding:
    return TextEmbedding(model_name=MODEL_NAME, cache_dir=CACHE_DIR)


def embed_texts(texts: list[str]) -> list[np.ndarray]:
    return [np.asarray(vec, dtype=np.float32) for vec in _get_model().embed(texts)]


def embed_query(question: str) -> np.ndarray:
    return embed_texts([question])[0]
