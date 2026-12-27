import pandas as pd

from vehicaldiag import engine as DIAEngineAnalysis
from vehicaldiag import fuel as DIAFuelMixture
from vehicaldiag import speed as DIASpeedVoilation

df = pd.read_csv("../Datasets/Dataset-1.csv")

EngineLoadLess, EngineLoadMore, EngineRPMLess, EngineRPMMore, \
VehicleSpeedLess, VehicleSpeedMore, ExpectedSpeed, LoadThreshold, \
RPMThreshold, CounterOverload = DIAEngineAnalysis.LoadAnalysis(
    df["Engine Load(%)"], df["Engine RPM(rpm)"], df['Speed (GPS)(km/h)'],
    df['Trip Time(Since journey start)(s)'])

CoolantTemperatureF_np, HighestTemperatureC, NormalTemperatureC, \
LowestTemperatureC, SafeState1, SafeState2, SafeState3, State0, \
IndexTripTimeThreshold, EngineLoadThreshold \
    = DIAEngineAnalysis.Coolant(
    df['Engine Coolant Temperature(°C)'],
    df['Engine Load(%)'],
    df['Trip Time(Since journey start)(s)'])

Lean, Rich, Nrml = DIAFuelMixture.Fuel_Mixture(df[
                                'O2 Volts Bank 1 sensor 2(V)'])

SpeedViolate = DIASpeedVoilation.SpeedVoilation(
    df["Speed (GPS)(km/h)"], df[' Latitude'], df[' Longitude'], 20)

