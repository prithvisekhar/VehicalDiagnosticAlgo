# ABOUTME: Mean voltage of an O2 sensor over a trip log.
# ABOUTME: Missing readings are skipped.
import pandas as pd


def O2_Sensor(O2_value):
    mean = pd.to_numeric(O2_value, errors='coerce').mean()
    if pd.isna(mean):
        raise ValueError("no O2 sensor readings in the log")
    return float(mean)
