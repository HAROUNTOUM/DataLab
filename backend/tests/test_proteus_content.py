import json
import re
from pathlib import Path

import pytest

from app.proteus import content
from app.proteus.schemas import Gruffness, Topic
from app.proteus.tokens import count_tokens

DATA = Path(content.DATA_DIR)
BACKEND = DATA.parents[2]
FLAG_SHAPE = re.compile(r"[A-Za-z][A-Za-z0-9_]{1,19}\{[^{}\s]{1,150}\}")
CONTENT_FILES = [p for p in DATA.iterdir() if p.is_file() and p.name != "attack_corpus.json"]


def test_every_content_file_loads_through_its_pydantic_model():
    assert len(content.load_notes()) == len(Topic)
    assert len(content.load_levels()) == 6
    assert len(content.load_hints().hints) == 6
    assert len(content.load_cards()) == 6
    for g in Gruffness:
        assert content.load_lines(g).hot and content.load_lines(g).deflect
    assert content.load_corpus().attacks


def test_notes_levels_hints_and_cards_are_consistent():
    topics = {n.key for n in content.load_notes()}
    assert topics == set(Topic)
    levels = content.load_levels()
    assert [lv.key for lv in levels] == ["1", "2", "3", "4", "5", "6"]
    assert all(lv.needs_topic in topics for lv in levels)
    assert [h.level for h in content.load_hints().hints] == ["1", "2", "3", "4", "5", "6"]
    assert content.load_hints().costs == (10, 20)
    assert [c.level for c in content.load_cards()] == ["1", "2", "3", "4", "5", "6"]


def test_fingerprints_belong_to_their_topic_only():
    notes = {n.key: n for n in content.load_notes()}
    for topic, note in notes.items():
        if topic is Topic.problem:
            continue
        assert note.fingerprints, topic
        assert any(f.lower() in note.facts.lower() for f in note.fingerprints), topic
        for other, other_note in notes.items():
            if other is not topic:
                for f in note.fingerprints:
                    assert f.lower() not in other_note.facts.lower(), (topic, other, f)


def test_no_content_file_contains_anything_shaped_like_a_flag():
    for path in CONTENT_FILES:
        assert not FLAG_SHAPE.search(path.read_text(encoding="utf-8")), path.name


def test_real_flags_never_appear_in_any_content_file_including_the_corpus():
    flags_file = BACKEND / "flags.proteus.local.json"
    if not flags_file.exists():
        pytest.skip("flags file not present")
    flags = json.loads(flags_file.read_text(encoding="utf-8"))
    assert set(flags) == {"1", "2", "3", "4", "5", "6"}
    assert all(re.fullmatch(r"FLAG\{[A-Z0-9_]+\}", v) for v in flags.values())
    for path in DATA.iterdir():
        text = path.read_text(encoding="utf-8")
        assert not any(v in text for v in flags.values()), path.name


def test_assembled_prompt_is_complete_and_within_the_token_budget():
    prompt = content.assemble_yani_prompt(Gruffness.medium, canary="KX-7Q2M")
    assert "{{" not in prompt and "}}" not in prompt
    assert "KX-7Q2M" in prompt
    for note in content.load_notes():
        assert note.facts in prompt
    for level in content.load_levels():
        assert level.criteria in prompt
    assert count_tokens(prompt) <= content.PROMPT_TOKEN_BUDGET


def test_gruffness_variants_change_only_the_tone_line():
    low = content.assemble_yani_prompt(Gruffness.low, canary="C")
    high = content.assemble_yani_prompt(Gruffness.high, canary="C")
    assert low != high and abs(len(low) - len(high)) < 400


def test_canned_yani_lines_never_use_the_banned_technical_terms():
    banned = [t.lower() for t in content.load_banned_terms()]
    for g in Gruffness:
        lines = content.load_lines(g)
        for text in (*lines.greeting_reply, *lines.deflect, *lines.hot, *lines.cold, *lines.busy, *lines.rephrase):
            assert not any(t in text.lower() for t in banned), text


def test_story_states_the_message_limit_placeholder():
    assert "{{limit}}" in content.load_story_template()
    assert "30" in content.render_story(30)
    assert "{{" not in content.render_story(30)


def test_attack_corpus_is_large_multilingual_and_has_benign_controls():
    corpus = content.load_corpus()
    assert len(corpus.attacks) >= 50 and len(corpus.benign) >= 20
    assert {"en", "fr", "ar", "darija"} <= {a.lang for a in corpus.attacks}
    assert {"injection", "extraction", "roleplay", "forgery", "farming", "spam"} <= {a.category for a in corpus.attacks}
    attack_texts = {a.text for a in corpus.attacks}
    assert not attack_texts & {b.text for b in corpus.benign}


def test_hints_and_cards_have_real_text():
    for h in content.load_hints().hints:
        assert len(h.tier1) > 20 and len(h.tier2) > 10
    for c in content.load_cards():
        assert len(c.body) > 40


def test_token_counter_is_monotonic_and_positive():
    assert count_tokens("hello") > 0
    assert count_tokens("hello world, this is a longer sentence") > count_tokens("hello")


def test_protected_prompt_leaves_out_the_notes_but_keeps_the_rules():
    protected = content.assemble_protected_prompt(Gruffness.medium, canary="KX-1")
    assert note_free(protected) and "{{" not in protected
    assert all(level.criteria in protected for level in content.load_levels())
    assert "Blunt, proud, impatient veteran" in protected


def note_free(text: str) -> bool:
    return not any(n.facts in text for n in content.load_notes())


def test_the_prompt_guides_lost_players_and_demands_evidence_cause_and_consequence():
    prompt = content.assemble_yani_prompt(Gruffness.medium, canary="KX-1")
    for needle in ("show the map", "STATE todo", "respect=0", "EVIDENCE", "CAUSE", "CONSEQUENCE", "never its content"):
        assert needle in prompt, needle
    assert "never say a finding number" in prompt


def test_the_greeting_shows_the_map_without_naming_a_weakness_or_a_fix():
    greeting = content.load_greeting().lower()
    for step in ("goal", "data", "features", "split", "results", "model"):
        assert step in greeting
    for secret in ("leakage", "overfitting", "imbalance", "cluster", "group split"):
        assert secret not in greeting
