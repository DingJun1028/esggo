# ── TPM 滾動視窗節流 ─────────────────────────────────────────────
"""Groq 免費層的每分鐘 token 節流器（配合 env_sanitize 使用）。"""
import os

from env_sanitize import (DEFAULT_TPM_BUDGET, MAX_OUTPUT_TOKENS_ENV,  # noqa: F401
                          TPM_BUDGET_ENV, clamp_max_tokens)

# Groq 免費層以「每分鐘累計 token」計價。單筆請求都在限額內，但 30 個
# 代理人連續呼叫會在同一分鐘加總爆額，因此送請求前先估算 token 並排隊。
CHARS_PER_TOKEN = 1.67  # 1 token ≈ 1.67 字元（中英混排保守值）


def resolve_tpm_budget(env=None):
    """讀取每分鐘 token 預算；未設用預設值，非法值明確失敗。"""
    if env is None:
        env = os.environ
    raw = env.get(TPM_BUDGET_ENV)
    if raw is None or str(raw).strip() == "":
        return DEFAULT_TPM_BUDGET
    try:
        value = int(str(raw).strip())
    except ValueError:
        raise ValueError(f"{TPM_BUDGET_ENV} 需為正整數，收到 {raw!r}") from None
    if value <= 0:
        raise ValueError(f"{TPM_BUDGET_ENV} 需為正整數，收到 {raw!r}")
    return value


def estimate_tokens(messages, max_tokens=None):
    """粗估單次請求的 token 量（輸入字元數換算 + 輸出上限）。"""
    chars = 0
    for m in messages or []:
        if isinstance(m, str):
            chars += len(m)
            continue
        if not isinstance(m, dict):
            continue
        content = m.get("content")
        if isinstance(content, str):
            chars += len(content)
        elif isinstance(content, list):
            for part in content:
                if isinstance(part, dict):
                    chars += len(str(part.get("text") or ""))
        chars += len(str(m.get("role") or "")) + 8
    return int(chars / CHARS_PER_TOKEN) + int(max_tokens or 0) + 32


class TokenWindowThrottle:
    """滾動視窗節流器：確保 window 秒內送出的 token 總量不超過 budget。

    時鐘與睡眠函式可注入，方便測試（不真的睡）。
    """

    def __init__(self, budget, window=60.0, clock=None, sleeper=None):
        import collections
        import time as _time
        self.budget = int(budget)
        self.window = float(window)
        self._clock = clock or _time.monotonic
        self._sleep = sleeper or _time.sleep
        self._events = collections.deque()

    def _prune(self, now):
        while self._events and now - self._events[0][0] >= self.window:
            self._events.popleft()

    def _used(self):
        return sum(tokens for _, tokens in self._events)

    def wait(self, tokens):
        """必要時睡眠，回傳實際等待秒數。tokens 超過預算時只保證盡量貼近。"""
        tokens = max(1, int(tokens))
        now = self._clock()
        self._prune(now)
        if self._used() + tokens <= self.budget:
            self._events.append((now, tokens))
            return 0.0
        slept = 0.0
        while self._events:
            oldest = self._events[0][0]
            need = max(0.05, self.window - (now - oldest) + 0.05)
            self._sleep(need)
            slept += need
            now = self._clock()
            self._prune(now)
            if self._used() + tokens <= self.budget:
                self._events.append((now, tokens))
                return slept
        self._events.append((now, tokens))
        return slept


class AsyncTokenWindowThrottle(TokenWindowThrottle):
    async def await_slot(self, tokens):
        import asyncio
        tokens = max(1, int(tokens))
        now = self._clock()
        self._prune(now)
        if self._used() + tokens <= self.budget:
            self._events.append((now, tokens))
            return 0.0
        slept = 0.0
        while self._events:
            oldest = self._events[0][0]
            need = max(0.05, self.window - (now - oldest) + 0.05)
            await asyncio.sleep(need)
            slept += need
            now = self._clock()
            self._prune(now)
            if self._used() + tokens <= self.budget:
                self._events.append((now, tokens))
                return slept
        self._events.append((now, tokens))
        return slept


def install_tpm_throttle():
    """在 litellm 呼叫前排隊，讓每分鐘 token 總量落在免費層額度內。"""
    installed = []
    budget = resolve_tpm_budget()
    sync_throttle = TokenWindowThrottle(budget)
    async_throttle = AsyncTokenWindowThrottle(budget)
    try:
        import litellm
        orig_c = getattr(litellm, "completion", None)
        if orig_c is not None and not getattr(orig_c, "_tpm_throttle", False):
            def _wrapped_c(*args, _orig=orig_c, **kwargs):
                kw = clamp_max_tokens(dict(kwargs))
                sync_throttle.wait(estimate_tokens(kw.get("messages"), kw.get("max_tokens")))
                return _orig(*args, **kw)
            _wrapped_c._tpm_throttle = True
            litellm.completion = _wrapped_c
            installed.append("litellm-completion-tpm")

        orig_a = getattr(litellm, "acompletion", None)
        if orig_a is not None and not getattr(orig_a, "_tpm_throttle", False):
            async def _wrapped_a(*args, _orig=orig_a, **kwargs):
                kw = clamp_max_tokens(dict(kwargs))
                await async_throttle.await_slot(estimate_tokens(kw.get("messages"), kw.get("max_tokens")))
                return await _orig(*args, **kw)
            _wrapped_a._tpm_throttle = True
            litellm.acompletion = _wrapped_a
            installed.append("litellm-acompletion-tpm")
    except Exception:
        pass
    return installed, budget