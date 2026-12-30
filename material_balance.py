"""Material-balance calculations for nonreactive liquid mixing."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence


TOLERANCE = 1e-7


@dataclass(frozen=True)
class Material:
    """單一原料；濃度以質量分率表示，例如 0.30 代表 30%。"""

    name: str
    concentration: float
    price: float
    available: float

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("原料名稱不可空白。")
        if not math.isfinite(self.concentration) or not 0 <= self.concentration <= 1:
            raise ValueError("原料濃度必須介於 0 到 1（即 0% 到 100%）。")
        if not math.isfinite(self.price) or self.price < 0:
            raise ValueError("單價必須是大於或等於 0 的有限數值。")
        if not math.isfinite(self.available) or self.available < 0:
            raise ValueError("可用量必須是大於或等於 0 的有限數值。")


def validate_request(total_mass: float, target_concentration: float) -> None:
    """檢查產品需求與目標濃度。"""
    if not math.isfinite(total_mass) or total_mass <= 0:
        raise ValueError("產品總質量必須是大於 0 的有限數值。")
    if (
        not math.isfinite(target_concentration)
        or not 0 <= target_concentration <= 1
    ):
        raise ValueError("目標濃度必須介於 0 到 1（即 0% 到 100%）。")


def validate_materials(materials: Sequence[Material]) -> None:
    """確認原料數量符合本程式支援的範圍。"""
    if not 2 <= len(materials) <= 10:
        raise ValueError("原料數量必須介於 2 到 10 種。")


def calculate_two_material_mix(
    concentration_a: float,
    concentration_b: float,
    target_concentration: float,
    total_mass: float,
) -> dict[str, float]:
    """用總質量與溶質平衡求兩種溶液的用量。"""
    validate_request(total_mass, target_concentration)
    for concentration in (concentration_a, concentration_b):
        if not math.isfinite(concentration) or not 0 <= concentration <= 1:
            raise ValueError("原料濃度必須介於 0 到 1。")

    low, high = sorted((concentration_a, concentration_b))
    if target_concentration < low - TOLERANCE or target_concentration > high + TOLERANCE:
        raise ValueError("目標濃度超出兩種原料濃度範圍，無法混合達成。")

    difference = concentration_b - concentration_a
    if abs(difference) <= TOLERANCE:
        if abs(target_concentration - concentration_a) > TOLERANCE:
            raise ValueError("兩種原料濃度相同，無法達到不同的目標濃度。")
        mass_a = total_mass
        mass_b = 0.0
    else:
        # 由 mA + mB = M 和 mA*cA + mB*cB = M*C 解聯立方程。
        mass_b = total_mass * (target_concentration - concentration_a) / difference
        mass_a = total_mass - mass_b

    if mass_a < -TOLERANCE or mass_b < -TOLERANCE:
        raise ValueError("計算得到負用量，目標濃度不可行。")

    mass_a = max(0.0, mass_a)
    mass_b = max(0.0, mass_b)
    final_concentration = (
        mass_a * concentration_a + mass_b * concentration_b
    ) / total_mass
    mass_residual = mass_a + mass_b - total_mass
    solute_residual = (
        mass_a * concentration_a
        + mass_b * concentration_b
        - total_mass * target_concentration
    )
    if abs(mass_residual) > TOLERANCE or abs(solute_residual) > TOLERANCE:
        raise ArithmeticError("兩原料計算未通過質量或溶質平衡檢查。")
    return {
        "mass_a": mass_a,
        "mass_b": mass_b,
        "total_mass": mass_a + mass_b,
        "final_concentration": final_concentration,
        "mass_residual": mass_residual,
        "solute_residual": solute_residual,
    }


def verify_recipe(
    materials: Sequence[Material],
    quantities: Sequence[float],
    total_mass: float,
    target_concentration: float,
    tolerance: float = TOLERANCE,
) -> dict[str, float | bool]:
    """獨立檢查物料衡算、非負用量與原料上限。"""
    validate_request(total_mass, target_concentration)
    if len(materials) != len(quantities):
        raise ValueError("原料清單與用量清單長度必須相同。")
    if not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("數值容許誤差必須是大於 0 的有限數值。")
    if any(not math.isfinite(float(amount)) for amount in quantities):
        raise ValueError("原料用量必須是有限數值。")

    total_used = sum(float(amount) for amount in quantities)
    solute_used = sum(
        float(amount) * material.concentration
        for material, amount in zip(materials, quantities)
    )
    mass_residual = total_used - total_mass
    solute_residual = solute_used - total_mass * target_concentration
    nonnegative = all(float(amount) >= -tolerance for amount in quantities)
    within_availability = all(
        float(amount) <= material.available + tolerance
        for material, amount in zip(materials, quantities)
    )
    return {
        "mass_residual": mass_residual,
        "solute_residual": solute_residual,
        "mass_balance_ok": abs(mass_residual) <= tolerance,
        "solute_balance_ok": abs(solute_residual) <= tolerance,
        "nonnegative_ok": nonnegative,
        "availability_ok": within_availability,
        "valid": (
            abs(mass_residual) <= tolerance
            and abs(solute_residual) <= tolerance
            and nonnegative
            and within_availability
        ),
    }
