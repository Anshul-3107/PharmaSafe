# Skin & Wound validation and backbone benchmarks

Development still serves V4. No new model is registered by these scripts. Run from the repository root in the existing virtual environment.

## First validation experiment

The current V4 baseline includes the independent computer photo check, image quality rules, adapter relevance, paired views and 60% confidence cutoff. The V5 experiment additionally requires a nonnegative relevance score and rejects any ImageNet prediction reaching 65%. These are experimental thresholds. ImageNet confidence alone cannot establish whether a photo contains skin.

| Held-out data | V4 | V5 experiment |
|---|---:|---:|
| Unrelated images rejected out of 1,500 | 1,466 | 1,492 |
| Unrelated images accepted from 450 categories-held-out samples | 25 | 5 |
| Skin photos rejected out of 1,497 | 256 | 372 |
| Correct skin predictions out of 1,497 | 1,084 | 978 |
| Injuries rejected out of 183 | 12 | 21 |
| Healthy skin correctly identified out of 173 | 127 | 110 |
| Non-healthy skin called healthy | 3 | 3 |

**Decision: keep V4.** On validation the new rule blocked seven more objects but also lost 106 correct skin predictions including 14 injuries. The held-out comparison shows the same problem. The object categories held out from the V4 adapter may have appeared during ImageNet pretraining. Imagenette is a limited proxy and has no dedicated wall category.

The 13,938-image manifest showed no cross-split overlaps in recorded subjects, split groups, duplicate clusters or MD5 hashes. Subject IDs were missing on 9,583 images. Fitzpatrick labels were absent on 9,584 images, including 915 of 1,497 test images. Only 14 test images had FST 6. No FST 1 or 2 labels were present. This cannot establish skin-tone parity or patient independence.

Prioritize independent, reviewed examples for herpes/shingles (27 train, 6 test), bacterial skin infections (80 train, 13 test) and hives (124 train, 18 test). All three currently come from one source each. Avoid changing the original evaluation splits. Collect a separate patient-disjoint test cohort before making deployment decisions.

## Reproduce or extend the comparison

Place only unrelated photos in optional local subfolders such as datasets/mode2_ood/local_test/walls or datasets/mode2_ood/local_test/furniture. Use generic category names because reports include folder names. Keep these images out of training. The scripts never upload photos.

```powershell
python -m ml.mode2.evaluate_v5 --audit-only
python -m ml.mode2.evaluate_v5
```

