# 09 住宅網格的 MPI 短測

## 量測方式

固定 A-slot 45°、2,520,242 格與同一份時間 0 初始場。每組從頭執行 12 次 SIMPLE 外迭代。1 行程直接執行 foamRun，2、4、8 行程以 Scotch 分割，使用 mpirun，允許排到邏輯執行緒，不指定核心綁定。各組循序執行。這項測試只比較計算成本，不使用暖機結果判斷舒適度。

- 每步時間取 OpenFOAM 第 12 與第 2 步 ClockTime 的差除以 10。ClockTime 取整秒，平均值解析度約 0.1 秒。
- 分割和求解各以牆鐘計時。求解包含啟動、讀取、前兩步及探針寫出。未包含建立測試副本、完整流場寫出或 reconstructPar。
- 每 0.5 秒加總容器中 foamRun、mpirun 與 decomposePar 的 VmRSS，分階段取最大值。共享記憶體可能重複計入，短暫尖峰也可能漏採。
- 第 10 步檢查 18 點的速度與壓力是否有有效數據。Scotch 分割會影響壓力方程迭代數，應連同每步時間判讀。

## 重現

先按 [08 收斂檢查](08-convergence.md) 準備 A-slot-45。只讀取正式案例的 0、constant 及 system。每次建立新的結果目錄，防止覆寫既有數據。臨時網格在容器結束時清除。

```bash
input="$PWD/private/home/model/v3/runs/A-slot-45"
out=$(mktemp -d "$PWD/private/home/model/v3/benchmarks-XXXXXXXX")
docker run --rm --network none --shm-size=1g --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$input:/input:ro" -v "$out:/results" \
  -v "$PWD/scripts/model/benchmark.sh:/benchmark.sh:ro" docker-room bash /benchmark.sh
uv run python scripts/model/benchmark_report.py "$out"
```

每組保存求解日誌、記憶體樣本、探針及 summary。各組均完成才匯出 summary.csv。若一組失敗，先保留失敗紀錄並修正原因，再對新的輸出目錄指定行程數重測。

## 第一次量測結果

測試環境為 Ryzen 5 5600G，6 核心、12 執行緒，WSL 可見記憶體約 13 GiB。每組各測一次。下表的求解峰值是行程 RSS 合計，壓力迭代數為第 3–12 步 GAMG 內迭代總數。

| 行程 | 分割秒數 | 求解秒數 | 分割加求解秒數 | 暖機後秒／步 | 加速比 | 求解峰值 MiB | 壓力迭代數 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0 | 102.15 | 102.15 | 5.8 | 1.00 | 3014 | 46 |
| 2 | 16.10 | 47.75 | 63.85 | 3.1 | 1.87 | 3348 | 44 |
| 4 | 16.21 | 37.15 | 53.36 | 2.5 | 2.32 | 3720 | 42 |
| 8 | 17.84 | 35.52 | 53.36 | 2.5 | 2.32 | 4195 | 43 |

四組皆完成 12 步，18 點速度與壓力讀值完整。第一次執行的 shell 摘要曾把 ClockTime 的等號當成數值，已修正取值欄位並從原始 solve.log 重算。Python 報表以正規表示式獨立解析時間。

建議先採 4 行程。8 行程以本次解析度觀察沒有每步優勢，峰值多約 475 MiB。單次短測無法區分小幅差異，也未測試 6 行程。正式長算需另計重啟、重建與收斂檢查。現有 monitor.py 仍讀取單行程場與原始面的索引，不能直接用 processor 內的局部編號加總門縫流量。
