"""Frozen sentence features for offline symptom experiments."""
from functools import lru_cache

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin

from ml.mode1.v4_assets import ASSETS, ENCODERS, fingerprint


@lru_cache(maxsize=1)
def load_encoder(name, expected):
    import torch
    from transformers import AutoModel, AutoTokenizer

    folder = ASSETS / name
    if fingerprint(folder) != expected:
        raise ValueError(f"Encoder files changed for {name}")
    opts = dict(local_files_only=True, trust_remote_code=False)
    tokenizer = AutoTokenizer.from_pretrained(folder, **opts)
    model = AutoModel.from_pretrained(folder, use_safetensors=True, **opts)
    model.eval().to("cuda" if torch.cuda.is_available() else "cpu")
    return tokenizer, model


def encode(name, expected, texts):
    import torch
    tokenizer, model = load_encoder(name, expected)
    with torch.inference_mode():
        tokens = tokenizer(texts, padding=True, truncation=True, max_length=256,
                           return_tensors="pt").to(model.device)
        hidden = model(**tokens).last_hidden_state.float()
        mask = tokens.attention_mask.unsqueeze(-1)
        pooled = (hidden * mask).sum(1) / mask.sum(1).clamp_min(1)
        return torch.nn.functional.normalize(pooled, dim=1).cpu().numpy()


class SentenceFeatures(TransformerMixin, BaseEstimator):
    def __init__(self, name, expected):
        self.name = name
        self.expected = expected

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        # Training-only cache of repeated descriptions. Empty text contributes zero.
        texts = [s.strip() for s in X["text"].fillna("")]
        vectors = getattr(self, "_cache", {})
        missing = list(dict.fromkeys(s for s in texts if s and s not in vectors))
        for i in range(0, len(missing), 16):
            batch = missing[i:i + 16]
            vectors.update(zip(batch, encode(self.name, self.expected, batch), strict=True))
        zero = np.zeros(ENCODERS[self.name][1], dtype=np.float32)
        return np.stack([vectors[s] if s else zero for s in texts])

    def __getstate__(self):
        state = super().__getstate__()
        state.pop("_cache", None)
        return state
