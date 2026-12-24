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
