# ABOUTME: Turn direction and turn quality from compass angle and speed.
# ABOUTME: Positions are row numbers within the trip.
import numpy as np
import pandas as pd


def check_turn(angle, start, end):
    x = angle.iloc[start] - angle.iloc[end]
    turn = 0
    if x < 0:
        if abs(x) > 180:
            turn = 'Left'
        else:
            turn = 'Right'
    if x > 0:
        if abs(x) > 180:
            turn = 'Right'
        else:
            turn = 'Left'
    return turn


def quality_turn(speed, start, end):
    """Percentage of the steps from start to end where speed did not rise.

    A step with a missing reading at either end is not scored.
    """
    if not 0 <= start < end < len(speed):
        raise ValueError("a turn needs at least two samples inside the trip")
    x = pd.to_numeric(speed.iloc[start:end + 1], errors='coerce').to_numpy(dtype=float)
    scored = ~(np.isnan(x[:-1]) | np.isnan(x[1:]))
    if not scored.any():
        raise ValueError("no speed readings in this turn")
    return round(float(np.mean(x[:-1][scored] >= x[1:][scored])) * 100, 2)
