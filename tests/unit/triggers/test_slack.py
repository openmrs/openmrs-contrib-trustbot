from src.engine.models import Trigger, TriggerEvent
from src.triggers.slack import (
    build_revoke_event,
    build_trust_event,
    matches_revoke,
    matches_trust,
)


def test_matches_trust_when_types_align():
    trigger = Trigger(type="slack_trust_command")
    event = TriggerEvent(type="slack_trust_command", openmrs_id="jdoe")

    assert matches_trust(trigger, event) is True


def test_matches_revoke_when_types_align():
    trigger = Trigger(type="slack_revoke_command")
    event = TriggerEvent(type="slack_revoke_command", openmrs_id="jdoe")

    assert matches_revoke(trigger, event) is True


def test_build_trust_event_from_trusted_channel():
    command = {
        "channel_id": "C0123456789",
        "text": "jdoe",
        "user_name": "alice",
    }

    event = build_trust_event(command, trusted_channel_id="C0123456789")

    assert event is not None
    assert event.type == "slack_trust_command"
    assert event.openmrs_id == "jdoe"
    assert event.source == "alice"


def test_build_trust_event_rejects_other_channel_with_no_event():
    command = {
        "channel_id": "C_UNAUTHORIZED",
        "text": "jdoe",
        "user_name": "alice",
    }

    event = build_trust_event(command, trusted_channel_id="C0123456789")

    assert event is None


def test_build_trust_event_strips_whitespace_from_target_id():
    command = {
        "channel_id": "C0123456789",
        "text": "  jdoe  ",
        "user_name": "alice",
    }

    event = build_trust_event(command, trusted_channel_id="C0123456789")

    assert event.openmrs_id == "jdoe"


def test_build_revoke_event_from_trusted_channel():
    command = {
        "channel_id": "C0123456789",
        "text": "jdoe",
        "user_name": "alice",
    }

    event = build_revoke_event(command, trusted_channel_id="C0123456789")

    assert event is not None
    assert event.type == "slack_revoke_command"
    assert event.openmrs_id == "jdoe"
    assert event.source == "alice"


def test_build_revoke_event_rejects_other_channel_with_no_event():
    command = {
        "channel_id": "C_UNAUTHORIZED",
        "text": "jdoe",
        "user_name": "alice",
    }

    event = build_revoke_event(command, trusted_channel_id="C0123456789")

    assert event is None


def test_build_revoke_event_strips_whitespace_from_target_id():
    command = {
        "channel_id": "C0123456789",
        "text": "  jdoe  ",
        "user_name": "alice",
    }

    event = build_revoke_event(command, trusted_channel_id="C0123456789")

    assert event.openmrs_id == "jdoe"


def test_build_trust_event_normalizes_mixed_case_target_id():
    command = {"channel_id": "C0123456789", "text": "JDoe", "user_name": "alice"}

    event = build_trust_event(command, trusted_channel_id="C0123456789")

    assert event.openmrs_id == "jdoe"


def test_build_trust_event_blanks_out_invalid_target_id():
    command = {
        "channel_id": "C0123456789",
        "text": "../admin/users/list/active",
        "user_name": "alice",
    }

    event = build_trust_event(command, trusted_channel_id="C0123456789")

    assert event is not None
    assert event.openmrs_id == ""


def test_build_trust_event_blanks_out_blank_target_id():
    command = {"channel_id": "C0123456789", "text": "", "user_name": "alice"}

    event = build_trust_event(command, trusted_channel_id="C0123456789")

    assert event is not None
    assert event.openmrs_id == ""


def test_build_revoke_event_normalizes_mixed_case_target_id():
    command = {"channel_id": "C0123456789", "text": "JDoe", "user_name": "alice"}

    event = build_revoke_event(command, trusted_channel_id="C0123456789")

    assert event.openmrs_id == "jdoe"


def test_build_revoke_event_blanks_out_invalid_target_id():
    command = {
        "channel_id": "C0123456789",
        "text": "../admin/users/list/active",
        "user_name": "alice",
    }

    event = build_revoke_event(command, trusted_channel_id="C0123456789")

    assert event is not None
    assert event.openmrs_id == ""


def test_build_revoke_event_blanks_out_blank_target_id():
    command = {"channel_id": "C0123456789", "text": "", "user_name": "alice"}

    event = build_revoke_event(command, trusted_channel_id="C0123456789")

    assert event is not None
    assert event.openmrs_id == ""


def test_build_trust_event_captures_stable_source_id():
    command = {
        "channel_id": "C0123456789",
        "text": "jdoe",
        "user_name": "alice",
        "user_id": "U0123456789",
    }

    event = build_trust_event(command, trusted_channel_id="C0123456789")

    assert event.source == "alice"
    assert event.source_id == "U0123456789"


def test_build_trust_event_source_id_is_none_when_absent():
    command = {"channel_id": "C0123456789", "text": "jdoe", "user_name": "alice"}

    event = build_trust_event(command, trusted_channel_id="C0123456789")

    assert event.source_id is None


def test_build_revoke_event_captures_stable_source_id():
    command = {
        "channel_id": "C0123456789",
        "text": "jdoe",
        "user_name": "alice",
        "user_id": "U0123456789",
    }

    event = build_revoke_event(command, trusted_channel_id="C0123456789")

    assert event.source == "alice"
    assert event.source_id == "U0123456789"


def test_build_revoke_event_source_id_is_none_when_absent():
    command = {"channel_id": "C0123456789", "text": "jdoe", "user_name": "alice"}

    event = build_revoke_event(command, trusted_channel_id="C0123456789")

    assert event.source_id is None
