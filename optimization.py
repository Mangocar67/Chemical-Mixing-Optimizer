"""Linear-programming optimizer for least-cost material mixing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np
from scipy.optimize import linprog

from material_balance import (
    Material,
    validate_materials,
    validate_request,
    verify_recipe,
)


@dataclass(frozen=True)
class OptimizationResult:
    quantities: tuple[float, ...]
    final_concentration: float
    total_cost: float
    average_cost: float
    utilizations: tuple[float, ...]
    mass_residual: float
    solute_residual: float


class OptimizationError(ValueError):
    """Raised when a valid minimum-cost recipe cannot be produced."""


def optimize_mixing(
    materials: Sequence[Material],
    total_mass: float,
    target_concentration: float,
) -> OptimizationResult:
    """以 linprog 最小化成本，並在回傳前獨立驗證解的限制式。"""
    validate_materials(materials)
    validate_request(total_mass, target_concentration)

    prices = np.asarray([material.price for material in materials], dtype=float)
    concentrations = np.asarray(
        [material.concentration for material in materials], dtype=float
    )
    equality_matrix = np.vstack((np.ones(len(materials)), concentrations))
    equality_values = np.asarray(
        (total_mass, total_mass * target_concentration), dtype=float
    )
    bounds = [(0.0, material.available) for material in materials]

    result = linprog(
        c=prices,
        A_eq=equality_matrix,
        b_eq=equality_values,
        bounds=bounds,
        method="highs",
    )
    if not result.success or result.x is None:
        raise OptimizationError(
            f"找不到符合需求的配方：{result.message} "
            "請檢查目標濃度、產品質量與原料庫存。"
        )

    solution = np.clip(
        result.x,
        0.0,
        np.asarray([material.available for material in materials], dtype=float),
    )
    quantities = tuple(float(amount) for amount in solution)
    validation = verify_recipe(
        materials, quantities, total_mass, target_concentration
    )
    if not validation["valid"]:
        raise OptimizationError(
            "最佳化器回傳的配方未通過物料衡算或庫存限制檢查；"
            "為避免顯示無效結果，已停止回傳。"
        )

    total_cost = float(np.dot(prices, solution))
    solute_mass = float(np.dot(concentrations, solution))
    final_concentration = solute_mass / total_mass
    utilizations = tuple(
        amount / material.available if material.available > 0 else 0.0
        for amount, material in zip(quantities, materials)
    )

    return OptimizationResult(
        quantities=quantities,
        final_concentration=final_concentration,
        total_cost=total_cost,
        average_cost=total_cost / total_mass,
        utilizations=utilizations,
        mass_residual=float(validation["mass_residual"]),
        solute_residual=float(validation["solute_residual"]),
    )
