"""Scenario calculations for one-at-a-time parameter sensitivity."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Sequence

import numpy as np

from material_balance import Material
from optimization import OptimizationError, OptimizationResult, optimize_mixing


@dataclass(frozen=True)
class SensitivityPoint:
    value: float
    feasible: bool
    result: OptimizationResult | None
    error: str | None


def parameter_range(start: float, stop: float, count: int) -> np.ndarray:
    """使用 NumPy 建立包含端點的參數掃描範圍。"""
    if count < 2:
        raise ValueError("參數範圍至少需要 2 個點。")
    if not np.isfinite(start) or not np.isfinite(stop) or start > stop:
        raise ValueError("參數範圍端點必須有限，且起點不可大於終點。")
    return np.linspace(start, stop, count)


def analyze_sensitivity(
    materials: Sequence[Material],
    total_mass: float,
    target_concentration: float,
    parameter: str,
    values: Sequence[float],
    material_index: int | None = None,
) -> list[SensitivityPoint]:
    """逐一改變指定參數；每一點都重新呼叫最佳化器。"""
    supported = {
        "target_concentration",
        "total_mass",
        "price",
        "available",
    }
    if parameter not in supported:
        raise ValueError(f"不支援的敏感度參數：{parameter}")
    if parameter in {"price", "available"}:
        if material_index is None or not 0 <= material_index < len(materials):
            raise ValueError("修改單一原料價格或庫存時，必須提供有效的原料索引。")

    points: list[SensitivityPoint] = []
    for value in values:
        scenario_materials = list(materials)
        scenario_mass = total_mass
        scenario_concentration = target_concentration
        try:
            if parameter == "target_concentration":
                scenario_concentration = float(value)
            elif parameter == "total_mass":
                scenario_mass = float(value)
            else:
                assert material_index is not None
                material = scenario_materials[material_index]
                scenario_materials[material_index] = replace(
                    material,
                    **{parameter: float(value)},
                )
            result = optimize_mixing(
                scenario_materials, scenario_mass, scenario_concentration
            )
            points.append(SensitivityPoint(float(value), True, result, None))
        except (ValueError, OptimizationError) as error:
            points.append(SensitivityPoint(float(value), False, None, str(error)))
    return points
