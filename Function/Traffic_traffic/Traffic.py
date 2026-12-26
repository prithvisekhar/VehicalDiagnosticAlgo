import pandas as pd


def traffic(SPEED, latitude, longitude):
    A = len(SPEED)
    LOW_CONGESTION_COUNT = 0
    MODERATE_CONGESTION_COUNT = 0
    HIGH_CONGESTION_COUNT = 0

    # for i in range(0, A):
    #    SPEED[i] = float(SPEED[i])

    LOW_CONGESTION_LOC = []
    MODERATE_CONGESTION_LOC = []
    HIGH_CONGESTION_LOC = []

    for i in range(0, A):
        if SPEED[i] < 10.00:
            HIGH_CONGESTION_COUNT += 1
            HIGH_CONGESTION_LOC.append([latitude[i], longitude[i],
                                        SPEED[i], i])
        elif SPEED[i] < 20.00:
            MODERATE_CONGESTION_COUNT += 1
            MODERATE_CONGESTION_LOC.append([latitude[i], longitude[i],
                                            SPEED[i], i])
        else:
            LOW_CONGESTION_COUNT += 1
            LOW_CONGESTION_LOC.append([latitude[i], longitude[i],
                                       SPEED[i], i])
    columns = ['Latitude', 'Longitude', 'Speed', 'Index']
    HighCongestion = pd.DataFrame(data=HIGH_CONGESTION_LOC, columns=columns)
    ModerateCongestion = pd.DataFrame(data=MODERATE_CONGESTION_LOC, columns=columns)
    LowCongestion = pd.DataFrame(data=LOW_CONGESTION_LOC, columns=columns)
    print("No. Of High Congestion Areas:%.2f" % HIGH_CONGESTION_COUNT)
    print("No. Of Moderate Congestion Areas:%.2f" % MODERATE_CONGESTION_COUNT)
    print("No. Of Low Congestion Areas:%.2f" % LOW_CONGESTION_COUNT)
    print()
    return HighCongestion, ModerateCongestion, LowCongestion


