# ABOUTME: Splits a trip's samples into high, moderate and low congestion by speed.
# ABOUTME: Missing speed readings are skipped.
import pandas as pd


def traffic(SPEED, latitude, longitude):
    speed = pd.to_numeric(pd.Series(SPEED), errors='coerce')

    LOW_CONGESTION_LOC = []
    MODERATE_CONGESTION_LOC = []
    HIGH_CONGESTION_LOC = []

    for i, value in speed.dropna().items():
        row = [latitude[i], longitude[i], value, i]
        if value < 10.00:
            HIGH_CONGESTION_LOC.append(row)
        elif value < 20.00:
            MODERATE_CONGESTION_LOC.append(row)
        else:
            LOW_CONGESTION_LOC.append(row)
    columns = ['Latitude', 'Longitude', 'Speed', 'Index']
    HighCongestion = pd.DataFrame(data=HIGH_CONGESTION_LOC, columns=columns)
    ModerateCongestion = pd.DataFrame(data=MODERATE_CONGESTION_LOC, columns=columns)
    LowCongestion = pd.DataFrame(data=LOW_CONGESTION_LOC, columns=columns)
    print("No. Of High Congestion Areas:%.2f" % len(HIGH_CONGESTION_LOC))
    print("No. Of Moderate Congestion Areas:%.2f" % len(MODERATE_CONGESTION_LOC))
    print("No. Of Low Congestion Areas:%.2f" % len(LOW_CONGESTION_LOC))
    print()
    return HighCongestion, ModerateCongestion, LowCongestion
