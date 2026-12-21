<h1 align="center"><img src="docs/pharmasafe.svg" width="100%" alt="PharmaSafe — Symptoms, skin scans and skincare"></h1>

<p align="center">
  <strong>Android prototype</strong> &nbsp; · &nbsp; Flutter &nbsp; / &nbsp; Django REST Framework &nbsp; / &nbsp; PyTorch &nbsp; / &nbsp; scikit-learn &nbsp; / &nbsp; OpenCV
</p>
<p align="center">
  <a href="#inside-the-app">App tour</a> &nbsp; · &nbsp;
  <a href="#phone-tests">Phone tests</a> &nbsp; · &nbsp;
  <a href="#how-a-skin-scan-works">Architecture</a> &nbsp; · &nbsp;
  <a href="#model-results">Benchmarks</a> &nbsp; · &nbsp;
  <a href="#run-locally">Quick start</a> &nbsp; · &nbsp;
  <a href="docs/railway.md">Railway deployment</a> &nbsp; · &nbsp;
  <a href="#privacy-and-security">Privacy</a>
</p>

**PharmaSafe** lets you start with a photo, a symptom description or a skincare goal. The Flutter app guides you through follow-up questions, shows which parts of a photo influenced the model, and lets you save or export the result. A Django server runs inference with locally hosted models.

<p align="center">
  <a href="docs/dashboard.png"><img src="docs/dashboard.png" width="31%" alt="Dark dashboard with three assessment cards"></a>&nbsp;
  <a href="docs/skin-scan.png"><img src="docs/skin-scan.png" width="31%" alt="Light skin scan form with camera, gallery and optional symptom controls"></a>&nbsp;
  <a href="docs/settings.png"><img src="docs/settings.png" width="31%" alt="Settings with account, theme, history and privacy controls"></a>
</p>
<p align="center"><sub>Dashboard &nbsp; · &nbsp; Medical Skin Scan &nbsp; · &nbsp; Settings &nbsp; | &nbsp; Flutter previews using a sample account</sub></p>

> [!IMPORTANT]
> PharmaSafe is an educational prototype without clinical validation. A scan cannot diagnose a condition or confirm that skin is healthy.

## Inside the app

| Start here | What you can do | Behind the screen |
| :--- | :--- | :--- |
| **[Skin & Wound](flutter_app/lib/screens/mode2_screen.dart)** | Add a close-up and optional symptoms. Compare the original photo with an adjustable heatmap. | V5.2 checks photo relevance and quality before presenting a result. |
| **[Skincare Studio](flutter_app/lib/screens/mode3_screen.dart)** | Select multiple concerns, inspect individual traits and build a morning and evening routine. | YuNet checks face framing. EfficientNetV2-S scores nine traits for the routine builder. |
| **[Check Symptoms](flutter_app/lib/screens/mode1_screen.dart)** | Describe symptoms, choose multiple options and answer follow-up questions. Carry your answers into a photo scan. | V4 combines MiniLM embeddings, TF-IDF and structured answers. |

**After an assessment** · Review urgent guidance, compare saved scores over [7, 14 or 30 days](flutter_app/lib/screens/progress_screen.dart) or [export a personal PDF](flutter_app/lib/services/report_export.dart). Lighting and framing can change scores, so a trend alone cannot establish improvement.

**From the ☰ menu** · Choose a light, dark or system theme. Open [Account Management](flutter_app/lib/screens/account_management_screen.dart) to edit your local profile, change your password or delete your account. [Privacy controls](flutter_app/lib/screens/settings_screen.dart) and the [offline policy](flutter_app/assets/privacy.md) have separate entries.

## Phone tests

**A tiled floor scored 85.5% for vitiligo in an early build.** That failure prompted a separate check for whether a photo belongs in a skin scan at all.

| Android camera test | Earlier behavior | V5.2 phone test |
| :--- | :--- | :--- |
| Tiled floor | Vitiligo · 85.5% | **Stopped** · Irrelevant image |
| Blue fabric | Healthy skin · 60.2% | **Retake** · No clear skin detected |
| Table, bottle and cables | — | **Stopped** · Irrelevant image |

These manual checks used household scenes photographed on a phone. The retests used similar scenes with different framing. All three stopped without displaying a condition, heatmap or care plan.

### How a skin scan works

```mermaid
flowchart LR
    A[Photo] --> B{Quality and skin checks}
    B -->|Fail| C[Retake]
    B -->|Pass| D[ConvNeXt-Tiny]
    D --> E{Enough evidence?}
    E -->|No| C
    E -->|Yes| F[Visual result]
    F --> G[Grad-CAM]
    F --> H[Combined assessment]
    I[Optional symptoms] --> H
    classDef gate fill:#143d40,stroke:#86dcca,color:#fff
    classDef stop fill:#492c20,stroke:#ee9b66,color:#fff
    class B,E gate
    class C stop
```

