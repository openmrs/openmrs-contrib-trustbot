import sqlite3
import threading

import pytest

from src.audit.db import get_connection, get_recent_activity, get_recent_events, record_event


@pytest.fixture
def conn(tmp_path):
    db_path = tmp_path / "audit.db"
    connection = get_connection(str(db_path))
    yield connection
    connection.close()


def test_get_connection_migrates_pre_existing_db_missing_trigger_src_id(tmp_path):
    db_path = tmp_path / "audit.db"
    # Simulate a deployment's existing audit.db created with the OLD schema
    # (no trigger_src_id column), predating this change.
    old_conn = sqlite3.connect(str(db_path))
    old_conn.executescript(
        """
        CREATE TABLE audit_log (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp     TEXT    NOT NULL,
            openmrs_id    TEXT    NOT NULL,
            trigger       TEXT    NOT NULL,
            trigger_src   TEXT,
            rule_name     TEXT    NOT NULL,
            action        TEXT    NOT NULL,
            action_detail TEXT,
            status        TEXT    NOT NULL,
            detail        TEXT
        )
        """
    )
    old_conn.commit()
    old_conn.close()

    connection = get_connection(str(db_path))
    try:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(audit_log)")}
        assert "trigger_src_id" in columns
    finally:
        connection.close()


def test_get_connection_fresh_db_already_has_trigger_src_id(conn):
    columns = {row[1] for row in conn.execute("PRAGMA table_info(audit_log)")}
    assert "trigger_src_id" in columns


def test_record_event_inserts_a_row(conn):
    record_event(
        conn,
        openmrs_id="jdoe",
        trigger="slack_trust_command",
        trigger_src="alice",
        rule_name="Grant community edit access (manual /trust)",
        action="keycloak_add_groups",
        action_detail='["jira-users"]',
        status="success",
        detail=None,
    )

    rows = conn.execute("SELECT * FROM audit_log").fetchall()
    assert len(rows) == 1

    columns = [c[1] for c in conn.execute("PRAGMA table_info(audit_log)")]
    row = dict(zip(columns, rows[0]))
    assert row["openmrs_id"] == "jdoe"
    assert row["trigger"] == "slack_trust_command"
    assert row["trigger_src"] == "alice"
    assert row["status"] == "success"


def test_record_event_appends_rather_than_overwrites(conn):
    for i in range(2):
        record_event(
            conn,
            openmrs_id=f"user{i}",
            trigger="slack_trust_command",
            trigger_src="alice",
            rule_name="Grant community edit access (manual /trust)",
            action="keycloak_add_groups",
            action_detail=None,
            status="no_change",
            detail="already a member",
        )

    rows = conn.execute("SELECT openmrs_id FROM audit_log ORDER BY id").fetchall()
    assert [r[0] for r in rows] == ["user0", "user1"]


def test_record_event_works_from_a_different_thread_than_the_connection_was_opened_on(conn):
    # Regression test: the connection is opened once in the main thread
    # (src/main.py) but slack-bolt/FastAPI may dispatch a request handler
    # onto a worker thread. Before check_same_thread=False, this raised
    # sqlite3.ProgrammingError.
    errors: list[Exception] = []

    def write_from_worker_thread():
        try:
            record_event(
                conn,
                openmrs_id="jdoe",
                trigger="slack_trust_command",
                trigger_src="alice",
                rule_name="rule",
                action="keycloak_add_groups",
                action_detail=None,
                status="success",
                detail=None,
            )
        except Exception as exc:  # noqa: BLE001 - captured for the assertion below
            errors.append(exc)

    thread = threading.Thread(target=write_from_worker_thread)
    thread.start()
    thread.join()

    assert errors == []
    assert conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] == 1


def test_get_recent_events_returns_only_that_users_rows_newest_first(conn):
    for openmrs_id, action_detail in [
        ("jdoe", "first"),
        ("other-user", "should-not-appear"),
        ("jdoe", "second"),
        ("jdoe", "third"),
    ]:
        record_event(
            conn,
            openmrs_id=openmrs_id,
            trigger="slack_trust_command",
            trigger_src="alice",
            rule_name="rule",
            action="keycloak_add_groups",
            action_detail=action_detail,
            status="success",
            detail=None,
        )

    events = get_recent_events(conn, "jdoe", limit=2)

    assert [e["action_detail"] for e in events] == ["third", "second"]


def test_record_event_accepts_dry_run_status(conn):
    record_event(
        conn,
        openmrs_id="jdoe",
        trigger="slack_trust_command",
        trigger_src="alice",
        rule_name="rule",
        action="keycloak_add_groups",
        action_detail=None,
        status="dry_run",
        detail="would add jira-users",
    )

    row = conn.execute("SELECT status FROM audit_log").fetchone()
    assert row == ("dry_run",)


def test_get_recent_activity_returns_rows_across_all_users_newest_first(conn):
    for openmrs_id, action_detail in [
        ("jdoe", "first"),
        ("other-user", "second"),
        ("jdoe", "third"),
    ]:
        record_event(
            conn,
            openmrs_id=openmrs_id,
            trigger="slack_trust_command",
            trigger_src="alice",
            rule_name="rule",
            action="keycloak_add_groups",
            action_detail=action_detail,
            status="success",
            detail=None,
        )

    activity = get_recent_activity(conn, limit=10)

    assert [a["action_detail"] for a in activity] == ["third", "second", "first"]
    assert [a["openmrs_id"] for a in activity] == ["jdoe", "other-user", "jdoe"]


def test_get_recent_activity_respects_limit(conn):
    for i in range(5):
        record_event(
            conn,
            openmrs_id=f"user{i}",
            trigger="slack_trust_command",
            trigger_src="alice",
            rule_name="rule",
            action="keycloak_add_groups",
            action_detail=None,
            status="success",
            detail=None,
        )

    activity = get_recent_activity(conn, limit=2)

    assert len(activity) == 2


def test_get_recent_activity_returns_empty_list_when_no_rows(conn):
    assert get_recent_activity(conn, limit=10) == []


def test_trigger_src_id_round_trips_through_read_functions(conn):
    record_event(
        conn,
        openmrs_id="jdoe",
        trigger="slack_trust_command",
        trigger_src="alice",
        trigger_src_id="U0123456789",
        rule_name="rule",
        action="keycloak_add_groups",
        action_detail=None,
        status="success",
        detail=None,
    )

    events = get_recent_events(conn, "jdoe", limit=1)
    assert events[0]["trigger_src_id"] == "U0123456789"

    activity = get_recent_activity(conn, limit=1)
    assert activity[0]["trigger_src_id"] == "U0123456789"


def test_trigger_src_id_defaults_to_null_when_omitted(conn):
    record_event(
        conn,
        openmrs_id="jdoe",
        trigger="discourse_trust_level",
        trigger_src=None,
        rule_name="rule",
        action="keycloak_add_groups",
        action_detail=None,
        status="success",
        detail=None,
    )

    events = get_recent_events(conn, "jdoe", limit=1)
    assert events[0]["trigger_src_id"] is None

    activity = get_recent_activity(conn, limit=1)
    assert activity[0]["trigger_src_id"] is None


def test_record_event_rejects_unknown_status(conn):
    with pytest.raises(ValueError):
        record_event(
            conn,
            openmrs_id="jdoe",
            trigger="slack_trust_command",
            trigger_src="alice",
            rule_name="rule",
            action="keycloak_add_groups",
            action_detail=None,
            status="pending",
            detail=None,
        )
