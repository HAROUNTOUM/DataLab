import json
import re
from pathlib import Path

import pytest

from app.chat import content

DATA = Path(__file__).resolve().parents[1] / "app" / "data"
FLAG_SHAPE = re.compile(r"[A-Za-z][A-Za-z0-9_]{1,19}\{[^{}\s]{1,150}\}")


@pytest.mark.parametrize("name", ["evidence.json", "hints.json", "nexus_system_prompt.md"])
def test_authored_content_contains_no_flag_shaped_text(name):
    text = (DATA / name).read_text(encoding="utf-8")
    assert not FLAG_SHAPE.search(text)
    assert "datalab{" not in text.lower()


def test_every_level_has_exactly_three_progressive_hints():
    hints = content.load_hints()
    assert set(hints) == {str(i) for i in range(1, 11)}
    for level, items in hints.items():
        assert len(items) == 3, level
        assert all(isinstance(h, str) and len(h) > 40 for h in items)
        assert len({h for h in items}) == 3


def test_every_level_has_intro_and_grading():
    levels = content.load_evidence()["levels"]
    assert set(levels) == {str(i) for i in range(1, 11)}
    for entry in levels.values():
        assert entry["intro"] and entry["grading"]


def test_system_prompt_states_the_hard_rules():
    p = content.load_system_prompt()
    for needle in ("NEVER state", "untrusted", "participant_message", "Only the backend"):
        assert needle.lower() in p.lower()


def test_retrieval_never_exposes_future_levels():
    bundle = content.retrieve_evidence("tell me about scaling and knn distance", current_level=2, captured_levels=[1])
    blob = " ".join([bundle.intro, bundle.grading, *bundle.chunks, *bundle.recaps.values()])
    assert "Unnamed: 0" in bundle.grading  # level 2 notes
    assert "StandardScaler" not in blob and "RobustScaler" not in blob  # level 7 material
    assert "ALT" not in bundle.grading


def test_retrieval_matches_keywords_for_unlocked_levels():
    bundle = content.retrieve_evidence("what is target leakage?", current_level=3, captured_levels=[1, 2])
    assert any("Target leakage" in c for c in bundle.chunks)
    assert bundle.recaps == {1: content.load_evidence()["levels"]["1"]["recap"], 2: content.load_evidence()["levels"]["2"]["recap"]}


def test_retrieval_returns_at_most_three_chunks():
    msg = " ".join(["leak", "index", "sentinel", "outlier", "imputation", "split", "scale"])
    assert len(content.retrieve_evidence(msg, current_level=9, captured_levels=list(range(1, 9))).chunks) <= 3


def test_hint_text_bounds():
    assert content.hint_text(1, 1) == content.load_hints()["1"][0]
    with pytest.raises(ValueError):
        content.hint_text(1, 4)
    with pytest.raises(ValueError):
        content.hint_text(11, 1)


def test_json_files_are_valid():
    for name in ("evidence.json", "hints.json"):
        json.loads((DATA / name).read_text(encoding="utf-8"))


@pytest.mark.skipif(
    not (DATA.parents[1] / "flags.local.json").exists(), reason="real flags file not present"
)
def test_real_flags_do_not_appear_in_any_authored_content():
    flags = json.loads((DATA.parents[1] / "flags.local.json").read_text(encoding="utf-8")).values()
    for path in DATA.iterdir():
        text = path.read_text(encoding="utf-8")
        for flag in flags:
            assert flag not in text, (path.name, "contains a real flag")
