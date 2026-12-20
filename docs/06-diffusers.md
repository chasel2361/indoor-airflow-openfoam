# 06 客餐廚風口初篩

先固定送風量，再比較 A、B2 的客廳送風口。每個位置各做三種等效開口，廚房支路與餐廳回風保持一致。這樣可以分辨客廳風口位置和開口設計的影響。設備尚未定案。

## 第一輪假設

總風量暫用 900 m³/h，客廳 630、廚房 270，回風 900。客廳送風從水平下偏 30° 或 45°，廚房固定下偏 45°，水平投影依方案。天花開口的法向速度由風量除以總開口面積取得，向下為負 Z。回風速度僅作流量核對，後續若指定回風壓力，由求解器計算出口速度。

| 客廳等效開口 | 幾何假設 | 總開口面積 m² | 向下速度大小 m/s |
|---|---|---:|---:|
| 線型 linear | 3 條 30 × 1150 mm | 0.1035 | 1.69 |
| 雙層百葉 grille | 1 個 145 × 700 mm 等效矩形 | 0.1015 | 1.72 |
| 隱藏縫隙 slot | 2 條 25 × 1200 mm | 0.0600 | 2.92 |

廚房與回風分別以 120 × 600、300 × 800 mm 代表。風口向上延伸 10 mm 方便分面。所有開口採均勻導向，未解析葉片、風箱與誘導效應。結果只能比較這批幾何假設。若要選型，應用原廠有效面積、射程、噪音、可用靜壓和各檔風量校正。相同總風量也未反映不同管阻下的實際供風量。

## 重建及驗證

先完成 [05 風口配置](05-placement.md)。本機 v3/screening.json 指定公共區取樣點與走道天花補片。腳本只修改記憶體中的幾何，維持 V2 原檔。關閉所有房門、外窗，排除衛浴和儲藏室，全熱、爐具和抽油煙機停用。

```bash
uv run python scripts/model/diffusers.py
docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$PWD/private/home/model/v3/screening:/s:ro" -w /tmp docker-room \
  bash -c 'source /opt/openfoam13/etc/bashrc; for f in /s/*/room.stl; do surfaceCheck "$f" || exit 1; done'
```

每組的 room.stl 以公尺輸出，保留 livingSupply、kitchenSupply、returnAir、walls 四個分區。closed.stl 是單區幾何檢查副本，建網格只讀 room.stl。targets.json 為目標值。程式檢查開口面積和目標淨流量。

## 效能評估順序

1. 先用最窄的縫隙檢查局部加密，對照網格前後的開口面積、分支流量及射流方向。檢查網格收斂後再跑六組等溫案例。
2. 比較沙發與餐桌坐姿、廚房站姿區的平均風速、高風速範圍與低流速區。用流線初查送回風短路。
3. 第二輪加入日照、窗面與人體熱負載，比較各區溫差和降溫時間。先維持不煮飯，後續再加爐具與排油煙。性能接近時，再比較外觀和施工需求。

## 7:3 版本與設備限制

[Panasonic 台灣隱藏型規格表](https://pstw.panasonic.com.tw/catalog/files/1_consumer/%E7%A9%BA%E8%B3%AA/CO/202503_Panasonic_%E7%A9%BA%E8%AA%BF.pdf#page=17)列出 CS-SX63BDA2 和 CS-SX71BDA2，機外靜壓 10 Pa（10–40 Pa）。尚缺各檔風量對靜壓曲線，900 m³/h 只是控制變數。門關閉且只靠門縫回流時，先檢查廚房壓差、門縫通量及風管阻力，再判斷是否可維持 7:3。縮小的門縫需要局部加密並檢查實際連通性。

六份幾何各產生 targets.json（45°）與 targets-30deg.json（30°）。兩者固定法向通量，角度較淺時總速度及所需動壓增加。probes.csv 存放坐姿區量測點。這些是前處理輸出，尚未產生求解結果。

參考 [IIT Bombay FOSSEE 的 IEA Annex 20 案例](https://cfd.fossee.in/case-study-project/download/project-file/328#page=2)的等溫不可壓縮氣流、標準 k-ε、入口紊流強度約 4% 和定壓出口。採 Foundation 13 穩態 SIMPLE 作為本案起點。另參考 [Miranda 等人的室內通風驗證](https://publicacoes.softaliza.com.br/cilamce2023/article/view/5054)，其非穩態模型比較僅供敏感度分析參考。

先以沙發與餐椅 0.6、1.1 m 處速度及高風速區避免直吹，再檢查 A 案沿射流方向的速度衰減與近窗覆蓋。循環扇關閉。入選後才加熱負載，穩態無法估算返家後降溫時間。
