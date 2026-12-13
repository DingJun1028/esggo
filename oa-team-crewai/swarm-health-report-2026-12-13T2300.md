# [swarm-health] OA-Team 30 萬能蜂群 健康檢查報告（2026-12-13 23:00）

**檢查時間**：2026-12-13 23:00 CST（UTC+08:00）
**檢查範圍**：(1) Hermes proxy 埠 8645 是否監聽；(2) `crew.jsonc` 結構是否為 30 agents / 5 tasks；(3) 繁體中文狀態報告與交付
**檢查環境**：Windows 本機（主機 DINGJUN）；Hermes gateway 程序 PID 37696 持續監聽 `127.0.0.1:8642` 與 `0.0.0.0/[::]:8644`（netstat 確認）
**總體結論**：**部分異常** — 2 項必要檢查中 1 項通過、1 項未通過。`crew.jsonc` 結構完整（30/5）且 SHA-256 與 17:00–21:00 完全相同；8645 沒有 listener，屬自 2026-10-10 起的持續歷史遺留，不是本次新故障。8642/8644 為實際運行中的 Hermes 埠（gateway / webhook），`/health` 均 HTTP 200。

## 一、結論摘要

| # | 檢查項目 | 預期 | 結果 | 關鍵證據 |
|---|---|---|---|---|
| 1 | Hermes proxy 埠 8645 監聽 | `127.0.0.1:8645` 應有 listener | ❌ **未通過** | socket `connect_ex = 10061`（WinError 10061，測量約 2.05 秒）；HTTP `000`；`netstat` 無 8645 記錄 |
| 2 | `crew.jsonc` 結構 | `agents` 30、`tasks` 5、MECE 5×6、5T gate | ✅ **通過** | 30 個唯一 agent、5 個 task、SHA-256 `097a9906…3fe64b3a6573`（與 17:00–21:00 相同）、46 行、1926 bytes |
| 3 | 輔助：Hermes 運行時埠 | 8642 gateway / 8644 webhook 運行 | ✅ **運行** | 兩者 `/health` HTTP 200；PID 37696（netstat） |
| 4 | 輔助：`agents/` 實體檔案 | 30 個 agent jsonc | ✅ **30 個** | `sage_01–06`、`rune_07–12`、`wing_13–18`、`forge_19–24`、`verify_25–30` 各 6 個 |

**與 21:00 報告的差異**：21:00 記錄 8645 為立即拒絕（10061）；本次 23:00 仍為 10061（但 socket 測量耗時約 2.05 秒，為 Windows TCP 堆疊對 RST 的回應延遲，不代表服務回應）。**8645 仍沒有 listener**。`crew.jsonc` 檔案未被修改，SHA-256 完全一致。

## 二、8645 埠檢查

### 預期
Hermes proxy 應於 `127.0.0.1:8645` 監聽。

### 實測
- `netstat -ano`：`127.0.0.1:8642 LISTENING PID 37696`、`0.0.0.0:8644` 與 `[::]:8644 LISTENING PID 37696`；**無 8645 記錄**。
- Python `socket.connect_ex(('127.0.0.1', 8645), timeout=3)` → **10061**（WinError 10061，立即拒絕；測量耗時約 2.05 秒）。
- `curl http://127.0.0.1:8645/health` → `000`；`Failed to connect to 127.0.0.1:8645 after 1 ms: Could not connect to server`。
- `http://127.0.0.1:8642/health` → HTTP 200，`{"status": "ok", "platform": "hermes-agent", "version": "1.0.3"}`
- `http://127.0.0.1:8644/health` → HTTP 200，`{"status": "ok", "platform": "webhook"}`

### 歷史趨勢
| 時間 | 8645 行為 | 錯誤碼 |
|---|---|---|
| 2026-10-10 14:19 | CLOSED（首次記錄） | 无 listener |
| 2026-12-13 17:00 | TCP 逾時 | `10035`（約 2 秒） |
| 2026-12-13 18:03 | 立即拒絕 | `10061` |
| 2026-12-13 20:00 | TCP 逾時 | `10035`（約 2.004 秒） |
| 2026-12-13 21:00 | 立即拒絕 | `10061` |
| 2026-12-13 23:00 | 立即拒絕（測量 2.05 秒） | `10061` |

### 判讀
8645 自 2026-10-10 起即沒有 listener（本日 17:00、18:03、20:00、21:00、23:00 均未通過）。17:00/20:00 的逾時與 18:03/21:00/23:00 的拒絕是 TCP stack 依連線狀態的不同回應方式，不代表服務出現或消失。8642（gateway）/8644（webhook）才是可回應的 Hermes 運行時埠，且 `/health` 均回 200。

**本次未修改設定、未重啟 Hermes**，以避免影響運行中服務；8645 若為外部依賴的必要入口，需另行確認 proxy 設定與啟動指令後再啟動。

## 三、`crew.jsonc` 結構檢查

