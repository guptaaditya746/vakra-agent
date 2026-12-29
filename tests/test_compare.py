import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
from compare_arms import interval, right  # noqa: E402


@pytest.mark.parametrize("ours, known, expected", [
    ("The director is Ben Sharpsteen.", "Ben Sharpsteen", True),
    ("$503 million less", [[503]], True),
    ("0", [[2]], False),
    ("3.14", [[3.14159]], True),
    ("3", [[3.14159]], False),
    ("Ana and Bo", [["Ana"], ["Bo"]], True),
    ("Ana", [["Ana"], ["Bo"]], False),
    ("I can not answer.", [["Ana"]], False),
    ("I cannot answer.", "I can not answer.", True),
    ("Ana", "I can not answer.", False),
    ("anything", [], False),
])
def test_right(ours, known, expected):
    assert right(ours, known) is expected


def test_interval_is_exact_without_variation():
    assert interval({"a": [1, 1], "b": [1]}) == {"value": 1.0, "interval": [1.0, 1.0]}
