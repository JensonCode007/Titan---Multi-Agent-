"""Validate and serialize the 768-dimensional vectors used by our pgvector schema."""
import math

DIMENSIONS = 768


def serialize_vector(values):
    vector = [float(value) for value in values]
    if len(vector) != DIMENSIONS:
        raise ValueError(f"Expected a {DIMENSIONS}-dimensional embedding, got {len(vector)}.")
    if not all(math.isfinite(value) for value in vector) or not any(vector):
        raise ValueError("Embedding must be finite and nonzero.")
    return "[" + ",".join(str(value) for value in vector) + "]"
