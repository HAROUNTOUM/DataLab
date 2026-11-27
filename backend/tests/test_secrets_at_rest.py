from sqlalchemy import select

from app.models import Level
from tests.conftest import PEPPER, TEST_FLAGS


def test_flags_are_stored_only_as_hashes(db):
    levels = db.scalars(select(Level).order_by(Level.sequence_number)).all()
    assert len(levels) == 10
    for level in levels:
        plain = TEST_FLAGS[level.sequence_number]
        assert level.flag_hash and level.flag_hash != plain
        assert plain not in level.flag_hash
        assert len(level.flag_hash) == 64


def test_seed_is_idempotent_and_updates_hashes(db):
    from app.seed import seed_levels

    before = {lv.sequence_number: lv.flag_hash for lv in db.scalars(select(Level))}
    seed_levels(db, TEST_FLAGS, PEPPER)
    assert db.scalars(select(Level)).all().__len__() == 10
    after = {lv.sequence_number: lv.flag_hash for lv in db.scalars(select(Level))}
    assert before == after


def test_seed_requires_a_flag_for_every_level(db):
    import pytest

    from app.seed import seed_levels

    partial = {k: v for k, v in TEST_FLAGS.items() if k != 4}
    with pytest.raises(ValueError):
        seed_levels(db, partial, PEPPER)
