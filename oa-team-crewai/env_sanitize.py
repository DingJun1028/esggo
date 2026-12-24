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
    if "429" in text or "rate limit" in text or "rate_limit" in text:
        return "rate-limit-429（免費層 TPM/RPD 上限，30 代理蜂群易觸發；降並發/換模型/等重置）"
    if "404" in text or "model_not_found" in text or "does not exist" in text:
        return "model-404（模型 id 不存在或已下架，查 provider 模型清單）"
    if "insufficient_quota" in text or "billing" in text:
        return "quota-billing（額度/帳單問題）"
    return f"other（{type(exc).__name__}，需看 run log 細節）"
