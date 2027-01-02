#!/usr/bin/env python3
"""憑證環境變數清洗（issue #904）。

GitHub secret 值曾含前置 U+FEFF BOM（165 字元 = 164 字元金鑰 + BOM），
使 HTTP Authorization header 編碼拋 UnicodeEncodeError，並可能被誤判為
金鑰失效（401）。在載入 CrewAI/litellm 之前，先去除 BOM 與首尾空白；
清洗後仍含非 ASCII 字元時明確報錯（只點名變數，不回顯值）。
"""
import os

CREDENTIAL_ENV_NAMES = (
    "OPENAI_API_KEY",
    "CREWAI_API_KEY",
    "GROQ_API_KEY",
    "FALLBACK_OPENAI_API_KEY",
)

# Groq 免費層對部分模型（如 qwen/qwen3.8-27b）的 TPM 僅 1000，且未指定
# max_tokens 時以 2048 計，必定觸發 413「Request too large」。
# 明確壓上上限，讓請求落在免費層額度內。
MAX_OUTPUT_TOKENS_ENV = "OA_MAX_OUTPUT_TOKENS"
DEFAULT_MAX_OUTPUT_TOKENS = 900

# Groq 免費層 TPM 是「每分鐘累計」：30 代理人 swarm 一次 kickoff 會連續發出
# 十幾個請求，單筆都在限額內、加總卻破 8000。送請求前先做滾動視窗節流。
TPM_BUDGET_ENV = "OA_TPM_BUDGET"
DEFAULT_TPM_BUDGET = 7200


def clean_credential(value: str) -> str:
    """去除 BOM 與首尾空白，不動金鑰本體字元。"""
    return value.replace("\ufeff", "").strip()


def sanitize_credentials(env=None, names=CREDENTIAL_ENV_NAMES):
    """就地清洗 env 中的憑證變數，回傳被修正的變數名稱清單。"""
    if env is None:
        env = os.environ
    changed = []
    for name in names:
        raw = env.get(name)
        if raw is None:
            continue
        cleaned = clean_credential(raw)
        if cleaned and not cleaned.isascii():
            raise ValueError(
                f"{name} 清洗後仍含非 ASCII 字元，請檢查該 secret 值"
                "（不回顯內容）；這是資料層問題，非金鑰失效證據。"
            )
        if cleaned != raw:
            if cleaned:
                env[name] = cleaned
            else:
                del env[name]
            changed.append(name)
    return changed


def credential_report(env=None, names=CREDENTIAL_ENV_NAMES):
    """只回報存在與長度（不回顯值），供 CI log 對照 BOM 清洗前後。"""
    if env is None:
        env = os.environ
    return {name: (len(env[name]) if env.get(name) else 0) for name in names}


def classify_llm_error(exc):
    """把 LLM 呼叫失敗分類為可行動類別；不回顯憑證值。

    crewai-run 的 log 需登入才看得到，annotation 是唯一公開訊號，
    故分類結果會由 main.py 以 ::error:: 寫出，讓下一次 run 可判讀根因。
    """
    text = f"{type(exc).__name__}: {exc}".lower()
    if "unicodeencodeerror" in text or "\\ufeff" in text:
        return "bom-encoding（憑證仍含 BOM/非 ASCII，清洗未生效或新變數未涵蓋）"
    if "401" in text or "invalid api key" in text or "authentication" in text:
        return "auth-401（憑證無效/已撤銷，需輪換該 provider secret）"
    if "request too large" in text or "tokens per minute" in text or "itpm" in text:
        return "token-limit（TPM/ITPM 超額：需壓 max_tokens、縮 prompt 或換 ITPM 較高模型）"
    if "429" in text or "rate limit" in text or "rate_limit" in text:
        return "rate-limit-429（免費層 TPM/RPD 上限，30 代理蜂群易觸發；降並發/換模型/等重置）"
    if "404" in text or "model_not_found" in text or "does not exist" in text:
        return "model-404（模型 id 不存在或已下架，查 provider 模型清單）"
    if "insufficient_quota" in text or "billing" in text:
        return "quota-billing（額度/帳單問題）"
    return f"other（{type(exc).__name__}，需看 run log 細節）"


def strip_cache_breakpoint(messages):
    """回傳移除 cache_breakpoint 的 messages 副本，不改原物件。

    CrewAI 對所有 provider 注入 cache_breakpoint，僅 Anthropic adapter
    會處理；Groq 等嚴格 API 直接 400（'messages.0' property
    'cache_breakpoint' is unsupported）。在送出前剝除即可相容。
    """
    if not isinstance(messages, (list, tuple)):
        return messages
    cleaned = []
    for msg in messages:
        if isinstance(msg, dict) and "cache_breakpoint" in msg:
            msg = {k: v for k, v in msg.items() if k != "cache_breakpoint"}
        cleaned.append(msg)
    return cleaned


