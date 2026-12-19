"""Experimental V5 rejection rules. Never infer a condition from ImageNet labels."""
import torch


def supported_photo(skin_scores, object_probs):
    """Require positive V4 relevance evidence and no strong generic object match.

    These are candidate cutoffs for evaluation, not calibrated probabilities of skin.
    """
    return (skin_scores >= 0) & (torch.amax(object_probs, dim=1) < 0.65)
