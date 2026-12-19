# 01 空房間｜從第一次求解到讀懂風向

[回到專案](../README.md) · [案例檔案](../cases/01-empty-room)

**問題**　水平出風後，空氣如何穿過房間？風速圖上深藍色的區域還有氣流嗎？

**閱讀路線**　[房間與風量](#房間示意圖) → [網格操作](#openfoam-動手練習) → [一階迎風格式](#一階迎風格式) → [ParaView](#視覺化操作) → [收斂檢查](#收斂檢查)

<a id="房間示意圖"></a>

## 1　先用手算預測風量

房間長、寬、高分別為 4、3、2.8 m。X 沿送風方向，Y 沿房寬，Z 向上。兩個風口位於相對牆面，中心高度 2.35 m。先假設等溫、穩態、不可壓縮流，使用 k–ε 紊流模型。這一步可研究送回風循環，冷房效果留待加入溫度後評估。

沿 Y 軸看中央切面，兩個風口等高。圖中的箭頭只標示進出方向。

```text
  Z (m)               4 m
  2.80    ┌───────────────────────────┐
  2.40    ├─                         ─┤
  2.35  →   supply        returnAir    →
  2.30    ├─                         ─┤
          │                           │
          │        Y = 1.5 m          │
  0.00    └───────────────────────────┘ → X
          0                           4 m
```

入口面積 0.8 × 0.1 = 0.08 m²。均勻垂直吹入風口平面的速度為 2 m/s，因此體積流量為 0.16 m³/s，乘以 3600 得 **576 m³/h**。這是室內循環風量，新風量要另外計算。

## 2　從設定檔追到結果

依 [README 的執行方式](../README.md#第一次執行) 在 WSL2 啟動 Docker。這次使用 OpenFOAM Foundation 13，Windows 端使用 ParaView 6.2.0。

| 要回答的問題 | 檔案或操作 | 本次結果 |
|---|---|---|
| 房間和風口在哪裡？ | [blockMeshDict](../cases/01-empty-room/system/blockMeshDict) → blockMesh | 278,400 個網格單元 |
| 哪裡吹風、哪裡回風？ | [U](../cases/01-empty-room/0/U) 與 [p](../cases/01-empty-room/0/p) | supply 指定速度，returnAir 指定參考壓力 |
| 網格檢查通過了嗎？ | [Allrun](../cases/01-empty-room/Allrun) → checkMesh | log.checkMesh 出現 Mesh OK |
| 為什麼有五個存檔？ | [controlDict](../cases/01-empty-room/system/controlDict) → foamRun | 每 100 次寫出一次，500 次結束，耗時 185 秒 |

第 500 次將各風口的 phi 逐面加總，再乘以 3600。以向外為正，送風為 −576.00、回風為 +576.03 m³/h。兩者相抵後的差額約占送風量 0.0052%。這項檢查衡量整體流量平衡，局部速度的穩定程度另看第 5 節。

### OpenFOAM 動手練習

**目標**　從風速圖上的紅色帶，追到設定它的那一行，再自己跑一次網格檢查。

在 WSL 專案根目錄執行。Compose 會把案例掛載到容器的 /case。這次用互動式 Bash 取代預設的 Allrun，先手動操作。

```bash
docker compose -f docker/compose.yaml run --rm room bash
```

進入容器後載入 OpenFOAM 環境，確認所在目錄，再讀取輸入檔。

```bash
source /opt/openfoam13/etc/bashrc
pwd
ls
cat 0/U
cat 0/p
```

#### 讀懂速度場

OpenFOAM 用大括號分組，分號結束一筆設定，圓括號中的三個分量依序對應 X、Y、Z。從 [0/U](../cases/01-empty-room/0/U) 找出這幾行。

```text
internalField uniform (0 0 0);
boundaryField
{
    supply { type fixedValue; value uniform (2 0 0); }
    returnAir { type zeroGradient; }
    walls { type noSlip; }
}
```

- **internalField** 給室內各網格初始速度。迭代開始後，求解器會更新這些值。
- **supply** 在整個風口固定沿 +X 吹入 2 m/s。uniform 表示各處相同。
- **returnAir** 讓速度沿邊界法向的梯度為零，出口仍可有流量。對照 0/p，這裡固定運動壓力為參考值 0，單位 m²/s²。
- **walls** 設為 noSlip，靜止牆面上的空氣速度為零。

**先預測**　若只把入口改成 (1 0 0)，初始室內速度與送風量各是多少？初始值仍為零，送風量減半至 288 m³/h。先保留原檔，方便接著做收斂比較。

#### 找到幾何與網格

```bash
cat system/blockMeshDict
checkMesh
```

在 vertices 從 0 開始數頂點。supply 的面 (10 18 20 12) 位於 X = 0，Y 從 1.1 到 1.9，Z 從 2.3 到 2.4 m。這就是風口的寬和高。對應的 hex 區塊分成 (80 16 4) 格，因此入口有 16 × 4 = 64 個面。checkMesh 讀取已生成的 constant/polyMesh，找出 cells 數量和最後的 Mesh OK，與上表比對。

#### 278,400 格怎麼來？

執行 Allrun 時，第一個指令 blockMesh 讀取 system/blockMeshDict，將網格寫到 constant/polyMesh。網格在求解前就存在。可在 log.blockMesh 搜尋 nCells，並對照 log.checkMesh 的 cells。

從出風牆沿 X 看，風口兩側和上下緣把 Y–Z 平面分成九個矩形。每個矩形沿 X 延伸 4 m，形成一個六面體區塊。相鄰區塊之間的空氣可以流通。

| 軸 | 分段長度（m） | 各段格數 | 合計 |
|---|---|---|---|
| X | 4 | 80 | 80 |
| Y | 1.1、0.8、1.1 | 22、16、22 | 60 |
| Z | 2.3、0.1、0.4 | 46、4、8 | 58 |

總數為 80 × 60 × 58 = 278,400。simpleGrading (1 1 1) 表示每個區塊內沿各軸等距切分。風口高度所在的整層厚 10 cm，分成 4 格，每格高 2.5 cm。其餘各層每格高 5 cm。

在 ParaView 選 Slice1，將 Surface 切換成 Surface With Edges，放大風口。試著數出四排扁格，沿著它們找到對面的回風口。

#### 為什麼切面有斜線？

![第 500 次迭代，出風口高度有四排扁格，切面每格有一條對角線](images/01-mesh-500.png)

在案例目錄執行 `grep -A 8 "Overall number of cells" log.checkMesh`，可確認三維網格有 278,400 個六面體、0 個四面體。這張圖的切面平行 X–Z 平面，每個六面體與切面相交形成矩形。[ParaView Slice](https://www.paraview.org/paraview-docs/nightly/python/paraview.simple.__init__.Slice.html) 可把每個矩形分成兩個三角形，Surface With Edges 會把共用的對角線也畫出來。

選 Slice1，在 Properties 搜尋 `triang`，需要時點齒輪顯示進階選項。取消 Triangulate the slice，按 Apply，維持 Surface With Edges，比較四排扁格的對角線是否消失。切面設定只影響後處理。

#### 追蹤一個內部面上的流量

在案例目錄執行以下指令，依序讀取三份網格清單的第一筆資料，以及第 500 次的第一筆內部面流量。這個案例的檔案採 ASCII 格式，編號從 0 開始。

```bash
for file in faces owner neighbour; do
    echo "$file"
    awk '/^[(]$/ {getline; print; exit}' "constant/polyMesh/$file"
done
grep -A 3 '^internalField' 500/phi
```

面 0 的資料為 `4(1 82 1945 1864)`。4 表示四個頂點，括號內是 points 清單的編號。owner 為格 0，neighbour 為格 1。內部面的正方向從 owner 指向 neighbour。本次 phi 為 +3.3522438 × 10⁻⁵ m³/s，格 0 流出的量等於格 1 流入的量。檢查單一格子的守恆時要加總所有面的帶符號流量。

**思考實驗：天花板多一根矩形梁。** 在只模擬空氣的案例中，沿梁的兩側和底面分塊，略去梁占據的體積，將接觸空氣的梁面指定為牆。這些面只有 owner，沒有跨入實體的 neighbour。若梁橫跨房寬，X–Z 剖面可切成上排左右兩塊和下排三塊，共五個流體區塊。

遇到斜牆、圓管或多件家具，可用 [snappyHexMesh](https://doc.cfd.direct/openfoam/user-guide-v13/snappyhexmesh) 從背景網格局部加密、保留空氣域並讓網格貼合表面。檢查狹縫是否連通、風口面積是否保留，再讀 checkMesh 的品質統計。

#### 四面體與局部加密

OpenFOAM 的[網格格式](https://doc.cfd.direct/openfoam/user-guide-v13/mesh-description)支援四面體、六面體和一般多面體。snappyHexMesh 從六面體背景網格開始，產生以六面體及分割六面體為主的網格。STL 三角形描述物體表面，體積單元類型由網格生成方式決定。

以 5 cm 立方格為例，每升一級，各邊減半，一格分八格。第 1、2、3 級邊長分別為 2.5、1.25、0.625 cm。同一原始格完整加密三級會產生 512 格。實際總量還受加密範圍、過渡區和幾何裁切影響。

風口表面用 refinementSurfaces，梁的銳邊用 features，風口下游的空氣可用 refinementRegions 指定盒狀區域。nCellsBetweenLevels 控制不同級別間的緩衝層數。比較粗細網格時固定邊界條件，在相同物理位置比較風速與射流走向。

#### 網格形狀與局部加密有什麼關係？

單元形狀、網格連接方式和加密範圍是三個不同的選擇。水平射流沿規則六面體的 X 方向流動，較容易降低橫向數值擴散。四面體方便貼合複雜物體。比較效率時，先要求兩種方案都能在指定誤差內預測射流中心速度和寬度，再比較耗時與記憶體。[網格方向與數值擴散](https://ansyshelp.ansys.com/public/Views/Secured/corp/v251/en/flu_ug/flu_ug_GridTypes.html)

本案例把整個風口高度帶從兩層改成四層，多出 80 × 60 × 2 = 9,600 格。snappyHexMesh 可在盒狀區域細分，粗格一側可接多個細格。FloTHERM 的 Localized Grid 則在背景網格內配置較細的子網格，V11 起支援局部網格互相重疊。[Siemens 的 Localized Grid 說明](https://blogs.sw.siemens.com/simulating-the-real-world/2015/11/30/top-7-flotherm-v11-features-5-overlapping-localized-grid/)

#### 查明求解順序

```bash
cat Allrun
cat constant/momentumTransport
cat system/fvSchemes
cat system/fvSolution
cat system/controlDict
tail -n 12 log.foamRun
exit
```

依序找出 kEpsilon（紊流模型）、steadyState（穩態）、SIMPLE（壓力與速度耦合）和 incompressibleFluid（foamRun 載入的求解模組）。在日誌中找 Ux 的 Initial residual 與 Final residual，兩者描述該次線性求解前後的殘差。要評估整體收斂，還需跨多次外迭代追蹤。

[Allrun](../cases/01-empty-room/Allrun) 先用 blockMesh 建網格，再做 checkMesh，最後用 foamRun 求解。現有 controlDict 指定從 0 開始，重跑會寫入同名結果目錄。本次練習只讀取既有結果並檢查網格。

### 一階迎風格式

**一股風穿過兩格之間的面時，該用哪一格的值？** 想像筆電散熱鰭片後方一小段風道。假設左格空氣 50°C，右格 30°C。溫度只是教學例子，這次空房間只算等溫流動。

```text
               共用面 f
                  │
     ┌────────────┬────────────┐
     │   50°C     │    30°C    │
     │    ●       │      ●     │
     └────────────┴────────────┘
          A       f      B
          ────────→          Tf ≈ 50°C
                  ←───────   Tf ≈ 30°C
```

**迎風**指沿著穿過面的流向往回找，取上游格中心值當作面值。若 A 是 owner、B 是 neighbour，phi 為正取 A，為負取 B。若通量為零，這個面沒有對流輸送。改變風向的兩行代表兩種假設情境。

#### 一階是怎麼看出來的？

假設溫度沿 X 線性下降，斜率固定為每公分 −5°C，面在兩格中心的正中間，氣流向右。只把網格加密，保持相同溫度分布。

```text
 X (cm)     −2      −1       0      +1      +2
             ●───────●───────│───────●───────●
 T (°C)     50      45      40      35      30
             ↑       ↑       ↑
           粗格中心 細格中心   面
```

| 格寬 | 上游中心距面 | 迎風估計 | 已知面溫 | 絕對誤差 |
|---|---|---|---|---|
| 4 cm | 2 cm | 50°C | 40°C | 10°C |
| 2 cm | 1 cm | 45°C | 40°C | 5°C |
| 1 cm | 0.5 cm | 42.5°C | 40°C | 2.5°C |

在平滑場且網格足夠細時，主要空間誤差約正比於格寬。格寬減半，這部分誤差約減半，稱為一階。實際房間還有紊流模型和迭代等誤差，整體誤差未必照表縮小。

#### 回到房間的紅色射流

[system/fvSchemes](../cases/01-empty-room/system/fvSchemes) 的這一行控制速度的對流項。

```text
div(phi,U) Gauss upwind;
```

- **phi** 記錄各面的體積流量，正負決定上游。**U** 是被輸送的速度向量。
- **Gauss** 利用各面通量的加總計算體積內的散度。**upwind** 用上游格的 U 估計面上的 U。
- 例如流量為 +0.01 m³/s，上游 Ux 為 2 m/s，下游為 0.6 m/s，則面上的 Ux 取 2 m/s。這只決定該面對流項用的值，下游格的速度還要聯立求解。

一階迎風容易把尖銳的速度差抹平，稱為數值擴散。回看第 4 節射流圖，紅帶變寬可能同時包含物理混合與數值擴散。要分辨兩者，先確認迭代穩定，再固定網格與邊界條件，只換速度對流格式，比較相同下游位置的速度剖面。另做一次只改網格的比較。

**自測**　若 A 比 B 熱但氣流由 B 往 A，迎風取哪格？取 B。判斷依據是穿過共用面的流向，溫度高低只影響取到的數值。

延伸閱讀：[CFD Direct 迎風格式與數值擴散](https://doc.cfd.direct/notes/cfd-general-principles/upwind-scheme)

<a id="視覺化操作"></a>

## 3　在 ParaView 重建視圖

1. 開啟案例目錄的 room.foam，勾選 internalMesh 和 U，按 Apply。上方 Time 在本案例代表迭代次數。選 500 可看最後存檔。
2. 選 room.foam，按 Ctrl + Space 搜尋 Slice。將 Origin 設成 (2, 1.5, 1.4)，Normal 設成 (0, 1, 0)，按 Apply。沿 Y 軸觀看，讓 X 朝右、Z 朝上。法向量固定時，改變 Origin 的 Y 才會平移此切面。
3. 隱藏 room.foam，顯示 Slice1，選 U → Magnitude。右側色條表示風速大小，單位 m/s。選 U → X 則能以正負號分辨向右或向左。
4. 選 Slice1 建立 Glyph。建議用 Arrow、Orientation Array 選 U、Scale Array 選 No scale array、Scale Factor 設 0.08，均勻分布約 500 點。按 Apply，選 Solid Color，讓 Slice1 和 Glyph1 同時顯示。等長設定用箭頭判讀方向，用底色讀速度。朝向視線的箭頭投影後會縮短。
5. 重現下圖時選 100。比較 400 和 500 時固定同一切面、視角及色階，例如 0 至 2.1 m/s。

## 4　讀圖練習

![第 100 次迭代的風速切面與方向箭頭](images/01-glyph-100.png)

**先看左上方的紅色帶。** 空氣從左向右吹，往下游逐漸擴散、減速。觀察射流下緣附近的箭頭，周圍空氣向射流靠近的現象稱為捲吸。

**再看房間下半部。** 中左側許多箭頭向上，右牆附近有向下的箭頭。深藍色仍可有明確流向。這個切面只能顯示部分三維流動，還需其他切面或流線才能追蹤完整回流路徑。

**待驗證的推測**　高速區有向天花板偏移的跡象。可固定風量、改變送風口距天花板的距離，比較射流中心高度，檢驗附壁效應的影響。

<a id="收斂檢查"></a>

## 5　為什麼還要檢查收斂？

本次從各存檔的 U 讀取同一網格中心 (2.975, 1.525, 2.3375) m 的 X 方向速度。此點靠近中央切面，與切面插值讀數可能略有差異。

| 迭代次數 | 100 | 200 | 300 | 400 | 500 |
|---|---:|---:|---:|---:|---:|
| Ux（m/s） | 0.862 | 0.169 | 0.657 | 0.576 | 0.667 |

用第 400 次的值作基準，最後兩次存檔相差約 16%。這些數字描述穩態求解過程，無法解讀為真實房間每 100 秒的風速變化。目前仍缺少局部流場已穩定的證據。

**下一個實驗**　保留本次結果，固定幾何與邊界條件，從第 500 次續算。同步追蹤射流和低速區的速度、壓力與速度殘差、送回風量差。先判斷監測量是否趨穩，再比較不同出風角度。

### 續算前的基準

在 WSL 專案根目錄執行 `python3 scripts/convergence.py`。腳本針對本例原始網格與 ASCII 存檔，逐一比較相鄰兩份速度場。

| 迭代 | 射流 Ux (m/s) | 室內 Ux (m/s) | 全場相對變化 | p 初始殘差 |
|---:|---:|---:|---:|---:|
| 100 | 0.8622 | −0.0809 | — | 0.1064 |
| 200 | 0.1686 | −0.0627 | 62.73% | 0.0476 |
| 300 | 0.6575 | −0.1303 | 42.10% | 0.0296 |
| 400 | 0.5761 | −0.0754 | 24.34% | 0.0197 |
| 500 | 0.6673 | −0.0738 | 18.62% | 0.0120 |

室內取樣點為 (1.975, 1.525, 1.175) m。全場相對變化是兩次速度向量場之差的體積加權 L2 範數，除以前一次速度場的同一範數。風口高度帶每格體積只有一般格的一半，因此權重也減半。

```text
每 100 次迭代的全場相對變化（每格約 2%）
100 → 200  ███████████████████████████████  62.73%
200 → 300  █████████████████████            42.10%
300 → 400  ████████████                     24.34%
400 → 500  █████████                        18.62%
```

風量差已小，但速度場仍在調整。先保持一階迎風與原網格，從最新存檔續算。使用原本已建好的映像檔，執行期間請勿同時啟動 Allrun。Continue 暫時設定 latestTime 和新的上限，結束時還原 controlDict。

```bash
LOCAL_UID=$(id -u) LOCAL_GID=$(id -g) docker compose -f docker/compose.yaml run --rm room bash Continue 1500
python3 scripts/convergence.py
```

1500 是檢查點。暫以連續三個 100 次區間的全場變化低於 1% 作為教學用初篩，同時檢查兩處速度、殘差趨勢和風量平衡。若持續振盪，先追查原因，再決定是否比較離散格式。

### 續算結果｜第 1 至 1500 次

![速度、壓力與紊流初始殘差、全室速度場變化及射流測點](images/01-convergence-1500.svg)

橫軸為穩態迭代次數。前兩圖取每次求解各變數前的初始殘差，縱軸每下降一格代表縮小十倍。後兩圖每 100 次存檔取樣一次。圖中第 500 次是首次求解終點，後續採用相同的一階迎風格式。

| 檢查點 | 全場相對變化 | 射流 Ux（m/s） | 最近 100 次的 p 初始殘差中位數 |
|---:|---:|---:|---:|
| 500 | 18.62% | 0.6673 | 0.01300 |
| 900 | 6.40% | 0.6551 | 0.00409 |
| 1000 | 11.45% | 0.6687 | 0.00536 |
| 1500 | 6.76% | 0.5644 | 0.00356 |

**判讀練習**　若只看第 900 到 1000 次的射流測點，速度只變約 2%。同一區間的全場變化卻達 11.45%，壓力殘差也回升。單一探針可能漏掉其他區域的調整。

最後三個區間的全場變化為 8.55%、7.15%、6.76%，尚未通過連續三段低於 1% 的初篩。第 1500 次送風 576.000、回風 576.009 m³/h，整體流量平衡良好。可先固定所有設定續算至 2500，再比較同一組指標。穩態迭代中的波動本身無法證明真實氣流隨時間振盪。
