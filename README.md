# 住宅冷氣與全熱交換氣流模擬

用 OpenFOAM 研究住宅裡的送風與回風。廚房拉門關上後，空氣怎麼回到餐廳？客廳改成平吹，沙發和餐桌哪裡會更有風？

**[住宅氣流 CFD 實作教學](docs/00-tutorial.md)**　·　[快速開始](#快速開始)　·　[案例與實驗索引](#案例與實驗索引)　·　[判讀收斂報告](docs/00-tutorial.md#第五課-怎麼判斷結果能不能用)

目前以客餐廚吊隱式冷氣為主，採穩態、等溫、不可壓縮流。可比較氣流路徑、座位風速與廚房壓差。全熱交換器、日照與熱負載尚未納入，現階段無法預測降溫時間。

## 快速開始

### 1. 跑一間空房

準備好 WSL 和 Docker Compose，在專案根目錄執行下列指令。首次建置會下載 Ubuntu 並安裝 OpenFOAM Foundation 13。這個練習只需要專案內的 [空房間案例](cases/01-empty-room)。

```bash
LOCAL_UID=$(id -u) LOCAL_GID=$(id -g) \
  docker compose -f docker/compose.yaml run --rm --build room
```

[Allrun](cases/01-empty-room/Allrun) 會依序執行 `blockMesh`、`checkMesh` 和 `foamRun`。重新執行會寫入同一個案例目錄，若要保留舊結果，請先備份。

### 2. 確認網格與求解紀錄

```bash
grep 'Mesh OK' cases/01-empty-room/log.checkMesh
tail -n 12 cases/01-empty-room/log.foamRun
```

`Mesh OK` 代表網格通過檢查。空房案例每 100 步存檔，預設上限為 500 步。判斷收斂還要看殘差、送回風量平衡及代表點風速的變化。

### 3. 在 ParaView 看風往哪裡吹

開啟 `cases/01-empty-room/room.foam`，按 **Apply**，選取最後一次存檔。新增 **Slice**，將 Origin 設為 `(2, 1.5, 1.4)`、Normal 設為 `(0, 1, 0)`，以 **U → Magnitude** 著色。固定色階，比較第 400 和 500 步的射流位置。

<details>
<summary>展開空房尺寸、風量手算與第 100 步風速切面</summary>

| 項目 | 空房設定 |
|---|---|
| 空間 | 4 × 3 × 2.8 m，X 沿送風方向，Y 沿房寬，Z 向上 |
| 送風與回風 | 位於相對兩面牆，開口各 0.8 × 0.1 m，中心離地 2.35 m |
| 入口條件 | 整面水平送風，均勻速度 2 m/s |
| 風量 | 0.8 × 0.1 × 2 = 0.16 m³/s，即 576 m³/h |

對照 [blockMeshDict](cases/01-empty-room/system/blockMeshDict) 的風口幾何與 [0/U](cases/01-empty-room/0/U) 的入口速度，沿高速區找出射流方向，再看周圍空氣如何回流。

![空房第 100 步的風速切面與流向箭頭](docs/images/01-glyph-100.png)

</details>

## 案例與實驗索引

| 主題 | 實作筆記 | 可以回答的問題 |
|---|---|---|
| 空房入門 | [01 空房間](docs/01-empty-room.md) · [02 二階迎風](docs/02-linear-upwind.md) | 怎麼讀流線？離散格式會改變射流形狀嗎？ |
| 住宅建模 | [03 交屋模型](docs/03-residential-model.md) · [04 裝潢模型](docs/04-interior.md) | 怎麼從圖面建立空氣可流動的空間？ |
| 風口與網格 | [05 吊隱機配置](docs/05-placement.md) · [06 風口初篩](docs/06-diffusers.md) · [07 網格校核](docs/07-mesh.md) | 怎麼比較風口面積、風速與門縫解析度？ |
| 求解與監控 | [08 收斂條件](docs/08-convergence.md) · [09 MPI 短測](docs/09-mpi.md) · [10 自動監控](docs/10-mpi-monitor.md) | 怎麼分段續算、選擇行程數與檢查收斂？ |
| 住宅配置比較 | [11 廚房風量與客廳側吹](docs/11-side.md) | 拉門、支路風量與送風角度有什麼影響？ |
| 數值實驗 | [12 求解器參數](docs/12-solver-trials.md) · [13 二階速度對流](docs/13-second-order.md) | 鬆弛係數和對流格式如何影響結果？ |

空房練習延伸閱讀　[OpenFOAM 動手練習](docs/01-empty-room.md#openfoam-動手練習) · [圖解一階迎風](docs/01-empty-room.md#一階迎風格式) · [續算與收斂分析](docs/01-empty-room.md#續算前的基準)

## 住宅案例

住宅原圖、模型與求解結果保留在本機 `private/`。已有資料可直接[查詢各案例進度與座位風速](docs/00-tutorial.md#第一課-先讀現有結果)。重建住宅案例時，用 `uv sync --locked` 安裝 Python 套件，再依[住宅建模教學](docs/00-tutorial.md#第三課-從住宅圖面建立空氣可以走的空間)準備資料。

| 階段 | 核對重點 |
|---|---|
| 建立模型 | 依平面圖校正比例，核對淨高、樑、天花、門窗開閉與主要家具尺寸。 |
| 設定風口 | 記錄座標、有效面積、導流方向、分支風量及送風溫度。暫估值取得廠商資料後再校正。 |
| 比較配置 | 每次只改一項條件，固定切面與色階，並用加密網格及現場量測檢查主要結論。 |

後續會固定冷氣設定，加入全熱交換器的送排風口，採用熱交換後的送風條件比較射流與回流區。再加入重力、送風溫度、室內熱源及牆面熱條件，評估各區平均溫度與溫差。
