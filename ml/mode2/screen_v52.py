"""Screen training negatives locally, keeping validation and test independent."""
import torch
import pandas as pd
from PIL import Image, ImageOps
from ml.mode2.prepare_v52 import OUT
from ml.mode2.semantic_gate import SemanticGate


def photo(path):
    with Image.open(path) as image:
        return ImageOps.exif_transpose(image).convert("RGB")


def screen():
    frame = pd.read_csv(OUT / "candidates.csv")
    gate = SemanticGate("cuda" if torch.cuda.is_available() else "cpu")
    indices = frame.index[(frame.split == "train") & (frame.label_id == -1)]
    frame["exclude"] = False
    for i in range(0, len(indices), 8):
        batch = indices[i:i+8]
        frame.loc[batch, "exclude"] = gate([photo(p) for p in frame.loc[batch, "image_path"]]).numpy()
        if i % 400 == 0:
            print(i, "/", len(indices), flush=True)
    print("Possible skin excluded", frame.exclude.sum())
    frame.to_csv(OUT / "screened.csv", index=False)


if __name__ == "__main__":
    screen()
