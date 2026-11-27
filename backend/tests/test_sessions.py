from sqlalchemy import func, select

from app.models import CapturedFlag
from app.services.flag_service import submit_flag
from app.services.sessions import get_or_create_active_session, restart_session
from tests.conftest import PEPPER, TEST_FLAGS


def test_get_or_create_is_idempotent(db, make_participant):
    p = make_participant()
    a = get_or_create_active_session(db, p.id)
    b = get_or_create_active_session(db, p.id)
    assert a.id == b.id
    assert a.current_level == 1 and a.total_score == 0 and a.status == "active"


def test_restart_creates_fresh_session_and_keeps_history(db, make_participant):
    p = make_participant()
    old = get_or_create_active_session(db, p.id)
    submit_flag(
        db,
        participant_id=p.id,
        session_id=old.id,
        level_sequence=1,
        submitted=TEST_FLAGS[1],
        pepper=PEPPER,
    )
    new = restart_session(db, participant_id=p.id, session_id=old.id)
    db.refresh(old)
    assert new.id != old.id
    assert old.status == "restarted"
    assert new.total_score == 0 and new.current_level == 1
    assert db.scalar(select(func.count()).select_from(CapturedFlag)) == 1
    assert get_or_create_active_session(db, p.id).id == new.id


def test_restarted_session_cannot_capture_flags(db, make_participant):
    import pytest

    from app.services.errors import SessionInactive

    p = make_participant()
    old = get_or_create_active_session(db, p.id)
    restart_session(db, participant_id=p.id, session_id=old.id)
    with pytest.raises(SessionInactive):
        submit_flag(
            db,
            participant_id=p.id,
            session_id=old.id,
            level_sequence=1,
            submitted=TEST_FLAGS[1],
            pepper=PEPPER,
        )


def test_new_session_can_recapture_flags(db, make_participant):
    p = make_participant()
    old = get_or_create_active_session(db, p.id)
    submit_flag(
        db, participant_id=p.id, session_id=old.id, level_sequence=1,
        submitted=TEST_FLAGS[1], pepper=PEPPER,
    )
    new = restart_session(db, participant_id=p.id, session_id=old.id)
    result = submit_flag(
        db, participant_id=p.id, session_id=new.id, level_sequence=1,
        submitted=TEST_FLAGS[1], pepper=PEPPER,
    )
    assert result.status == "correct" and result.total_score == 100
