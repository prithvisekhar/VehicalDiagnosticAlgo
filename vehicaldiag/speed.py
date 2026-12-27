# ABOUTME: Finds the samples where a trip exceeded a speed limit.
# ABOUTME: Missing speed readings are skipped.
import pandas as pd


def SpeedVoilation(Speed, Latitude, Longitude, ThresholdSpeed):
    speed = pd.to_numeric(Speed, errors='coerce')
    TempSpeedVoilation = []
    for i in speed.index:
        if speed[i] > ThresholdSpeed:
            TempSpeedVoilation.append([Latitude[i], Longitude[i], speed[i], i])
    return pd.DataFrame(data=TempSpeedVoilation, columns=['Latitude', 'Longitude', 'Speed', 'Index'])
