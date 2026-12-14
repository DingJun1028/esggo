# esggo 部署修復提案 2026-12-14

workflow YAML 因 GitHub App 無 Workflows 權限（403），以下 diff 需 DingJun 以網頁編輯器套用；不跳過檢查、不假綠。Actions log 無法由 connector 讀取，Oracle/Cloudflare 精確失敗 step 待 run log 確認。

## 1. deploy-ftg-static.yml（確定缺陷：rsync 缺 ssh 選項）
```diff
-          ssh-private-key: ${{ secrets.SSH_PRIVATE_KEY }}
+          ssh-private-key: ${{ secrets.SSH_PRIVATE_KEY || secrets.VPS_SSH_KEY }}
@@ Sync FTG build to VPS
-          rsync -avz --delete \
+          rsync -avz --delete --exclude='.well-known' \
+            -e "ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=30" \
             "$FTG_SRC/" \
             "${{ secrets.VPS_USER }}@${{ secrets.VPS_HOST }}:$FTG_DST/"
```

## 2. deploy-oracle.yml（倉庫缺陷）
- Deploy direct 兩處移除 `-i ~/.ssh/deploy_key`（ssh-agent 不寫該檔）。
- `ssh-keyscan ... || true` 改失敗即 exit 1 具名錯誤，或 StrictHostKeyChecking=accept-new。
- 健康檢查：WEB 探 universal-translator:8788 而非 esggo-core:3000；break 條件含必敗 FTG:8787 必跑滿 12 輪。改探 core、UT/FTG 降 DEGRADED。
- pm2 kill 前 preflight：`test -x apps/stt/.venv/bin/python3`、`test -d /opt/deer-flow`，缺件先中止勿先殺全站。

## 3. deploy-cloudflare.yml（高機率 token 權限）
- `CLOUDFLARE_API_TOKEN || CF_API_TOKEN` 不回退 DNS token（缺 Workers Edit 會 403 掩蓋真因）。
- Deploy 前 preflight 驗 token 權限（Workers Scripts:Edit + zone Workers Routes:Edit，apex/www routes 為 #1460 首次新增）。
- Verify 擴三域名（web/esggo.co/www），待 Access bypass 擴域後啟用；Access 偵測 grep 改 jq 精確比對。

## 4. crewai-run / PR #1449
- #1449 diff 為空，修正已在 main a17d4f0，建議關閉（superseded）。
- 模型硬編碼 groq/qwen/qwen3.8-27b 倉庫內無佐證；改讀 vars.GROQ_MODEL_NAME，預設 groq/llama-3.3-70b-versatile（倉庫已用），或實跑驗證後定版。

## 待 DingJun（外部/金鑰，只確認名稱與權限，不貼值）
- 失敗 run 連結或失敗 step error 行（Oracle/Cloudflare/crewai 各一）。
- Secrets 存在性：SSH_PRIVATE_KEY、VPS_SSH_KEY、VPS_HOST、VPS_USER、CLOUDFLARE_API_TOKEN（production environment，含 Routes Edit）、GROQ_API_KEY。
- Cloudflare Access app domain 擴 esggo.co/www（Everyone→Skip）。
- Vercel：仍連動 htb-b2b 的專案斷開 Git/刪專案，移除 GitHub Vercel App 對 esggo 的安裝。
- VPS：22 埠、/var/www/ftgtours 權限、apps/stt/.venv、/opt/deer-flow、pm2 list、磁碟。
