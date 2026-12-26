# ABOUTME: Checks the congestion split in Traffic.traffic.
# ABOUTME: A trip may have no samples in one or more congestion classes.
import Traffic


def test_empty_congestion_classes():
    high, moderate, low = Traffic.traffic([30.0, 40.0], [1.0, 2.0], [3.0, 4.0])
    assert high.empty and moderate.empty
    assert list(high.columns) == ["Latitude", "Longitude", "Speed", "Index"]
    assert len(low) == 2
