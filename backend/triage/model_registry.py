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

from PIL import Image
from services.integrity import verified_file

from services import Mode1TriageEngine, Mode2Predictor, Mode3Predictor, fuse_mode1_and_mode2

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
REGISTRY_PATH = PROJECT_ROOT / "artifacts" / "production_models.json"

_vision_init_lock = threading.Lock()
_mode1_lock = threading.Lock()
_mode2_lock = threading.Lock()
_mode3_lock = threading.Lock()

_mode1_engine: Mode1TriageEngine | None = None
_mode2_predictor: Mode2Predictor | None = None
_mode3_predictor: Mode3Predictor | None = None


def get_production_manifest() -> dict[str, Any]:
    with verified_file(REGISTRY_PATH) as f:
        return json.load(f)


def get_mode1_engine() -> Mode1TriageEngine:
    global _mode1_engine
    if _mode1_engine is None:
        with _mode1_lock:
            if _mode1_engine is None:
                _mode1_engine = Mode1TriageEngine()
    return _mode1_engine


def get_mode2_predictor() -> Mode2Predictor:
    global _mode2_predictor
    if _mode2_predictor is None:
        with _vision_init_lock:
            if _mode2_predictor is None:
                _mode2_predictor = Mode2Predictor(registry_path=REGISTRY_PATH, enable_gradcam=True)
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
        return engine.predict(**kwargs)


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
