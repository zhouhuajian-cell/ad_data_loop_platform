def load_indices(key):
    """Load local review decisions only when starting the corresponding training run."""
    import json
    import os
    path = os.environ.get("ADLOOP_REVIEW_INDICES")
    if not path:
        raise ValueError("Set ADLOOP_REVIEW_INDICES to a private JSON file with " + key)
    with open(path, encoding="utf-8") as stream:
        indices = json.load(stream)[key]
    if not isinstance(indices, list) or not all(type(i) is int and i >= 0 for i in indices):
        raise ValueError("Expected nonnegative integer indices")
    return set(indices)
