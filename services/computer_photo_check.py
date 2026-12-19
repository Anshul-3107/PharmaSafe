"""Independent ImageNet check for common electronics in medical photo uploads."""
import hashlib
import io
import logging
from pathlib import Path

import torch
from torchvision.models import ConvNeXt_Tiny_Weights, convnext_tiny

from .integrity import IntegrityError

CHECKPOINT = "convnext_tiny-983f1562.pth"
SHA256 = "983f1562536e84ff750a1576fb08e54de751dbf2e17c0d8a4a13704341fdcd3d"
WEIGHTS = ConvNeXt_Tiny_Weights.IMAGENET1K_V1
LABELS = WEIGHTS.meta["categories"]
COMPUTER = ("laptop", "notebook", "computer keyboard", "space bar", "desktop computer")
INDICES = [LABELS.index(label) for label in COMPUTER]


class ComputerPhotoCheck:
    def __init__(self, device):
        self.device = device
        self.model = None
        path = Path(torch.hub.get_dir()) / "checkpoints" / CHECKPOINT
        if not path.is_file():
            logging.getLogger(__name__).warning("Computer photo check unavailable: no cached weights")
            return
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != SHA256:
            raise IntegrityError("Computer photo check failed verification")
        model = convnext_tiny(weights=None)
        model.load_state_dict(torch.load(io.BytesIO(data), map_location="cpu", weights_only=True))
        self.model = model.to(device).eval()
        self.transform = WEIGHTS.transforms()

    def __call__(self, image):
        return self.inspect(image)[0]

    @torch.inference_mode()
    def inspect(self, image):
        if self.model is None:
            return False, None
        batch = self.transform(image).unsqueeze(0).to(self.device)
        scores = self.model(batch).softmax(dim=1)[0].cpu()
        # Group overlapping labels, but require the leading class to be in the group.
        computer = scores.argmax().item() in INDICES and scores[INDICES].sum().item() >= 0.35
        return computer, scores.max().item()