def install_cache_breakpoint_guard():
    """停用 CrewAI cache_breakpoint 注入，並在 litellm 送出前剝除。

    雙層防護：① patch crewai.llms.cache.mark_cache_breakpoint 為 no-op
    （含已載入模組中同名參照）；② wrap litellm.completion/acompletion，
    剝除 messages 內的 cache_breakpoint 並啟用 drop_params。
    任一層不存在都不報錯，回傳實際安裝的層清單。
    """
    import sys
    installed = []

    def _noop(msg):
        return msg

    try:
        import crewai.llms.cache as _cache
        _cache.mark_cache_breakpoint = _noop
        installed.append("crewai-cache-noop")
        for mod in list(sys.modules.values()):
            if mod is not None and getattr(mod, "mark_cache_breakpoint", None) is not None:
                try:
                    mod.mark_cache_breakpoint = _noop
                except Exception:
                    pass
    except Exception:
        pass

    try:
        import litellm
        litellm.drop_params = True
        installed.append("litellm-drop-params")
        for name in ("completion", "acompletion"):
            orig = getattr(litellm, name, None)
            if orig is None or getattr(orig, "_cache_breakpoint_guard", False):
                continue
            if name == "completion":
                def _wrapped(*args, _orig=orig, **kwargs):
                    if "messages" in kwargs:
                        kwargs["messages"] = strip_cache_breakpoint(kwargs["messages"])
                    return _orig(*args, **kwargs)
            else:
                async def _wrapped(*args, _orig=orig, **kwargs):
                    if "messages" in kwargs:
                        kwargs["messages"] = strip_cache_breakpoint(kwargs["messages"])
                    return await _orig(*args, **kwargs)
            _wrapped._cache_breakpoint_guard = True
            setattr(litellm, name, _wrapped)
            installed.append(f"litellm-{name}-strip")
    except Exception:
        pass
    return installed


def resolve_max_output_tokens(env=None):
    """讀取輸出上限；未設用預設值，非法值明確失敗（不靜默吞掉）。"""
    if env is None:
        env = os.environ
    raw = env.get(MAX_OUTPUT_TOKENS_ENV)
    if raw is None or str(raw).strip() == "":
        return DEFAULT_MAX_OUTPUT_TOKENS
    try:
        value = int(str(raw).strip())
    except ValueError:
        raise ValueError(f"{MAX_OUTPUT_TOKENS_ENV} 需為正整數，收到 {raw!r}") from None
    if value <= 0:
        raise ValueError(f"{MAX_OUTPUT_TOKENS_ENV} 需為正整數，收到 {raw!r}")
    return value


def clamp_max_tokens(kwargs, cap=None):
    """把 max_tokens 壓到上限：未指定則補上，超過則截平，非法值不動。"""
    if not isinstance(kwargs, dict):
        return kwargs
    if cap is None:
        cap = resolve_max_output_tokens()
    current = kwargs.get("max_tokens")
    if current is None:
        kwargs["max_tokens"] = cap
        return kwargs
    try:
        current_int = int(current)
    except (TypeError, ValueError):
        return kwargs
    if current_int > cap:
        kwargs["max_tokens"] = cap
    return kwargs


def install_output_token_guard():
    """在 litellm 送出前壓住 max_tokens，避免免費層 TPM 413。

    與 install_cache_breakpoint_guard 可並存（各自 flag 不同），
    安裝順序為 cache 先、token 後，外層會呼叫到內層。
    """
    installed = []
    cap = resolve_max_output_tokens()
    try:
        import litellm
        for name in ("completion", "acompletion"):
            orig = getattr(litellm, name, None)
            if orig is None or getattr(orig, "_output_token_guard", False):
                continue
            if name == "completion":
                def _wrapped(*args, _orig=orig, **kwargs):
                    return _orig(*args, **clamp_max_tokens(dict(kwargs), cap))
            else:
                async def _wrapped(*args, _orig=orig, **kwargs):
                    return await _orig(*args, **clamp_max_tokens(dict(kwargs), cap))
            _wrapped._output_token_guard = True
            setattr(litellm, name, _wrapped)
            installed.append(f"litellm-{name}-max-tokens")
    except Exception:
        pass
    return installed, cap