The [CLIPSeg checkpoint](https://huggingface.co/CIDAS/clipseg-rd64-refined) is an optional separate experiment. Only the first command downloads assets. The second runs offline. Its semantic column applies prompt-based foreground and center coverage to V4 survivors independently of the failed ImageNet rule. These masks need validation on skin and injury images. They are not clinical segmentation labels.

```powershell
python -m ml.mode2.semantic_gate --fetch
python -m ml.mode2.evaluate_v5 --semantic --batch-size 4
```

Local reports are written under artifacts/mode2_validation_v5. Compare coverage, accepted objects, injury rejection, false healthy predictions and per-class performance. Do not select new thresholds using the test set.

## Optional CNN training for a later comparison

These commands start training and can download pretrained weights. Run only when ready to train. Both use the same V3 manifest, seed, augmentation, optimizer settings and batch size. Outputs stay under artifacts/mode2_benchmark. The V4 adapter is specific to the existing Tiny checkpoint and cannot be reused with a newly trained backbone.

```powershell
python -m ml.mode2.train_mode2 --benchmark tiny --batch-size 4 --grad-accum 8 --num-workers 0
python -m ml.mode2.train_mode2 --benchmark small --batch-size 4 --grad-accum 8 --num-workers 0
python -m ml.mode2.compare_backbones
```

The comparison checks matched settings and reports macro F1, recall by class, coverage, injuries called healthy, paired top-1 differences and peak allocated GPU memory. It does not measure serving latency. The paired test assumes independent examples, which the missing subject metadata cannot guarantee.

## V5.1 conditional CLIPSeg experiment

Run python -m ml.mode2.evaluate_hybrid to reproduce the offline comparison with verified local weights. The threshold search considers only validation examples. It disallows additional injury rejections and caps extra skin rejections at 1% of the skin validation set. Among eligible candidates it minimizes accepted objects, then lost skin photos, then additional checks. The selection is recorded in artifacts/mode2_validation_v5/hybrid_comparison.json. Regeneration never changes the serving rule.

The selected rule checks coverage when the V4 relevance logit is below -0.25 or the leading ImageNet score is at least 0.90. Existing quality, computer, relevance and 60% confidence gates remain mandatory. Online, the extra check runs before the disease head. The evaluation skips computing masks for cases already rejected by low confidence, so its checked count refers only to V4 survivors. The test split has been used for previous comparisons and is not an independent clinical evaluation.

| Test result | V4 | V5.1 |
|---|---:|---:|
| Objects accepted / 1,500 | 34 | 21 |
| Skin photos accepted / 1,497 | 1,241 | 1,239 |
| Injuries accepted / 183 | 171 | 171 |
| Correct skin predictions | 1,084 | 1,082 |
| Conditions called healthy | 3 | 3 |

One additional eczema and one additional vitiligo image were rejected. A separate exploratory test on 16 synthetic flat and noisy surfaces still produced three accepted images. No real wall benchmark was available. To test locally, place unrelated photos only in datasets/mode2_ood/local_test/ and run python -m ml.mode2.evaluate_hybrid --local-objects. This prints aggregate outcomes without retaining images or paths in the report.

Keep V4 as the development default. For an isolated development preview with the current local assets, start a separate PowerShell session in the project root and run the following. The main service can remain on port 8000.

```powershell
$env:PHARMASAFE_DEV_MODE2 = 'v5.1'
.\.venv\Scripts\python backend/manage.py runserver 127.0.0.1:8001 --noreload
```

For USB testing run adb reverse tcp:8000 tcp:8001 and restore adb reverse tcp:8000 tcp:8000 when finished. Production ignores the preview setting.

## V5.2 offline skin gate

Run from the repository root in the existing virtual environment. This candidate
does not change serving. Keep MIT Indoor67 and DTD use within research terms.
FMD uses the image folder only. Keep original failed phone images in
datasets/mode2_ood/local_test for regression checks. Use only non-skin photos
there. These examples are already known failures, so also test on fresh photos.

1. Run python -m ml.mode2.prepare_v52 to rebuild candidates after data changes.
2. Run python -m ml.mode2.screen_v52 after every rebuild. CLIPSeg flags possible
   skin in training negatives only. Review screened.csv for residual label
   errors. Exclude additional ambiguous training objects with exclude=True.
   Validation and test include unfiltered scenes which may contain people.
3. Run python -m ml.mode2.train_v52 --fetch once to cache torchvision weights.
4. Run python -m ml.mode2.train_v52 --epochs 8 --batch 16 to train locally.
   The default uses zero worker processes to limit memory use on Windows.
   Reruns replace best.pt and reports under artifacts/mode2_gate_v52.

The binary label means a skin assessment photo versus an unrelated scene.
Known V3 groups stay in their original splits. Indoor categories are assigned
as whole groups using a seeded shuffle, independent of the MIT benchmark.
DTD uses split 1. FMD is split by file within each material category. Imagenette
reuses V4 sampling. The validation cutoff targets 98% skin retention and 99%
injury retention. Check report.json for actual held-out acceptance by source and
class. Inspect test_scores.csv for object false accepts and skin false rejects.
These are gate-only measurements. Compare the full pipeline with V5.1 on
matching samples and review injuries and skin tones before considering rollout.

### V5.2 healthy-result review

Run `python -m ml.mode2.audit_skin --split test` after preparing the screened
manifest. This runs the serving predictor without heatmaps and writes aggregate
counts to `artifacts/mode2_gate_v52/skin_audit_test.json`. It does not fit a model.

A healthy result now requires a base classifier healthy score of at least
0.75 and an adjusted full-frame healthy score of at least 0.60 in addition
to the standard center crop. These are correlated checks on one backbone.
Reported injuries or warning flags veto a healthy result. The audit supplies
no user reports. When checks disagree the scan asks for a retake.

| Held-out group | Photos | Exact label | Different condition | False healthy | Retake |
| --- | ---: | ---: | ---: | ---: | ---: |
| All skin | 1497 | 1067 | 154 | 2 | 274 |
| Healthy | 173 | 117 | 8 | 0 | 48 |
| Burns | 142 | 129 | 4 | 0 | 9 |
| Abrasions and bruises | 25 | 18 | 3 | 0 | 4 |
| Cuts and wounds | 16 | 14 | 1 | 0 | 1 |

On the same split, the previous pipeline returned three false healthy results,
one on an injury. The new rule withheld that injury result and seven correct
healthy results. It left the eight healthy-to-condition errors unchanged.
This development evaluation reuses a previously inspected test set. It does
not establish clinical performance or generalization to new phone photos.