- **Before classification** · [MobileNetV3-Large](services/skin_gate.py) screens for unrelated photos. The [V5.2 pipeline](services/mode2_predictor.py) also checks for computer equipment and uses CLIPSeg on selected ambiguous images.
- **Before a healthy result** · The base model and a second view of the full frame must support the result. A reported injury or warning sign prevents a healthy result.
- **When symptoms are attached** · [Fusion](services/mode1_triage.py) combines compatible predictions using 75% image and 25% symptom scores by default. Grad-CAM highlights influential regions. It cannot establish a condition’s extent or severity.

## Model results

### V5.2 · Photo screening and assessment

The standalone skin validator rejected **5,355 of 5,409 unrelated photos** and accepted **1,485 of 1,497 skin photos**. Those figures measure whether a photo passes the first check. The complete pipeline below also checks quality, ranks conditions and can request a retake.

| Held-out skin photos | Total | Correct label | Incorrect label | Retake |
| :--- | ---: | ---: | ---: | ---: |
| **All skin photos** | **1,497** | **1,067** | **156** | **274** |
| ↳ Burns, abrasions and wounds | 183 | 161 | 8 | 14 |
| ↳ Healthy skin | 173 | 117 | 8 | 48 |

The extra healthy-result checks caught one abrasion previously labeled healthy. Seven additional healthy photos required a retake. Two other skin conditions still received a healthy label. The [evaluation notes](docs/mode2-validation.md) cover the reused test split, missing skin-tone data and remaining limitations.

<details>
<summary><strong>Registered model benchmarks and earlier experiments</strong></summary>

These [registered models][registry] were evaluated separately. Their scores exclude later photo checks. Skincare uses multiple labels per image.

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

**Symptom model experiments**

How much does the classifier depend on users selecting symptom chips? On the **320 text-only cases**, V4 classified **184** correctly compared with **144** for V1. Across all 599 cases, the gain was smaller, from 411 to 429 correct predictions.

| Version | Approach | Top-1 | Top-3 | Macro F1 | Text only |
| --- | --- | ---: | ---: | ---: | ---: |
| V1 · baseline | TF-IDF and logistic regression | 68.61% | 87.48% | 0.6381 | 45.00% |
| [V2][v2] | Training with missing inputs | 70.95% | 91.82% | 0.7153 | 56.25% |
| [V3][v3] | Latent semantic analysis and temperature scaling | 71.29% | 90.65% | 0.7219 | 55.94% |
| [V4][v4] · default | MiniLM embeddings, TF-IDF and structured inputs | **71.62%** | **92.49%** | **0.7484** | **57.50%** |

The [V4 experiment][experiment] compared two feature weights each for [MiniLM][mini] and [PubMedBERT][pubmed]. MiniLM won on validation. Top-3 accuracy counts cases where the reference label appeared anywhere in the first three suggestions.

**Where the model struggles.** Only 226 of the 599 test cases had descriptions unseen in training. V4's accuracy on those cases was **62.39%**. On a [separate synthetic dataset][external], it classified 75 of 75 influenza examples correctly but only 18 of 75 measles examples. These two categories cannot establish performance across all 22.

<details>
<summary><strong>Explore the experiment and its data</strong></summary>

- [V2 training][v2code] creates variations with text, body area or symptom chips omitted. These variations reuse existing cases.
- [V3 screening][screen] retained 147 supplemental descriptions from [Gretel][gretel] across five categories. Another 50 were reserved for evaluation.
- [V4 training][experiment] uses the same training data as V3 and adds frozen sentence embeddings. The [download script][fetch] pins encoder and dataset revisions.
- The reports are available without downloading any weights. Replaying the full comparison requires the local V1–V3 model files, Gretel splits and V4 assets. The repository excludes trained weights.

</details>

</details>

## Run locally

**Windows · PowerShell · Python 3.11 · Flutter · Android**

The repository includes source, tests and experiment reports. Datasets and the full set of inference weights are excluded. You can run account and privacy tests with a fresh clone. For scans, provision the [registered models][registry] and check their [integrity pins][hashes].

