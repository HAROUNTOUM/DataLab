# LLM capabilities (probe result)

- Probed: 2026-11-26T18:40:11+00:00
- Endpoint: `https://api.tokenrouter.com/v1`
- Model: `deepseek/deepseek-v4.1-flash-1017-free`

| Check | Result | Detail |
|---|---|---|
| model listed in /models | PASS | 1 models listed; configured id present |
| plain completion | PASS | reply: 'pong' |
| JSON mode (response_format) | PASS | parsed keys: ['answer', 'confident'] |
| native tool calling | PASS | 1 tool call(s) returned |
| with_structured_output (LangChain) | PASS | returned Verdict |

Phase 3 rule: use a native feature only if it PASSED; otherwise use JSON text + Pydantic validation with one retry.
