"""Serializable inference adapter for multiclass temperature scaling."""
import numpy as np
from scipy.special import softmax


def scale(probabilities, temperature):
    if temperature <= 0 or not np.isfinite(temperature):
        raise ValueError("Invalid temperature")
    return softmax(np.log(np.clip(probabilities, 1e-15, 1)) / temperature, axis=1)


class ScaledClassifier:
    def __init__(self, model, temperature):
        self.model = model
        self.classes_ = model.classes_
        self.temperature = temperature

    def predict_proba(self, frame):
        return scale(self.model.predict_proba(frame), self.temperature)

    def predict(self, frame):
        return self.classes_[self.predict_proba(frame).argmax(axis=1)]
