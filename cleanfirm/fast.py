"""Fast mode: solve at a coarser time step (default 2-hour blocks).

Consecutive hours are averaged (capacity factors, prices, duty), each step is
weighted by its length, and storage equations use the step length. On the
bundled demo case annual costs are within a few percent of the full hourly
model, for solve times of a few seconds instead of up to a few minutes. Use full mode
(step = 1) for final numbers.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def aggregate(prof: pd.DataFrame, D: np.ndarray, step: int = 2):
    """Return (profile, duty, weights) averaged over ``step``-hour blocks."""
    if step <= 1:
        return prof.reset_index(drop=True), np.asarray(D, float), np.ones(len(D))
    g = np.arange(len(D)) // step
    p = prof[["solar", "wind", "lmp"]].groupby(g).mean()
    for c in ["month", "hour", "day"]:
        if c in prof:
            p[c] = prof[c].groupby(g).first()
    d = pd.Series(D).groupby(g).mean().values
    w = pd.Series(np.ones(len(D))).groupby(g).sum().values
    return p.reset_index(drop=True), d, w
