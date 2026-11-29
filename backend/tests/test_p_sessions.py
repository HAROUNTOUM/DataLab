import pytest
from sqlalchemy import select

from app.config import get_settings
from app.proteus import sessions as S
from app.proteus.errors import (
    AlreadyInSession, BudgetExhausted, CodeLocked, InvalidCode, NotOwner, SessionClosed, SessionFull,
)
from app.proteus.models import PLevel, PSolved
from app.proteus.seed import reveal_flag, seed_proteus_levels
from app.models import utcnow
from tests.conftest import PEPPER

ENC = "KhpNXpPZ0gM2c7a0xJt4a6oP3sQm1m6c0R0o3yJQ7k8="
FLAGS = {str(i): f"FLAG{{TEST_{i}}}" for i in range(1, 7)}


@pytest.fixture(autouse=True)
def _reset_limiters():
    S.CODE_ATTEMPTS.reset()
    S.CODE_ATTEMPTS_IP.reset()


def join(db, p, code, ip="1.1.1.1", maxm=6):
    return S.join_by_code(db, p, code, ip=ip, max_members=maxm)


def test_codes_have_the_planned_shape_and_are_unique(db, make_participant):
    a = S.create_session(db, name="Alpha", owner=make_participant())
    b = S.create_session(db, name="Beta", owner=make_participant())
    assert len(a.code) == 8 and set(a.code) <= set(S.CODE_ALPHABET) and a.code != b.code
    assert S.display_code(a.code) == f"{a.code[:4]}-{a.code[4:]}"


def test_joining_tolerates_case_and_dash_and_shares_the_session(db, make_participant):
    owner, mate = make_participant(), make_participant()
    s = S.create_session(db, name="Alpha", owner=owner)
    joined = join(db, mate, S.display_code(s.code).lower())
    assert joined.id == s.id
    assert {m.role for m, _ in S.list_members(db, s.id)} == {"owner", "member"}


def test_wrong_codes_all_look_the_same_and_lock_out(db, make_participant):
    p = make_participant()
    for _ in range(5):
        with pytest.raises(InvalidCode):
            join(db, p, "ZZZZZZZZ")
    with pytest.raises(CodeLocked):
        join(db, p, "ZZZZZZZZ")


def test_one_session_per_participant_and_member_cap(db, make_participant):
    owner = make_participant()
    s = S.create_session(db, name="Alpha", owner=owner)
    with pytest.raises(AlreadyInSession):
        S.create_session(db, name="Other", owner=owner)
    with pytest.raises(AlreadyInSession):
        join(db, owner, s.code)
    for _ in range(2):
        join(db, make_participant(), s.code, maxm=3)
    with pytest.raises(SessionFull):
        join(db, make_participant(), s.code, maxm=3)


def test_rotation_kills_the_old_code_and_only_the_owner_can_rotate(db, make_participant):
    owner, mate = make_participant(), make_participant()
    s = S.create_session(db, name="Alpha", owner=owner)
    old = s.code
    join(db, mate, old)
    with pytest.raises(NotOwner):
        S.rotate_code(db, mate)
    S.rotate_code(db, owner)
    with pytest.raises(InvalidCode):
        join(db, make_participant(), old)


def test_owner_can_remove_members_and_members_can_leave(db, make_participant):
    owner, mate, other = make_participant(), make_participant(), make_participant()
    s = S.create_session(db, name="Alpha", owner=owner)
    join(db, mate, s.code)
    join(db, other, s.code)
    S.remove_member(db, owner, mate.id)
    assert S.get_membership(db, mate.id) is None
    S.leave(db, other)
    with pytest.raises(NotOwner):
        S.leave(db, owner)


def test_organizer_made_session_gets_its_owner_from_the_first_joiner(db, make_participant):
    [s] = S.bulk_create(db, count=1)
    assert s.owner_id is None
    first, second = make_participant(), make_participant()
    join(db, first, s.code)
    join(db, second, s.code)
    roles = {p.id: m.role for m, p in S.list_members(db, s.id)}
    assert roles[first.id] == "owner" and roles[second.id] == "member"


def test_bulk_create_makes_distinct_named_sessions(db):
    made = S.bulk_create(db, count=3)
    assert len({s.name for s in made}) == 3 and len({s.code for s in made}) == 3


def test_budget_is_spent_atomically_and_closes_at_the_limit(db, make_participant):
    s = S.create_session(db, name="Alpha", owner=make_participant(), message_limit=3)
    for expected in (1, 2, 3):
        assert S.use_message(db, s) == expected
    assert s.status == "closed" and s.closed_at is not None
    with pytest.raises(SessionClosed):
        S.ensure_open(s)
    with pytest.raises(BudgetExhausted):
        S.use_message(db, s)


def test_hints_follow_the_lowest_unsolved_level_with_two_paid_tiers(db, make_participant):
    s = S.create_session(db, name="Alpha", owner=make_participant())
    h1, h2, h3 = S.next_hint(db, s), S.next_hint(db, s), S.next_hint(db, s)
    assert (h1.level, h1.tier, h1.cost) == ("1", 1, 10) and h1.text
    assert (h2.tier, h2.cost) == (2, 20) and h3.exhausted and h3.text is None
    assert S.score(db, s.id) == 0  # 0 flags x 100, never below zero
    db.add(PSolved(session_id=s.id, level_key="1"))
    db.commit()
    assert S.next_hint(db, s).level == "2"
    assert S.score(db, s.id) == 100 - 40  # one more tier-1 hint on level 2


def test_five_hint_presses_on_one_level_cost_30_in_total(db, make_participant):
    s = S.create_session(db, name="Alpha", owner=make_participant())
    for _ in range(5):
        S.next_hint(db, s)
    assert S.hint_cost_total(db, s.id) == 30


def test_ranking_orders_by_flags_score_messages_then_time(db, make_participant):
    a = S.create_session(db, name="A", owner=make_participant())
    b = S.create_session(db, name="B", owner=make_participant())
    c = S.create_session(db, name="C", owner=make_participant())
    for sess, levels in ((a, ["1", "2"]), (b, ["1", "2"]), (c, ["1"])):
        for lv in levels:
            db.add(PSolved(session_id=sess.id, level_key=lv))
    a.messages_used, b.messages_used = 12, 8
    db.commit()
    assert [r.name for r in S.ranking(db)] == ["B", "A", "C"]


def test_flags_are_stored_hashed_and_encrypted_and_can_be_revealed(db):
    seed_proteus_levels(db, FLAGS, pepper=PEPPER, encryption_secret=ENC)
    rows = {r.key: r for r in db.scalars(select(PLevel))}
    assert len(rows) == 6
    for key, flag in FLAGS.items():
        assert flag not in rows[key].flag_ciphertext and len(rows[key].flag_hash) == 64
        assert reveal_flag(db, key, encryption_secret=ENC) == flag


def test_seed_rejects_missing_or_misshaped_flags(db):
    with pytest.raises(ValueError):
        seed_proteus_levels(db, {k: v for k, v in FLAGS.items() if k != "3"}, pepper=PEPPER, encryption_secret=ENC)
    bad = {**FLAGS, "2": "DATALAB{x}"}
    with pytest.raises(ValueError):
        seed_proteus_levels(db, bad, pepper=PEPPER, encryption_secret=ENC)
