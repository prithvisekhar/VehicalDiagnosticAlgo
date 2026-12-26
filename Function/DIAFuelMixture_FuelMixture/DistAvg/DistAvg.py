import pandas as pd

def AverageDistance(Distance, Fuel, Kmpl):
    ExpectedDistance = []
    TotalDistance = Distance.iloc[-1]
    TotalDistance = float(TotalDistance)
    print("The total Distance covered:", TotalDistance)
    Fuel = pd.to_numeric(Fuel, errors='coerce')
    # Missing readings arrive as "-" or "0"
    Readings = Fuel[Fuel > 0]
    UsedFuel = Readings.iloc[0] - Readings.iloc[-1] if len(Readings) else 0
    if UsedFuel <= 0:
        raise ValueError("No fuel used; distance to empty cannot be estimated")
    RemainingFuel = Readings.iloc[-1]
    print ("UsedFuel:", UsedFuel)
    Mileage = TotalDistance/UsedFuel
    TimeIndex = 28 #int(input('Enter the Time : '))
    for i in Distance.index:
        ExpectedDistance.append([Fuel[i] * Mileage, i])
    if TimeIndex < Kmpl.index[-1]:
        TempExpectedDistance = Fuel[TimeIndex]*Mileage
    else:
        TempExpectedDistance = RemainingFuel*Mileage
    print('Expected Distance', TempExpectedDistance)
    DistanceToZero = pd.DataFrame(data=ExpectedDistance, columns=['DistanceToZero', 'Index'])
    return DistanceToZero
