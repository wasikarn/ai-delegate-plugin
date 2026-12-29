# AI Delegate Plugin

Claude Code plugin for multi-agent AI delegation with domain expert debate.

## Architecture

```
cli.py (task type → default model) → BackendClient → DebateOrchestrator
├── ExpertRunner (parallel)
│   ├── OWASP Expert → findings
│   ├── Auth Expert → findings
│   └── Input Expert → findings
├── ConsensusCalculator (80% agreement threshold)
└── Adjudicator (same model as the client) → final verdict
```

## Model Selection

### Default Models (via Ollama)

| Task | Model | CLI |
|------|-------|-----|
| audit | glm-5:cloud | Ollama |
| analyze | glm-5:cloud | Ollama |
| architecture | kimi-k2.5:cloud | Ollama |
| review | kimi-k2.5:cloud | Ollama |
| refactor | kimi-k2.5:cloud | Ollama |
| migrate | kimi-k2.5:cloud | Ollama |

### Fallback

Ollama stays rate limited after 3 tries → `claude` CLI with `sonnet`. Other Ollama errors raise.

## Constants Reference

All values centralized in `ai_delegate/constants.py`:

```python
from ai_delegate.constants import (
    Models,              # Model name strings
    TokenLimits,         # LOW=2000, MEDIUM=4000, HIGH=8000
    ComplexityThresholds, # LOW_LINES=100, MEDIUM_LINES=500
    QualityThresholds,    # FAST=90%, STANDARD=70%
    RetryConfig,         # MAX_RETRIES=3, API_TIMEOUT=60
    TimeoutConfig,       # SUBPROCESS=60s, SDK_LOCAL=60s, SDK_CLOUD=180s
    CLIPriority,         # OLLAMA=1, CLAUDE=2, GLM=3
    TaskTypes,           # AUDIT, ANALYZE, ARCHITECTURE, etc.
    WorkerConstants,     # DEFAULT_MAX_WORKERS=4
)
```

## Quality Tiers

| Consensus | Tier | Process |
|-----------|------|---------|
| ≥ 90% | FAST | Output immediately |
| 70-90% | STANDARD | Debate + adjudication |
| < 70% | DEEP | Judge evaluation |

**Always DEEP:** audit, architecture, migrate

## Key Files

- `ai_delegate/constants.py` - All centralized constants
- `ai_delegate/model_assigner.py` - ModelAssigner: agent → execution path (SDK, CLI, Agent) and model
- `ai_delegate/model_selector.py` - Model lookup helpers over `MODEL_INFO`
- `ai_delegate/debate/orchestrator.py` - Debate orchestration, heterogeneous models, sparse topology
- `ai_delegate/models.py` - TaskConfig dataclass (expert_models, sparse_topology_k)
- `ai_delegate/client.py` - BackendClient: Anthropic SDK → Ollama proxy (localhost:11434) with fallback

## Debate Quality Features

### Heterogeneous Models (`TaskConfig.expert_models`)

Per-expert model override. The override keeps the session client's `cli_type`, so give an Ollama session only Ollama models:

```python
config = TaskConfig.from_task_type("audit", expert_models={
    "owasp": "glm-5:cloud",
    "auth": "kimi-k2.5:cloud",
})
```

### Sparse Topology (`TaskConfig.sparse_topology_k`)

Limit each expert to see only `k` peers' findings in debate (reduces token cost):

```python
config = TaskConfig.from_task_type("audit", sparse_topology_k=2)
# Each expert sees 2 peers' findings instead of all N-1
```

- `None` (default) = full topology, all experts see all peers
- `k=2` = 2-3.3× token reduction for large expert pools

## Testing

```bash
python -m pytest tests/ -v --cov=ai_delegate
```

## No Hardcoding Rule

All configuration values must reference `constants.py`:

- Model names → `Models.*`
- Token limits → `TokenLimits.*`
- Thresholds → `QualityThresholds.*` / `ComplexityThresholds.*`
- Task types → `TaskTypes.*`
- Worker config → `WorkerConstants.*`
