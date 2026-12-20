# 07 客餐廚網格與風口比較

![三種送風口的天花板仰視圖與等效開口](images/diffusers.png)

左側是外觀示意，右側是初篩幾何。標註為條數 × 長度 × 寬度（mm）。客廳固定 630 m³/h，法向速度為流量除以有效面積。雙層百葉用單一等效面搭配速度方向，未建葉片。這些開口是比較用假設，並非產品施工尺寸。圖中速度無法直接代表人體位置的風速。

## 為何先用正交網格

本輪關門後的 STL 全部由軸對齊的平面組成。以每個面的座標建立切割平面，再從下往上掃描判斷空氣所在的格子。只保留流體格，依表面分區寫出 OpenFOAM polyMesh，省去貼合表面時把狹縫封住的風險。這個流程直接產生網格，不需要再執行 blockMesh 或 snappyHexMesh。若改成斜開門片、弧面或實體百葉，需換用可處理斜面的網格方法。

## 重現

先依 [06 客餐廚風口初篩](06-diffusers.md) 生成私有表面。圖例僅需要專案套件與 diffusers.json。網格取用 mesh.json 指定的案例，輸出至 private/home/model/v3/mesh 下的同名目錄。

```bash
uv run python scripts/model/draw_ports.py
uv run python scripts/model/mesh.py
docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$PWD/private/home/model/v3/mesh/A-slot:/case" docker-room \
  bash -c 'source /opt/openfoam13/etc/bashrc && checkMesh -allGeometry -allTopology > log.checkMesh 2>&1 && tail -50 log.checkMesh'
```

開啟 room.foam 檢查送回風口和門底切面。system 目錄借用空房間案例的數值字典供讀網格使用，尚未配置住宅求解的初始場與邊界條件。

## A-slot 校核

第一版最大格距 80 mm。完整檢查發現部分薄通道只有一格厚，且相鄰尺寸跳動過大。改成每個方向的通道至少兩格，並限制鄰格尺寸比至 5，插值權重通過，仍有 186 格的 determinant 偏低。第三版將最大格距降至 40 mm。

兩條 25 mm 縫各以 5 格解析寬度，10 mm 門底以 4 層解析高度。產生時逐一核對客廳送風、廚房送風及回風面積，並逐格檢查門縫截面。正交網格會把細分平面延伸到其他空間，需留意計算成本。幾何檢查通過後仍須用不同解析度比較流量、壓差和座位風速，才能判斷網格敏感度。

OpenFOAM Foundation 13 完整檢查結果為 Mesh OK。共 2,520,242 個六面體、一個連通區、最大長寬比 16、最大非正交角 0°、最小 determinant 0.001372。三個風口面積依序為 0.060、0.072 和 0.240 m²。這份網格可供同一種風口的兩個出風角度共用。
