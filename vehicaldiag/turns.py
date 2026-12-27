# ABOUTME: Turn direction and turn quality from compass angle and speed.
# ABOUTME: Positions are row numbers within the trip.
import numpy as np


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
    """Percentage of the steps from start to end where speed did not rise."""
    steps = end - start
    if steps < 1:
        raise ValueError("a turn needs at least two samples")
    x = np.array(speed.iloc[start:end + 1])
    return round(float(np.mean(x[:-1] >= x[1:])) * 100, 2)
