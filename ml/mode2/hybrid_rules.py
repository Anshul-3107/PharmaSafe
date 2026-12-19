"""Validation-only selection for a conditional CLIPSeg check.

Relevance is a raw logit. The peak ImageNet probability is an object cue,
not a calibrated estimate that a photo is unrelated.
"""

# Frozen on the validation split, before inspecting test outcomes.
HYBRID_RULE = {"relevance": -0.25, "object": 0.9}
RELEVANCE = (-2., -.75, -.25, 0., .5, 1., 2., 3.)
OBJECT = (1.1, .95, .9, .8, .65, .5, .35, .25)


def needs_check(relevance, object_score, rule):
    return (relevance < rule["relevance"]) | (object_score >= rule["object"])


def decide(rows, rule):
    check = rows.v4 & needs_check(rows.rel, rows.peak, rule)
    return check, rows.v4 & (~check | rows.coverage)


def select_rule(rows):
    if set(rows.split) != {"val"}:
        raise ValueError("Only validation rows may select the rule")
    skin = rows.label_id >= 0
    injuries = rows.label_id.isin([2, 14, 15])
    best = None
    for rel in RELEVANCE:
        for peak in OBJECT:
            rule = dict(relevance=rel, object=peak)
            check, accepted = decide(rows, rule)
            lost = rows.v4 & ~accepted
            if (lost & injuries).any() or (lost & skin).sum() > .01 * skin.sum():
                continue
            key = (int((accepted & ~skin).sum()), int((lost & skin).sum()), int(check.sum()))
            if best is None or key < best[0]:
                best = key, rule
    if best is None:
        raise ValueError("No eligible rule")
    return best[1]


def report(rows, rule):
    from ml.mode2.evaluate_v5 import breakdown
    check, accepted = decide(rows, rule)
    results = breakdown(rows.assign(hybrid=accepted))
    results["summary"] = dict(checked=int(check.sum()), total=len(rows),
                              extra_rejected_skin=int((rows.v4 & ~accepted & (rows.label_id >= 0)).sum()),
                              objects_accepted=int((accepted & (rows.label_id < 0)).sum()))
    return results
