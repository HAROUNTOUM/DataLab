from sqlalchemy import select

from app.memory.schemas import MemoryObservation, sanitize
from app.memory.service import (
    clear_memory,
    learning_view,
    load_investigations,
    load_learning,
    merge_learning,
    save_observation,
)
from app.models import Investigation, LearningProfile
from app.services.sessions import get_or_create_active_session


def _obs(**kw):
    return sanitize(MemoryObservation(**kw))


def test_investigation_merge_replaces_hypothesis_and_appends_unique_evidence(db, make_participant):
    p = make_participant()
    s = get_or_create_active_session(db, p.id)
    save_observation(db, p.id, s.id, 1, _obs(hypothesis="first idea", evidence_examined=["crosstab"], reasoning=["a"]))
    save_observation(
        db, p.id, s.id, 1,
        _obs(hypothesis="better idea", evidence_examined=["Crosstab", "value_counts"], reasoning=["b"], conclusion="done"),
    )
    inv = load_investigations(db, s.id)[1]
    assert inv.hypothesis == "better idea" and inv.conclusion == "done"
    assert inv.evidence_examined == ["crosstab", "value_counts"]
    assert inv.reasoning == ["a", "b"]


def test_empty_observation_changes_nothing(db, make_participant):
    p = make_participant()
    s = get_or_create_active_session(db, p.id)
    save_observation(db, p.id, s.id, 1, _obs())
    assert db.scalars(select(Investigation)).all() == []
    assert db.scalars(select(LearningProfile)).all() == []


def test_learning_counts_and_threshold_before_surfacing(db, make_participant):
    p = make_participant()
    s = get_or_create_active_session(db, p.id)
    save_observation(db, p.id, s.id, 1, _obs(misconceptions=["thinks index is a feature"]))
    assert learning_view(load_learning(db, p.id)).misconceptions == ()  # one slip is not a label
    save_observation(db, p.id, s.id, 2, _obs(misconceptions=["Thinks index is a feature"]))
    assert learning_view(load_learning(db, p.id)).misconceptions == ("thinks index is a feature",)


def test_demonstrating_a_concept_resolves_misconception_and_reinforcement(db, make_participant):
    p = make_participant()
    s = get_or_create_active_session(db, p.id)
    for _ in range(2):
        save_observation(db, p.id, s.id, 1, _obs(misconceptions=["data leakage"], concepts_to_reinforce=["data leakage"]))
    assert learning_view(load_learning(db, p.id)).concepts_to_reinforce
    save_observation(db, p.id, s.id, 3, _obs(demonstrated_concepts=["Data leakage"]))
    view = learning_view(load_learning(db, p.id))
    assert view.misconceptions == () and view.concepts_to_reinforce == ()
    assert view.strengths == ("data leakage",)


def test_single_weak_signal_does_not_undo_an_established_strength(db, make_participant):
    p = make_participant()
    s = get_or_create_active_session(db, p.id)
    for _ in range(2):
        save_observation(db, p.id, s.id, 1, _obs(demonstrated_concepts=["scaling"]))
    for _ in range(3):
        save_observation(db, p.id, s.id, 2, _obs(concepts_to_reinforce=["scaling"]))
    assert learning_view(load_learning(db, p.id)).concepts_to_reinforce == ()


def test_merge_learning_is_pure():
    before = {"strengths": [{"text": "a", "count": 1}], "concepts_to_reinforce": [], "misconceptions": []}
    snapshot = repr(before)
    merged = merge_learning(before, _obs(demonstrated_concepts=["b"]))
    assert repr(before) == snapshot and merged is not before


def test_memory_is_isolated_per_participant(db, make_participant):
    a, b = make_participant(), make_participant()
    sa, sb = get_or_create_active_session(db, a.id), get_or_create_active_session(db, b.id)
    save_observation(db, a.id, sa.id, 1, _obs(hypothesis="A's idea", demonstrated_concepts=["leakage"]))
    assert load_investigations(db, sb.id) == {}
    assert learning_view(load_learning(db, b.id)).strengths == ()


def test_clear_memory_removes_notes_and_learning(db, make_participant):
    p = make_participant()
    s = get_or_create_active_session(db, p.id)
    save_observation(db, p.id, s.id, 1, _obs(hypothesis="x", demonstrated_concepts=["y"]))
    clear_memory(db, p.id)
    assert db.scalars(select(Investigation)).all() == [] and db.scalars(select(LearningProfile)).all() == []
