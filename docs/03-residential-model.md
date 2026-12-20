# 03 住宅建模｜從交屋圖到封閉空氣表面

這一階段要確認空氣能走到哪些房間。客浴、主浴、儲藏室先排除，牆與關閉的門保留為邊界。模型以交屋狀態為準。

## 建模紀錄

1. V0 從設計平面 PDF 擷取向量線條，以標註尺寸校正比例。這份底圖只供對照。
2. V1 依建商右側客變建築圖重建牆、梁、柱、開口和廚具。對照驗屋影片估計高度，梁底暫用淨高加樓板厚度再減梁深。
3. V1.1 將水平切面疊回建築圖，另對地板圖檢查窗位。廚房牆上的斜線分段曾被誤讀為缺口，已依連續牆線修正。
4. V1.2 由門洞生成門片，依鉸鏈位置、開角及門底間隙定位。頂板從淨高向上延伸。
5. V1.3 將室內地板輪廓向上延伸到頂板下緣並聯集，以 manifold3d 扣除牆、梁、柱、玻璃、廚具及門。重疊實體只扣一次。以各室內部取樣點辨識連通區，排除指定房間，再按體積由大到小分檔。

## 本機目錄

在 `private/home/model/` 下，`v0/` 保存向量底圖，`v1/` 保存交屋版，`v2/` 保存[裝潢版](04-interior.md)。兩版共用的住宅尺寸與門況、設備設定位於 `shared/`，驗屋截圖位於 `references/`。各版的日間與夜間 STL 分別存放在該版的 `surface/` 和 `night/surface/`。

## 重建與檢查

通用幾何運算與檢視器位於 `scripts/model/`。原圖、住宅參數、重建入口及輸出在 Git 忽略的 `private/home/`，請另外備份。單獨複製 Git 倉庫無法還原私人住宅。備妥本機資料後，在專案根目錄執行

```bash
uv sync --locked
uv run python private/home/model/v0/plan_underlay.py
uv run python private/home/model/v1/build.py
uv run python private/home/model/v1/test_cases.py
```

開啟 `private/home/model/v1/shell-v1.html`。切換「流體域」檢查連通範圍，取消「低牆」檢視完整高度。顯示選項不會改變輸出。DXF 是毫米建築面片，供核對格局。供 OpenFOAM 使用的是 `surface/air-*.stl`，輸出時已轉成公尺。每次重建會更新這組檔案，區號會隨門況改變。區域體積與三角形數記在 `surface/zones.json`。

沿用前兩課的 Docker 映像，從根目錄檢查每個表面

```bash
docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$PWD/private/home/model/v1/surface:/surfaces:ro" -w /tmp docker-room \
  bash -c 'source /opt/openfoam13/etc/bashrc; for f in /surfaces/*.stl; do surfaceCheck "$f" || exit 1; done'
```

逐份檢查輸出。表面須封閉、沒有非法三角形，每檔只有一個連通區和一個法向一致區。第一次檢查發現全開門片在門框處僅以邊接觸，兩條邊各連到超過兩個面。調整全開門片靠框位置和開門時的頂部間隙後，預設案例通過 OpenFOAM 13 surfaceCheck。匯出前也會合併同座標點來檢查邊的配對。

## 門況回歸測試

兩間臥室同步設定，其餘門窗封閉。以下為幾何連通性，尚未計算風量。

| 開角 | 底縫 | 預期及實測區數 |
|---|---|---|
| 90° | 0 | 1 |
| 45° | 0 | 1 |
| 0° | 0 | 3 |
| 0° | 10 mm | 1 |

底縫連通不代表後續體網格能解析該縫。建立 snappyHexMesh 案例前，需決定是否保留細縫、指定風口面及每區內部點。建立體網格後再執行 checkMesh 並核對連通區與體積。多個隔離區若要各自求解，需分別處理壓力基準。

## 設備預留與夜間情境

重建時讀取本機 hvac.json。檢視器將預留區投影到頂板下緣，方便對照梁的位置。標記不參與幾何運算。夜間另輸出 night/surface，臥室門關閉且暫無底縫，供比較隔離區域。未來配置送回風時，封閉區域需各自平衡風量，或明確建模跨區通風路徑。冷氣設定溫度與出風溫度分開記錄。
