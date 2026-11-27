from app.audit.coverage import covered_levels, missing_levels
from tests.audit_fixtures import GOOD_AUDIT, WEAK_AUDIT


def test_good_audit_covers_all_nine():
    assert covered_levels(GOOD_AUDIT) == set(range(1, 10))
    assert missing_levels(GOOD_AUDIT) == []


def test_weak_audit_covers_few():
    assert len(covered_levels(WEAK_AUDIT)) < 5


def test_each_level_is_detected_independently():
    assert covered_levels("the Lab_Room column leaks") == {1}
    assert covered_levels("remove the Unnamed: 0 column") == {2}
    assert covered_levels("ALT has -999 values") == {3}
    assert covered_levels("CHOL outliers like 9999") == {4}
    assert covered_levels("df.fillna(0) is wrong") == {5}
    assert covered_levels("fit_transform before the split leaks") == {6}
    assert covered_levels("KNN needs feature scaling") == {7}
    assert covered_levels("LabelEncoder is for targets") == {8}
    assert covered_levels("the classes are imbalanced") == {9}


def test_missing_levels_lists_gaps_in_order():
    text = GOOD_AUDIT.replace("-999", "x").replace("sentinel", "y")
    assert missing_levels(text) == [3]


def test_matching_is_case_insensitive():
    assert covered_levels("LAB_ROOM") == {1}
