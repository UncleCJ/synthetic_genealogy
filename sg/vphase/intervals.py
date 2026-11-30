"""Interval arithmetic on segment ends (numpy, elementwise)."""
import numpy as np


def overlap(a0, a1, b0, b1):
    """Length shared by [a0, a1] and [b0, b1], elementwise, >= 0."""
    return np.clip(np.minimum(a1, b1) - np.maximum(a0, b0), 0, None)


def jaccard(a0, a1, b0, b1):
    """Shared length / joint length (0 when disjoint)."""
    inter = overlap(a0, a1, b0, b1)
    joint = np.maximum(a1, b1) - np.minimum(a0, b0)
    return np.where(joint > 0, inter / np.where(joint > 0, joint, 1), 0.0)
