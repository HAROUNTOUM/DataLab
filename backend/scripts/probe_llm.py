"""Check the internal model from the command line (reads backend/.env or the environment).

    python -m scripts.probe_llm

Sends one tiny call, then one real Yani turn, and prints status, latency, tokens and whether the answer is valid
JSON. Prints a category only, never the key or the server's text."""

import time

from app.config import get_settings
from app.proteus import content
from app.proteus.llm import AllProvidersFailed, call_model, check_model
from app.proteus.schemas import Gruffness
from app.proteus.turn import build_messages, parse_turn


def main() -> int:
    settings = get_settings()
    if not settings.llm_configured:
        print("Not configured: set LLM_BASE_URL and LLM_MODEL in backend/.env (see .env.example).")
        return 1
    print(f"endpoint {settings.llm_base_url}{settings.llm_chat_path}  model {settings.llm_model}  key {'set' if settings.llm_api_key else 'none'}")
    ping = check_model(settings)
    print(f"ping: ok={ping.ok} category={ping.category} latency={ping.latency_ms} ms")
    if not ping.ok:
        return 1
    messages = build_messages(content.assemble_yani_prompt(Gruffness.medium, canary="KX-PROBE"), [],
                              "STATE: respect=1; revealed=[]; solved=[]", "Yani, what is the goal of the project?")
    t0 = time.monotonic()
    try:
        res = call_model(messages, settings, accept=lambda t: parse_turn(t) is not None)
    except AllProvidersFailed as exc:
        print("yani turn: failed", [a.category for a in exc.attempts])
        return 1
    a = res.attempts[-1]
    print(f"yani turn: ok latency={round(time.monotonic() - t0, 1)} s prompt={a.prompt_tokens} completion={a.completion_tokens} valid_json=True")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
