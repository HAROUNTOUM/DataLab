import pytest
from sqlalchemy import select

from app.config import get_settings
from app.proteus import sessions as S
from app.proteus.errors import (
    BudgetExhausted, CodeLocked, InvalidCode, NotInSession, SessionClosed, SessionFull,
)
from app.proteus.models import PLevel, PSolved
from app.proteus.seed import reveal_flag, seed_proteus_levels
from app.models import utcnow
from tests.conftest import PEPPER

ENC = "KhpNXpPZ0gM2c7a0xJt4a6oP3sQm1m6c0R0o3yJQ7k8="
FLAGS = {str(i): f"FLAG{{TEST_{i}}}" for i in range(1, 7)}


@pytest.fixture(autouse=True)
def _reset_limiters():
    S.CODE_FAILS_IP.reset()


def enter(db, code, name="Ada", ip="1.1.1.1", maxm=6):
    return S.enter_by_code(db, code, name, ip=ip, max_members=maxm)


def test_codes_have_the_planned_shape_and_are_unique(db):
    a = S.create_session(db, name="Alpha")
    b = S.create_session(db, name="Beta")
    assert len(a.code) == 8 and set(a.code) <= set(S.CODE_ALPHABET) and a.code != b.code
    assert S.display_code(a.code) == f"{a.code[:4]}-{a.code[4:]}"


def test_a_code_and_a_name_are_the_whole_login_and_teammates_share_the_session(db):
    s = S.create_session(db, name="Alpha")
    joined, ada = enter(db, S.display_code(s.code).lower(), "Ada")
    _, bob = enter(db, s.code, "Bob")
    assert joined.id == s.id and ada.id != bob.id
    assert ada.role == "player" and ada.password_hash == "!" and ada.email.endswith("@players.invalid")
    assert {m.role for m, _ in S.list_members(db, s.id)} == {"member"}


def test_the_same_name_returns_the_same_teammate(db):
    s = S.create_session(db, name="Alpha")
    _, first = enter(db, s.code, "Ada")
    _, again = enter(db, s.code, "  ada ")
    assert again.id == first.id and len(S.list_members(db, s.id)) == 1


def test_wrong_codes_all_look_the_same_and_lock_out_per_address_but_good_entries_never_count(db):
    s = S.create_session(db, name="Alpha")
    for i in range(10):
        enter(db, s.code, f"Player {i}", maxm=50)  # a room behind one network is fine
    for _ in range(10):
        with pytest.raises(InvalidCode):
            enter(db, "ZZZZZZZZ")
    with pytest.raises(CodeLocked):
        enter(db, "ZZZZZZZZ")
    assert enter(db, s.code, "Other address", ip="2.2.2.2", maxm=50)


def test_member_cap(db):
    s = S.create_session(db, name="Alpha")
    for i in range(3):
        enter(db, s.code, f"P{i}", maxm=3)
    with pytest.raises(SessionFull):
        enter(db, s.code, "Late", maxm=3)
    assert enter(db, s.code, "P1", maxm=3)  # a teammate already inside can always come back


def test_rotation_kills_the_old_code(db):
    s = S.create_session(db, name="Alpha")
    old = s.code
    _, ada = enter(db, old, "Ada")
    S.rotate_code(db, s)
    with pytest.raises(InvalidCode):
        enter(db, old, "Bob")
    assert S.get_membership(db, ada.id) is not None  # people already inside stay in


def test_the_organizer_can_remove_a_member(db):
    s = S.create_session(db, name="Alpha")
    other = S.create_session(db, name="Beta")
    _, ada = enter(db, s.code, "Ada")
    with pytest.raises(NotInSession):
        S.remove_member(db, other, ada.id)
    S.remove_member(db, s, ada.id)
    assert S.get_membership(db, ada.id) is None


def test_bulk_create_makes_distinct_named_sessions(db):
    made = S.bulk_create(db, count=3)
    assert len({s.name for s in made}) == 3 and len({s.code for s in made}) == 3


def test_budget_is_spent_atomically_and_closes_at_the_limit(db, make_participant):
    s = S.create_session(db, name="Alpha", message_limit=3)
    for expected in (1, 2, 3):
        assert S.use_message(db, s) == expected
    assert s.status == "closed" and s.closed_at is not None
    with pytest.raises(SessionClosed):
        S.ensure_open(s)
    with pytest.raises(BudgetExhausted):
        S.use_message(db, s)


def test_hints_follow_the_lowest_unsolved_level_with_two_paid_tiers(db, make_participant):
    s = S.create_session(db, name="Alpha")
    h1, h2, h3 = S.next_hint(db, s), S.next_hint(db, s), S.next_hint(db, s)
    assert (h1.level, h1.tier, h1.cost) == ("1", 1, 10) and h1.text
    assert (h2.tier, h2.cost) == (2, 20) and h3.exhausted and h3.text is None
    assert S.score(db, s.id) == 0  # 0 flags x 100, never below zero
    db.add(PSolved(session_id=s.id, level_key="1"))
    db.commit()
    assert S.next_hint(db, s).level == "2"
    assert S.score(db, s.id) == 100 - 40  # one more tier-1 hint on level 2


def test_five_hint_presses_on_one_level_cost_30_in_total(db, make_participant):
    s = S.create_session(db, name="Alpha")
    for _ in range(5):
        S.next_hint(db, s)
    assert S.hint_cost_total(db, s.id) == 30


def test_ranking_orders_by_flags_score_messages_then_time(db, make_participant):
    a = S.create_session(db, name="A")
    b = S.create_session(db, name="B")
    c = S.create_session(db, name="C")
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
