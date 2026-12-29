"""Findings from experts must reach the verdict in every tier and mode."""
import json
from unittest.mock import Mock, patch

import pytest

from ai_delegate.cli import main
from ai_delegate.client import BackendClient
from ai_delegate.debate.orchestrator import DebateOrchestrator, _resolve_client, parse_verdict_fields
from ai_delegate.models import ExpertResult, Finding, TaskConfig
from ai_delegate.party_mode import PartyDebate

TASKS = ["audit", "analyze", "architecture", "refactor", "migrate", "review"]


def fake_client(adjudicated):
    """Each expert reports its own finding; the adjudicator returns `adjudicated`."""
    client = Mock(spec=BackendClient)
    client.model = "glm-5:cloud"

    def run_json(prompt):
        if "neutral Judge" in prompt:
            return {"selected_verdict": 2, "confidence": 90, "reasoning": "r"}
        if "Adjudicator" in prompt.split("\n")[0]:
            return adjudicated
        return {"findings": [{"severity": "high", "issue": f"issue {hash(prompt)}"}]}

    client.run_json.side_effect = run_json
    return client


@pytest.mark.parametrize("task", TASKS)
@pytest.mark.parametrize("tier", ["auto", "fast", "standard", "deep"])
def test_expert_findings_survive_an_adjudicator_without_findings(task, tier):
    config = TaskConfig.from_task_type(task)
    verdict = DebateOrchestrator(fake_client({"critical_vulnerabilities": []}), config).analyze("x", tier=tier)
    assert len(verdict.findings) == len(config.experts) > 0


@pytest.mark.parametrize("tier", ["standard", "deep"])
def test_adjudicator_findings_and_lists_are_used(tier):
    client = fake_client({
        "findings": [{"severity": "low", "issue": "merged"}, "not an object"],
        "recommendations": ["r1", {"step": 2}],
        "action_items": "not a list",
    })
    verdict = DebateOrchestrator(client, TaskConfig.from_task_type("audit")).analyze("x", tier=tier)
    assert [f.issue for f in verdict.findings] == ["merged"]
    assert verdict.recommendations == ["r1", '{"step": 2}']
    assert verdict.action_items == []


def test_consensus_score_is_reported_for_deep():
    client = Mock(spec=BackendClient)
    client.model = "glm-5:cloud"
    client.run_json.return_value = {"findings": [{"severity": "high", "issue": "same"}]}
    verdict = DebateOrchestrator(client, TaskConfig.from_task_type("audit")).analyze("x")
    assert (verdict.tier_used, verdict.consensus_score) == ("deep", 1.0)


@pytest.mark.parametrize("task", TASKS)
def test_party_mode_keeps_findings(task):
    verdict = PartyDebate(fake_client({}), TaskConfig.from_task_type(task)).run("x")
    assert verdict.findings


@pytest.mark.parametrize("run", [
    lambda c, t: DebateOrchestrator(c, t).analyze("x", tier="fast"),
    lambda c, t: PartyDebate(c, t).run("x"),
])
def test_all_experts_failing_is_an_error_not_a_clean_result(run):
    client = Mock(spec=BackendClient)
    client.model = "glm-5:cloud"
    client.run_json.side_effect = RuntimeError("server down")
    with pytest.raises(RuntimeError, match="No expert completed"):
        run(client, TaskConfig.from_task_type("audit"))


@pytest.mark.parametrize("output", [["x"], {"findings": [{"severity": "high"}]}, {"findings": None}])
def test_unusable_adjudicator_output_falls_back(output):
    results = [ExpertResult("a", "audit", findings=[Finding("high", "XSS")])]
    assert [f.issue for f in parse_verdict_fields(output, results)["findings"]] == ["XSS"]


@pytest.mark.parametrize("raw", [{"title": "XSS"}, {"description": "XSS", "severity": None}])
def test_finding_accepts_other_names_for_the_issue(raw):
    finding = Finding.from_dict(raw)
    assert (finding.issue, finding.severity) == ("XSS", "medium")


def test_claude_session_runs_the_requested_model():
    executor = Mock()
    executor.check_available.return_value = True
    executor.execute.return_value = "ok"
    BackendClient(model="opus", cli_type="claude", executor=executor).run("p")
    cmd = executor.execute.call_args.args[0]
    assert cmd[cmd.index("--model") + 1] == "opus"


def test_expert_override_picks_the_backend_of_its_model():
    base = Mock(model="glm-5:cloud", fallback_model="sonnet", verbose=False, cli_type="ollama")
    config = TaskConfig.from_task_type("audit", expert_models={"owasp": "opus"})
    assert _resolve_client(base, config, "owasp").cli_type == "claude"


def test_stdout_is_only_json(tmp_path, capsys):
    source = tmp_path / "a.py"
    source.write_text("x = 1")
    result = {"task_type": "audit", "consensus_score": 1.0, "tier_used": "fast", "findings": [], "_run_id": 1}
    argv = ["ai-delegate", "audit", "--file", str(source), "--verbose", "--show-cost"]
    with patch("sys.argv", argv), patch("ai_delegate.cli.run_analysis", return_value=result), \
            patch("builtins.input", side_effect=EOFError):
        main()
    captured = capsys.readouterr()
    assert json.loads(captured.out) == result
    assert captured.err.count("tokens  $") == len(TaskConfig.from_task_type("audit").experts)


def test_directory_is_a_clear_error(tmp_path, capsys):
    with patch("sys.argv", ["ai-delegate", "audit", "--file", str(tmp_path)]), pytest.raises(SystemExit) as e:
        main()
    assert e.value.code == 1
    assert "is a directory" in capsys.readouterr().err
