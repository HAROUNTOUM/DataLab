from datetime import timedelta

from sqlalchemy import select

from app.models import Conversation, utcnow
from app.services.retention import purge_old_conversations
from app.services.sessions import get_or_create_active_session


def test_purge_deletes_only_conversations_older_than_the_cutoff(db, make_participant):
    p = make_participant()
    s = get_or_create_active_session(db, p.id)
    now = utcnow()
    db.add_all(
        [
            Conversation(session_id=s.id, role="user", content="old", created_at=now - timedelta(days=100)),
            Conversation(session_id=s.id, role="assistant", content="recent", created_at=now - timedelta(days=5)),
        ]
    )
    db.commit()
    assert purge_old_conversations(db, days=90, now=now) == 1
    assert [c.content for c in db.scalars(select(Conversation))] == ["recent"]


def test_purge_rejects_nonpositive_days(db):
    import pytest

    with pytest.raises(ValueError):
        purge_old_conversations(db, days=0)