- 路徑：`/c/Users/dingj/esggo/oa-team-crewai/crew.jsonc`（`healthcheck_swarm.sh` 預期路徑；為 esggo 倉庫追蹤檔，55 個 tracked 檔）
- 大小：1926 bytes；46 行
- SHA-256：`097a99068d88a121be33d0e68936cc4473ec45fd9f7b1e85cd963fe64b3a6573`（與 17:00、18:03、20:00、21:00 完全相同，無未預期修改）
- 解析：移除 `//` 與 `/* */` 註釋後以 JSON 解析成功
- `agents`：30 個，唯一值 30（無重複）
- `tasks`：5 個；每個 task 唯一，對應 distinct agent
- MECE：5 組 × 6 代理（`sage_01`–`sage_06`、`rune_07`–`rune_12`、`wing_13`–`wing_18`、`forge_19`–`forge_24`、`verify_25`–`verify_30`）
- 5T gate：**PASS**
- `agents/` 目錄：30 個 `.jsonc`（與 crew.jsonc 30 個 agent 完全對應）

task → agent 映射：

| task | agent |
|---|---|
| `extract_essence` | `sage_01` |
| `forge_contract` | `rune_07` |
| `dispatch_swarm` | `wing_13` |
| `entropy_forge` | `forge_19` |
| `verify_5t` | `verify_25` |

註：`/c/Users/dingj/oa-team-crewai/`（舊根目錄）沒有 `crew.jsonc`；正式檔位於 `esggo` 倉庫的 `oa-team-crewai/` 子目錄。`/c/Users/dingj/oa-team-crewai/` 內的舊健康報告不作為本次權威依據。

## 四、5T 對應與風險

| 5T | 本報告的實作 | 驗證 |
|---|---|---|
| Traceable | 檔案路徑、SHA-256、檢查時間、command/output 記載 | 皆可重現 |
| Trackable | `swarm_health.log` 追加本次三行（8645 CLOSED、crew 30/5、報告落檔）；PID 37696 與埠對應 | 紀錄可追蹤 |
| Tangible | 繁中 Markdown 報告 + 日誌（可感知交付物） | 檔案已落檔 |
| Transparent | 未通過項、歷史差異、限制均公開；不以「全部正常」掩蓋 | 本文明示 |
| Trustworthy | 未重啟/未修改服務；hash 一致；不以模型自述當事實 | 命令輸出為據 |

- **風險等級**：中（若 8645 是必要的外部入口）；低（若 8645 僅為歷史遺留監控目標）。8642/8644 運行正常，蜂群契約（30/5）完整，可執行。
- **已知限制**：8645 沒有 listener，proxy 功能本身無法驗證；`/health` 200 僅表示服務回應，不代表全部 API/依賴正常；本次未包含 VPS（161.118.248.180）檢查，僅以本機檢查為主；未重啟任何服務。

## 五、下次檢查建議

1. 保留 8645 監聽檢查，但明確區分「no listener」「refused（10061）」與「timeout（10035）」；本次記錄 10061（測量 2.05 秒）。
2. 若 8645 為必要入口，先確認 proxy 設定與啟動指令，啟動前備份當前 port/process 狀態；若僅為歷史遺留，建議將監控目標更新為 8642/8644，避免每日誤報。
3. 保留 8642/8644 `/health` 200 探測與 PID 37696 比對，確認運行時未被替換。
4. 下次檢查再記錄 8420 狀態（上次 21:00 記錄為無 listener），但以 8645 與 `crew.jsonc` 為必要項。

## 六、證據清單

- `netstat -ano`：8642 LISTENING（127.0.0.1，PID 37696）、8644 LISTENING（0.0.0.0 與 `[::]`，PID 37696）；**無 8645 記錄**
- socket 連線結果：`8642=0`、`8644=0`、`8645=10061`
- `/health` 200 身分：8642 `hermes-agent 1.0.3`；8644 `webhook`
- `crew.jsonc`：30 agents / 5 tasks / 46 行 / 1926 bytes / SHA-256 `097a99068d88a121be33d0e68936cc4473ec45fd9f7b1e85cd963fe64b3a6573`
- `agents/`：30 個 `.jsonc` 檔案
- `swarm_health.log`：追加 23:00 三行（8645 CLOSED、crew 30/5、報告落檔）
- 交付：`/c/Users/dingj/esggo/oa-team-crewai/swarm-health-report-2026-12-13T2300.md`

## 七、交付

- 繁中報告：`oa-team-crewai/swarm-health-report-2026-12-13T2300.md`
- 日誌：`oa-team-crewai/swarm_health.log` 追加 `[2026-12-13 23:00 CST] [swarm-health]` 三行
- Git：branch `swarm-health-push`，commit 消息 `swarm-health: 2026-12-13 23:00 OA-Team 30 健康檢查報告（[swarm-health]）`
- Push：`origin`（`https://github.com/DingJun1028/esggo.git`）
- Commit hash：提交後由 `git log -1 --format=%H` 取得（本報告所屬 commit）
