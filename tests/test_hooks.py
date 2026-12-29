import re
import subprocess
import json
import pytest
from pathlib import Path

HOOK = Path(__file__).parent.parent / "hooks" / "validate-ai-command.sh"


def run_hook(command: str) -> dict:
    """Run hook with a fake Bash tool_input and return parsed output."""
    payload = json.dumps({"tool_input": {"command": command}})
    result = subprocess.run(
        ["bash", str(HOOK)],
        input=payload,
        capture_output=True,
        text=True,
    )
    try:
        return json.loads(result.stdout) if result.stdout.strip() else {}
    except json.JSONDecodeError:
        return {"exit_code": result.returncode, "stdout": result.stdout}


class TestHookAllowsNonAiDelegate:
    def test_mkdir_with_ai_delegate_in_path_is_allowed(self):
        """mkdir of a path containing 'ai-delegate' must not be blocked."""
        result = run_hook("mkdir -p /path/to/ai-delegate-plugin/docs/plans")
        assert result == {}

    def test_ls_ai_delegate_dir_is_allowed(self):
        result = run_hook("ls /Users/dev/ai-delegate-plugin/src")
        assert result == {}

    def test_cat_file_in_ai_delegate_dir_is_allowed(self):
        result = run_hook("cat /home/user/ai-delegate-plugin/README.md")
        assert result == {}

    def test_grep_inside_ai_delegate_dir_is_allowed(self):
        result = run_hook("grep -r 'pattern' /path/ai-delegate-plugin/")
        assert result == {}


class TestHookBlocksInvalidAiDelegateTask:
    def test_unknown_task_is_denied(self):
        result = run_hook("ai-delegate unknown-task --file src/main.py")
        assert result.get("hookSpecificOutput", {}).get("permissionDecision") == "deny"

    @pytest.mark.parametrize("task", ["test", "quality", "database"])
    def test_task_the_cli_does_not_have_is_denied(self, task):
        result = run_hook(f"ai-delegate {task} --file src/main.py")
        assert result.get("hookSpecificOutput", {}).get("permissionDecision") == "deny"

    def test_ai_delegate_without_task_is_denied(self):
        result = run_hook("ai-delegate --file src/main.py")
        assert result.get("hookSpecificOutput", {}).get("permissionDecision") == "deny"


class TestHookAllowsValidAiDelegateCommands:
    @pytest.mark.parametrize("task", ["audit", "analyze", "architecture", "refactor", "migrate", "review"])
    def test_valid_task_with_file_is_allowed(self, task):
        result = run_hook(f"ai-delegate {task} --file src/main.py")
        assert result == {}

    def test_version_flag_is_allowed(self):
        result = run_hook("ai-delegate --version")
        assert result == {}

    def test_help_flag_is_allowed(self):
        result = run_hook("ai-delegate --help")
        assert result == {}

    @pytest.mark.parametrize("sub", ["rate --last y", "search xss", "catalog --json", "assess --file a.py", "memory check"])
    def test_subcommands_are_allowed(self, sub):
        assert run_hook(f"ai-delegate {sub}") == {}


@pytest.mark.parametrize("prompt,agent", [
    ("improve unit test coverage", "testing-expert"),
    ("check readability", "code-quality-expert"),
    ("look at the schema", "database-expert"),
])
def test_prompt_hook_suggests_an_agent_when_the_cli_has_no_task(prompt, agent):
    hook = HOOK.parent / "detect-analysis-task.sh"
    out = subprocess.run(["bash", str(hook)], input=json.dumps({"prompt": prompt}), capture_output=True, text=True).stdout
    context = json.loads(out)["hookSpecificOutput"]["additionalContext"]
    assert agent in context
    assert "ai-delegate " not in context
    assert (HOOK.parent.parent / "agents" / f"{agent}.md").exists()


@pytest.mark.parametrize("agent", sorted(p.stem for p in (HOOK.parent.parent / "agents").glob("*.md")))
def test_expert_hook_runs_for_the_plugin_agent_name(agent):
    """Claude Code sends plugin agents as "<plugin>:<agent>"."""
    name = f"ai-delegate:{agent}"
    entry = json.loads((HOOK.parent / "hooks.json").read_text())["hooks"]["SubagentStart"][0]
    assert re.search(entry["matcher"], name)
    out = subprocess.run(["bash", str(HOOK.parent / "expert-context.sh")], input=json.dumps({"agent_type": name}), capture_output=True, text=True).stdout
    assert "Focus on" in json.loads(out)["hookSpecificOutput"]["additionalContext"]


def test_every_hook_script_is_registered():
    registered = re.findall(r"hooks/([\w-]+\.sh)", (HOOK.parent / "hooks.json").read_text())
    assert sorted(registered) == sorted(p.name for p in HOOK.parent.glob("*.sh"))
