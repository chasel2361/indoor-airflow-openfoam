# 04 裝潢模型｜用設計簡報更新流體域

保留交屋版作為比較基準。V2.0 用簡報平面圖決定相對位置，用多張透視圖判讀高度與遮擋。遇到設計圖與結構圖不一致時，保留交屋版梁柱、外牆和開口。沒有施工尺寸的部分採暫估，詳細依據與數值記在本機模型目錄的 README。

## 重建

先依 [03 住宅建模](03-residential-model.md) 準備環境。建模程式會讀取本機的 `shared/layout.py`、`v2/interior.py`、`shared/doors.json` 和 `shared/hvac.json`（相對於 `private/home/model/`）。這四份私人資料應獨立備份，僅從 Git 下載的程式缺少實際格局。

```bash
uv sync --locked
uv run python scripts/model/build_interior.py
```

輸出至 `private/home/model/v2/`。開啟 `shell-v2.html`，先用平面與低牆對照家具，再關閉低牆並切到軸測核對玻璃、梁及裝潢天花。顯示開關只改畫面。流體域顯示日間模型，夜間另存 STL。平面圖為 `plan-v2.png`，分層 CAD 為 `shell-v2.dxf`。

## 建模取捨

- 先複製交屋幾何和門況，再加隔間、上方玻璃、門、主要櫃體、桌椅、沙發、床與分區天花。保留桌下通道，省略軟裝、圓角、五金及細小縫隙。
- 玻璃視為不透風。書房門依簡報半開，夜間只關兩間臥室。門底暫時密封。兩間衛浴和儲藏室沿用前一版排除規則。
- 裝潢天花到頂板之間視為實體。設備預留框只供定位。後續若要模擬天花內回風，需重新定義這段空間。
- 櫃體和家具用簡化尺寸建模，座椅下方封實可能低估局部流通面積。取得剖面圖後優先校正梁底、吊頂、玻璃和設備淨空。

## 驗證

建模時檢查連通區數與 DXF 回讀。日間應有一區，夜間應有三區。各資料夾的 zones.json 記錄體積和三角形數。這次四份表面均通過 OpenFOAM 13 檢查，沒有非法三角形，每檔封閉且只有一個連通區及一個法向一致區。

```bash
docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$PWD/private/home/model/v2:/v2:ro" -w /tmp docker-room \
  bash -c 'source /opt/openfoam13/etc/bashrc; for f in /v2/{,night/}surface/*.stl; do surfaceCheck "$f" || exit 1; done'
```

下一階段才建立風管末端、壁掛機、全熱送排風口和計算網格。表面封閉檢查無法驗證實際設備是否裝得下或氣流是否舒適。
