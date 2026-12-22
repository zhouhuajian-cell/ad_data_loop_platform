"""In-memory relevance feedback for normalized image embeddings."""
import numpy as np


def feedback(examples, labels, candidates, *, guard=False):
    return fit_feedback(examples, labels, guard=guard).predict(candidates)


class ReviewModel:
    """One in-memory model per reviewed query. Never shared across jobs."""
    def __init__(self, x, y, alpha, threshold):
        self.x, self.y = x, y
        self.weights = x.T @ alpha
        self.bias, self.threshold = alpha.sum(), float(threshold)

    def _check(self, candidates):
        z = np.asarray(candidates, dtype=np.float32)
        if z.ndim != 2 or z.shape[1] != self.x.shape[1] or not np.isfinite(z).all():
            raise ValueError("invalid candidate features")
        return z

    def predict(self, candidates):
        return self._check(candidates) @ self.weights + self.bias, self.threshold

    def affinity(self, candidates):
        """Class-balanced similarity to both review sets. Ranking only."""
        logits = 15 * (self._check(candidates) @ self.x.T)
        weights = np.exp(logits - logits.max(axis=1, keepdims=True))
        pos = weights[:, self.y == 1].mean(1)
        neg = weights[:, self.y == 0].mean(1)
        return (pos-neg) / (pos+neg)


def fit_feedback(examples, labels, *, guard=False):
    """Fit once from reviewed examples. Select cutoff by leave-one-out predictions."""
    x = np.asarray(examples, dtype=np.float32)
    y = np.asarray(labels, dtype=np.float32)
    if x.ndim != 2 or y.shape != (len(x),):
        raise ValueError("incompatible feature dimensions")
    if not np.isin(y, [0, 1]).all() or min(y.sum(), len(y)-y.sum()) < 4:
        raise ValueError("need four confirmed examples of each class")
    if not np.isfinite(x).all():
        raise ValueError("invalid features")
    # Kernel ridge with intercept. LOO residual = alpha / diag(inverse).
    kernel = x @ x.T + 1
    kernel.flat[::len(x)+1] += .25
    inverse = np.linalg.inv(kernel)
    alpha = inverse @ y
    loo = y - alpha / inverse.diagonal()
    order = np.argsort(-loo)
    tp = y[order].cumsum()
    f1 = 2 * tp / (y.sum() + np.arange(1, len(x)+1))
    ends = np.r_[np.diff(loo[order]) != 0, True]
    best = np.argmax(f1 * ends)
    threshold = loo[order[best]]
    if guard:
        # Skip calibration if either class fails leave-one-out discrimination.
        mask = loo >= threshold
        if mask[y==1].mean() < .75 or mask[y==0].mean() > .25:
            threshold = 0.
    return ReviewModel(x, y, alpha, threshold)


def semantic_score(features, positive, negative, background):
    """Calibrate each prompt against an independent background embedding sample."""
    if not len(positive) or not len(negative) or len(background) < 2:
        raise ValueError("missing concept or background examples")
    bank = np.vstack((positive, negative))
    control = background @ bank.T
    spread = control.std(axis=0)
    if not np.all(np.isfinite(spread)) or np.any(spread < 1e-6):
        raise ValueError("invalid background variance")
    z = (features @ bank.T - control.mean(axis=0)) / spread
    return z[:, :len(positive)].mean(axis=1) - .45 * z[:, len(positive):].max(axis=1)


def fuse_reference(scores, threshold, reference_pass):
    """Use strong localized reference matches to recover borderline whole scenes."""
    if threshold <= 0 or not np.isfinite(threshold):
        raise ValueError("unusable feedback cutoff")
    scores = np.asarray(scores)
    reference_pass = np.asarray(reference_pass, dtype=bool)
    if scores.shape != reference_pass.shape:
        raise ValueError("expected one reference decision per image")
    return (scores >= threshold) | (reference_pass & (scores >= .5 * threshold))
