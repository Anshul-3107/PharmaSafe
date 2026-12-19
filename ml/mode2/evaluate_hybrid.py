"""Offline V5.1 paired evaluation. Scores stay in memory. No training or downloads."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter

import pandas as pd
import torch
from PIL import Image, ImageOps

from ml.mode2.evaluate_v5 import MANIFEST, OUT, audit
from ml.mode2.hybrid_rules import HYBRID_RULE, RELEVANCE, OBJECT, select_rule, report
from ml.mode2.train_v4 import object_rows
from ml.mode2.semantic_gate import SemanticGate
from services.computer_photo_check import INDICES
from services.image_quality import assess_image_quality
from services.integrity import ROOT
from services.mode2_predictor import Mode2Predictor

BATCH = 8


def load_photo(path):
    with Image.open(path) as raw:
        image = ImageOps.exif_transpose(raw).convert("RGB")
    return image, assess_image_quality(image).passed


@torch.inference_mode()
def collect(frame, model, gate):
    frame = frame.reset_index(drop=True)
    check = model.computer_check
    rows = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        pending = {}
        for start in range(0, len(frame), BATCH):
            for j in range(start, min(start + BATCH * 2, len(frame))):
                if j not in pending:
                    pending[j] = pool.submit(load_photo, frame.image_path.iloc[j])
            data = [pending.pop(i).result() for i in range(start, min(start+BATCH, len(frame)))]
            photos, quality = zip(*data)
            general = torch.stack([check.transform(im) for im in photos]).to(model.device)
            probs = check.model(general).softmax(1).cpu()
            computer = torch.isin(probs.argmax(1), torch.tensor(INDICES)) & (probs[:, INDICES].sum(1) >= .35)
            x = torch.stack([model.eval_tf(im) for im in photos]).to(model.device)
            features = (model._encode(x) + model._encode(x.flip(3))) / 2
            logits, relevance = model._adapt(features)
            conf, pred = (logits / model.temperature_tta).softmax(1).cpu().max(1)
            rel = relevance.cpu()
            peak = probs.amax(1)
            v4 = torch.tensor(quality) & ~computer & (rel >= model.adapter["threshold"]) & (conf >= model.uncertain_threshold)
            need = v4 & ((rel < max(RELEVANCE)) | (peak >= min(OBJECT)))
            scores = torch.zeros_like(v4)
            indices = need.nonzero().flatten().tolist()
            for offset in range(0, len(indices), 4):
                ids = indices[offset:offset+4]
                scores[ids] = gate([photos[i] for i in ids])
            rows.append(pd.DataFrame(dict(pred=pred.numpy(), v4=v4.numpy(), rel=rel.numpy(),
                                          peak=peak.numpy(), coverage=scores.numpy())))
            if start % 400 == 0:
                print(f"{start}/{len(frame)}", flush=True)
    return pd.concat([frame, pd.concat(rows, ignore_index=True)], axis=1)


def evaluate_local_objects():
    """Exercise the actual single-image pipeline on user-provided negatives."""
    directory = ROOT / "datasets/mode2_ood/local_test"
    paths = [p for p in sorted(directory.rglob("*"))
             if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg"}]
    if not paths:
        raise FileNotFoundError(f"Add unrelated images under {directory} first.")
    predictor = Mode2Predictor(use_v4=True, use_hybrid=True, enable_gradcam=False)
    counts = {}
    for path in paths:
        result = predictor.predict(path, return_gradcam=False)
        reason = result.get("reason", "accepted")
        counts[reason] = counts.get(reason, 0) + 1
    print(json.dumps({"total": len(paths), "outcomes": counts}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local-objects", action="store_true",
                        help="Check only local non-skin examples with the frozen rule")
    args = parser.parse_args()
    torch.set_num_threads(2)
    if args.local_objects:
        evaluate_local_objects()
        return
    skin = pd.read_csv(MANIFEST)
    audit(skin)
    model = Mode2Predictor(use_v4=True, enable_gradcam=False)
    if model.computer_check.model is None:
        raise RuntimeError("Missing verified ImageNet model")
    gate = SemanticGate(model.device)
    if not (skin.label_id.map(dict(enumerate(model.class_names))) == skin.label).all():
        raise ValueError("Manifest label mismatch")
    frame = pd.concat([skin, object_rows(skin)], ignore_index=True)
    result = {}
    for split in ("val", "test"):
        start = perf_counter()
        rows = collect(frame[frame.split == split], model, gate)
        if split == "val":
            rule = select_rule(rows)
            result["rule"] = rule
            if rule != HYBRID_RULE:
                print("Validation rule differs from frozen deployment rule. Serving policy unchanged.")
        result[split] = report(rows, rule)
        print(split, rule, result[split]["summary"], round(perf_counter()-start), flush=True)
    OUT.mkdir(exist_ok=True)
    (OUT / "hybrid_comparison.json").write_text(json.dumps(result, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