### 1. Set up the backend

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
python backend/manage.py test triage.tests.AccountTests triage.test_privacy triage.test_monitoring
```

For an NVIDIA GPU with a CUDA 13.0 compatible driver, replace `/whl/cpu` with `/whl/cu130` during installation. Activate the project environment in each new terminal.

<details>
<summary><strong>Model files, development versions and rollback</strong></summary>

| Service | Production | Local development |
| --- | --- | --- |
| Symptoms | V4 | V4 with MiniLM in `datasets/mode1_v4/minilm` and the pinned classifier. |
| Skin & wound | V5.2 | V5.2 with MobileNet, V4 adaptation, CLIPSeg and the V3 classifier. |
| Skincare | V1 | V1 with a verified [YuNet face detector](services/face_gate.py). |

Skincare Studio requires the local YuNet face detector. From the repository root, provision it once with the commands below. The backend checks its digest before loading it. A missing or modified detector prevents skincare analysis.

```powershell
New-Item -ItemType Directory -Force datasets/mode2_ood
curl.exe -fL https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx -o datasets/mode2_ood/yunet.onnx
```

Both environments use [V5.2 skin validation](docs/mode2-validation.md). Provision the reviewed MobileNet checkpoint, V4 candidate, CLIPSeg model and ImageNet weights before startup. The production worker loads all models before accepting traffic. Model settings describe the intended configuration. Public hosting is pending.

Use `PHARMASAFE_DEV_MODE1` and `PHARMASAFE_DEV_MODE2` for local overrides or the corresponding `PHARMASAFE_PROD_MODE1` and `PHARMASAFE_PROD_MODE2` for explicit production rollback. Previous versions include V1 for text and V3 for photos. Changing versions requires a restart and can disable newer photo checks.

</details>

### 2. Start the API

```powershell
python backend/manage.py runserver 127.0.0.1:8000
```

Check [API health](http://127.0.0.1:8000/api/v1/health/) for registered versions and loaded models. Skincare loads on its first request.

### 3. Launch the Android app

Open a second terminal at the repository root with the device connected.

```powershell
cd flutter_app
flutter pub get --enforce-lockfile
adb reverse tcp:8000 tcp:8000
flutter run
```

Create a test account in the app. Use synthetic inputs for development. The USB connection uses local HTTP in debug builds. Release builds require HTTPS and a signing key.

## Deploy to Railway

The [manual deployment guide](docs/railway.md) covers the CPU Docker image, private model bucket, PostgreSQL, readiness checks and signed Android builds. Start with `python backend/railway_assets.py check` on the machine that holds the trained weights. The [inventory](backend/railway_models.json) contains names, sizes and hashes only. A fresh clone needs access to the reviewed private assets.

## Verification

With the local models and datasets available, run these checks from the repository root. The [skin audit](ml/mode2/audit_skin.py) also requires the [screened manifest](docs/mode2-validation.md).

```powershell
$env:PHARMASAFE_DEV_MODE2='v5.2'
python backend/manage.py test triage ml.mode2.test_v4 ml.mode2.test_v5 ml.mode2.test_v52 --noinput
python -m ml.mode2.audit_skin
cd flutter_app
flutter test --no-pub
dart analyze lib test
```

## Privacy and security

[Privacy policy and account deletion](flutter_app/assets/privacy.md) · Also available offline from Sign in and Settings.

- **On the device** — Encrypted storage keeps the optional profile picture, display name, saved routine and up to 30 assessments per account. Scan history excludes photos and heatmaps. Clearing history leaves the profile intact.
- **Account access** — Changing a password requires the current password and ends the session. Account deletion also clears the account’s local data on the current device. Users remove exported PDFs separately.
- **During upload** — The app re-encodes image pixels and replaces the original filename. Photos are sent to the backend for analysis.
- **On the server** — Account authentication, request quotas and model integrity checks protect the API. The [inference queue][queue] skips expired requests and keeps a running job's slot occupied until it finishes.
- **During development** — Automated checks cover authentication, privacy, inference limits and dependency advisories. The [initial scan][scan] records findings from before the dependency upgrades. Run `python scripts/security_audit.py --installed` to check the local environment.

**Engineering guides** &nbsp; [Deployment][deploy] · [Security operations][security] · [API routes][routes] · [Training code][training]

[text]: artifacts/mode1_symptom_triage/test_metrics.json
[vision]: artifacts/mode2_convnext_tiny_v3/test_metrics.json
[face]: artifacts/mode3_efficientnet_v2_s/test_metrics.json
[paired]: artifacts/mode2_v2_v3_by_class.csv
[backup]: artifacts/production_models_v2_backup.json
[registry]: artifacts/production_models.json
[hashes]: services/model_hashes.json
[runtime]: backend/runtime-versions.txt
[scan]: backend/advisories.txt
[deploy]: backend/DEPLOYMENT.md
[security]: backend/SECURITY_OPERATIONS.md
[routes]: backend/triage/urls.py
[training]: ml
[v2]: artifacts/mode1_symptom_triage_v2/comparison.json
[v3]: artifacts/mode1_symptom_triage_v3/comparison.json
[v4]: artifacts/mode1_symptom_triage_v4/comparison.json
[v2code]: ml/mode1/train_v2.py
[experiment]: ml/mode1/train_v4.py
[screen]: ml/mode1/v3_data.py
[fetch]: ml/mode1/fetch_v4.py
[queue]: backend/triage/inference.py
[mini]: https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2
[pubmed]: https://huggingface.co/NeuML/pubmedbert-base-embeddings
[external]: https://huggingface.co/datasets/notlath/eng_dataset
[gretel]: https://huggingface.co/datasets/gretelai/symptom_to_diagnosis
