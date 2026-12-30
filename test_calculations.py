"""Focused tests for material balance, optimization, and sensitivity."""

from dataclasses import replace
from itertools import combinations
import unittest

import numpy as np

from material_balance import (
    Material,
    calculate_two_material_mix,
    verify_recipe,
)
from optimization import OptimizationError, optimize_mixing
from sensitivity_analysis import analyze_sensitivity, parameter_range


class MaterialBalanceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.example = [
            Material("A", 0.10, 12.0, 100.0),
            Material("B", 0.30, 18.0, 100.0),
            Material("C", 0.60, 35.0, 100.0),
            Material("D", 0.80, 50.0, 100.0),
        ]

    def test_two_material_known_answer(self) -> None:
        result = calculate_two_material_mix(0.20, 0.70, 0.40, 100)
        self.assertAlmostEqual(result["mass_a"], 60.0)
        self.assertAlmostEqual(result["mass_b"], 40.0)

    def test_multi_material_optimizer_matches_independent_reference(self) -> None:
        result = optimize_mixing(self.example, 100, 0.40)
        # 兩條等式的線性規劃極點至多有兩個非零變數，可枚舉各原料對作獨立基準。
        pair_costs = []
        for first, second in combinations(self.example, 2):
            if first.concentration == second.concentration:
                continue
            second_mass = (
                100 * (0.40 - first.concentration)
                / (second.concentration - first.concentration)
            )
            first_mass = 100 - second_mass
            if (
                0 <= first_mass <= first.available
                and 0 <= second_mass <= second.available
            ):
                pair_costs.append(
                    first_mass * first.price + second_mass * second.price
                )
        self.assertTrue(pair_costs)
        self.assertAlmostEqual(result.total_cost, min(pair_costs))
        self.assertAlmostEqual(result.total_cost, 2366.666666666667)
        self.assertAlmostEqual(result.quantities[1], 200 / 3)
        self.assertAlmostEqual(result.quantities[2], 100 / 3)
        self.assertTrue(
            verify_recipe(self.example, result.quantities, 100, 0.40)["valid"]
        )

    def test_impossible_target_is_reported(self) -> None:
        with self.assertRaisesRegex(ValueError, "濃度範圍"):
            calculate_two_material_mix(0.10, 0.30, 0.40, 100)
        with self.assertRaises(OptimizationError):
            optimize_mixing(self.example, 100, 0.95)

    def test_insufficient_availability_is_reported(self) -> None:
        limited = [
            replace(self.example[0], available=10),
            replace(self.example[1], available=10),
            replace(self.example[2], available=10),
            replace(self.example[3], available=10),
        ]
        with self.assertRaises(OptimizationError):
            optimize_mixing(limited, 100, 0.40)

    def test_zero_inventory_is_valid_but_negative_inventory_is_not(self) -> None:
        self.assertEqual(replace(self.example[0], available=0).available, 0)
        with self.assertRaisesRegex(ValueError, "可用量"):
            replace(self.example[0], available=-1)

    def test_mass_balance_is_checked(self) -> None:
        report = verify_recipe(self.example, (50, 50, 0, 0), 100, 0.20)
        self.assertTrue(report["mass_balance_ok"])
        self.assertAlmostEqual(report["mass_residual"], 0)

    def test_solute_balance_is_checked(self) -> None:
        report = verify_recipe(self.example, (50, 50, 0, 0), 100, 0.20)
        self.assertTrue(report["solute_balance_ok"])
        self.assertAlmostEqual(report["solute_residual"], 0)

    def test_cost_is_independently_calculated(self) -> None:
        result = optimize_mixing(self.example, 100, 0.40)
        independent_cost = sum(
            material.price * amount
            for material, amount in zip(self.example, result.quantities)
        )
        self.assertAlmostEqual(result.total_cost, independent_cost)
        self.assertAlmostEqual(result.average_cost, result.total_cost / 100)

    def test_sensitivity_returns_feasible_and_infeasible_scenarios(self) -> None:
        points = analyze_sensitivity(
            self.example, 100, 0.40, "target_concentration", [0.20, 0.40, 0.95]
        )
        self.assertEqual([point.feasible for point in points], [True, True, False])
        self.assertIsNotNone(points[1].result)
        self.assertIsNotNone(points[2].error)

    def test_invalid_concentrations_and_nonnegative_recipe(self) -> None:
        with self.assertRaisesRegex(ValueError, "原料濃度"):
            Material("錯誤", 1.01, 2, 10)
        with self.assertRaisesRegex(ValueError, "目標濃度"):
            calculate_two_material_mix(0.2, 0.7, -0.1, 100)
        report = verify_recipe(self.example, (-1, 101, 0, 0), 100, 0.302)
        self.assertFalse(report["nonnegative_ok"])
        self.assertFalse(report["valid"])

    def test_parameter_range_is_a_numpy_array(self) -> None:
        values = parameter_range(0, 1, 3)
        self.assertIsInstance(values, np.ndarray)
        np.testing.assert_allclose(values, [0, 0.5, 1])


if __name__ == "__main__":
    unittest.main()
