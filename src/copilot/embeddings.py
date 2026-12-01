from functools import lru_cache

import numpy as np
from sentence_transformers import SentenceTransformer

MODEL_NAME = "BAAI/bge-small-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


@lru_cache
def get_model() -> SentenceTransformer:
    return SentenceTransformer(MODEL_NAME, device="cpu")


def embed_texts(text: list[str], batch_size: int = 32) -> np.ndarray:
    return get_model().encode(text, batch_size=batch_size, normalize_embeddings=True)


def embed_query(question: str) -> np.ndarray:
    return embed_texts([QUERY_PREFIX + question])[0]
