"""Explicit user-run download. No network access from the training pipeline."""
import json

from ml.mode1.v4_assets import ASSETS, ENCODERS, fingerprint

REVISIONS = {
    "minilm": "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
    "pubmedbert": "b79526d6ef3645e0df4530322e266f24c829f5ef",
    "external": "da84c9912db80c51d643c0da74799d293db4b12c",
}


def main():
    from huggingface_hub import snapshot_download

    ASSETS.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for name, (repo, _) in ENCODERS.items():
        folder = ASSETS / name
        snapshot_download(repo, revision=REVISIONS[name], local_dir=folder, allow_patterns=[
            "config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json",
            "special_tokens_map.json", "vocab.txt", "added_tokens.json",
        ])
        if not (folder / "model.safetensors").is_file():
            raise FileNotFoundError(f"Missing safetensors weights for {repo}")
        manifest[name] = {"repo": repo, "revision": REVISIONS[name], "hash": fingerprint(folder)}
    repo = "notlath/eng_dataset"
    paths = ["data/test-00000-of-00001.parquet"]
    snapshot_download(repo, repo_type="dataset", revision=REVISIONS["external"], local_dir=ASSETS / "external",
                      allow_patterns=paths)
    manifest["external"] = {"repo": repo, "revision": REVISIONS["external"], "paths": paths}
    (ASSETS / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print("Local V4 assets ready. No training started.")


if __name__ == "__main__":
    main()
