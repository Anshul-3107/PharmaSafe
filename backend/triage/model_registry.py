"""
Thread-safe lazy singleton registry for PharmaSafe Mode 1, Mode 2, and Mode 3 engines.

Because Mode 2 and Mode 3 Grad-CAM hooks store per-forward activations/gradients on the
predictor instance, each predictor is paired with an inference lock so concurrent API
requests never interfere with each other's Grad-CAM heatmaps.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from django.conf import settings
from PIL import Image
from services.integrity import IntegrityError, verified_file

from services import Mode1TriageEngine, Mode2Predictor, Mode3Predictor, fuse_mode1_and_mode2

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
REGISTRY_PATH = PROJECT_ROOT / "artifacts" / "production_models.json"
V4_PATH = PROJECT_ROOT / "artifacts/mode1_symptom_triage_v4/best_mode1_triage.joblib"

_vision_init_lock = threading.Lock()
_mode1_lock = threading.Lock()
_mode2_lock = threading.Lock()
_mode3_lock = threading.Lock()

_mode1_engine: Mode1TriageEngine | None = None
_mode2_predictor: Mode2Predictor | None = None
_mode3_predictor: Mode3Predictor | None = None


def use_v4() -> bool:
    return settings.ENVIRONMENT == "development" and settings.MODE1_VERSION == "v4"


def use_mode2_v4() -> bool:
    return settings.ENVIRONMENT == "development" and settings.MODE2_VERSION in {"v4", "v5.1", "v5.2"}


def get_active_manifest() -> dict[str, Any]:
    with verified_file(REGISTRY_PATH) as f:
        manifest = json.load(f)
    if use_v4():
        manifest["mode1"].update(
            version="v4", architecture="minilm_x1",
            model_path=V4_PATH.relative_to(PROJECT_ROOT).as_posix(),
            metrics_path="artifacts/mode1_symptom_triage_v4/test_metrics.json",
        )
    if use_mode2_v4():
        manifest["mode2"].update(
            version=settings.MODE2_VERSION,
            metrics_path=("artifacts/mode2_gate_v52/report.json"
                          if settings.MODE2_VERSION == "v5.2"
                          else "artifacts/mode2_validation_v5/hybrid_comparison.json"
                          if settings.MODE2_VERSION == "v5.1"
                          else "artifacts/mode2_convnext_tiny_v4/comparison.json"),
        )
    return manifest


def _build_mode1() -> Mode1TriageEngine:
    if not use_v4():
        return Mode1TriageEngine()
    try:
        engine = Mode1TriageEngine(model_path=V4_PATH)
        from ml.mode1.semantic import load_encoder

        # The pinned classifier carries the expected MiniLM fingerprint.
        features = engine.pipeline.model.named_steps["features"]
        semantic = dict(features.transformer_list)["semantic"]
        labels = json.load(verified_file(PROJECT_ROOT / "data/processed/mode1_label_map.json"))
        expected = [labels["id_to_label"][str(i)] for i in range(labels["num_classes"])]
        if (engine.model_name != "minilm_x1" or semantic.name != "minilm"
                or engine.class_names != expected):
            raise IntegrityError("Invalid V4 model configuration")
        load_encoder(semantic.name, semantic.expected)
        return engine
    except (ImportError, OSError, ValueError) as exc:
        raise IntegrityError("V4 dependencies or encoder unavailable") from exc


def get_mode1_engine() -> Mode1TriageEngine:
    global _mode1_engine
    if _mode1_engine is None:
        with _mode1_lock:
            if _mode1_engine is None:
                _mode1_engine = _build_mode1()
    return _mode1_engine


def get_mode2_predictor() -> Mode2Predictor:
    global _mode2_predictor
    if _mode2_predictor is None:
        with _vision_init_lock:
            if _mode2_predictor is None:
                _mode2_predictor = Mode2Predictor(
                    registry_path=REGISTRY_PATH, enable_gradcam=True, use_v4=use_mode2_v4(),
                    use_hybrid=use_mode2_v4() and settings.MODE2_VERSION in {"v5.1", "v5.2"},
                    use_skin_gate=use_mode2_v4() and settings.MODE2_VERSION == "v5.2",
                )
    return _mode2_predictor


def get_mode3_predictor() -> Mode3Predictor:
    global _mode3_predictor
    if _mode3_predictor is None:
        with _vision_init_lock:
            if _mode3_predictor is None:
                _mode3_predictor = Mode3Predictor(registry_path=REGISTRY_PATH, enable_gradcam=True)
    return _mode3_predictor


def run_mode1_triage(**kwargs: Any) -> dict[str, Any]:
    engine = get_mode1_engine()
    with _mode1_lock:
        return {**engine.predict(**kwargs), "model_version": "v4" if use_v4() else "v1"}


def run_mode2_analysis(image: Image.Image, **kwargs: Any) -> dict[str, Any]:
    predictor = get_mode2_predictor()
    with _mode2_lock:
        return predictor.predict(image, **kwargs)


def run_mode3_analysis(image: Image.Image, **kwargs: Any) -> dict[str, Any]:
    predictor = get_mode3_predictor()
    with _mode3_lock:
        return predictor.predict(image, **kwargs)


def run_fusion_analysis(
    image: Image.Image,
    mode1_kwargs: dict[str, Any],
    mode2_kwargs: dict[str, Any],
) -> dict[str, Any]:
    mode2_res = run_mode2_analysis(image, **mode2_kwargs)
    mode1_res = run_mode1_triage(**mode1_kwargs)
    fusion = (
        fuse_mode1_and_mode2(mode1_res, mode2_res)
        if mode1_res.get("status") != "insufficient_input" and mode2_res.get("status") != "retake_required"
        else None
    )
    return {
        "mode": "fusion_mode1_mode2",
        "mode1": mode1_res,
        "mode2": mode2_res,
        "fusion": fusion,
    }


def loaded_status() -> dict[str, bool]:
    return {
        "mode1_loaded": _mode1_engine is not None,
        "mode2_loaded": _mode2_predictor is not None,
        "mode3_loaded": _mode3_predictor is not None,
    }
