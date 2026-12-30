"""Scientific charts for mixing, cost, and sensitivity results."""

from __future__ import annotations

from collections.abc import Sequence

import matplotlib
from matplotlib import font_manager
from matplotlib.figure import Figure
import numpy as np

from material_balance import Material
from optimization import OptimizationResult
from sensitivity_analysis import SensitivityPoint


def _supports_chinese() -> bool:
    available_fonts = {font.name for font in font_manager.fontManager.ttflist}
    return any(
        font_name in available_fonts
        for font_name in ("Microsoft JhengHei", "Microsoft YaHei", "SimHei", "Noto Sans CJK TC")
    )


def _labels() -> dict[str, str]:
    if _supports_chinese():
        matplotlib.rcParams["font.sans-serif"] = [
            "Microsoft JhengHei",
            "Microsoft YaHei",
            "SimHei",
            "Noto Sans CJK TC",
        ]
        matplotlib.rcParams["axes.unicode_minus"] = False
        return {
            "concentration_title": "原料溶質濃度比較",
            "price_title": "原料單位成本比較",
            "composition_title": "最低成本配方組成",
            "scenario_title": "不同需求情境的最低生產成本",
            "sensitivity_title": "參數敏感度分析",
            "target_title": "目標濃度與最低成本",
            "material": "原料",
            "concentration": "溶質質量分率 (%)",
            "price": "單價 (貨幣單位/kg)",
            "quantity": "用量 (kg)",
            "cost": "總成本 (貨幣單位)",
            "scenario": "情境",
            "parameter": "參數值",
            "target": "目標濃度 (%)",
            "infeasible": "不可行",
        }
    return {
        "concentration_title": "Raw Material Concentrations",
        "price_title": "Raw Material Unit Prices",
        "composition_title": "Minimum-Cost Mixing Recipe",
        "scenario_title": "Minimum Cost by Demand Scenario",
        "sensitivity_title": "Parameter Sensitivity Analysis",
        "target_title": "Target Concentration vs. Minimum Cost",
        "material": "Material",
        "concentration": "Solute mass fraction (%)",
        "price": "Unit price (currency/kg)",
        "quantity": "Amount used (kg)",
        "cost": "Total cost (currency units)",
        "scenario": "Scenario",
        "parameter": "Parameter value",
        "target": "Target concentration (%)",
        "infeasible": "Infeasible",
    }


def _material_names(materials: Sequence[Material]) -> list[str]:
    if _supports_chinese():
        return [material.name for material in materials]
    return [f"Material {index}" for index in range(1, len(materials) + 1)]


def plot_material_concentrations(materials: Sequence[Material]) -> Figure:
    labels = _labels()
    figure = Figure(figsize=(7, 4), tight_layout=True)
    axes = figure.subplots()
    axes.bar(
        _material_names(materials),
        [material.concentration * 100 for material in materials],
        color="#4C9F70",
    )
    axes.set(title=labels["concentration_title"], xlabel=labels["material"], ylabel=labels["concentration"])
    axes.set_ylim(0, 100)
    axes.grid(axis="y", alpha=0.25)
    return figure


def plot_material_prices(materials: Sequence[Material]) -> Figure:
    labels = _labels()
    figure = Figure(figsize=(7, 4), tight_layout=True)
    axes = figure.subplots()
    axes.bar(
        _material_names(materials),
        [material.price for material in materials],
        color="#E39C37",
    )
    axes.set(title=labels["price_title"], xlabel=labels["material"], ylabel=labels["price"])
    axes.grid(axis="y", alpha=0.25)
    return figure


def plot_recipe_composition(
    materials: Sequence[Material], result: OptimizationResult
) -> Figure:
    labels = _labels()
    figure = Figure(figsize=(7, 4), tight_layout=True)
    axes = figure.subplots()
    axes.bar(
        _material_names(materials),
        result.quantities,
        color="#4C78A8",
    )
    axes.set(title=labels["composition_title"], xlabel=labels["material"], ylabel=labels["quantity"])
    axes.grid(axis="y", alpha=0.25)
    return figure


def plot_scenario_costs(
    scenario_names: Sequence[str], costs: Sequence[float | None]
) -> Figure:
    """None 代表該情境不可行，圖上明確標記且不假造成本。"""
    if len(scenario_names) != len(costs) or not scenario_names:
        raise ValueError("情境名稱與成本必須同長且不可為空。")
    labels = _labels()
    figure = Figure(figsize=(8, 4.5), tight_layout=True)
    axes = figure.subplots()
    x_values = np.arange(len(scenario_names))
    feasible = [
        (index, float(cost))
        for index, cost in enumerate(costs)
        if cost is not None and np.isfinite(cost)
    ]
    if feasible:
        axes.bar(
            [index for index, _ in feasible],
            [cost for _, cost in feasible],
            color="#4C78A8",
        )
    for index, cost in enumerate(costs):
        if cost is None or not np.isfinite(cost):
            axes.text(index, 0.02, labels["infeasible"], rotation=90, ha="center", va="bottom")
    axes.set_xticks(x_values, scenario_names)
    axes.set(title=labels["scenario_title"], xlabel=labels["scenario"], ylabel=labels["cost"])
    axes.grid(axis="y", alpha=0.25)
    return figure


def plot_sensitivity(
    points: Sequence[SensitivityPoint],
    parameter_label: str,
    target_concentration_sweep: bool = False,
) -> Figure:
    if not points:
        raise ValueError("敏感度分析至少需要一個情境。")
    labels = _labels()
    figure = Figure(figsize=(8, 4.5), tight_layout=True)
    axes = figure.subplots()
    feasible = [point for point in points if point.feasible and point.result is not None]
    infeasible = [point for point in points if not point.feasible]
    axes.plot(
        [point.value * 100 if target_concentration_sweep else point.value for point in feasible],
        [point.result.total_cost for point in feasible if point.result is not None],
        marker="o",
        color="#4C78A8",
        label=labels["cost"],
    )
    if infeasible:
        axes.scatter(
            [point.value * 100 if target_concentration_sweep else point.value for point in infeasible],
            [0] * len(infeasible),
            marker="x",
            color="#D62728",
            label=labels["infeasible"],
        )
    x_label = labels["target"] if target_concentration_sweep else parameter_label
    axes.set(title=labels["target_title"] if target_concentration_sweep else labels["sensitivity_title"], xlabel=x_label, ylabel=labels["cost"])
    axes.grid(alpha=0.25)
    axes.legend()
    return figure
