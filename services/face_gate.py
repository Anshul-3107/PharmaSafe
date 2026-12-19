"""Local face framing checks for the exact crop used by Skincare Studio."""
import numpy as np
from PIL import ImageOps

from .integrity import ROOT, IntegrityError, verified_file


def framing_issue(faces, size):
    if faces is None or not len(faces):
        return "No clear face detected. Take a front-facing selfie in even light."
    if len(faces) != 1:
        return "Multiple faces detected. Retake the photo with only your face in view."
    face = faces[0]
    x, y, w, h = face[:4] / size
    if not np.isfinite(face).all() or min(w, h) < .28:
        return "Move closer so your face fills most of the center of the photo."
    if (min(x, y) < -.08 or max(x+w, y+h) > 1.08
            or max(abs(x+w/2-.5), abs(y+h/2-.5)) > .21):
        return "Center your face and include your forehead and chin."
    eyes = face[4:8].reshape(2, 2) / size
    nose = face[8:10] / size
    lips = face[10:14].reshape(2, 2) / size
    if (abs(eyes[0, 0]-eyes[1, 0]) < .22*w or abs(eyes[0, 1]-eyes[1, 1]) > .2*h
            or not eyes[:, 1].mean() < nose[1] < lips[:, 1].mean()
            or not min(eyes[:, 0]) < nose[0] < max(eyes[:, 0])):
        return "Face the camera directly with both eyes visible and your head level."
    return None


class FaceGate:
    def __init__(self):
        try:
            import cv2
        except ImportError as exc:
            raise IntegrityError("Face detector runtime missing") from exc
        weights = verified_file(ROOT / "datasets/mode2_ood/yunet.onnx").getvalue()
        self.detector = cv2.FaceDetectorYN.create(
            "onnx", np.frombuffer(weights, dtype=np.uint8), np.empty(0, dtype=np.uint8),
            (384, 384), .8, .3, 5000)

    def _detect(self, image):
        bgr = np.asarray(ImageOps.pad(image, (384, 384)))[:, :, ::-1].copy()
        _, faces = self.detector.detect(bgr)
        return faces

    def __call__(self, crop, original):
        issue = framing_issue(self._detect(crop), 384)
        if issue:
            return issue
        # A second person may have been outside the classifier's square crop.
        faces = self._detect(original)
        if faces is None or len(faces) != 1:
            return framing_issue(faces, 384)
        return None
