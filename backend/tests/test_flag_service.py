import pytest
from sqlalchemy import func, select

from app.models import AuditEvent, CapturedFlag
from app.services.errors import LevelNotFound, SessionNotFound
from app.services.flag_service import submit_flag
from app.services.sessions import get_or_create_active_session
from tests.conftest import PEPPER, TEST_FLAGS


def _submit(db, participant, session, level, flag):
    return submit_flag(
        db,
        participant_id=participant.id,
        session_id=session.id,
        level_sequence=level,
        submitted=flag,
        pepper=PEPPER,
    )


@pytest.fixture()
def ctx(db, make_participant):
    p = make_participant()
    s = get_or_create_active_session(db, p.id)
    return p, s


def test_correct_flag_awards_points_and_unlocks_next_level(db, ctx):
    p, s = ctx
    result = _submit(db, p, s, 1, TEST_FLAGS[1])
    assert result.status == "correct"
    assert result.points_awarded == 100
    assert result.total_score == 100
    assert result.current_level == 2
    db.refresh(s)
    assert s.total_score == 100 and s.current_level == 2


def test_incorrect_flag_awards_nothing(db, ctx):
    p, s = ctx
    result = _submit(db, p, s, 1, "TEST{wrong}")
    assert result.status == "incorrect"
    assert result.points_awarded == 0
    assert result.total_score == 0
    assert db.scalar(select(func.count()).select_from(CapturedFlag)) == 0


def test_surrounding_whitespace_is_ignored(db, ctx):
    p, s = ctx
    assert _submit(db, p, s, 1, f"  {TEST_FLAGS[1]}\n").status == "correct"


def test_case_changes_are_not_normalized(db, ctx):
    p, s = ctx
    assert _submit(db, p, s, 1, TEST_FLAGS[1].lower()).status == "incorrect"


def test_duplicate_correct_flag_awards_no_extra_points(db, ctx):
    p, s = ctx
    _submit(db, p, s, 1, TEST_FLAGS[1])
    again = _submit(db, p, s, 1, TEST_FLAGS[1])
    assert again.status == "already_captured"
    assert again.points_awarded == 0
    assert again.total_score == 100
    assert db.scalar(select(func.count()).select_from(CapturedFlag)) == 1


def test_wrong_flag_for_captured_level_is_incorrect(db, ctx):
    p, s = ctx
    _submit(db, p, s, 1, TEST_FLAGS[1])
    assert _submit(db, p, s, 1, "TEST{nope}").status == "incorrect"


def test_flag_of_another_level_is_incorrect(db, ctx):
    p, s = ctx
    assert _submit(db, p, s, 1, TEST_FLAGS[2]).status == "incorrect"


def test_locked_level_cannot_be_completed_out_of_order(db, ctx):
    p, s = ctx
    result = _submit(db, p, s, 3, TEST_FLAGS[3])
    assert result.status == "locked"
    assert result.points_awarded == 0
    assert db.scalar(select(func.count()).select_from(CapturedFlag)) == 0


def test_cannot_submit_for_another_participants_session(db, make_participant, ctx):
    _, s = ctx
    intruder = make_participant()
    with pytest.raises(SessionNotFound):
        _submit(db, intruder, s, 1, TEST_FLAGS[1])


def test_unknown_session_raises(db, ctx):
    p, _ = ctx
    with pytest.raises(SessionNotFound):
        submit_flag(
            db,
            participant_id=p.id,
            session_id="does-not-exist",
            level_sequence=1,
            submitted=TEST_FLAGS[1],
            pepper=PEPPER,
        )


def test_unknown_level_raises(db, ctx):
    p, s = ctx
    with pytest.raises(LevelNotFound):
        _submit(db, p, s, 99, "x")


def test_nine_flags_make_final_audit_available(db, ctx):
    p, s = ctx
    for n in range(1, 10):
        assert _submit(db, p, s, n, TEST_FLAGS[n]).status == "correct"
    db.refresh(s)
    assert s.total_score == 900
    assert s.status == "final_audit_available"
    assert s.current_level == 10


def test_final_flag_is_locked_until_audit_accepted(db, ctx):
    p, s = ctx
    for n in range(1, 10):
        _submit(db, p, s, n, TEST_FLAGS[n])
    assert _submit(db, p, s, 10, TEST_FLAGS[10]).status == "locked"
    s.final_audit_accepted = True
    db.commit()
    result = _submit(db, p, s, 10, TEST_FLAGS[10])
    assert result.status == "correct"
    assert result.total_score == 1000
    db.refresh(s)
    assert s.status == "completed" and s.completed_at is not None


def test_final_flag_locked_without_nine_flags_even_if_accepted_flag_set(db, ctx):
    p, s = ctx
    s.final_audit_accepted = True
    db.commit()
    assert _submit(db, p, s, 10, TEST_FLAGS[10]).status == "locked"


def test_validation_events_are_audited_without_storing_the_submission(db, ctx):
    p, s = ctx
    _submit(db, p, s, 1, "TEST{secret_guess}")
    _submit(db, p, s, 1, TEST_FLAGS[1])
    events = db.scalars(select(AuditEvent).order_by(AuditEvent.id)).all()
    types = [e.event_type for e in events]
    assert "flag_rejected" in types and "flag_accepted" in types
    assert "secret_guess" not in str([e.event_data for e in events])
