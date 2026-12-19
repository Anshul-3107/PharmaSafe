"""Local V5.2 skin relevance check, before any medical inference."""
import torch
from torchvision import transforms as T
from torchvision.models import mobilenet_v3_large

from .integrity import IntegrityError, ROOT, verified_file


class SkinGate:
    def __init__(self, device):
        checkpoint = torch.load(verified_file(ROOT / "artifacts/mode2_gate_v52/best.pt"),
                                map_location="cpu", weights_only=True)
        self.threshold = float(checkpoint["threshold"])
        if not 0 < self.threshold <= 1:
            raise IntegrityError("Invalid skin threshold")
        self.device = device
        self.model = mobilenet_v3_large(weights=None, num_classes=1)
        self.model.load_state_dict(checkpoint["state"])
        self.model.eval().to(device)
        self.transform = T.Compose([
            T.Resize((224, 224)), T.ToTensor(),
            T.Normalize([.485, .456, .406], [.229, .224, .225]),
        ])

    @torch.inference_mode()
    def __call__(self, photo):
        x = self.transform(photo).unsqueeze(0).to(self.device)
        logit = self.model(x).squeeze()
        return bool(torch.isfinite(logit) & (logit.sigmoid() >= self.threshold))
