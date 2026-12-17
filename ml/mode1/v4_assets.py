"""Shared asset metadata independent of the training environment."""
import hashlib
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[2] / "datasets" / "mode1_v4"
ENCODERS = {
    "minilm": ("sentence-transformers/all-MiniLM-L6-v2", 384),
    "pubmedbert": ("NeuML/pubmedbert-base-embeddings", 768),
}


def fingerprint(folder):
    digest = hashlib.sha256()
    for path in sorted(folder.glob("*")):
        if path.is_file() and path.suffix in {".json", ".txt", ".safetensors"}:
            digest.update(path.name.encode())
            with path.open("rb") as stream:
                digest.update(hashlib.file_digest(stream, "sha256").digest())
    return digest.hexdigest()
