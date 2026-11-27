"""Probe what the configured free model actually supports, then write docs/llm-capabilities.md.

Usage (key comes from the environment, never from argv):
    TOKENROUTER_API_KEY=... python -m scripts.probe_llm

Optional: TOKENROUTER_BASE_URL, TOKENROUTER_MODEL. Phase 3 reads the result file to choose
between native structured output / tool calls and JSON-text + Pydantic validation.
"""

import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx
from pydantic import BaseModel

BASE_URL = os.environ.get("TOKENROUTER_BASE_URL", "https://api.tokenrouter.com/v1").rstrip("/")
MODEL = os.environ.get("TOKENROUTER_MODEL", "deepseek/deepseek-v4.1-flash-1017-free")
OUT = Path(__file__).resolve().parents[2] / "docs" / "llm-capabilities.md"
TIMEOUT = 60.0


class Verdict(BaseModel):
    answer: str
    confident: bool


def _chat(client: httpx.Client, headers: dict, **extra) -> dict:
    body = {"model": MODEL, "max_tokens": 200, **extra}
    r = client.post(f"{BASE_URL}/chat/completions", headers=headers, json=body)
    r.raise_for_status()
    return r.json()


def check_models(client, headers) -> tuple[bool, str]:
    r = client.get(f"{BASE_URL}/models", headers=headers)
    r.raise_for_status()
    ids = [m.get("id") for m in r.json().get("data", [])]
    return MODEL in ids, f"{len(ids)} models listed; configured id {'present' if MODEL in ids else 'MISSING'}"


def check_plain(client, headers) -> tuple[bool, str]:
    data = _chat(client, headers, messages=[{"role": "user", "content": "Reply with the word: pong"}])
    text = (data["choices"][0]["message"].get("content") or "").strip()
    return bool(text), f"reply: {text[:60]!r}"


def check_json_mode(client, headers) -> tuple[bool, str]:
    data = _chat(
        client,
        headers,
        messages=[{"role": "user", "content": 'Return JSON {"answer": "yes", "confident": true}'}],
        response_format={"type": "json_object"},
    )
    parsed = json.loads(data["choices"][0]["message"]["content"])
    return isinstance(parsed, dict), f"parsed keys: {sorted(parsed)}"


def check_tools(client, headers) -> tuple[bool, str]:
    tools = [{
        "type": "function",
        "function": {
            "name": "get_hint_level",
            "description": "Return the hint level requested by the user.",
            "parameters": {
                "type": "object",
                "properties": {"level": {"type": "integer"}},
                "required": ["level"],
            },
        },
    }]
    data = _chat(
        client, headers,
        messages=[{"role": "user", "content": "I want hint number 2. Use the tool."}],
        tools=tools, tool_choice="auto",
    )
    calls = data["choices"][0]["message"].get("tool_calls") or []
    return bool(calls), f"{len(calls)} tool call(s) returned"


def check_structured() -> tuple[bool, str]:
    from langchain_openai import ChatOpenAI
    from pydantic import SecretStr

    llm = ChatOpenAI(base_url=BASE_URL, api_key=SecretStr(os.environ["TOKENROUTER_API_KEY"]),
                     model=MODEL, timeout=TIMEOUT, max_retries=0)
    out = llm.with_structured_output(Verdict).invoke("Is water wet? Answer briefly.")
    return isinstance(out, Verdict), f"returned {type(out).__name__}"


def main() -> int:
    key = os.environ.get("TOKENROUTER_API_KEY")
    if not key:
        print("Set TOKENROUTER_API_KEY in the environment.", file=sys.stderr)
        return 2
    headers = {"Authorization": f"Bearer {key}"}
    results: list[tuple[str, bool, str]] = []
    with httpx.Client(timeout=TIMEOUT, follow_redirects=False) as client:
        checks = [
            ("model listed in /models", lambda: check_models(client, headers)),
            ("plain completion", lambda: check_plain(client, headers)),
            ("JSON mode (response_format)", lambda: check_json_mode(client, headers)),
            ("native tool calling", lambda: check_tools(client, headers)),
            ("with_structured_output (LangChain)", check_structured),
        ]
        for name, fn in checks:
            try:
                ok, detail = fn()
            except httpx.HTTPStatusError as exc:
                ok, detail = False, f"HTTP {exc.response.status_code}"
            except Exception as exc:  # noqa: BLE001 - report category only, never the message
                ok, detail = False, type(exc).__name__
            results.append((name, ok, detail))
            print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# LLM capabilities (probe result)",
        "",
        f"- Probed: {datetime.now(UTC).isoformat(timespec='seconds')}",
        f"- Endpoint: `{BASE_URL}`",
        f"- Model: `{MODEL}`",
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
        *[f"| {n} | {'PASS' if ok else 'FAIL'} | {d} |" for n, ok, d in results],
        "",
        "Phase 3 rule: use a native feature only if it PASSED; otherwise use JSON text + Pydantic "
        "validation with one retry.",
        "",
    ]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
