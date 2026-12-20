# 08 住宅穩態求解與自動收斂檢查

使用 OpenFOAM Foundation 13 的單行程或[並行重建](10-mpi-monitor.md) ASCII 案例。先讀 [07 網格](07-mesh.md)。判斷依據是跨 SIMPLE 外迭代的變化，線性求解器的 tolerance 和 relTol 控制每一次方程求解。

## 建立及執行

在專案根目錄執行。網格產生程式會保存 monitor.npz，內含流體格體積、各邊界面數與門底截面的內部面編號。舊版網格只有在 STL 與網格參數未變時才能以 `uv run python scripts/model/mesh.py --metadata-only` 補建。若網格拓撲改變，必須連同量測資料一起重建。

本機 v3/screening.json 的 pressure_probes_m 依序為兩個廚房點及兩個餐廳點，單位 m。公用的 criteria.json 會在建立案例時複製到新目錄。已存在的案例不會被 prepare 覆寫。

```bash
uv run python scripts/model/test_monitor.py
uv run python scripts/model/prepare.py A-slot --angle 45
case_dir=private/home/model/v3/runs/A-slot-45
uv run python scripts/model/monitor.py "$case_dir" --run
```

省略 --run 只讀取已完成的 log.foamRun.N 與時間目錄。已建好的案例直接從 case_dir 開始。--run 每次在 docker-room 執行 100 步，從最新完整存檔續算。中途失敗先檢查 failure.json 和對應日誌，殘缺區間不會自動覆寫。切換角度或修改物理設定時建立獨立案例，避免沿用已驗收的歷史。

供風取自 targets.json 或 targets-30deg.json。入口湍流強度取設定的 4%，k 使用 1.5(I|U|)²，ε 使用 0.09^0.75 × k^1.5 / (0.07 Dh)，Dh 為單條矩形開口水力直徑，廚房取約 0.2 m。回風定壓，牆面無滑移。本版沿用第一課一階迎風做初篩。

## 驗收規則

每 10 步取樣，每 100 步檢查一次。前 500 步內蒐集資料，從第 500 步開始可計入連續次數。任何一項不通過就歸零，連續三次全部通過才標為 CONVERGED。最早 700 步，至 10000 步仍不足三次標為 NOT_CONVERGED。

| 項目 | 每個檢查區間的判定 |
|---|---|
| 殘差 | 100 步內每步首次 Initial residual 的最大值，p < 1e-4，Ux、Uy、Uz、k、epsilon 各 < 1e-5 |
| 全室 | 兩送風與回風 phi 淨和的絕對值除以總送風量 < 0.1% |
| 廚房 | 門縫朝餐廳淨流出與廚房送風之差的絕對值除以廚房送風量 < 0.5% |
| 速度場 | 相隔 100 步的速度向量差之體積加權 L2 範數除以當前場的加權範數 < 0.5% |
| 座位 | 各點比較相鄰兩個 200 步視窗的平均速率，差值 < 0.005 m/s 或相對變化 < 2%，且近 200 步峰谷差 < 0.02 m/s |
| 壓差 | 廚房與餐廳各兩點平均運動壓力之差乘 1.2 kg/m³，兩視窗平均值之差 < 0.1 Pa 或相對變化 < 2% |
| 紊流 | 該區間無 bounding k 或 epsilon，存檔的 k、epsilon 不得為負 |

速度與壓差的相對變化分母取前一視窗平均值絕對值。兩視窗各 20 筆，相鄰驗收時段有重疊。流量與全場變化只在存檔步檢查。非有限值或負紊流量中止，缺檔與執行錯誤另記錄。回風逆流量、最高風速另列供判讀。仍須人工檢查射流位置、壓差可行性、壁面 y+ 和網格敏感度。

## 報告及容量

report/index.html 為離線曲線，checks.csv 有各項數值、14 點速率、失敗項目與連續次數。流量單位 m³/h，送風為負，flow、field、kitchen 是小數比例。residuals-N.csv 保存逐步殘差，history.json 用於接續判定。

rotate_fields 預設開啟。每次 --run 執行只保留這次產生的最新三份完整流場，較早的 U、p、phi、k、epsilon、nut 在寫完報告後移除。歷史紀錄、探針與日誌保留。需要所有流場時，請在執行前將案例 criteria.json 的 rotate_fields 設為 false。

## 驗證範圍

A-slot 45° 獨立短測完成 10 次外迭代，驗證 18 個位置、phi、流場和報告讀取。短測使用近似 50 mm 的客廳水力直徑，正式設定使用矩形公式。完整收斂及續算判斷用合成資料測試。短測不能用於評比方案。
