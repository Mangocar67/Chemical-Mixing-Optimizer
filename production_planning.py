"""簡化工廠生產排程與訂單可行性分析。"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence

from material_balance import Material, TOLERANCE, validate_request
from optimization import OptimizationError, optimize_mixing


@dataclass(frozen=True)
class ProductionPlanInput:
    """生產規劃輸入；交期以距今日的天數表示。"""

    order_quantity: float
    target_concentration: float
    maximum_batch_capacity: float
    processing_time_per_batch: float
    available_hours_per_day: float
    deadline_days: float


@dataclass(frozen=True)
class ProductionPlanResult:
    """生產規劃結果。"""

    required_batches: int
    total_processing_hours: float
    minimum_production_days: int
    deadline_met: bool
    inventory_sufficient: bool
    total_material_cost: float | None
    required_quantities: tuple[float, ...]
    feasible: bool
    reasons: tuple[str, ...]


def analyze_production_plan(
    materials: Sequence[Material],
    plan: ProductionPlanInput,
) -> ProductionPlanResult:
    """依簡化模型計算批次、工時、庫存與交期可行性。"""
    numeric_values = (
        plan.order_quantity,
        plan.maximum_batch_capacity,
        plan.processing_time_per_batch,
        plan.available_hours_per_day,
        plan.deadline_days,
    )
    if any(not math.isfinite(value) for value in numeric_values):
        raise ValueError("生產規劃數值必須是有限數值。")
    if plan.order_quantity <= 0:
        raise ValueError("訂單數量必須大於 0。")
    if plan.maximum_batch_capacity <= 0:
        raise ValueError("每批最大產能必須大於 0。")
    if plan.processing_time_per_batch < 0:
        raise ValueError("每批處理時間不可為負。")
    if plan.available_hours_per_day <= 0:
        raise ValueError("每日可用工時必須大於 0。")
    if plan.deadline_days < 0:
        raise ValueError("交期天數不可為負。")
    validate_request(plan.order_quantity, plan.target_concentration)

    batch_count = math.ceil(
        (plan.order_quantity / plan.maximum_batch_capacity) - TOLERANCE
    )
    total_processing_hours = batch_count * plan.processing_time_per_batch
    if plan.available_hours_per_day > 0:
        minimum_days = math.ceil(
            (total_processing_hours / plan.available_hours_per_day) - TOLERANCE
        )
    else:
        minimum_days = 0
    deadline_met = minimum_days <= plan.deadline_days

    required_quantities: tuple[float, ...] = ()
    total_material_cost: float | None = None
    try:
        optimization = optimize_mixing(
            materials,
            plan.order_quantity,
            plan.target_concentration,
        )
        required_quantities = optimization.quantities
        total_material_cost = optimization.total_cost
        inventory_sufficient = all(
            quantity <= material.available + TOLERANCE
            for material, quantity in zip(materials, required_quantities)
        )
    except (ValueError, OptimizationError):
        inventory_sufficient = False

    reasons: list[str] = []
    if not deadline_met:
        reasons.append("最少生產天數超過交期。")
    if not inventory_sufficient:
        reasons.append("現有原料庫存不足或目標配方不可行。")
    feasible = deadline_met and inventory_sufficient
    if feasible:
        reasons.append("訂單在簡化模型下可行。")

    return ProductionPlanResult(
        required_batches=batch_count,
        total_processing_hours=total_processing_hours,
        minimum_production_days=minimum_days,
        deadline_met=deadline_met,
        inventory_sufficient=inventory_sufficient,
        total_material_cost=total_material_cost,
        required_quantities=required_quantities,
        feasible=feasible,
        reasons=tuple(reasons),
    )
