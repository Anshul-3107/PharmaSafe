"""Offline CLIPSeg experiment. The only network operation is the explicit --fetch command."""
import argparse
import hashlib
from pathlib import Path

import torch

from services.integrity import IntegrityError, ROOT

LOCATION = ROOT / "datasets/mode2_ood/clipseg"
REPO = "CIDAS/clipseg-rd64-refined"
REVISION = "999e0328d9e10b484360c477313983f9afdd7050"
WEIGHTS = "model.safetensors"
DIGEST = "d00ca85d6b859f9d07b7cfb8ef26fe9771cb275b34c9368f2ecf603139307f55"
BLOBS = {
    "config.json": "9c1a3a8693f29070857102aea691cadcb7e8a806",
    "merges.txt": "76e821f1b6f0a9709293c3b6b51ed90980b3166b",
    "preprocessor_config.json": "30fe86be4cc83725316cbc68ed8c78f9d1483642",
    "special_tokens_map.json": "2c2130b544c0c5a72d5d00da071ba130a9800fb2",
    "tokenizer_config.json": "446c39016ef7112b9ace812c98641502da0193d1",
    "vocab.json": "469be27c5c010538f845f518c4f5e8574c78f7c8",
}


def verify(directory: Path):
    if not (directory / WEIGHTS).is_file():
        raise FileNotFoundError("Run python -m ml.mode2.semantic_gate --fetch first.")
    with (directory / WEIGHTS).open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != DIGEST:
            raise IntegrityError("Unexpected CLIPSeg weights")
    for name, expected in BLOBS.items():
        data = (directory / name).read_bytes()
        header = f"blob {len(data)}".encode() + bytes(1)
        if hashlib.sha1(header + data).hexdigest() != expected:
            raise IntegrityError(f"Unexpected CLIPSeg asset: {name}")


def sufficient_coverage(logits):
    # Heuristic prompt masks, not validated anatomical segmentations.
    mask = logits.sigmoid() >= .5
    h, w = mask.shape[-2:]
    center = mask[:, h // 4:3*h // 4, w // 4:3*w // 4]
    return (mask.float().mean((1, 2)) >= .15) & (center.float().mean((1, 2)) >= .25)


class SemanticGate:
    @torch.inference_mode()
    def __init__(self, device):
        verify(LOCATION)
        from transformers import CLIPSegForImageSegmentation, CLIPSegProcessor

        self.device = device
        self.processor = CLIPSegProcessor.from_pretrained(LOCATION, local_files_only=True)
        self.model = CLIPSegForImageSegmentation.from_pretrained(
            LOCATION, local_files_only=True, use_safetensors=True
        ).eval().to(device)
        text = self.processor(text=["human skin", "a wound on human skin"],
                              return_tensors="pt", padding=True).to(device)
        self.prompts = self.model.get_conditional_embeddings(
            batch_size=2, input_ids=text.input_ids, attention_mask=text.attention_mask
        )

    @torch.inference_mode()
    def __call__(self, photos):
        pixels = self.processor(images=photos, return_tensors="pt").pixel_values.to(self.device)
        logits = [self.model(pixel_values=pixels, conditional_embeddings=p.expand(len(photos), -1)).logits
                  for p in self.prompts]
        return sufficient_coverage(torch.maximum(*logits)).cpu()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    if parser.parse_args().fetch:
        from huggingface_hub import snapshot_download
        snapshot_download(REPO, revision=REVISION, local_dir=LOCATION, allow_patterns=[WEIGHTS, *BLOBS])
    verify(LOCATION)
    print("Verified local CLIPSeg assets.")
