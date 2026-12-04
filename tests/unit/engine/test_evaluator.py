from src.audit.db import get_connection
from src.engine import evaluator
from src.engine.models import Action, ActionResult, Rule, RuleSet, Trigger, TriggerEvent


def test_registries_are_populated_on_import():
    assert "slack_trust_command" in evaluator.TRIGGER_MATCHERS
    assert "slack_revoke_command" in evaluator.TRIGGER_MATCHERS
    assert "webhook" in evaluator.TRIGGER_MATCHERS
    assert "workflow" in evaluator.TRIGGER_MATCHERS
    assert "keycloak_add_groups" in evaluator.ACTION_EXECUTORS
    assert "keycloak_remove_groups" in evaluator.ACTION_EXECUTORS


def make_rule(name, trigger_types, *, enabled=True, action_type="keycloak_add_groups"):
    return Rule(
        name=name,
        enabled=enabled,
        triggers=[Trigger(type=t) for t in trigger_types],
        actions=[Action(type=action_type, groups=["jira-users"])],
    )


def test_evaluate_matches_rule_with_multiple_triggers_on_either_one():
    rule = make_rule("multi", ["workflow", "slack_trust_command"])
    rule_set = RuleSet(rules=[rule])
    event = TriggerEvent(type="slack_trust_command", openmrs_id="jdoe")

    matched = evaluator.evaluate(rule_set, event)

    assert matched == [rule]


def test_evaluate_skips_disabled_rule():
    rule = make_rule("disabled", ["slack_trust_command"], enabled=False)
    rule_set = RuleSet(rules=[rule])
    event = TriggerEvent(type="slack_trust_command", openmrs_id="jdoe")

    assert evaluator.evaluate(rule_set, event) == []


def test_evaluate_matches_multiple_independent_rules():
    rule_a = make_rule("a", ["slack_trust_command"])
    rule_b = make_rule("b", ["slack_trust_command"])
    rule_set = RuleSet(rules=[rule_a, rule_b])
    event = TriggerEvent(type="slack_trust_command", openmrs_id="jdoe")

    matched = evaluator.evaluate(rule_set, event)

    assert matched == [rule_a, rule_b]


def test_evaluate_unregistered_trigger_type_never_matches():
    rule = make_rule("future", ["github_contribution"])
    rule_set = RuleSet(rules=[rule])
    event = TriggerEvent(type="github_contribution", openmrs_id="jdoe")

    assert evaluator.evaluate(rule_set, event) == []


def test_evaluate_logs_event_and_matched_rule_names_at_debug(caplog):
    rule = make_rule("grant", ["slack_trust_command"])
    rule_set = RuleSet(rules=[rule])
    event = TriggerEvent(type="slack_trust_command", openmrs_id="jdoe", source="alice")

    with caplog.at_level("DEBUG"):
        evaluator.evaluate(rule_set, event)

    messages = [r.message for r in caplog.records]
    assert any("slack_trust_command" in m and "jdoe" in m for m in messages)
    assert any("grant" in m for m in messages)


def test_evaluate_logs_no_match_at_debug(caplog):
    rule_set = RuleSet(rules=[])
    event = TriggerEvent(type="slack_trust_command", openmrs_id="jdoe")

    with caplog.at_level("DEBUG"):
        evaluator.evaluate(rule_set, event)

    assert any("no rules matched" in r.message for r in caplog.records)


def test_evaluate_logs_no_match_at_info_for_a_resolved_event(caplog):
    rule_set = RuleSet(rules=[])
    event = TriggerEvent(
        type="workflow", name="trusted", openmrs_id="jdoe", source="https://talk.openmrs.org"
    )

    with caplog.at_level("INFO"):
        evaluator.evaluate(rule_set, event)

        info_records = [r for r in caplog.records if r.levelname == "INFO"]
        assert len(info_records) == 1
        message = info_records[0].message
        assert "no rule matched" in message
        assert "workflow" in message
        assert "trusted" in message
        assert "jdoe" in message
        assert "talk.openmrs.org" in message


def test_execute_rule_dispatches_to_registered_executor_and_audits(tmp_path, monkeypatch):
    calls = []

    def fake_executor(action, event, dry_run):
        calls.append((action.type, event.openmrs_id, dry_run))
        return ActionResult(status="success", detail="ok", action_detail='["jira-users"]')

    monkeypatch.setitem(evaluator.ACTION_EXECUTORS, "keycloak_add_groups", fake_executor)

    rule = make_rule("grant", ["slack_trust_command"])
    event = TriggerEvent(type="slack_trust_command", openmrs_id="jdoe", source="alice")
    conn = get_connection(str(tmp_path / "audit.db"))

    results = evaluator.execute_rule(rule, event, conn=conn)

    assert calls == [("keycloak_add_groups", "jdoe", False)]
    assert [r.status for r in results] == ["success"]

    row = conn.execute("SELECT rule_name, trigger_src, status FROM audit_log").fetchone()
    assert row == ("grant", "alice", "success")


