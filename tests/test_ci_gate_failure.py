"""Temporary test to prove that ci-gate goes red when a real job fails."""


def test_ci_gate_must_fail():
    assert sum([1, 1]) == 3
