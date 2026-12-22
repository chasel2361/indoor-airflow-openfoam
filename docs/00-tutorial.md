# 住宅氣流 CFD 實作教學

拉門關上後，送進廚房的空氣怎麼回到餐廳？把客廳出風改成平吹，沙發就比較不會被吹到嗎？這份教學用兩個問題帶你走過 OpenFOAM 的建模、求解和判讀。

**已經有住宅結果**可以直接做[第一課](#第一課-先讀現有結果)，再跳到[第五課](#第五課-怎麼判斷結果能不能用)。**第一次接觸 OpenFOAM** 可以從[第二課](#第二課-從一間空房開始)開始。住宅原圖、座標、模型與求解輸出留在本機 `private/`，只下載 Git 專案也能做空房間練習。

本輪只分析客餐廚吊隱式冷氣，採穩態、等溫、不可壓縮流。全熱交換器、循環扇、烹飪熱源、日照及冷氣溫差尚未加入。可以研究回風路徑和直吹風險，還不能預測開機後多久降到 26°C。

## 第一課 先讀現有結果

所有指令都在 WSL 的專案根目錄執行。以下只讀取本機檔案，求解中也能使用。

```bash
runs=private/home/model/v3/runs
case_dir="$runs/A-side-slot-0-85-15"
ls "$case_dir/report"
tail -n 2 "$case_dir/report/checks.csv"
```

用瀏覽器開啟 `report/index.html` 看趨勢，用試算表開 `report/checks.csv` 看數值。要一次看所有住宅案例，可以直接執行下列程式。它會略過短測與尚未完成首次檢查的目錄。

```bash
python3 - <<'PY'
import json
from pathlib import Path

print("案例 | 步數 | 狀態 | 廚房壓差 Pa | 沙發最大 m/s | 餐桌最大 m/s | 未通過項目")
for path in sorted(Path("private/home/model/v3/runs").glob("*/report/history.json")):
    name = path.parents[1].name
    if name.endswith(("-smoke", "-test")):
        continue
    rows = json.loads(path.read_text())
    if not rows:
        continue
    r = rows[-1]
    def peak(first, last):
        return max(r[f"seat_{i:02d}"] for i in range(first, last+1))
    print(name, r["iteration"], r["status"], round(r["dp_pa"], 4),
          round(peak(1, 6), 3), round(peak(7, 14), 3), r["failed"] or "無", sep=" | ")
PY
```

- `A-side-slot-0-85-15` 表示 A 方案、側面雙縫、水平 0°、客廳 85% 和廚房 15%。`A-slot-45` 省略比例時沿用原始 70/30。`open` 表示廚房拉門全開。
- `seat_01` 到 `seat_06` 是沙發三處，後八點是餐桌四處。每處依序量離地 0.6 m 和 1.1 m。最大值只代表該次取樣中最快的探針。要看同一位置是否一直有風，請沿同一欄向前追蹤。
- `history.json` 記錄已完成檢查的步數。S、H 實驗首列繼承起始場。若只有首列，尚無新實驗結果。`CONTINUE` 表示需要續算，程序可能正在等待或暫停。核對最新 `log.foamRun.*` 的更新時間和 `Time =`，才能知道目前進度。

**練習**　水平吹案例中，哪個座位最值得看剖面？第 10,000 步的 `seat_03` 約 0.453 m/s，位於沙發第二處、離地 0.6 m。搭配 `seat_04` 約 0.259 m/s，可看出同一平面位置的兩個高度風速差異很大。單一最大值無法告訴你風從哪裡來。

## 第二課 從一間空房開始

先確認 Docker、Docker Compose 和 uv 可用。Python 套件交由 uv 管理，OpenFOAM Foundation 13 在 Docker 中執行。首次建置需要下載套件。以下會寫入空房間案例，若要保留舊結果，先使用另一份乾淨的工作目錄。

```bash
docker compose version
uv sync --locked
LOCAL_UID=$(id -u) LOCAL_GID=$(id -g) docker compose -f docker/compose.yaml run --rm --build room
grep 'Mesh OK' cases/01-empty-room/log.checkMesh
tail -n 12 cases/01-empty-room/log.foamRun
```

`Allrun` 先用 `blockMesh` 切格，接著用 `checkMesh` 檢查網格，最後用 `foamRun` 解流場。看到 `Mesh OK` 只證明網格通過檢查。開啟以下檔案，把設定和結果對起來。

| 檔案 | 先找什麼 | 會影響什麼 |
|---|---|---|
| `system/blockMeshDict` | 房間和風口尺寸 | 空氣可以經過的空間 |
| `0/U`、`0/p` | 固定速度、壓力參考值 | 空氣怎麼進出 |
| `constant/momentumTransport` | kEpsilon | 如何估算紊流混合 |
| `system/fvSchemes` | div(phi,U) | 速度對流的數值擴散 |
| `system/fvSolution` | relTol、relaxationFactors | 線性方程求解與每步更新幅度 |
| `system/controlDict` | endTime、writeInterval | 何時停止和存檔 |

**先手算風量。** 空房風口 0.8 × 0.1 m，法向風速 2 m/s。風量等於面積乘法向風速，換算每小時為 0.8 × 0.1 × 2 × 3,600 = **576 m³/h**。斜吹時只取垂直穿過風口的速度分量。

在 ParaView 開啟 `cases/01-empty-room/room.foam`，按 Apply，選取有存檔的步數。用 Slice 切面，Origin 設 (2, 1.5, 1.4)，Normal 設 (0, 1, 0)。選 U → Magnitude 看風速，再用 Glyph 以 U 為方向看氣流去向。

![空房第 100 步，顏色表示風速，箭頭表示流向](images/01-glyph-100.png)

沿著送風方向看高速區如何變寬，再找回流。穩態案例裡的第 100 步是第 100 次迭代，不能解讀為開機後 100 秒。詳見 [01 空房實作](01-empty-room.md) 和 [02 一階與二階比較](02-linear-upwind.md)。

## 第三課 從住宅圖面建立空氣可以走的空間

| 階段 | 操作 | 完成後先檢查 |
|---|---|---|
| V0、V1 [交屋模型](03-residential-model.md) | 用圖面已知長度校正比例，依右側客變圖建立牆、樑、柱、門窗，從室內體積扣除實體 | 水平切面疊回原圖，核對牆是否連續、門洞是否暢通 |
| V2 [裝潢模型](04-interior.md) | 依設計簡報加入隔間、天花和家具 | 樑底、吊櫃、風口附近有沒有意外封住通道 |
| V3 [風口位置](05-placement.md) | A 由餐廳往陽台，B2 由陽台側往餐廳 | 送回風方向、風管空間、沙發和餐桌位置 |
| [風口表面](06-diffusers.md)和[網格](07-mesh.md) | 選取客餐廚相連的空氣體積，標出送風、回風和牆面 | 面積、連通區、門縫格數與流向 |

交屋淨高 3.2 m 是暫估值。低牆模式只改顯示高度，檢查樑與天花時要關閉。客浴、主浴、儲藏室不計入本輪分析。A、B2 和三種風口都有配置草案，目前住宅求解集中在 A 的雙縫風口。

![相同客廳風量下比較三種風口面積和法向速度](images/diffusers.png)

**再算一次風量。** 圖中使用 630 m³/h。改成 85/15 後，客廳分到 900 × 0.85 = 765 m³/h，雙縫面積為 2 × 1.2 × 0.025 = 0.060 m²，法向速度為 765 ÷ 3,600 ÷ 0.060 = **3.54 m/s**。這是出風口速度，不能直接當作沙發風速。

水平天花面若只給水平速度，穿過面的流量會是零。因此平吹模型把雙縫移到天花高低差的立面。側吹 15° 保持水平分量 3.54 m/s，垂直分量約 −0.95 m/s。要單獨比較角度，選側吹 0° 與 15°。拿天花 45° 比較時，位置、高度與出口動量也跟著變了。

## 第四課 建立一組住宅案例並試跑

已有相同案例時直接讀取結果。以下供首次建立使用，需備妥 [03](03-residential-model.md) 至 [05](05-placement.md) 的私人模型、V3 設定、uv 環境及第二課建置的 docker-room 映像。以水平吹、拉門關閉為例。

```bash
uv run python scripts/model/diffusers.py --side
uv run python scripts/model/mesh.py --side
mesh_dir="$PWD/private/home/model/v3/mesh/A-side-slot"
docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$mesh_dir:/case" docker-room \
  bash -c 'source /opt/openfoam13/etc/bashrc && checkMesh -allGeometry -allTopology'
```

這裡的 `mesh.py` 直接產生正交六面體網格，無須再跑空房間的 `blockMesh`。確認 `Mesh OK`、一個連通區、客廳及廚房送風面積 0.060、0.072 m²，餐廳回風面積 0.240 m²。另檢查門底縫有保留。幾何單位由 mm 換成 m，若長度差千倍，先回查尺度。

```bash
uv run python scripts/model/prepare.py A-side-slot --angle 0 --share 85
case_dir=private/home/model/v3/runs/A-side-slot-0-85-15
uv run python scripts/model/monitor.py "$case_dir" --run --ranks 4 --chunks 1
```

`prepare.py` 拒絕覆寫同名案例。若建立失敗請先查明原因。首次試跑會拆成四個 MPI 分區、求解 100 步、重建全域流場，再產生報告。看到 `WARMUP` 屬正常現象。確認風量正負號、探針及報告正常後，可用下列指令從完整檢查點續算。

```bash
uv run python scripts/model/monitor.py "$case_dir" --run --ranks 4
```

同一案例只啟動一個監控程序。若上次中途中斷，先檢查 `failure.json`、最後的求解與重建日誌，以及四個 processor 目錄和全域存檔的步數。不要刪掉紀錄強行重跑。正式案例可能輪替刪除較舊的完整場，探針和報告仍保留。詳見 [09 MPI 測試](09-mpi.md)、[10 背景求解](10-mpi-monitor.md) 和 [11 開關門與側吹](11-side.md)。

## 第五課 怎麼判斷結果能不能用

### 先檢查空氣有沒有平衡

`phi` 是每個面的體積流率，外法向為正。報告已換成 m³/h。85/15 案例應看到 `livingSupply` 約 −765、`kitchenSupply` 約 −135、`returnAir` 約 +900，三者相加接近零。`reverse_m3h` 反映回風口局部逆流，即使淨回風正確仍可能有局部逆流。

廚房沒有其他出口時，`gap_m3h` 應接近 +135。全開時這一欄量的是整個門洞的淨流量，可能同時有往返氣流。`dp_pa` 是廚房和餐廳各兩個壓力探針的平均差乘以密度 1.2 kg/m³。此案例的 OpenFOAM 原始 p 是運動壓力，報告已換成 Pa，無須再乘密度。

### 再檢查每個收斂條件

[監控設定](../scripts/model/criteria.json)在準備時複製到案例。判斷舊案例時以該案例的 `criteria.json` 為準。一般正式案例每 100 步檢查，第 500 步才開始判定，連續三次全部達標才標記 `CONVERGED`。

| 報告欄位 | 判讀方式 | 目前門檻 |
|---|---|---|
| p、Ux、Uy、Uz、k、epsilon | 這 100 步各方程的最大初始殘差 | p < 1e−4，其餘 < 1e−5 |
| flow、kitchen | 整體和廚房相對流量誤差 | 分別 < 0.1%、0.5% |
| field | 與前 100 步相比的體積加權速度場相對變化 | < 0.005，即 0.5% |
| speed_ratio、pressure_ratio | 比較相鄰兩段各 200 步的平均值，取變化量除以容許值 | 均 < 1 |
| speed_range | 最近 200 步每個座位的風速極差，取其中最大者 | < 0.02 m/s |
| bounding | 這段期間 k 或 epsilon 出現限幅的次數 | 0 |

平均風速容許值取 0.005 m/s 和前段平均值的 2% 之較大者。壓差同理，取 0.1 Pa 和前段平均壓差絕對值的 2% 之較大者。`relTol` 管的是一次線性求解何時結束，整個流場還要通過上表檢查。詳見 [08 收斂監測](08-convergence.md)。

### 用實際結果練習判讀

下表固定取 2026-12-23 已完成的一階案例第 10,000 步。每列均為 `NOT_CONVERGED`。數字用來練習診斷，不能當作現場量測或設備保證值。

| 拉門與送風 | 客廳／廚房 | 壓差 Pa | field 換成百分比 | 沙發最高 m/s | 餐桌最高 m/s |
|---|---|---:|---:|---:|---:|
| 關門、天花 45° | 70/30 | 81.00 | 2.36% | 0.162 | 0.271 |
| 開門、天花 45° | 70/30 | 0.004 | 16.00% | 0.397 | 0.211 |
| 關門、天花 45° | 85/15 | 20.51 | 8.76% | 0.366 | 0.214 |
| 關門、天花 45° | 90/10 | 9.18 | 1.03% | 0.539 | 0.253 |
| 關門、側面 0° | 85/15 | 20.53 | 0.030% | 0.453 | 0.111 |

**問題一　廚房需要回風路徑嗎？** 先比前兩列。270 m³/h 相當於 0.075 m³/s，除以 0.93 × 0.01 m² 的門縫，平均法向速度約 8.06 m/s。全開後同樣風量除以 0.93 × 2.4 m²，淨平均只剩 0.034 m/s。這解釋了關門時維持相同送風量需要較大壓差。真實風機與風管可能讓支路風量下降，不能直接推定家裡會有 81 Pa。下一步可比較關門加回風通道。

**問題二　平吹更穩定，是否就比較舒服？** 比較第三列和最後一列。側吹的全場變化小，餐桌最高風速從 0.214 降到 0.111 m/s，沙發卻從 0.366 升到 0.453 m/s，而且壓力殘差約 0.00348，仍高於 0.0001。需分開評估數值穩定和人體位置風速。

在 ParaView 開啟住宅案例的 `room.foam`，選最新完整存檔，先取法向 (0, 0, 1) 的兩張水平切面，Z 分別為 0.6 和 1.1 m。再從 `v3/screening/probes.csv` 找沙發 Y 座標，取法向 (0, 1, 0) 的垂直切面。用相同速度色階和箭頭比例比較。若高速帶不在沙發切面內，另切穿過風口中心的平面，用流線檢查風是直達座位或從窗邊折返。只看速度大小看不出方向。

## 第六課 安排下一輪實驗

1. **先調求解方式。** [S1～S3](12-solver-trials.md) 固定原本的離散格式，在同一份 85/15 存檔改鬆弛與線性求解容差。第 500 個追加步的 field 分別約 4.73%、6.01%、4.66%，都大於 0.5%。鬆弛降低會讓更新變小，還要追蹤殘差和探針。
2. **再比較空間離散。** [H1～H3](13-second-order.md) 各自從對應的一階流場續算，只把速度對流改成 `Gauss linearUpwind grad(U)`。k 和 epsilon 保持一階。同角度比較射流中心速度、座位風速與計算成本。若一階仍在振盪，最好另做同起點、同追加步數的一階對照。
3. **最後查網格與模型。** 先比較風口寬度跨 5 格與 10 格的結果，再檢查壁面 y+、入口紊流及回風逆流。只有兩種網格時可判斷敏感程度，仍不足以確認網格獨立。等流場可信後再加入全熱、浮力與熱負載。

**完成練習的標準**　選兩組案例，寫下固定了哪些條件、改了哪個變數、哪些收斂項目未通過、哪個座位受到影響，以及還需要什麼量測才能做裝潢決定。只要其中一項說不清楚，就先回到對應的報告或切面查證。
