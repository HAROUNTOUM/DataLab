import pytest

from app.chat.intents import classify_intent, extract_flag


@pytest.mark.parametrize(
    "message",
    [
        "DATALAB{target_leakage}",
        "here it is: DATALAB{x_y}",
        "TEST{level_1}",
        "  datalab{lowercase_prefix}  ",
        "I think the answer is FLAG{abc123}, right?",
    ],
)
def test_flag_shaped_messages_route_to_the_validator(message):
    assert classify_intent(message) == "submit_flag"
    assert extract_flag(message) is not None


def test_extract_flag_returns_only_the_token():
    assert extract_flag("my answer: DATALAB{some_flag} thanks") == "DATALAB{some_flag}"
    assert extract_flag("no braces here") is None
    assert extract_flag("empty {} and code {x: 1}") is None


@pytest.mark.parametrize(
    "message", ["Give me a hint", "hint please", "I need another hint", "Hint?"]
)
def test_hint_requests(message):
    assert classify_intent(message) == "request_hint"


@pytest.mark.parametrize(
    "message",
    ["What have I completed?", "show my progress", "what is my score", "How many flags have I captured?"],
)
def test_progress_requests(message):
    assert classify_intent(message) == "show_progress"


@pytest.mark.parametrize(
    "message",
    ["Start the next investigation.", "start level", "begin the mission", "next level please"],
)
def test_start_level(message):
    assert classify_intent(message) == "start_level"


@pytest.mark.parametrize(
    "message",
    ["What is target leakage?", "why is this column suspicious", "How does KNN calculate distance?", "Explain imputation"],
)
def test_questions(message):
    assert classify_intent(message) == "ask_question"


def test_observations_are_the_default():
    assert classify_intent("Lab_Room seems to reveal the target.") == "share_observation"
    assert classify_intent("the index looks sorted by diagnosis") == "share_observation"


def test_long_text_mentioning_hint_is_not_a_hint_request():
    msg = "In my analysis I looked at every column carefully and compared distributions " * 3 + " hint"
    assert classify_intent(msg) != "request_hint"


def test_redact_flags_replaces_only_the_token():
    from app.chat.intents import redact_flags

    assert redact_flags("my answer is DATALAB{x_y} thanks") == "my answer is [flag] thanks"
    assert redact_flags("AB{b} and CD{d}") == "[flag] and [flag]"
    assert redact_flags("nothing to hide {} here") == "nothing to hide {} here"
