# [swarm-health] OA-Team 30 萬能蜂群 健康檢查報告

- **檢查時間**：2026-12-13 17:00 CST（UTC+08:00）
- **檢查模式**：Cron 週期性健康檢查
- **報告語言**：繁體中文
- **檢查範圍**：Hermes proxy port 8645；`crew.jsonc` 結構（30 agents / 5 tasks）
- **儲存庫**：`C:\Users\dingj\esggo\oa-team-crewai`（branch `swarm-health-push`）

## 總結

| 檢查項目 | 結果 | 主要依據 |
|---|---|---|
| 1. Hermes proxy 8645 是否監聽 | ❌ **未通過** | 無 listener；TCP 連線逾時；HTTP 000 |
| 2. `crew.jsonc` 30 agents / 5 tasks | ✅ **通過** | `verify_health.py`：agents=30、tasks=5 |
| 3. 輔助：Hermes 運行時埠 8642/8644 | ✅ 運行 | PID 37696 監聽；HTTP root 404（服務回應） |

**總體狀態：部分異常（1 項通過 / 1 項未通過）。** 8645 未監聽屬持續情狀（歷史紀錄自 2026-10-10 起），非本次新故障；`crew.jsonc` 結構完整，蜂群契約可執行。

---

## 1. Hermes proxy 端口檢查

**預期**：Hermes proxy 於 `127.0.0.1:8645` 監聽。

**實測**：

- `netstat -ano`：8642 LISTENING（127.0.0.1，PID 37696）、8644 LISTENING（0.0.0.0 與 `[::]`，PID 37696）；**無 8645 記錄**。
- Python `socket` 連線 `127.0.0.1:8645` → `TimeoutError`（連線逾時，非立即 refusal；可能被防火牆丟包）。
- `curl -m 3 http://127.0.0.1:8645/` → HTTP `000`（無回應）。
- 8642/8644 同樣 HTTP root 回 `404`，表示 port 已由服務回應（404 代表服務在線，不等於所有 API 正常）。

**實際 Hermes 運行時**：

- PID 37696，`ProcessName: python`，路徑：`...\HermesAgent_2026.8299.1770.0_x64__sznbd6dv1j3v4\app\resource\agent-payload\tools\python-3.14.9+20261021-win32-x64\python.exe`
- 啟動時間：2026-12-13 04:45:17
- 8642（127.0.0.1）與 8644（0.0.0.0 / `[::]`）均由此 process 監聽。

**結論**：8645 目前不是實際服務埠；8642/8644 是可回應的 Hermes 運行時埠。8645 未監聸屬異常/設定不一致，但非蜂群結構異常。因連線逾時而非 refusal，需留意防火牆或 port 釋放狀態。

**延續性**：歷史紀錄顯示 8645 自 2026-10-10 起即未監聽（曾出現 connection refused，後為 timeout）。本次未修改設定，未嘗試重啟 Hermes，以避免影響運行中服務。

**建議**：

1. 若 8645 是外部依賴的必要入口，先確認 proxy 設定與啟動指令，再啟動；啟動前建議備份當前 port 與 process 狀態。
2. 若 8642/8644 為既定 gateway，建議更新監控目標，並將「8645 未監聽」標示為歷史遺留期望，避免每日誤報。
3. 下次檢查明確區分「no listener」與「timeout」，並記錄 PID/埠對應。

---

## 2. `crew.jsonc` 結構檢查

**檔案**：`C:\Users\dingj\esggo\oa-team-crewai\crew.jsonc`（46 行，1,926 bytes）

**SHA-256**：`097a99068d88a121be33d0e68936cc4473ec45fd9f7b1e85cd963fe64b3a6573`

**解析**：移除 JSONC 註釋後通過 JSON 解析；top-level keys 為 `name`、`agents`、`tasks`、`process`、`verbose`。

| 項目 | 預期 | 實際 | 狀態 |
|---|---|---|---|
| 名稱 | `oa_team_30_swarm` | `oa_team_30_swarm` | ✅ |
| 代理數 | 30 | **30** | ✅ |
| 任務數 | 5 | **5** | ✅ |
| 流程 | sequential | `sequential` | ✅ |
| verbose | true | `true` | ✅ |

**代理分布（5 陣列 × 6）**：

- 策略組 `sage_01` ~ `sage_06`（6）
- 技術組 `rune_07` ~ `rune_12`（6）
- 創意組 `wing_13` ~ `wing_18`（6）
- 營銷組 `forge_19` ~ `forge_24`（6）
- 守衛組 `verify_25` ~ `verify_30`（6）

**任務對應**：

1. `extract_essence` → `sage_01`
2. `forge_contract` → `rune_07`
3. `dispatch_swarm` → `wing_13`
4. `entropy_forge` → `forge_19`
5. `verify_5t` → `verify_25`

**5T gate**：`PASS`（結構完整、MECE 5×6、task→agent 映射完整、無重複代理）。

---

## 3. 總評、風險與 5T 對應

- **風險等級**：中（若 8645 是必要外部入口；若僅歷史遺留期望，風險低）。
- **Traceable**：檔案路徑、SHA-256、PID、port 與檢查時間皆記錄。
- **Trackable**：`swarm_health.log` 追加本次 3 行紀錄；可追溯至 Cron 執行。
- **Tangible**：以 `netstat`、`socket`、`curl`、`verify_health.py` 實測輸出為證。
- **Transparent**：本報告公開，包含未通過項目與可能原因，不以「全部正常」掩蓋。
- **Trustworthy**：結構驗證由既定 script 執行；未以推測替代實測；未重啟或修改服務設定。

**已知限制**：8645 沒有 listener，無法驗證 proxy 功能本身；8642/8644 的 HTTP 404 只表示服務回應，不代表全部 API/依賴正常。

**下次檢查建議**：保留 8645 監聽檢查，並新增「listener 存在但連線逾時」的差別式判別；8642/8644 增加 `/health` 級別探測（如可用）。

---

## 證據

- `netstat -ano`：8642/8644 LISTENING（PID 37696），無 8645。
- Python socket：8645 `TimeoutError`；8642/8644 可連線。
- `curl`：8642/8644 root `404`；8645 `000`。
- `python3 verify_health.py`：agents count 30、tasks count 5、task 清單完整。
- `sha256sum oa-team-crewai/crew.jsonc`：`097a99068d88a121be33d0e68936cc4473ec45fd9f7b1e85cd963fe64b3a6573`。

**交付**：本報告與 `swarm_health.log` 追加，提交至 branch `swarm-health-push` 並推送至 `origin`。
