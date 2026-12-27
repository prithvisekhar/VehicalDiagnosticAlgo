# ABOUTME: Guards callers of code that moved into the vehicaldiag package.
# ABOUTME: Notebooks are not linted, so a stale import there goes unnoticed.
import re

from conftest import FUNCTION

MOVED = "Turning|DistAvg|FFT|DIASpeedVoilation|DIAFuelMixture|DIAO2Sensor|DIAEngineAnalysis"


def test_nothing_imports_a_moved_module():
    stale = [
        path.name
        for folder in (FUNCTION, FUNCTION.parent / "Algorithm")
        for path in folder.rglob("*")
        if path.suffix in (".py", ".ipynb")
        and re.search(rf"\bfrom ({MOVED}) import|^\W*import ({MOVED})\b",
                      path.read_text(encoding="utf-8"), re.M)
    ]
    assert stale == []
