"""Deterministic NEXUS-voice replies for flows that must never depend on the LLM."""

from app.chat.content import HINTS_PER_LEVEL
from app.services.flag_service import SubmissionResult

EXHAUSTED_HINTS = (
    "No further hints remain for this level, investigator. Return to the evidence: write down your "
    "hypothesis and decide what observation would prove it wrong."
)


def hint_reply(number: int, text: str) -> str:
    return f"Hint {number}/{HINTS_PER_LEVEL}. {text}"


def progress_reply(
    *, score: int, max_score: int, captured_titles: list[str], current_title: str, status: str
) -> str:
    done = "; ".join(captured_titles) if captured_titles else "none yet"
    lines = [
        f"Status report: {score} of {max_score} points.",
        f"Levels cleared ({len(captured_titles)}): {done}.",
    ]
    if status == "completed":
        lines.append("Every level is complete. The audit is accepted.")
    elif status == "final_audit_available":
        lines.append("All nine vulnerabilities are captured. The final audit is open.")
    else:
        lines.append(f"Current investigation: {current_title}.")
    return "\n".join(lines)


def flag_reply(
    result: SubmissionResult, *, recap: str, next_title: str | None, final_audit_open: bool
) -> str:
    if result.status == "correct":
        parts = [f"Flag verified by the backend. +{result.points_awarded} points, {result.total_score} in total."]
        if recap:
            parts.append(f"What you uncovered: {recap}")
        if final_audit_open:
            parts.append("All nine vulnerabilities are captured. The final audit is now open.")
        elif next_title:
            parts.append(f"Next investigation: {next_title}. Say 'start' when you are ready.")
        return "\n".join(parts)
    if result.status == "already_captured":
        return "That flag is already captured. No further points; the evidence stands."
    if result.status == "locked":
        return "That investigation is not open yet. Clear the current one first."
    return "That flag does not validate. Trust the evidence, not the accuracy score."
