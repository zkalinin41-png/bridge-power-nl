"""Model clients.

Demo and evals use the scripted client, which only chooses the next tool. It
does not invent kilowatts. A live run tries Ollama, then an OpenAI-compatible
endpoint when both OPENAI_BASE_URL and OPENAI_API_KEY are set.
"""

from __future__ import annotations

import json
from typing import Protocol

import httpx
from pydantic import BaseModel, Field

RECORDED_NOTE = (
    "Indicative only. This note does not add figures. Use the table and the spec sheet. "
    "Congestion data: https://github.com/zkalinin41-png/netcongestie-nl"
)

SYSTEM_PROMPT = """You orchestrate tools for an indicative Dutch grid-congestion comparison.
Call the tools. Do not calculate kW, kWh, or months yourself.
When you write the final note:
- say the work is indicative and is not a certification
- cite only URLs that appeared in tool results
- do not state a price, an emissions figure, a permit requirement, or a binding capacity
- do not invent a relief year
Write at most one short paragraph. No hidden reasoning.
"""

PLAN = ("resolve_location", "lookup_congestion", "normalize_load", "size_options")


class ToolCall(BaseModel):
    id: str
    name: str
    arguments: dict[str, object] = Field(default_factory=dict)


class Turn(BaseModel):
    content: str = ""
    calls: list[ToolCall] = Field(default_factory=list)


class Model(Protocol):
    name: str

    def complete(self, messages: list[dict[str, object]], tools: list[dict[str, object]]) -> Turn:
        """Return the next tool call or a final note."""
        ...


class ScriptedModel:
    """Recorded demo policy: one tool at a time, then a fixed note."""

    name = "scripted-demo"

    def complete(self, messages: list[dict[str, object]], tools: list[dict[str, object]]) -> Turn:
        del tools
        done = sum(1 for message in messages if message.get("role") == "tool")
        if done < len(PLAN):
            return Turn(calls=[ToolCall(id=f"call-{done}", name=PLAN[done])])
        return Turn(content=RECORDED_NOTE)


class ChatModel:
    """OpenAI-compatible chat completions, including Ollama's /v1 endpoint."""

    def __init__(self, name: str, base_url: str, model: str, api_key: str | None) -> None:
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key

    def complete(self, messages: list[dict[str, object]], tools: list[dict[str, object]]) -> Turn:
        headers: dict[str, str] = {"content-type": "application/json"}
        if self.api_key:
            headers["authorization"] = f"Bearer {self.api_key}"
        body = {
            "model": self.model,
            "messages": messages,
            "tools": tools,
            "temperature": 0,
        }
        response = httpx.post(
            f"{self.base_url}/chat/completions",
            headers=headers,
            json=body,
            timeout=120,
        )
        response.raise_for_status()
        payload = response.json()
        message = payload["choices"][0]["message"]
        calls: list[ToolCall] = []
        for index, raw in enumerate(message.get("tool_calls") or []):
            function = raw.get("function") or {}
            arguments = function.get("arguments") or {}
            if isinstance(arguments, str):
                loaded = json.loads(arguments or "{}")
                arguments = loaded if isinstance(loaded, dict) else {}
            calls.append(
                ToolCall(
                    id=str(raw.get("id") or f"call-{index}"),
                    name=str(function.get("name") or ""),
                    arguments=arguments if isinstance(arguments, dict) else {},
                )
            )
        content = message.get("content") or ""
        return Turn(content=content if isinstance(content, str) else "", calls=calls)


def select_model(*, demo: bool, ollama_base_url: str, ollama_model: str) -> tuple[Model, str | None]:
    if demo:
        return ScriptedModel(), None
    ollama = ChatModel("ollama", _v1(ollama_base_url), ollama_model, None)
    if _reachable(ollama.base_url):
        return ollama, None
    import os

    base = os.environ.get("OPENAI_BASE_URL", "").strip()
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    cloud_model = os.environ.get("OPENAI_MODEL", "").strip() or "gpt-4o-mini"
    if base and key:
        return ChatModel("openai-compatible", _v1(base), cloud_model, key), None
    return (
        ScriptedModel(),
        "No local model responded and no OpenAI-compatible fallback is configured. "
        "The recorded template was used.",
    )


def _v1(base_url: str) -> str:
    trimmed = base_url.rstrip("/")
    if trimmed.endswith("/v1"):
        return trimmed
    return trimmed + "/v1"


def _reachable(base_url: str) -> bool:
    try:
        response = httpx.get(base_url.removesuffix("/v1") + "/api/tags", timeout=1.5)
    except httpx.HTTPError:
        return False
    return response.status_code == 200
