# 11 廚房風量與客廳側吹

先維持 A-slot 的天花風口與向下 45°，比較客廳和廚房的風量分配。再將兩條等效縫口移到餐廳與客廳天花高低差的立面，固定 85:15 比較水平及向下 15°。所有案例採 900 m³/h、穩態等溫。除全開對照組外，廚房拉門關閉，等效門底縫 10 mm。

| 送風面 | 客廳角度（水平往下） | 客廳／廚房 m³/h | 用途 |
|---|---:|---:|---|
| 天花 | 45° | 630／270 | 原參考，達步數上限未收斂 |
| 天花 | 45° | 630／270 | 拉門全開，對照原參考 |
| 天花 | 45° | 765／135 | 降低廚房流量 |
| 天花 | 45° | 810／90 | 進一步降低廚房流量 |
| 側面 | 0° | 765／135 | 水平射流 |
| 側面 | 15° | 765／135 | 固定側面位置比較角度 |

水平天花面上的純水平速度沒有法向流量。側面風口改用朝客廳的 X 速度維持流量，垂直分量取負的 X 速度乘下偏角正切。兩條縫口的總開口面積為 0.060 m²。85:15 側吹的水平分量為 3.542 m/s，0° 和 15° 的垂直分量分別為 0 和 −0.949 m/s。固定體積流量不等於固定出口動量，天花與側面之間也改了位置和高度。

## 重現

需有第 06–10 篇既有模型、風口與 A-slot 網格。首次建立案例使用下列指令。prepare.py 會拒絕覆寫已存在的案例。

```bash
uv run python scripts/model/diffusers.py --side
uv run python scripts/model/mesh.py --side
docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$PWD/private/home/model/v3/mesh/A-side-slot:/case" docker-room \
  bash -c 'source /opt/openfoam13/etc/bashrc && checkMesh -allGeometry -allTopology'
uv run python scripts/model/prepare.py A-slot --share 85
uv run python scripts/model/prepare.py A-slot --share 90
uv run python scripts/model/prepare.py A-side-slot --angle 0 --share 85
uv run python scripts/model/prepare.py A-side-slot --angle 15 --share 85
```

確認網格通過後，依序執行，每組使用 4 行程。遇到錯誤即停，達到步數上限仍未收斂的案例保留狀態，繼續下一組。

```bash
bash scripts/model/compare.sh A-slot-45-85-15 A-slot-45-90-10 A-side-slot-0-85-15 A-side-slot-15-85-15
```

比較廚房壓差、門縫流量、沙發與餐桌風速，以及射流到達窗側後的下沉位置。相同門縫下，降低廚房送風也會增加客廳風量。等溫結果不能直接預測冷射流下沉或廚房降溫效果。未收斂的案例僅供診斷。

## 拉門全開對照

假設門片完全收起，不計收納後的突出量，保留門楣。開口由 930 × 10 mm 增為 930 × 2400 mm。沿用監測欄位 gap_m3h，開門時代表整個門洞由廚房往餐廳的淨流量。固定送風時，兩者淨流量都應接近 270 m³/h。門洞可能同時有雙向流動，應另看壓差與局部速度。原關門案例未收斂，對照結果只能作初步判讀。

```bash
uv run python scripts/model/diffusers.py --open
uv run python scripts/model/mesh.py --open
docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$PWD/private/home/model/v3/mesh/A-open-slot:/case" docker-room \
  bash -c 'source /opt/openfoam13/etc/bashrc && checkMesh -allGeometry -allTopology'
uv run python scripts/model/prepare.py A-open-slot
bash scripts/model/compare.sh A-open-slot-45
```
