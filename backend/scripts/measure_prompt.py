"""Measure the PROTEUS prompt budget (plan 5.11/5.12).  Usage: python -m scripts.measure_prompt"""

from app.proteus import content
from app.proteus.schemas import Gruffness
from app.proteus.tokens import count_tokens

HISTORY_TOKENS = 340  # last 6 messages plus a state line (estimate from the plan)
MESSAGE_TOKENS = 60
OUTPUT_TOKENS = {"non-reasoning": 100, "reasoning (capped)": 500}
CALLS = 13 * 30
OVERHEAD = 1.15


def main() -> None:
    print("Assembled Yani prompt (tokens, cl100k approximation)")
    for g in Gruffness:
        print(f"  {g.value:<7} {count_tokens(content.assemble_yani_prompt(g, canary='KX-7Q2M'))}")
    parts = {
        "persona/rules": count_tokens(content.assemble_yani_prompt(Gruffness.medium, canary="K"))
        - count_tokens("\n".join(n.facts for n in content.load_notes()))
        - count_tokens("\n".join(lv.criteria for lv in content.load_levels()))
        - count_tokens(content._text("clarifications.md"))
        - count_tokens(content._text("glossary.md")),
        "notes": count_tokens("\n".join(n.facts for n in content.load_notes())),
        "level criteria": count_tokens("\n".join(lv.criteria for lv in content.load_levels())),
        "clarifications": count_tokens(content._text("clarifications.md")),
        "glossary": count_tokens(content._text("glossary.md")),
    }
    print("Breakdown (approx.):", ", ".join(f"{k} {v}" for k, v in parts.items()))
    system = count_tokens(content.assemble_yani_prompt(Gruffness.medium, canary="KX-7Q2M"))
    per_call_in = system + HISTORY_TOKENS + MESSAGE_TOKENS
    print(f"\nInput per call: {per_call_in}")
    for label, out in OUTPUT_TOKENS.items():
        print(f"Event ({CALLS} calls, +15%): input {per_call_in * CALLS * OVERHEAD / 1e6:.2f}M, "
              f"output {out * CALLS * OVERHEAD / 1e6:.2f}M  [{label}]")


if __name__ == "__main__":
    main()
