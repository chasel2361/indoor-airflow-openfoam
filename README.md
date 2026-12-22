# 住宅冷氣與全熱交換氣流模擬

從空房間學習 OpenFOAM，再評估冷氣與全熱交換器同時運轉時，冷氣射流、回風路徑與各區溫度分布如何改變。

**第一次使用請從 [住宅氣流 CFD 實作教學](docs/00-tutorial.md) 開始。** 可直接讀取既有結果，或從空房間練習建模、求解及判讀。

## 學習紀錄

[01 空房間｜從第一次求解到讀懂風向](docs/01-empty-room.md) · [OpenFOAM 動手練習](docs/01-empty-room.md#openfoam-動手練習) · [圖解一階迎風格式](docs/01-empty-room.md#一階迎風格式)
[續算與收斂分析](docs/01-empty-room.md#續算前的基準)
[02 二階迎風｜射流強度與偏移](docs/02-linear-upwind.md)

[03 住宅建模｜從交屋圖到封閉空氣表面](docs/03-residential-model.md) · [04 裝潢模型｜用設計簡報更新流體域](docs/04-interior.md) · [05 客餐廚吊隱機配置草案](docs/05-placement.md)
[06 客餐廚風口初篩](docs/06-diffusers.md) · [07 客餐廚網格與風口比較](docs/07-mesh.md) · [08 穩態收斂檢查](docs/08-convergence.md)
[09 住宅網格 MPI 短測](docs/09-mpi.md) · [10 MPI 自動收斂](docs/10-mpi-monitor.md) · [11 廚房風量與客廳側吹](docs/11-side.md) · [12 求解器實驗](docs/12-solver-trials.md) · [13 二階速度對流](docs/13-second-order.md)

每個案例一篇筆記，依序記錄問題、設定、重現步驟、觀察、限制與下一個實驗。截圖檔名包含課次、視圖和迭代數。

## 第一個練習

使用 4 × 3 × 2.8 m 的空房間。冷氣出風口為 0.8 × 0.1 m，水平送風速度 2 m/s，對應 0.16 m³/s（576 m³/h）。先假設風口整面均勻出風，採穩態、等溫、不可壓縮流。回風口與出風口同尺寸，位於對面牆。兩者中心高度 2.35 m。

1. 先驗證網格品質、送回風量平衡、殘差及代表點速度是否穩定，再看穿過出風口中心的垂直切面與流線。
2. 固定冷氣設定，加入全熱交換器的送排風口，比較開關全熱交換器時的射流走向和回流區。
3. 加入送風溫度、重力、室內熱源與牆面熱條件，比較各區平均溫度與區內溫差。用加密網格確認主要結論。

## 住宅建模與配置比較

可從平面圖校正比例、描出室內空間，再依施工圖補上淨高、梁、天花板和風口。若缺少廠商配置，先自行建立基準方案，標記假設尺寸與風量，取得資料後再更新。

取得平面圖、淨高、隔間、門窗開閉狀態和主要家具尺寸後建立全室模型。向廠商取得各風口的座標、有效出風面積、導流方向、分支風量和送風溫度。全熱交換器採用熱交換後進入室內的送風條件。

在相同熱負載和設備工況下，每次只調整一項參數，例如某一風口方向。用相同切面與色階比較結果，並在有現場量測時核對風速與溫度。

## 執行環境規劃

預計用 Docker 固定 OpenFOAM 版本，將案例目錄掛載至容器，在 Windows 用 ParaView 讀取結果。先用單行程跑通小案例，再測試 4 個行程的耗時與記憶體使用量。

## 第一次執行

在 WSL 的專案根目錄執行，第一次會下載 Ubuntu 並安裝 OpenFOAM Foundation 13 到映像檔內。

```bash
LOCAL_UID=$(id -u) LOCAL_GID=$(id -g) docker compose -f docker/compose.yaml run --rm --build room
```

案例位於 `cases/01-empty-room`。先讀 `system/blockMeshDict` 看房間與風口，再讀 `0/U` 看入口速度。X 軸沿送風方向，Y 軸沿房寬，Z 軸向上。

`Allrun` 會跑 blockMesh、checkMesh 和 foamRun。確認 log.checkMesh 出現 Mesh OK。穩態 k–ε 案例每 100 次迭代存檔，500 是迭代上限，收斂仍需檢查 log.foamRun 的殘差、連續性誤差和流場穩定性。

在 ParaView 開啟 room.foam，按 Apply，選最後一次存檔。新增 Slice，設定 Origin 為 (2, 1.5, 1.4)、Normal 為 (0, 1, 0)，按 Apply 後以 U 的 Magnitude 著色。比較第 400 和 500 次迭代的射流形狀，保持色階相同。
