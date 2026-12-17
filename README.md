<h1 align="center"><img src="docs/pharmasafe.svg" width="100%" alt="PharmaSafe — Symptoms, skin scans and skincare"></h1>

<p align="center">
  <strong>Flutter · Django REST Framework · scikit-learn · PyTorch</strong>
</p>
<p align="center">
  <a href="https://github.com/Anshul-3107/PharmaSafe/tree/security/pharmasafe-hardening"><strong>Explore the latest code ↗</strong></a>
  &nbsp; · &nbsp; <a href="#model-results">Model results</a>
  &nbsp; · &nbsp; <a href="#run-locally">Run locally</a>
  &nbsp; · &nbsp; <a href="#privacy-and-security">Privacy and security</a>
</p>

**PharmaSafe** is a mobile health prototype that combines written symptoms and photos in one assessment. A user can start with a symptom description, carry those answers into a skin scan, and see which parts of the image influenced the model. A separate skincare flow turns a selfie and personal preferences into a morning and evening routine.

> [!NOTE]
> This page describes the [v3 development branch](https://github.com/Anshul-3107/PharmaSafe/tree/security/pharmasafe-hardening). The default branch contains an earlier app version. The prototype has not been clinically validated and cannot diagnose a condition or rule one out.

## Inside the app

| Experience | What the user can do | How it works |
| --- | --- | --- |
| 💬 **Symptom check** | Describe symptoms, select multiple concerns and flag urgent signs. | Logistic regression ranks 22 categories. Red-flag rules can override the prediction. |
| 📷 **Skin & wound scan** | Upload a photo, retake low-quality images and inspect a heatmap. | ConvNeXt-Tiny ranks 17 classes, including healthy skin. Grad-CAM highlights regions that influenced the prediction. |
| ☀️ **Skincare routine** | Combine a selfie with skin type and multiple concerns, then save an AM/PM routine. | EfficientNetV2-S scores nine traits independently. A rules engine builds the routine. |

### How a combined scan works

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

The [fusion function](https://github.com/Anshul-3107/PharmaSafe/blob/security/pharmasafe-hardening/services/mode1_triage.py#L402) combines the models’ top-three scores by label. By default, the image contributes **75%** and the symptom description contributes **25%**. The heatmap shows where the vision model focused. It does not establish the cause or boundaries of a skin condition.

## Model results

These figures come from the project's saved test reports. Each row uses a different dataset. The skincare model can predict multiple traits per image, so its report uses per-trait thresholds.

| Model | Test samples | Top-1 accuracy | Top-3 accuracy | Macro F1 |
| --- | ---: | ---: | ---: | ---: |
| [Symptom classifier][text] | 599 | 68.61% | 87.48% | 0.6381 |
| [Skin & wound v3][vision] | 1,497 | **82.57%** | **95.39%** | 0.7065 |
| [Skincare traits][face] | 2,260 | — | — | 0.8779 |

<details>
<summary><strong>Why v3? A comparison on the same 1,082 images</strong></summary>

The original v2 and v3 reports use different test sets. On the [shared evaluation images][paired], v3 classified **847** correctly versus **823** for v2. The largest gain came from eczema and dermatitis, with 31 additional correct predictions.

Results varied by class. For healthy skin, v3 classified 9 of 14 images correctly, compared with 10 for v2. That small sample leaves substantial uncertainty. The [v2 configuration][backup] remains available for comparison.

</details>

## Run locally

Use **Python 3.11**, **Flutter 3.50** and an Android device with USB debugging enabled. The repository includes evaluation reports and model hashes. Datasets and trained weights are excluded. You can run the security tests without them.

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
- **On the server** — Account authentication, request quotas, bounded inference queues and model integrity checks protect the API.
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