def test_execute_rule_passes_dry_run_through_to_executor(tmp_path, monkeypatch):
    calls = []

    def fake_executor(action, event, dry_run):
        calls.append(dry_run)
        return ActionResult(status="dry_run" if dry_run else "success", detail="ok")

    monkeypatch.setitem(evaluator.ACTION_EXECUTORS, "keycloak_add_groups", fake_executor)

    rule = make_rule("grant", ["slack_trust_command"])
    event = TriggerEvent(type="slack_trust_command", openmrs_id="jdoe", source="alice")
    conn = get_connection(str(tmp_path / "audit.db"))

    results = evaluator.execute_rule(rule, event, conn=conn, dry_run=True)

    assert calls == [True]
    assert [r.status for r in results] == ["dry_run"]

    row = conn.execute("SELECT status FROM audit_log").fetchone()
    assert row == ("dry_run",)


def test_execute_rule_records_failure_and_continues_when_executor_raises(tmp_path, monkeypatch):
    def broken_executor(action, event, dry_run):
        raise RuntimeError("boom")

    monkeypatch.setitem(evaluator.ACTION_EXECUTORS, "keycloak_add_groups", broken_executor)

    rule = Rule(
        name="two actions",
        enabled=True,
        triggers=[Trigger(type="slack_trust_command")],
        actions=[
            Action(type="keycloak_add_groups", groups=["jira-users"]),
            Action(type="keycloak_add_groups", groups=["confluence-users"]),
        ],
    )
    event = TriggerEvent(type="slack_trust_command", openmrs_id="jdoe", source="alice")
    conn = get_connection(str(tmp_path / "audit.db"))

    results = evaluator.execute_rule(rule, event, conn=conn)

    assert [r.status for r in results] == ["failure", "failure"]
    assert "boom" in results[0].detail

    rows = conn.execute("SELECT status FROM audit_log").fetchall()
    assert len(rows) == 2


def test_execute_rule_logs_action_attempt_and_result_at_debug(tmp_path, monkeypatch, caplog):
    def fake_executor(action, event, dry_run):
        return ActionResult(status="success", detail="ok")

    monkeypatch.setitem(evaluator.ACTION_EXECUTORS, "keycloak_add_groups", fake_executor)

    rule = make_rule("grant", ["slack_trust_command"])
    event = TriggerEvent(type="slack_trust_command", openmrs_id="jdoe", source="alice")
    conn = get_connection(str(tmp_path / "audit.db"))

    with caplog.at_level("DEBUG"):
        evaluator.execute_rule(rule, event, conn=conn)

    messages = [r.message for r in caplog.records]
    assert any("executing action" in m and "grant" in m and "keycloak_add_groups" in m for m in messages)
    assert any("action result" in m and "success" in m for m in messages)


def test_execute_rule_logs_failure_result_at_debug(tmp_path, monkeypatch, caplog):
    def broken_executor(action, event, dry_run):
        raise RuntimeError("boom")

    monkeypatch.setitem(evaluator.ACTION_EXECUTORS, "keycloak_add_groups", broken_executor)

    rule = make_rule("grant", ["slack_trust_command"])
    event = TriggerEvent(type="slack_trust_command", openmrs_id="jdoe")
    conn = get_connection(str(tmp_path / "audit.db"))

    with caplog.at_level("DEBUG"):
        evaluator.execute_rule(rule, event, conn=conn)

    messages = [r.message for r in caplog.records]
    assert any("action result" in m and "failure" in m and "boom" in m for m in messages)


def test_execute_rule_logs_success_outcome_at_info(tmp_path, monkeypatch, caplog):
    def fake_executor(action, event, dry_run):
        return ActionResult(status="success", detail="Added 'jdoe' to: jira-users")

    monkeypatch.setitem(evaluator.ACTION_EXECUTORS, "keycloak_add_groups", fake_executor)

    rule = make_rule("grant", ["slack_trust_command"])
    event = TriggerEvent(type="slack_trust_command", openmrs_id="jdoe", source="alice")
    conn = get_connection(str(tmp_path / "audit.db"))

    with caplog.at_level("INFO"):
        evaluator.execute_rule(rule, event, conn=conn)

        info_records = [r for r in caplog.records if r.levelname == "INFO"]
        assert len(info_records) == 1
        message = info_records[0].message
        assert "alice" in message
        assert "jdoe" in message
        assert "grant" in message
        assert "keycloak_add_groups" in message
        assert "success" in message


