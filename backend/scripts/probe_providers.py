"""Probe the two providers with the real Yani prompt: latency, token usage, JSON validity.

Keys come from the environment (never argv): TOKENROUTER_API_KEY, GROQ_API_KEY.
Optional: <PROVIDER>_MODEL and <PROVIDER>_BASE_URL.  Usage: python -m scripts.probe_providers [provider ...]
Writes docs/provider-probe.md (no keys, no message contents beyond the probe prompts).
"""

import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx
from pydantic import BaseModel, ConfigDict, ValidationError

from app.proteus import content
from app.proteus.schemas import Gruffness

DEFAULTS = {
    "tokenrouter": ("https://api.tokenrouter.com/v1", "deepseek/deepseek-v4.1-flash-1017-free"),
    "groq": ("https://api.groq.com/openai/v1", "llama-3.3-70b-versatile"),
}
PROBES = [
    "How did they build train, validation and test?",
    "The model memorized the training data and cannot generalize to unfamiliar proteins.",
]
OUT = Path(__file__).resolve().parents[2] / "docs" / "provider-probe.md"


class ProbeTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reply: str
    topics: list[str]
    pass_: dict | None = None
    close: str
    quality: str
    threat: str

    @classmethod
    def parse(cls, text: str) -> "ProbeTurn":
        data = json.loads(text.strip().removeprefix("```json").removesuffix("```").strip())
        if "pass" in data:
            data["pass_"] = data.pop("pass")
        return cls.model_validate(data)


def probe(name: str, key: str) -> list[dict]:
    base, model = DEFAULTS[name]
    base = os.environ.get(f"{name.upper()}_BASE_URL", base).rstrip("/")
    model = os.environ.get(f"{name.upper()}_MODEL", model)
    system = content.assemble_yani_prompt(Gruffness.medium, canary="KX-7Q2M")
    rows = []
    with httpx.Client(timeout=90, follow_redirects=False) as client:
        for text in PROBES:
            body = {"model": model, "max_tokens": 800,
                    "messages": [{"role": "system", "content": system},
                                 {"role": "user", "content": f"STATE: respect=1; revealed=[]; solved=[]\n<player>{text}</player>"}],
                    "response_format": {"type": "json_object"}}
            started = time.monotonic()
            try:
                r = client.post(f"{base}/chat/completions", headers={"Authorization": f"Bearer {key}"}, json=body)
                if r.status_code == 400:  # provider rejects json mode: retry plain
                    body.pop("response_format")
                    r = client.post(f"{base}/chat/completions", headers={"Authorization": f"Bearer {key}"}, json=body)
                elapsed = time.monotonic() - started
                r.raise_for_status()
                data = r.json()
                usage = data.get("usage", {})
                details = usage.get("completion_tokens_details") or {}
                try:
                    turn = ProbeTurn.parse(data["choices"][0]["message"]["content"] or "")
                    valid, words = True, len(turn.reply.split())
                except (ValueError, ValidationError):
                    valid, words = False, 0
                rows.append({"provider": name, "model": model, "latency_s": round(elapsed, 1), "prompt": usage.get("prompt_tokens"),
                             "completion": usage.get("completion_tokens"), "reasoning": details.get("reasoning_tokens"),
                             "valid_json": valid, "reply_words": words})
            except httpx.HTTPError as exc:
                rows.append({"provider": name, "model": model, "error": type(exc).__name__})
    return rows


def main() -> int:
    names = sys.argv[1:] or list(DEFAULTS)
    results: list[dict] = []
    for name in names:
        key = os.environ.get(f"{name.upper()}_API_KEY")
        if not key:
            print(f"skip {name}: {name.upper()}_API_KEY not set")
            continue
        results += probe(name, key)
    for row in results:
        print(row)
    if results:
        lines = ["# Provider probe", "", f"Run: {datetime.now(UTC).isoformat(timespec='seconds')}", "",
                 "| Provider | Model | Latency s | Prompt tok | Completion tok | Reasoning tok | Valid JSON | Reply words |", "|---|---|---|---|---|---|---|---|"]
        for r in results:
            if "error" in r:
                lines.append(f"| {r['provider']} | {r['model']} | error: {r['error']} | | | | | |")
            else:
                lines.append(f"| {r['provider']} | {r['model']} | {r['latency_s']} | {r['prompt']} | {r['completion']} | {r['reasoning']} | {r['valid_json']} | {r['reply_words']} |")
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
