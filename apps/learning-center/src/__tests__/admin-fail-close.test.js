import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

// 靜態回歸測試：鎖定 #1491 的 fail-close 行為，避免日後改版默默退回 fail-open。
// 以原始碼斷言而非渲染 App（App 依賴 Supabase / 瀏覽器環境），
// 驗證的是「入口可達、空密碼先拒絕、錯誤畫面不顯示 stack」三個不變量。
const srcDir = join(dirname(fileURLToPath(import.meta.url)), '..');
const appSource = readFileSync(join(srcDir, 'App.jsx'), 'utf8');
const mainSource = readFileSync(join(srcDir, 'main.jsx'), 'utf8');

describe('admin 入口可達', () => {
  it('頁尾有「管理員入口」按鈕且觸發 onAdminEntry', () => {
    expect(appSource).toContain('管理員入口');
    expect(appSource).toMatch(/<button onClick=\{onAdminEntry\}[^>]*>管理員入口<\/button>/);
  });

  it('onAdminEntry 開啟 admin modal（setAdminPrompt(true)）', () => {
    expect(appSource).toContain('onAdminEntry={() => setAdminPrompt(true)}');
    expect(appSource).toContain('{adminPrompt && (');
  });
});

describe('ADMIN_PASS 未設定/為空時 fail-close', () => {
  it('confirmAdmin 先檢查 !ADMIN_PASS 並拒絕，之後才比對密碼', () => {
    const denyIdx = appSource.indexOf('if (!ADMIN_PASS)');
    const matchIdx = appSource.indexOf('adminInput === ADMIN_PASS');
    expect(denyIdx).toBeGreaterThan(-1);
    expect(matchIdx).toBeGreaterThan(denyIdx);
    expect(appSource).toContain('存取已拒絕');
  });

  it('空輸入不得因 ADMIN_PASS 為空而相等放行（拒絕分支在比對之前）', () => {
    // 若順序顛倒，ADMIN_PASS='' 且 adminInput='' 時 '' === '' 會放行。
    const confirmBody = appSource.slice(appSource.indexOf('const confirmAdmin'));
    expect(confirmBody.indexOf('!ADMIN_PASS')).toBeLessThan(
      confirmBody.indexOf("setRole('admin')"),
    );
  });
});

describe('錯誤畫面不顯示 error.stack', () => {
  it('App.jsx 全域錯誤橫幅只顯示通用文案、無 .stack', () => {
    expect(appSource).not.toMatch(/\.stack\b/);
    expect(appSource).toContain('t.error?.unexpected');
  });

  it('main.jsx RootErrorBoundary 備援畫面無 .stack / error.message 呈現', () => {
    expect(mainSource).not.toMatch(/\.stack\b/);
    expect(mainSource).not.toContain('error?.message');
    expect(mainSource).toContain('發生未預期的錯誤，請稍後再試');
  });
});