def test_execute_rule_logs_no_change_outcome_at_info(tmp_path, monkeypatch, caplog):
    def fake_executor(action, event, dry_run):
        return ActionResult(status="no_change", detail="'jdoe' is already a member of: jira-users")

    monkeypatch.setitem(evaluator.ACTION_EXECUTORS, "keycloak_add_groups", fake_executor)

    rule = make_rule("grant", ["slack_trust_command"])
    event = TriggerEvent(type="slack_trust_command", openmrs_id="jdoe", source="alice")
    conn = get_connection(str(tmp_path / "audit.db"))

    with caplog.at_level("INFO"):
        evaluator.execute_rule(rule, event, conn=conn)

        info_records = [r for r in caplog.records if r.levelname == "INFO"]
        assert len(info_records) == 1
        assert "no_change" in info_records[0].message


def test_execute_rule_logs_dry_run_outcome_at_info(tmp_path, monkeypatch, caplog):
    def fake_executor(action, event, dry_run):
        return ActionResult(status="dry_run", detail="Would add 'jdoe' to: jira-users")

    monkeypatch.setitem(evaluator.ACTION_EXECUTORS, "keycloak_add_groups", fake_executor)

    rule = make_rule("grant", ["slack_trust_command"])
    event = TriggerEvent(type="slack_trust_command", openmrs_id="jdoe", source="alice")
    conn = get_connection(str(tmp_path / "audit.db"))

    with caplog.at_level("INFO"):
        evaluator.execute_rule(rule, event, conn=conn, dry_run=True)

        info_records = [r for r in caplog.records if r.levelname == "INFO"]
        assert len(info_records) == 1
        assert "dry_run" in info_records[0].message


def test_execute_rule_logs_failure_outcome_at_info(tmp_path, monkeypatch, caplog):
    def broken_executor(action, event, dry_run):
        raise RuntimeError("boom")

    monkeypatch.setitem(evaluator.ACTION_EXECUTORS, "keycloak_add_groups", broken_executor)

    rule = make_rule("grant", ["slack_trust_command"])
    event = TriggerEvent(type="slack_trust_command", openmrs_id="jdoe", source="alice")
    conn = get_connection(str(tmp_path / "audit.db"))

    with caplog.at_level("INFO"):
        evaluator.execute_rule(rule, event, conn=conn)

        info_records = [r for r in caplog.records if r.levelname == "INFO"]
        assert len(info_records) == 1
        assert "failure" in info_records[0].message
        assert "boom" in info_records[0].message


def test_execute_rule_unknown_action_type_is_recorded_as_failure(tmp_path):
    rule = make_rule("unknown action", ["slack_trust_command"], action_type="not_a_real_action")
    event = TriggerEvent(type="slack_trust_command", openmrs_id="jdoe")
    conn = get_connection(str(tmp_path / "audit.db"))

    results = evaluator.execute_rule(rule, event, conn=conn)

    assert results[0].status == "failure"
    assert "not_a_real_action" in results[0].detail


def test_execute_rule_records_event_source_id_in_audit_row(tmp_path, monkeypatch):
    def fake_executor(action, event, dry_run):
        return ActionResult(status="success", detail="ok")

    monkeypatch.setitem(evaluator.ACTION_EXECUTORS, "keycloak_add_groups", fake_executor)

    rule = make_rule("grant", ["slack_trust_command"])
    event = TriggerEvent(
        type="slack_trust_command",
        openmrs_id="jdoe",
        source="alice",
        source_id="U0123456789",
    )
    conn = get_connection(str(tmp_path / "audit.db"))

    evaluator.execute_rule(rule, event, conn=conn)

    row = conn.execute("SELECT trigger_src, trigger_src_id FROM audit_log").fetchone()
    assert row == ("alice", "U0123456789")


def test_execute_rule_continues_and_logs_error_when_audit_write_raises(
    tmp_path, monkeypatch, caplog
):
    calls = []

    def fake_executor(action, event, dry_run):
        calls.append(action.type)
        return ActionResult(status="success", detail="ok")

    monkeypatch.setitem(evaluator.ACTION_EXECUTORS, "keycloak_add_groups", fake_executor)

    def broken_record_event(*args, **kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr(evaluator, "record_event", broken_record_event)

    rule = Rule(
        name="two actions",
        enabled=True,
        triggers=[Trigger(type="slack_trust_command")],
        actions=[
            Action(type="keycloak_add_groups", groups=["jira-users"]),
            Action(type="keycloak_add_groups", groups=["confluence-users"]),
        ],
    )
    event = TriggerEvent(type="slack_trust_command", openmrs_id="jdoe", source="alice")
    conn = get_connection(str(tmp_path / "audit.db"))

    with caplog.at_level("ERROR"):
        results = evaluator.execute_rule(rule, event, conn=conn)

    assert calls == ["keycloak_add_groups", "keycloak_add_groups"]
    assert [r.status for r in results] == ["success", "success"]

    error_records = [r for r in caplog.records if r.levelname == "ERROR"]
    assert len(error_records) == 2
    assert all("disk full" in r.message for r in error_records)
