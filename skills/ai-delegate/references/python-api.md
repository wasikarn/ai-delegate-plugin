# Python API

## Basic Usage

```python
from ai_delegate import BackendClient, ComplexityAssessor, DebateOrchestrator, TaskConfig

content = open("src/auth.py").read()

# Rule-based size and keyword score, no AI call
score = ComplexityAssessor.assess(content, "auth.py")
print(score.level, score.domains)  # "low" | "medium" | "high"

# BackendClient uses the Anthropic SDK against the local Ollama server
config = TaskConfig.from_task_type("audit")
client = BackendClient(model=config.default_model)
verdict = DebateOrchestrator(client=client, task_config=config).analyze(content, tier="auto")

print(verdict.tier_used, verdict.consensus_score)
for finding in verdict.findings:
    print(finding.severity, finding.issue)
```

In `standard` and `deep`, `verdict.raw_output` also holds the full adjudicator JSON. `analyze` raises `RuntimeError` when every expert fails.

## Per-expert Models and Sparse Topology

```python
from ai_delegate import TaskConfig

config = TaskConfig.from_task_type(
    "audit",
    expert_models={"owasp": "glm-5:cloud", "auth": "kimi-k2.5:cloud"},
    sparse_topology_k=2,  # each expert sees 2 peers in the debate
)
```

## Route Catalog Agents to Execution Paths

```python
from pathlib import Path

from ai_delegate import (
    AgentCatalog, AgentExecutor, AgentExecutorConfig, AgentPool,
    ComplexityAssessor, ExecutionPath, ModelAssigner,
)

agents = AgentCatalog().for_domains(["security"])
complexity = ComplexityAssessor.assess_files([Path("src/auth.py")])
assignments = ModelAssigner.assign_all(agents, complexity)

pool = AgentPool(AgentExecutor(AgentExecutorConfig(repo_path=Path("."))))
results = pool.run_parallel(
    [a for a in assignments if a.path == ExecutionPath.CLI],
    task="audit src/auth.py for security issues",
)
```

## Model Lookup

```python
from ai_delegate import get_model_for_task

get_model_for_task("refactor")                       # "gemma4:31b-cloud"
get_model_for_task("architecture", budget_mode=True)  # "glm-5:cloud"
```

The CLI does not use these helpers. It reads `DEFAULT_MODELS`, which differs for some tasks (`refactor`: kimi-k2.5:cloud).
