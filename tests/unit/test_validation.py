import pytest

from src.validation import normalize_openmrs_id


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("jdoe", "jdoe"),
        ("  jdoe  ", "jdoe"),
        ("Jdoe", "jdoe"),
        ("ALICE", "alice"),
        ("j.doe_1-2", "j.doe_1-2"),
        ("a" * 64, "a" * 64),
    ],
)
def test_valid_openmrs_id_is_accepted_and_normalized(raw, expected):
    assert normalize_openmrs_id(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "../admin/users/list/active",
        "jdoe/../evil",
        "<@everyone>",
        "<http://evil|text>",
        "jdoe|pwned",
        "`jdoe`",
        "a" * 65,
    ],
)
def test_invalid_openmrs_id_is_rejected(raw):
    assert normalize_openmrs_id(raw) is None
