"""Tkinter interface for the chemical mixing optimizer."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Sequence

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from material_balance import (
    Material,
    calculate_two_material_mix,
    validate_request,
    verify_recipe,
)
from optimization import OptimizationError, OptimizationResult, optimize_mixing
from production_planning import ProductionPlanInput, analyze_production_plan
from sensitivity_analysis import analyze_sensitivity, parameter_range
from visualization import (
    plot_material_concentrations,
    plot_material_prices,
    plot_recipe_composition,
    plot_scenario_costs,
    plot_sensitivity,
)


EXAMPLE_MATERIALS = (
    Material("原料 A", 0.10, 12.0, 100.0),
    Material("原料 B", 0.30, 18.0, 100.0),
    Material("原料 C", 0.60, 35.0, 100.0),
    Material("原料 D", 0.80, 50.0, 100.0),
)


class MixingOptimizerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("化工混合配方與物料平衡最佳化系統")
        self.root.minsize(900, 650)
        self.materials: list[Material] = list(EXAMPLE_MATERIALS)
        self.editing_index: int | None = None
        self.last_result: OptimizationResult | None = None

        self.name_var = tk.StringVar()
        self.concentration_var = tk.StringVar()
        self.price_var = tk.StringVar()
        self.available_var = tk.StringVar()
        self.total_mass_var = tk.StringVar(value="100")
        self.target_var = tk.StringVar(value="40")
        self.status_var = tk.StringVar(value="已載入假設範例資料。")

        self._build_ui()
        self._refresh_materials()

    def _build_ui(self) -> None:
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True)

        optimizer_tab = ttk.Frame(notebook)
        planning_tab = ttk.Frame(notebook)
        notebook.add(optimizer_tab, text="配方與最佳化")
        notebook.add(planning_tab, text="生產可行性")

        container = ttk.Frame(optimizer_tab, padding=12)
        container.pack(fill="both", expand=True)
        container.columnconfigure(0, weight=1)

        material_frame = ttk.LabelFrame(container, text="原料資料（濃度輸入百分比）", padding=8)
        material_frame.grid(row=0, column=0, sticky="nsew")
        material_frame.columnconfigure(0, weight=1)
        self.material_tree = ttk.Treeview(
            material_frame,
            columns=("name", "concentration", "price", "available"),
            show="headings",
            height=7,
        )
        for column, title, width in (
            ("name", "原料名稱", 180),
            ("concentration", "濃度 (%)", 120),
            ("price", "單價 / kg", 140),
            ("available", "可用量 (kg)", 140),
        ):
            self.material_tree.heading(column, text=title)
            self.material_tree.column(column, width=width, anchor="center")
        self.material_tree.grid(row=0, column=0, columnspan=6, sticky="ew")
        self.material_tree.bind("<<TreeviewSelect>>", self._select_material)

        form = ttk.Frame(material_frame)
        form.grid(row=1, column=0, columnspan=6, sticky="ew", pady=(8, 4))
        fields = (
            ("名稱", self.name_var, 15),
            ("濃度 (%)", self.concentration_var, 10),
            ("單價 / kg", self.price_var, 10),
            ("可用量 kg", self.available_var, 10),
        )
        for index, (label, variable, width) in enumerate(fields):
            ttk.Label(form, text=label).grid(row=0, column=index * 2, padx=(0, 3))
            ttk.Entry(form, textvariable=variable, width=width).grid(
                row=0, column=index * 2 + 1, padx=(0, 8)
            )
        ttk.Button(form, text="新增 / 儲存原料", command=self._save_material).grid(
            row=0, column=8, padx=4
        )
        ttk.Button(form, text="移除選取", command=self._remove_material).grid(
            row=0, column=9, padx=4
        )

        demand = ttk.LabelFrame(container, text="產品需求", padding=8)
        demand.grid(row=1, column=0, sticky="ew", pady=8)
        ttk.Label(demand, text="產品總質量 (kg)").grid(row=0, column=0, padx=4)
        ttk.Entry(demand, textvariable=self.total_mass_var, width=12).grid(row=0, column=1)
        ttk.Label(demand, text="目標濃度 (%)").grid(row=0, column=2, padx=(18, 4))
        ttk.Entry(demand, textvariable=self.target_var, width=12).grid(row=0, column=3)
        ttk.Button(demand, text="兩原料計算", command=self._calculate_basic).grid(
            row=0, column=4, padx=(16, 4)
        )
        ttk.Button(demand, text="最低成本最佳化", command=self._optimize).grid(
            row=0, column=5, padx=4
        )
        ttk.Button(demand, text="敏感度分析", command=self._run_sensitivity).grid(
            row=0, column=6, padx=4
        )

        actions = ttk.Frame(container)
        actions.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        ttk.Button(actions, text="載入範例", command=self._load_example).pack(side="left", padx=3)
        ttk.Button(actions, text="重設", command=self._reset).pack(side="left", padx=3)
        ttk.Button(actions, text="產生圖表", command=self._show_charts).pack(side="left", padx=3)

        result_frame = ttk.LabelFrame(container, text="計算結果", padding=8)
        result_frame.grid(row=3, column=0, sticky="nsew")
        result_frame.columnconfigure(0, weight=1)
        result_frame.rowconfigure(0, weight=1)
        self.result_tree = ttk.Treeview(
            result_frame, columns=("material", "quantity", "utilization"), show="headings", height=7
        )
        for column, title, width in (
            ("material", "原料", 220),
            ("quantity", "用量 (kg)", 180),
            ("utilization", "庫存使用率 (%)", 180),
        ):
            self.result_tree.heading(column, text=title)
            self.result_tree.column(column, width=width, anchor="center")
        self.result_tree.grid(row=0, column=0, sticky="nsew")
        self.summary_label = ttk.Label(result_frame, text="尚未計算。", justify="left")
        self.summary_label.grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Label(container, textvariable=self.status_var, foreground="#555").grid(
            row=4, column=0, sticky="w", pady=(6, 0)
        )
        container.rowconfigure(3, weight=1)
        self._build_production_tab(planning_tab)

    def _build_production_tab(self, tab: ttk.Frame) -> None:
        tab.columnconfigure(0, weight=1)
        settings = ttk.LabelFrame(tab, text="生產規劃輸入", padding=10)
        settings.grid(row=0, column=0, sticky="ew", padx=12, pady=12)

        self.production_order_var = tk.StringVar(value="100")
        self.production_target_var = tk.StringVar(value="40")
        self.production_capacity_var = tk.StringVar(value="60")
        self.production_time_var = tk.StringVar(value="8")
        self.production_hours_var = tk.StringVar(value="8")
        self.production_deadline_var = tk.StringVar(value="3")

        fields = (
            ("訂單數量 (kg)", self.production_order_var),
            ("目標濃度 (%)", self.production_target_var),
            ("每批最大產能 (kg)", self.production_capacity_var),
            ("每批處理時間 (小時)", self.production_time_var),
            ("每日可用工時 (小時)", self.production_hours_var),
            ("交期 (天)", self.production_deadline_var),
        )
        for row, (label, variable) in enumerate(fields):
            ttk.Label(settings, text=label).grid(
                row=row, column=0, sticky="w", padx=4, pady=3
            )
            ttk.Entry(settings, textvariable=variable, width=18).grid(
                row=row, column=1, sticky="w", padx=4, pady=3
            )

        ttk.Button(settings, text="分析生產可行性", command=self._analyze_production).grid(
            row=len(fields), column=0, columnspan=2, pady=(10, 2)
        )

        self.production_result_var = tk.StringVar(
            value="尚未分析。簡化模型不考慮排程衝突、換批清洗、維修及延遲風險。"
        )
        ttk.Label(
            tab,
            textvariable=self.production_result_var,
            justify="left",
            wraplength=820,
        ).grid(row=1, column=0, sticky="w", padx=12, pady=12)

    def _refresh_materials(self) -> None:
        self.material_tree.delete(*self.material_tree.get_children())
        for material in self.materials:
            self.material_tree.insert(
                "",
                "end",
                values=(
                    material.name,
                    f"{material.concentration * 100:g}",
                    f"{material.price:g}",
                    f"{material.available:g}",
                ),
            )

    def _select_material(self, *_: tk.Event) -> None:
        selection = self.material_tree.selection()
        if not selection:
            return
        self.editing_index = self.material_tree.index(selection[0])
        material = self.materials[self.editing_index]
        self.name_var.set(material.name)
        self.concentration_var.set(f"{material.concentration * 100:g}")
        self.price_var.set(f"{material.price:g}")
        self.available_var.set(f"{material.available:g}")

    def _save_material(self) -> None:
        try:
            material = Material(
                self.name_var.get().strip(),
                float(self.concentration_var.get()) / 100,
                float(self.price_var.get()),
                float(self.available_var.get()),
            )
            if self.editing_index is None:
                if len(self.materials) >= 10:
                    raise ValueError("最多只能輸入 10 種原料。")
                self.materials.append(material)
            else:
                self.materials[self.editing_index] = material
            self.editing_index = None
            self._clear_material_form()
            self._refresh_materials()
            self.status_var.set("原料資料已更新。")
        except ValueError as error:
            messagebox.showerror("輸入錯誤", str(error))

    def _remove_material(self) -> None:
        selection = self.material_tree.selection()
        if not selection:
            messagebox.showinfo("提示", "請先選取要移除的原料。")
            return
        self.materials.pop(self.material_tree.index(selection[0]))
        self.editing_index = None
        self._clear_material_form()
        self._refresh_materials()
        self.status_var.set("已移除選取的原料。")

    def _clear_material_form(self) -> None:
        for variable in (
            self.name_var,
            self.concentration_var,
            self.price_var,
            self.available_var,
        ):
            variable.set("")

    def _read_demand(self) -> tuple[float, float]:
        total_mass = float(self.total_mass_var.get())
        target_concentration = float(self.target_var.get()) / 100
        validate_request(total_mass, target_concentration)
        return total_mass, target_concentration

    def _calculate_basic(self) -> None:
        try:
            if len(self.materials) < 2:
                raise ValueError("兩原料計算至少需要兩種原料。")
            total_mass, target = self._read_demand()
            first, second = self.materials[:2]
            calculation = calculate_two_material_mix(
                first.concentration, second.concentration, target, total_mass
            )
            validation = verify_recipe(
                (first, second),
                (calculation["mass_a"], calculation["mass_b"]),
                total_mass,
                target,
            )
            if not validation["valid"]:
                raise ValueError("兩原料配方未通過質量、溶質、非負或庫存限制檢查。")
            self._display_result(
                (calculation["mass_a"], calculation["mass_b"]),
                total_mass,
                target,
                first.price * calculation["mass_a"]
                + second.price * calculation["mass_b"],
                float(validation["mass_residual"]),
                float(validation["solute_residual"]),
            )
            self.status_var.set("兩原料物料衡算完成，質量與溶質平衡均已檢查。")
        except (ValueError, TypeError) as error:
            messagebox.showerror("無法計算", str(error))

    def _optimize(self) -> None:
        try:
            total_mass, target = self._read_demand()
            result = optimize_mixing(self.materials, total_mass, target)
            self.last_result = result
            self._display_result(
                result.quantities,
                total_mass,
                target,
                result.total_cost,
                result.mass_residual,
                result.solute_residual,
            )
            self.status_var.set("最低成本配方已找到，且通過限制式驗證。")
        except (ValueError, OptimizationError) as error:
            self.last_result = None
            messagebox.showerror("最佳化失敗", str(error))

    def _display_result(
        self,
        quantities: Sequence[float],
        total_mass: float,
        target: float,
        total_cost: float | None,
        mass_residual: float,
        solute_residual: float,
    ) -> None:
        self.result_tree.delete(*self.result_tree.get_children())
        for material, amount in zip(self.materials, quantities):
            utilization = (
                amount / material.available * 100 if material.available > 0 else 0.0
            )
            self.result_tree.insert(
                "", "end", values=(material.name, f"{amount:.6f}", f"{utilization:.2f}")
            )
        actual_concentration = (
            sum(amount * material.concentration for material, amount in zip(self.materials, quantities))
            / total_mass
        )
        summary = (
            f"產品質量：{total_mass:.6g} kg    "
            f"實際濃度：{actual_concentration * 100:.6g}%    "
            f"目標濃度：{target * 100:.6g}%\n"
            f"質量平衡殘差：{mass_residual:.3g} kg    "
            f"溶質平衡殘差：{solute_residual:.3g} kg"
        )
        if total_cost is not None:
            summary += (
                f"\n總成本：{total_cost:.6g}    "
                f"平均成本：{total_cost / total_mass:.6g} / kg"
            )
        self.summary_label.configure(text=summary)

    def _load_example(self) -> None:
        self.materials = list(EXAMPLE_MATERIALS)
        self.total_mass_var.set("100")
        self.target_var.set("40")
        self.last_result = None
        self._refresh_materials()
        self._clear_result()
        self.status_var.set("已載入假設教育範例，不代表實際市場價格。")

    def _reset(self) -> None:
        self.materials = []
        self.total_mass_var.set("")
        self.target_var.set("")
        self.last_result = None
        self._clear_material_form()
        self._refresh_materials()
        self._clear_result()
        self.status_var.set("輸入與結果已重設。")

    def _clear_result(self) -> None:
        self.result_tree.delete(*self.result_tree.get_children())
        self.summary_label.configure(text="尚未計算。")

    def _analyze_production(self) -> None:
        try:
            plan = ProductionPlanInput(
                order_quantity=float(self.production_order_var.get()),
                target_concentration=float(self.production_target_var.get()) / 100,
                maximum_batch_capacity=float(self.production_capacity_var.get()),
                processing_time_per_batch=float(self.production_time_var.get()),
                available_hours_per_day=float(self.production_hours_var.get()),
                deadline_days=float(self.production_deadline_var.get()),
            )
            result = analyze_production_plan(self.materials, plan)
            inventory_text = "足夠" if result.inventory_sufficient else "不足或配方不可行"
            deadline_text = "可在交期內" if result.deadline_met else "不可在交期內"
            cost_text = (
                "無可用成本"
                if result.total_material_cost is None
                else f"{result.total_material_cost:.6g} 貨幣單位"
            )
            quantity_text = (
                "無有效配方"
                if not result.required_quantities
                else ", ".join(
                    f"{material.name}：{quantity:.6g} kg"
                    for material, quantity in zip(
                        self.materials, result.required_quantities
                    )
                )
            )
            self.production_result_var.set(
                f"批次數：{result.required_batches}；總處理時間："
                f"{result.total_processing_hours:.6g} 小時；"
                f"最少生產天數：{result.minimum_production_days}。\n"
                f"交期判定：{deadline_text}；原料庫存：{inventory_text}。\n"
                f"原料需求：{quantity_text}\n"
                f"最佳化原料成本：{cost_text}\n"
                f"整體簡化可行性：{'可行' if result.feasible else '不可行'}。"
                f"{'；' + '；'.join(result.reasons) if result.reasons else ''}"
            )
        except (ValueError, TypeError) as error:
            messagebox.showerror("生產規劃輸入錯誤", str(error))

    def _show_figure(self, figure: Figure, title: str) -> None:
        window = tk.Toplevel(self.root)
        window.title(title)
        canvas = FigureCanvasTkAgg(figure, master=window)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)

    def _show_charts(self) -> None:
        if len(self.materials) < 2:
            messagebox.showerror("無法產生圖表", "至少需要兩種原料。")
            return
        try:
            total_mass, target = self._read_demand()
            result = optimize_mixing(self.materials, total_mass, target)
        except (ValueError, OptimizationError) as error:
            messagebox.showerror("無法產生圖表", str(error))
            return
        self.last_result = result
        self._show_figure(plot_material_concentrations(self.materials), "原料濃度")
        self._show_figure(plot_material_prices(self.materials), "原料單價")
        self._show_figure(
            plot_recipe_composition(self.materials, result), "最佳配方組成"
        )
        scenario_masses = [total_mass * 0.9, total_mass, total_mass * 1.1]
        scenario_names = [f"{mass:g} kg" for mass in scenario_masses]
        costs: list[float | None] = []
        for mass in scenario_masses:
            try:
                costs.append(optimize_mixing(self.materials, mass, target).total_cost)
            except OptimizationError:
                costs.append(None)
        self._show_figure(
            plot_scenario_costs(scenario_names, costs), "產品需求情境成本"
        )
        concentrations = parameter_range(
            min(material.concentration for material in self.materials),
            max(material.concentration for material in self.materials),
            21,
        )
        points = analyze_sensitivity(
            self.materials, total_mass, target, "target_concentration", concentrations
        )
        self._show_figure(
            plot_sensitivity(points, "目標濃度", target_concentration_sweep=True),
            "目標濃度敏感度",
        )

    def _run_sensitivity(self) -> None:
        try:
            total_mass, target = self._read_demand()
        except (ValueError, TypeError) as error:
            messagebox.showerror("敏感度分析失敗", str(error))
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("敏感度分析設定")
        dialog.transient(self.root)
        dialog.grab_set()
        parameter_names = (
            "目標濃度 (%)",
            "產品總質量 (kg)",
            "原料單價 (貨幣/kg)",
            "原料可用量 (kg)",
        )
        parameter_var = tk.StringVar(value=parameter_names[0])
        material_var = tk.StringVar(value=self.materials[0].name)
        start_var = tk.StringVar(value="20")
        stop_var = tk.StringVar(value="80")
        count_var = tk.StringVar(value="15")

        ttk.Label(dialog, text="變動參數").grid(row=0, column=0, padx=8, pady=6)
        parameter_box = ttk.Combobox(
            dialog, textvariable=parameter_var, values=parameter_names, state="readonly"
        )
        parameter_box.grid(row=0, column=1, padx=8, pady=6)
        ttk.Label(dialog, text="指定原料（價格/庫存）").grid(row=1, column=0, padx=8, pady=6)
        material_box = ttk.Combobox(
            dialog,
            textvariable=material_var,
            values=[material.name for material in self.materials],
            state="readonly",
        )
        material_box.grid(row=1, column=1, padx=8, pady=6)
        ttk.Label(dialog, text="起始值").grid(row=2, column=0, padx=8, pady=6)
        ttk.Entry(dialog, textvariable=start_var).grid(row=2, column=1, padx=8, pady=6)
        ttk.Label(dialog, text="結束值").grid(row=3, column=0, padx=8, pady=6)
        ttk.Entry(dialog, textvariable=stop_var).grid(row=3, column=1, padx=8, pady=6)
        ttk.Label(dialog, text="情境數").grid(row=4, column=0, padx=8, pady=6)
        ttk.Entry(dialog, textvariable=count_var).grid(row=4, column=1, padx=8, pady=6)

        def update_defaults(*_: tk.Event) -> None:
            selected = parameter_var.get()
            if selected == parameter_names[0]:
                start_var.set("20")
                stop_var.set("80")
            elif selected == parameter_names[1]:
                start_var.set(f"{max(1.0, total_mass * 0.5):g}")
                stop_var.set(f"{total_mass * 1.5:g}")
            else:
                index = [material.name for material in self.materials].index(
                    material_var.get()
                )
                material = self.materials[index]
                current = material.price if selected == parameter_names[2] else material.available
                start_var.set(f"{max(0.0, current * 0.5):g}")
                stop_var.set(f"{current * 1.5:g}")

        parameter_box.bind("<<ComboboxSelected>>", update_defaults)
        material_box.bind("<<ComboboxSelected>>", update_defaults)

        def run_analysis() -> None:
            try:
                selected = parameter_var.get()
                start, stop, count = (
                    float(start_var.get()),
                    float(stop_var.get()),
                    int(count_var.get()),
                )
                values = parameter_range(start, stop, count)
                target_sweep = selected == parameter_names[0]
                if target_sweep:
                    values = values / 100
                    parameter = "target_concentration"
                    material_index = None
                    axis_label = "目標濃度 (%)"
                elif selected == parameter_names[1]:
                    parameter = "total_mass"
                    material_index = None
                    axis_label = "產品總質量 (kg)"
                else:
                    parameter = "price" if selected == parameter_names[2] else "available"
                    material_index = [item.name for item in self.materials].index(
                        material_var.get()
                    )
                    axis_label = selected
                points = analyze_sensitivity(
                    self.materials,
                    total_mass,
                    target,
                    parameter,
                    values,
                    material_index,
                )
                dialog.destroy()
                self._show_figure(
                    plot_sensitivity(
                        points, axis_label, target_concentration_sweep=target_sweep
                    ),
                    "敏感度分析",
                )
                feasible_count = sum(point.feasible for point in points)
                self.status_var.set(
                    f"敏感度分析完成：{feasible_count}/{len(points)} 個情境可行。"
                )
            except (ValueError, TypeError) as error:
                messagebox.showerror("敏感度分析失敗", str(error), parent=dialog)

        ttk.Button(dialog, text="開始分析", command=run_analysis).grid(
            row=5, column=0, columnspan=2, pady=10
        )


def launch_gui() -> None:
    root = tk.Tk()
    MixingOptimizerApp(root)
    root.mainloop()
