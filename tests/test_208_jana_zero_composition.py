"""Regression: Jana2020 zero-count composition tokens must not reject input.

Jana2020 writes the Run-Superflip formula scaled by Z into the .inflip
composition keyword and keeps elements whose count is zero (observed live:
``composition Zn4 Cl24 C32 N0 H0``). Before 2.0.8 this raised
"Composition count must be positive: N0" and the whole Jana-origin input
failed to load in the wizard.
"""
from pathlib import Path

import pytest

from phase_studio.app import (
    drop_zero_count_composition_tokens,
    parse_inflip_crystallography,
    validate_composition_text,
)


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Zn4 Cl24 C32 N0 H0", "Zn4 Cl24 C32"),
        ("Ag 196 S 108", "Ag 196 S 108"),
        ("Ag 196 S 0", "Ag 196"),
        ("N0 H0", ""),
        ("Zn", "Zn"),
        ("Zn 0", ""),
        ("C1.5 O0.0 N2", "C1.5 N2"),
        ("", ""),
    ],
)
def test_zero_count_tokens_are_dropped(raw, expected):
    assert drop_zero_count_composition_tokens(raw) == expected


def test_jana_zero_composition_inflip_parses(tmp_path: Path):
    inflip = tmp_path / "Zn_Superflip.inflip"
    inflip.write_text(
        "\n".join(
            [
                "cell 12.9154 19.257 6.1867 90.0 90.0 90.0",
                "spacegroup Pnma",
                "composition Zn4 Cl24 C32 N0 H0",
            ]
        ),
        encoding="utf8",
    )
    cell, sg, hm, composition = parse_inflip_crystallography(inflip)
    assert composition == "Zn4 Cl24 C32"
    assert sg.number == 62  # Pnma
    assert abs(cell.a - 12.9154) < 1e-9


def test_validator_remains_strict_for_user_text():
    # A user-typed zero count is still rejected with an actionable error;
    # only the Jana inflip boundary drops the tokens.
    with pytest.raises(ValueError, match="Composition count must be positive"):
        validate_composition_text("N0 H0")
