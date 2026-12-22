# 13 二階速度對流

執行 `uv run python scripts/model/second_order.py`。本次使用暫時性使用者服務 airflow-second-order，透過 15° 案例的監控檔案鎖等待一階批次完成。基準必須已收斂或達步數上限。首次建立才執行，既有目錄不覆寫。中斷後先檢查各組的 monitor.log 和 report/history.json。

依序比較 H1 側吹 0°、H2 側吹 15°、H3 天花 45°。三組皆為關門、85:15，各自從對應一階末次存檔複製，保留網格、探針、四分區、鬆弛、線性求解容差與邊界。只將 div(phi,U) 從 Gauss upwind 改為 Gauss linearUpwind grad(U)。k 與 epsilon 保留一階。每組最多追加 1,000 步，每 100 步評估，追加 500 步後開始計入連續三次通過的條件。報告首列是重啟基準。

同角度比較中心線速度、射流衰減、窗邊下沉、座位風速與壓差，並檢查殘差、逆流、紊流限幅和耗時。基準未收斂時，差異也可能來自繼續迭代。側吹和天花風口位置不同，跨風口比較不能只歸因於角度。

[OpenFOAM 13 離散格式](https://doc.cfd.direct/openfoam/user-guide-v13/fvschemes)指出 linearUpwind 無界。若發生局部超調，另測梯度限制。先檢查風口網格敏感度、壁面 y+ 和回風邊界，再決定是否測試更高階格式。
