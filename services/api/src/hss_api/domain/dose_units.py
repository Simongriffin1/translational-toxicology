"""Dose unit validation and limited unit conversion helpers."""

from __future__ import annotations

from dataclasses import dataclass

from hss_api.models.enums import DoseUnit

_CONCENTRATION_TO_UM: dict[DoseUnit, float] = {
    DoseUnit.UM: 1.0,
    DoseUnit.NM: 0.001,
    DoseUnit.MM: 1000.0,
}
_MASS_TO_MG: dict[DoseUnit, float] = {
    DoseUnit.MG: 1.0,
    DoseUnit.UG: 0.001,
}
_MASS_PER_KG_TO_MG_PER_KG: dict[DoseUnit, float] = {
    DoseUnit.MG_PER_KG: 1.0,
    DoseUnit.UG_PER_KG: 0.001,
}
_SOLN_TO_UG_PER_ML: dict[DoseUnit, float] = {
    DoseUnit.UG_PER_ML: 1.0,
    DoseUnit.NG_PER_ML: 0.001,
}


@dataclass(frozen=True, slots=True)
class ConvertedDose:
    amount: float
    unit: DoseUnit


class DoseUnitError(ValueError):
    pass


def parse_dose_unit(raw: str) -> DoseUnit:
    try:
        return DoseUnit(raw)
    except ValueError as exc:
        raise DoseUnitError(f"invalid dose unit: {raw!r}") from exc


def is_valid_dose_unit(raw: str) -> bool:
    try:
        parse_dose_unit(raw)
        return True
    except DoseUnitError:
        return False


def convert_dose(amount: float, from_unit: DoseUnit, to_unit: DoseUnit) -> ConvertedDose:
    if amount < 0:
        raise DoseUnitError("dose amount must be non-negative")
    if from_unit == to_unit:
        return ConvertedDose(amount=amount, unit=to_unit)
    for table in (
        _CONCENTRATION_TO_UM,
        _MASS_TO_MG,
        _MASS_PER_KG_TO_MG_PER_KG,
        _SOLN_TO_UG_PER_ML,
    ):
        if from_unit in table and to_unit in table:
            base = amount * table[from_unit]
            converted = base / table[to_unit]
            return ConvertedDose(amount=converted, unit=to_unit)
    if from_unit == DoseUnit.PERCENT or to_unit == DoseUnit.PERCENT:
        raise DoseUnitError("percent doses cannot be converted to mass or molar units")
    if from_unit == DoseUnit.OTHER or to_unit == DoseUnit.OTHER:
        raise DoseUnitError("other dose units are not convertible")
    raise DoseUnitError(f"incompatible dose units: {from_unit.value} -> {to_unit.value}")
