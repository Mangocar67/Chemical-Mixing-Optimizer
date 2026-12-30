"""生產規劃模組的自動化測試。"""

import unittest

from material_balance import Material
from production_planning import ProductionPlanInput, analyze_production_plan


class ProductionPlanningTests(unittest.TestCase):
    def setUp(self) -> None:
        self.materials = [
            Material("A", 0.10, 12.0, 100.0),
            Material("B", 0.30, 18.0, 100.0),
            Material("C", 0.60, 35.0, 100.0),
            Material("D", 0.80, 50.0, 100.0),
        ]

    def test_feasible_production_order(self) -> None:
        result = analyze_production_plan(
            self.materials,
            ProductionPlanInput(100, 0.40, 60, 8, 8, 3),
        )
        self.assertTrue(result.feasible)
        self.assertEqual(result.required_batches, 2)
        self.assertEqual(result.total_processing_hours, 16)
        self.assertEqual(result.minimum_production_days, 2)
        self.assertTrue(result.deadline_met)
        self.assertTrue(result.inventory_sufficient)
        self.assertIsNotNone(result.total_material_cost)

    def test_order_exceeding_single_batch_capacity_is_split(self) -> None:
        result = analyze_production_plan(
            self.materials,
            ProductionPlanInput(250, 0.40, 100, 5, 8, 20),
        )
        self.assertEqual(result.required_batches, 3)
        # 最後一批只需承載餘量，不假設每批都裝滿。
        self.assertLessEqual(250, result.required_batches * 100)

    def test_insufficient_inventory(self) -> None:
        limited_materials = [
            Material("A", 0.10, 12.0, 10.0),
            Material("B", 0.30, 18.0, 10.0),
            Material("C", 0.60, 35.0, 10.0),
            Material("D", 0.80, 50.0, 10.0),
        ]
        result = analyze_production_plan(
            limited_materials,
            ProductionPlanInput(100, 0.40, 50, 5, 8, 5),
        )
        self.assertFalse(result.inventory_sufficient)
        self.assertFalse(result.feasible)

    def test_invalid_input_values(self) -> None:
        invalid_plans = (
            ProductionPlanInput(0, 0.40, 50, 5, 8, 5),
            ProductionPlanInput(100, 0.40, 0, 5, 8, 5),
            ProductionPlanInput(100, 0.40, 50, -1, 8, 5),
            ProductionPlanInput(100, 0.40, 50, 5, 0, 5),
            ProductionPlanInput(100, 0.40, 50, 5, 8, -1),
        )
        for plan in invalid_plans:
            with self.subTest(plan=plan):
                with self.assertRaises(ValueError):
                    analyze_production_plan(self.materials, plan)

    def test_batch_rounding(self) -> None:
        result = analyze_production_plan(
            self.materials,
            ProductionPlanInput(120, 0.40, 50, 2, 8, 5),
        )
        self.assertEqual(result.required_batches, 3)
        self.assertEqual(result.total_processing_hours, 6)
        self.assertEqual(result.minimum_production_days, 1)

    def test_delivery_deadline_constraint(self) -> None:
        result = analyze_production_plan(
            self.materials,
            ProductionPlanInput(100, 0.40, 25, 10, 8, 2),
        )
        self.assertEqual(result.required_batches, 4)
        self.assertEqual(result.minimum_production_days, 5)
        self.assertFalse(result.deadline_met)
        self.assertFalse(result.feasible)


if __name__ == "__main__":
    unittest.main()
