from __future__ import annotations

import pytest

from hss_api.domain.dose_units import (
    DoseUnitError,
    convert_dose,
    is_valid_dose_unit,
    parse_dose_unit,
)
from hss_api.models.enums import DoseUnit


def test_parse_and_validate_units() -> None:
    assert parse_dose_unit("uM") is DoseUnit.UM
    assert is_valid_dose_unit("mg/kg")
    assert not is_valid_dose_unit("bananas")


def test_concentration_conversion() -> None:
    converted = convert_dose(1000.0, DoseUnit.NM, DoseUnit.UM)
    assert converted.amount == pytest.approx(1.0)
    assert converted.unit is DoseUnit.UM


def test_mass_conversion() -> None:
    converted = convert_dose(2000.0, DoseUnit.UG, DoseUnit.MG)
    assert converted.amount == pytest.approx(2.0)


def test_incompatible_units_raise() -> None:
    with pytest.raises(DoseUnitError):
        convert_dose(1.0, DoseUnit.UM, DoseUnit.MG_PER_KG)


def test_negative_amount_rejected() -> None:
    with pytest.raises(DoseUnitError):
        convert_dose(-1.0, DoseUnit.UM, DoseUnit.NM)
