#!/usr/bin/env python3
"""
OA-Team 30 萬能蜂群 — CrewAI JSON-first + Flow 入口
對應 soul.md 的「30 Souls Matrix」與「萬有引力協作協定」。

模式 (依 CrewAI Quickstart 推薦):
  - crew.jsonc + agents/*.jsonc (JSON-first)
  - load_crew() 載入 (無需手寫 Agent/Task class)
  - Flow 擁有 state + execution order，crew 在 step 內執行

協作流程 (三步極簡工作流):
  1. 本質提純 (Extract)  → 智庫聖所 (01-06)
  2. 蜂群協同 (Dispatch) → 符文契約(07-12) + 光之羽翼(13-18) + 煉金熵減(19-24)
  3. 5T 驗算 (Verify)    → 5T 驗算小隊 (25-30)

用法:
  python main.py "為 ESG-GO 產出一個 5T 合規的元件骨架"
"""
import os
import sys
from pathlib import Path

# issue #904：secret 值可能含前置 BOM，須在載入 CrewAI/litellm 前清洗，
# 否則 Authorization header 編碼拋 UnicodeEncodeError。
sys.path.insert(0, str(Path(__file__).resolve().parent))
from env_sanitize import (classify_llm_error, credential_report,
                          install_cache_breakpoint_guard,
                          install_output_token_guard, sanitize_credentials)

_changed = sanitize_credentials()
print(f"憑證清洗（#904）：修正={_changed or '無'} 長度={credential_report()} "
      f"模型={os.environ.get('OPENAI_MODEL_NAME', '(未設)')}")

# CrewAI 注入的 cache_breakpoint 會被 Groq 拒收（400 unsupported），
# 在 crew 載入前安裝剝除守衛（no-op 注入 + litellm drop_params/剝除）。
print(f"cache_breakpoint 守衛：{install_cache_breakpoint_guard()}")

# Groq 免費層 TPM 僅 1000，未指定 max_tokens 時以 2048 計必觸 413；
# 在 crew 載入前壓上限（預設 900，可用 OA_MAX_OUTPUT_TOKENS 覆寫）。
_token_guard, _token_cap = install_output_token_guard()
print(f"max_tokens 上限守衛：{_token_guard} cap={_token_cap}")

# TPM 是「每分鐘累計」：單筆合規但加總破表照樣 429，送請求前先排隊。
from env_sanitize_rate import install_tpm_throttle  # noqa: E402
print(f"TPM 節流：{install_tpm_throttle()}")

from crewai.flow import Flow, listen, start
from crewai.project import load_crew
from pydantic import BaseModel


class SwarmState(BaseModel):
    task: str = ""
    result: str = ""


class OATeamFlow(Flow[SwarmState]):
    @start()
    def prepare_task(self, crewai_trigger_payload: dict | None = None):
        if crewai_trigger_payload:
            self.state.task = crewai_trigger_payload.get("task", "ESG-GO 5T 元件骨架")
        else:
            self.state.task = sys.argv[1] if len(sys.argv) > 1 else "為 ESG-GO 產出一個 5T 合規的元件骨架"
        print("🐝 OA-Team 30 萬能蜂群啟動")
        print(f"   任務: {self.state.task}")
        print(f"   靈魂核心: Hermes Agent / Celestial Command")
        print(f"   狀態機: 可自理 / 可協作 / 可演化 / 可溯源 / 不可篡改")

    @listen(prepare_task)
    def run_swarm(self):
        crew, default_inputs = load_crew(Path(__file__).with_name("crew.jsonc"))
        # CrewAI 預設 allow_delegation=True，會替每個代理掛「委派給同事」工具；
        # gpt-oss 系列會吐壞的 tool call JSON（Failed to parse tool call
        # arguments as JSON）。純摘要型 swarm 不需要委派，預設關閉。
        if os.getenv("OA_ALLOW_DELEGATION", "0") != "1":
            for _agent in crew.agents:
                _agent.allow_delegation = False
            print("代理委派：停用（OA_ALLOW_DELEGATION=1 可開回）")
        result = crew.kickoff(inputs={**default_inputs, "task": self.state.task})
        self.state.result = result.raw
        return result


def kickoff():
    try:
        OATeamFlow().kickoff()
    except Exception as exc:
        # annotation 是公開可讀的唯一失敗訊號（log 需登入）；分類不含憑證值
        print(f"::error::crewai-run 失敗分類：{classify_llm_error(exc)}")
        raise


def plot():
    OATeamFlow().plot()


if __name__ == "__main__":
    kickoff()
