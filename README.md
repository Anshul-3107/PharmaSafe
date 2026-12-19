<h1 align="center"><img src="docs/pharmasafe.svg" width="100%" alt="PharmaSafe — Symptoms, skin scans and skincare"></h1>

<p align="center">
  <strong>Flutter · Django REST Framework · scikit-learn · PyTorch · Transformers</strong>
</p>
<p align="center">
  <a href="https://github.com/Anshul-3107/PharmaSafe/tree/security/pharmasafe-hardening"><strong>Explore the latest code ↗</strong></a>
  &nbsp; · &nbsp; <a href="#model-results">Model results</a>
  &nbsp; · &nbsp; <a href="#symptom-model-experiments">V1–V4 comparison</a>
  &nbsp; · &nbsp; <a href="#run-locally">Run locally</a>
  &nbsp; · &nbsp; <a href="#privacy-and-security">Privacy and security</a>
</p>

**PharmaSafe** is a mobile health prototype for checking symptoms, exploring skin and wound photos, and building skincare routines. Users can start with a description, answer optional follow-up questions and carry those details into a photo scan. A heatmap shows which parts of the image influenced the prediction.

> [!NOTE]
> This guide covers the [development branch](https://github.com/Anshul-3107/PharmaSafe/tree/security/pharmasafe-hardening). Local development uses **V4** when its classifier is present. Production uses **V1** for symptoms. PharmaSafe has not been clinically validated and cannot diagnose or rule out a condition.

## Inside the app

| Experience | What the user can do | How it works |
| --- | --- | --- |
| 💬 **Symptom check** | Describe symptoms, select multiple concerns and flag urgent signs. | Logistic regression ranks 22 categories. Red-flag rules can override the prediction. |
| 📷 **Skin & wound scan** | Upload a photo, retake low-quality images and inspect a heatmap. | ConvNeXt-Tiny ranks 17 classes, including healthy skin. Grad-CAM highlights regions that influenced the prediction. |
| ☀️ **Skincare routine** | Combine a selfie with skin type and multiple concerns, then save an AM/PM routine. | EfficientNetV2-S scores nine traits independently. A rules engine builds the routine. |

### From a symptom description to a photo scan

For example, typing *“I have an itchy rash”* brings up **Review related symptoms**. The user can confirm details such as a raised patch, flaky skin or a ring-shaped edge. The [prompt rules][questions] run on the phone. They never select symptoms on the user's behalf. Selecting an urgent warning sign skips this optional step.

```mermaid
flowchart LR
    S[Symptoms] --> T[Text classifier]
    P[Photo] --> Q{Image quality}
    Q -->|Retake| P
    Q -->|Pass| V[Vision classifier]
    T --> F[Combine predictions]
    V --> F
    F --> R[Ranked results]
    V --> H[Grad-CAM heatmap]
```

The [fusion function](https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/services/mode1_triage.py#L404) combines the models’ top-three scores for compatible labels. By default, the image contributes **75%** and the symptom description contributes **25%**. The heatmap does not establish the cause or boundaries of a skin condition.

## Model results

These are the models selected in the [app registry][registry]. Each uses a different test set. The skincare model scores multiple traits per image, so its report uses per-trait thresholds.

| Model | Test samples | Top-1 accuracy | Top-3 accuracy | Macro F1 |
| --- | ---: | ---: | ---: | ---: |
| [Symptom classifier V1][text] | 599 | 68.61% | 87.48% | 0.6381 |
| [Skin & wound v3][vision] | 1,497 | **82.57%** | **95.39%** | 0.7065 |
| [Skincare traits][face] | 2,260 | — | — | 0.8779 |

<details>
<summary><strong>Skin &amp; wound scans · Why V3? A comparison on 1,082 shared images</strong></summary>

The original v2 and v3 reports use different test sets. On the [shared evaluation images][paired], v3 classified **847** correctly versus **823** for v2. The largest gain came from eczema and dermatitis, with 31 additional correct predictions.

Results varied by class. For healthy skin, v3 classified 9 of 14 images correctly, compared with 10 for v2. That small sample leaves substantial uncertainty. The [v2 configuration][backup] remains available for comparison.

</details>

### Symptom model experiments

How much does the classifier depend on users selecting symptom chips? On the **320 text-only cases**, V4 classified **184** correctly compared with **144** for V1. Across all 599 cases, the gain was smaller, from 411 to 429 correct predictions.

| Version | Approach | Top-1 | Top-3 | Macro F1 | Text only |
| --- | --- | ---: | ---: | ---: | ---: |
| V1 · production | TF-IDF and logistic regression | 68.61% | 87.48% | 0.6381 | 45.00% |
| [V2][v2] | Training with missing inputs | 70.95% | 91.82% | 0.7153 | 56.25% |
| [V3][v3] | Latent semantic analysis and temperature scaling | 71.29% | 90.65% | 0.7219 | 55.94% |
| [V4][v4] · development | MiniLM embeddings, TF-IDF and structured inputs | **71.62%** | **92.49%** | **0.7484** | **57.50%** |

The [V4 experiment][experiment] compared two feature weights each for [MiniLM][mini] and [PubMedBERT][pubmed]. MiniLM won on validation. Top-3 accuracy counts cases where the reference label appeared anywhere in the first three suggestions.

**Where the model struggles.** Only 226 of the 599 test cases had descriptions unseen in training. V4's accuracy on those cases was **62.39%**. On a [separate synthetic dataset][external], it classified 75 of 75 influenza examples correctly but only 18 of 75 measles examples. These two categories cannot establish performance across all 22.

<details>
<summary><strong>Explore the experiment and its data</strong></summary>

- [V2 training][v2code] creates variations with text, body area or symptom chips omitted. These variations reuse existing cases.
- [V3 screening][screen] retained 147 supplemental descriptions from [Gretel][gretel] across five categories. Another 50 were reserved for evaluation.
- [V4 training][experiment] uses the same training data as V3 and adds frozen sentence embeddings. The [download script][fetch] pins encoder and dataset revisions.
- The reports are available without downloading any weights. Replaying the full comparison requires the local V1–V3 model files, Gretel splits and V4 assets. The repository excludes trained weights.

</details>

### Skin & Wound V4 experiment

At runtime both skin model versions request a retake below 60% confidence. A separate ImageNet check for laptops and keyboards uses the SHA-256 verified local Torch Hub checkpoint `checkpoints/convnext_tiny-983f1562.pth`. If absent, the server logs a warning and continues without computer recognition. An invalid checkpoint fails verification. The 35% combined computer score threshold is experimental. Historical comparison metrics below predate both runtime checks.

Production stays on V3. Development selects V4 when the local candidate exists. Set `$env:PHARMASAFE_DEV_MODE2="v3"` before starting Django to revert. V4 always uses both image orientations and requires a matching SHA-256 pin in `services/model_hashes.json`. A changed candidate fails verification until reviewed.

Rebuilding the candidate needs the original V3 images, split manifest and verified checkpoint. From the project root in the activated environment, run the check, download [Imagenette](https://github.com/fastai/imagenette) once, then train and compare.

```powershell
python -m ml.mode2.train_v4 --check-only
python -c "from torchvision.datasets import Imagenette; Imagenette('datasets/mode2_ood', size='320px', download=True)"
python -m ml.mode2.train_v4 --batch-size 8
```

Two logistic classifiers use frozen V3 features to score image relevance and healthy skin. Validation determines the rejection threshold, healthy score adjustment and temperature. A zero blend weight preserves the V3 class ranking. The three held-out object categories are unseen by the new classifiers and may have appeared during backbone pretraining.

Review `artifacts/mode2_convnext_tiny_v4/comparison.json` before considering deployment. Classifier metrics cover all test photos of skin. Pipeline metrics include image quality checks and count rejections as unsuccessful predictions. Object counts measure how often unrelated samples get through. Imagenette provides a limited stress test. Real user photos and independent validation are still needed.

## Run locally

Use **Python 3.11**, **Flutter 3.50** and an Android device with USB debugging enabled. The security tests below run without the original image datasets or trained weights.

### 1. Set up the backend

From PowerShell on Windows, using a fresh virtual environment

```powershell
git clone --branch security/pharmasafe-hardening https://github.com/Anshul-3107/PharmaSafe.git
cd PharmaSafe
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --no-deps -c backend/runtime-versions.txt torch torchvision --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r backend/requirements-deploy.txt
python -m pip check
python scripts/security_audit.py --installed
python backend/manage.py migrate
python backend/manage.py test triage.tests.AccountTests triage.test_inference triage.test_privacy triage.test_monitoring
python backend/manage.py runserver 127.0.0.1:8000
```

For an NVIDIA GPU with a CUDA 13.0 compatible driver, replace `/whl/cpu` with `/whl/cu130` during installation. Activate the project environment in each new terminal.

Check the [local health endpoint](http://127.0.0.1:8000/api/v1/health/). This checks the service and model registry. **Full inference requires the trained files** listed in the [model registry][registry] and matching the [integrity hashes][hashes]. The [runtime inventory][runtime] records the evaluated Python versions for reproducibility.

For local V4 testing, the server needs the pinned V4 classifier, the packages in `ml/mode1/requirements-v4.txt` and the matching MiniLM files in `datasets/mode1_v4/minilm`. The development server verifies and warms up V4 at startup. Check `registered_versions.mode1` on the health endpoint. To use V1 instead, set `$env:PHARMASAFE_DEV_MODE1='v1'` in PowerShell before starting the server. Clear the override with `Remove-Item Env:PHARMASAFE_DEV_MODE1` and restart to restore automatic selection.

### 2. Launch the Android app

Open a second terminal at the repository root with the device connected.

```powershell
cd flutter_app
flutter pub get --enforce-lockfile
adb reverse tcp:8000 tcp:8000
flutter run
```

Create a test account in the app. Use synthetic inputs for development. The USB connection uses local HTTP in debug builds. Release builds require HTTPS and a signing key.

## Privacy and security

- **On the device** — History and saved routines use platform secure storage. Users can disable history or delete their saved records.
- **During upload** — The app re-encodes image pixels and replaces the original filename. Photos are sent to the backend for analysis.
- **On the server** — Account authentication, request quotas and model integrity checks protect the API. The [inference queue][queue] skips expired requests and keeps a running job's slot occupied until it finishes.
- **During development** — Automated checks cover authentication, privacy, inference limits and dependency advisories. The [initial scan][scan] records findings from before the dependency upgrades. Run the installed audit above for current results.

**Engineering guides** &nbsp; [Deployment][deploy] · [Security operations][security] · [API routes][routes] · [Training code][training]

[text]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/artifacts/mode1_symptom_triage/test_metrics.json
[vision]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/artifacts/mode2_convnext_tiny_v3/test_metrics.json
[face]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/artifacts/mode3_efficientnet_v2_s/test_metrics.json
[paired]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/artifacts/mode2_v2_v3_by_class.csv
[backup]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/artifacts/production_models_v2_backup.json
[registry]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/artifacts/production_models.json
[hashes]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/services/model_hashes.json
[runtime]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/backend/runtime-versions.txt
[scan]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/backend/advisories.txt
[deploy]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/backend/DEPLOYMENT.md
[security]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/backend/SECURITY_OPERATIONS.md
[routes]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/backend/triage/urls.py
[training]: https://github.com/Anshul-3107/PharmaSafe/tree/security/pharmasafe-hardening/ml
[questions]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/flutter_app/lib/models/symptom_questions.dart
[v2]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/artifacts/mode1_symptom_triage_v2/comparison.json
[v3]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/artifacts/mode1_symptom_triage_v3/comparison.json
[v4]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/artifacts/mode1_symptom_triage_v4/comparison.json
[v2code]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/ml/mode1/train_v2.py
[experiment]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/ml/mode1/train_v4.py
[screen]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/ml/mode1/v3_data.py
[fetch]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/ml/mode1/fetch_v4.py
[queue]: https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/backend/triage/inference.py
[mini]: https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2
[pubmed]: https://huggingface.co/NeuML/pubmedbert-base-embeddings
[external]: https://huggingface.co/datasets/notlath/eng_dataset
[gretel]: https://huggingface.co/datasets/gretelai/symptom_to_diagnosis
