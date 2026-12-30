# 化工混合配方與物料平衡最佳化系統

## 專案介紹

本專題是一個以 Python 製作的化工混合與成本計算程式。使用者輸入原料濃度、單價、庫存及產品需求後，程式可以計算兩原料比例，也可以在多種原料中找出符合濃度、質量及庫存限制的最低成本配方。

本專題結合質量衡算、線性規劃、圖表、Tkinter 介面及簡化的工廠生產規劃。

範例原料價格與資料均為假設數據，不代表即時市場價格或實際工廠成本。

## 主要功能

- 計算兩種原料的混合用量。
- 使用多種原料進行最低成本配方最佳化。
- 檢查質量平衡、溶質平衡、非負用量及庫存上限。
- 顯示配方用量、實際濃度、成本及庫存使用率。
- 分析目標濃度、產品質量、原料價格或庫存變動的敏感度。
- 以 Matplotlib 顯示原料濃度、單價、配方組成及成本情境。
- 計算訂單批次、處理時間、最少生產天數、交期及原料庫存。

## 數學原理

令原料 i 的質量為 mᵢ kg，濃度為 cᵢ，單價為 pᵢ，可用庫存為 Aᵢ。產品總質量為 M kg，目標質量分率為 C。介面濃度以百分比輸入，例如 40%；計算時轉成 0.40。

總質量平衡為：

Σmᵢ = M，其中 i = 1, 2, …, n。

溶質質量平衡為：

Σ(mᵢ × cᵢ) = M × C，其中 i = 1, 2, …, n。

原料限制為：

0 ≤ mᵢ ≤ Aᵢ

成本最小化目標是：

min Z = Σ(pᵢ × mᵢ)，其中 i = 1, 2, …, n。

決策變數是各原料質量，限制式與目標函數都是線性的。SciPy 的 `linprog` 使用 HiGHS 求解器尋找最低成本配方，求解後再檢查質量、溶質及庫存限制。

兩原料計算可以直接由下列聯立方程求解：

mA + mB = M

mA × cA + mB × cB = M × C

目標濃度必須介於兩原料濃度之間；若超出範圍，程式會回報不可行。

### 生產可行性

訂單量為 Q、每批最大產能為 K、每批處理時間為 Tb、每日可用工時為 H，則：

B = ⌈Q ÷ K⌉

Ttotal = B × Tb

Dmin = ⌈Ttotal ÷ H⌉

其中 B 是必要批次數，Dmin 是最少生產天數。若最少天數不超過交期，且整筆訂單的原料需求不超過庫存，簡化模型判定可行。

## 程式與套件

- NumPy：建立數值陣列、計算內積及參數掃描。
- SciPy：執行線性規劃。
- Matplotlib：繪製濃度、價格、配方組成及敏感度圖。
- Tkinter：提供桌面圖形介面。

主要模組為 `material_balance.py`、`optimization.py`、`sensitivity_analysis.py`、`visualization.py`、`production_planning.py` 與 `gui.py`；`main.py` 負責啟動 GUI。資料流程是輸入驗證、線性規劃、限制式核對，再顯示配方或圖表。

## 安裝與執行

需要 Windows 10/11、Python 3.10 或更新版本，以及 NumPy、SciPy、Matplotlib。一般 Windows Python 安裝會包含 Tkinter。

在專案資料夾建立虛擬環境：

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

若 PowerShell 不允許啟用虛擬環境，可直接執行：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

若找不到 `py` 或 `python`，請在 VS Code 使用「Python: Select Interpreter」選擇解譯器。

執行完整測試：

```powershell
py -m unittest discover -v
```

## GUI 操作

主視窗分為「配方與最佳化」及「生產可行性」分頁。

配方分頁可新增、修改或移除原料。濃度欄位輸入百分比；輸入產品質量及目標濃度後，「兩原料計算」使用清單前兩項，「最低成本最佳化」使用所有原料，「敏感度分析」設定參數掃描，「產生圖表」開啟圖表視窗。

結果會顯示原料用量、庫存使用率、實際濃度、平衡殘差及成本。

生產分頁輸入訂單量、目標濃度、最大批量、每批處理時間、每日工時及交期天數後，按「分析生產可行性」即可查看批次、工時、庫存及整體可行性。

## 範例與驗證

範例原料：

| 原料 | 濃度 | 單價（假設） | 可用量 |
|---|---:|---:|---:|
| A | 10% | 12/kg | 100 kg |
| B | 30% | 18/kg | 100 kg |
| C | 60% | 35/kg | 100 kg |
| D | 80% | 50/kg | 100 kg |

當產品需求為 100 kg、目標濃度為 40% 時，最低成本配方為原料 B 約 66.67 kg、原料 C 約 33.33 kg，成本約為 2366.67。質量與溶質平衡及庫存限制均已通過程式驗證。

使用 20% 與 70% 原料配成 100 kg、40% 產品時，直接計算結果為 60 kg 與 40 kg。

專案包含約 11 項計算與最佳化測試及 6 項生產規劃測試。專案既有紀錄顯示，2026 年 12 月 28 日共有 17 項測試全部通過。手動 GUI 檢查不應視為完整的自動化介面測試。

## 假設與限制

本模型假設沒有化學反應、蒸發、洩漏或密度變化，並只處理單一溶質及質量分率。原料價格是固定的假設值，程式不會取得即時市場價格。

生產規劃不考慮設備維護、換批清洗、排程衝突、意外延遲、假日及採購提前期；因此是課堂規劃示範，不是完整工廠排程或工業設計。

## 參考資料

- NumPy：https://numpy.org/doc/stable/
- SciPy `linprog`：https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.linprog.html
- Matplotlib：https://matplotlib.org/stable/
- Tkinter：https://docs.python.org/3/library/tkinter.html
- Python `unittest`：https://docs.python.org/3/library/unittest.html
