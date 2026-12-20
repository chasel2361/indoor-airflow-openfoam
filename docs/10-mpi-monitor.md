# 10 串接 MPI、流場重建與自動收斂

接續 [09 行程短測](09-mpi.md)，採用 4 個 MPI 行程。收斂規則同 [08 住宅穩態求解](08-convergence.md)。每個案例只能有一個監控程序，程式用案例目錄內的檔案鎖防止重複啟動。

## 執行

使用已準備好的 A-slot 45° 案例，在 repo 根目錄執行。前景執行和背景服務二選一。已在執行的案例只需查看進度。

```bash
case_dir=private/home/model/v3/runs/A-slot-45
uv run python scripts/model/monitor.py "$case_dir" --run --ranks 4
```

指定 `--chunks 1` 可在下一次檢查後暫停。每次重新啟動沿用 history.json，接續前一次完整的檢查點。首次使用 decomposePar 與 Scotch 拆分網格。其後僅在分區數目、各分區最新時間及全域時間一致時續算。分區數改變或區間中斷時，先檢查失敗日誌。

每 100 步執行 reconstructPar，把 U、p、phi、k、epsilon 和 nut 還原成全域編號，再計算體積加權速度變化和門縫流量。18 個探針直接讀取並行求解輸出。依 criteria.json 的 rotate_fields 設定，單次啟動期間保留最近三個新檢查點的全域與分區流場，保留完整文字紀錄。

## 背景服務與狀態

下列啟動指令用於有 systemd 使用者服務和 Docker 的 WSL。先建立專案的 .venv。服務隨目前使用者環境運作，關閉 WSL 或電腦會中斷求解。

```bash
case_dir=private/home/model/v3/runs/A-slot-45
systemd-run --user --unit=airflow-a-slot-45 --working-directory="$PWD" \
  --setenv=PATH=/usr/local/bin:/usr/bin:/bin:/snap/bin \
  --property=StandardOutput=append:"$PWD/$case_dir/monitor.log" \
  --property=StandardError=inherit "$PWD/.venv/bin/python" -u \
  scripts/model/monitor.py "$case_dir" --run --ranks 4
```

查看狀態與當前求解進度：

```bash
case_dir=private/home/model/v3/runs/A-slot-45
systemctl --user status airflow-a-slot-45 --no-pager
tail -n 2 "$case_dir/monitor.log"
tail -n 10 "$(ls -t "$case_dir"/log.foamRun.* | head -1)"
```

第一段重建完成後才產生 report/index.html 與 report/checks.csv。服務結束後看最後一列 status，若有錯誤，另查 failure.json、log.split.*、log.foamRun.* 和 log.reconstruct.*。

## 核對門縫通量

獨立測試副本採兩段各 10 次外迭代，從 0 到 10，再由 10 到 20。測試時將副本的 criteria.json 的 interval 和 system/controlDict 的全場 writeInterval 都設為 10，以 --ranks 4 --chunks 2 求解。兩次檢查均為 WARMUP。全場變化指標由第二次開始計算。

```bash
test_dir=private/home/model/v3/runs/A-slot-45-mpi-test
uv run python scripts/model/check_gap.py "$test_dir" 10
uv run python scripts/model/check_gap.py "$test_dir" 20
```

檢查器以 faceProcAddressing 找出全域門縫截面的正向擁有者，排除分區交界另一側的重複面。104 個面在兩個時刻皆完整。分區加總與重建後的淨流量分別同為 266.50904818 及 269.94575300 m³/h。這些數字只驗證並行資料傳遞，不能用作設計結論。
