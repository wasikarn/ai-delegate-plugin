# AI Delegate Plugin

**Multi-agent AI delegation framework with domain expert debate.**

[![Version](https://img.shields.io/badge/version-0.0.2-blue.svg)](https://github.com/wasikarn/ai-delegate-plugin)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![checks](https://github.com/wasikarn/ai-delegate-plugin/actions/workflows/checks.yml/badge.svg?branch=develop)](https://github.com/wasikarn/ai-delegate-plugin/actions/workflows/checks.yml)

---

## Idea & Concept

**Problem:** Single AI agents miss issues that domain experts would catch. Running multiple full analyses is expensive.

**Solution:** Domain experts run in parallel on Ollama cloud models, debate their findings, and an adjudicator writes the verdict.

```
┌─────────────────────────────────────────────────────┐
│  Input: code.py                                     │
│                                                      │
│  Task type → default model (constants.py)           │
│       ↓                                              │
│  Expert Runner (parallel)                           │
│       ├── OWASP Expert → findings                    │
│       ├── Auth Expert → findings                     │
│       └── Input Expert → findings                    │
│       ↓                                              │
│  Consensus Calculator (≥90% agree = FAST tier)      │
│       ↓                                              │
│  Adjudicator (same model) → final verdict           │
└─────────────────────────────────────────────────────┘
```

**Cost:** the default models run on an Ollama cloud subscription, not per-token billing. The CLI calls Claude only as the rate-limit fallback, or when you pass a Claude model.

---

## Features

### 🎯 Model Selection

Each task type has a default model (`DEFAULT_MODELS` in `constants.py`); `--model` overrides it:

- **Ollama** (glm-5:cloud, kimi-k2.5:cloud) - Anthropic SDK via localhost:11434 proxy
- **Claude** (sonnet) - `claude` CLI, used when Ollama stays rate limited

### 🎭 Multi-Agent Debate System

- Domain experts analyze in parallel
- Debate findings for consensus
- Adjudicator synthesizes final verdict
- Quality tiers: FAST (≥90%), STANDARD (70-90%), DEEP (<70%)

### 🧩 Heterogeneous Models (per-expert model selection)

Assign different models to different experts. All of them run on the same backend as the session client:

```python
config = TaskConfig.from_task_type("audit", expert_models={
    "owasp": "glm-5:cloud",
    "auth": "kimi-k2.5:cloud",
})
```

### 🕸️ Sparse Topology (k-limited peer visibility)

Reduce token costs in debate by limiting how many peers each expert sees:

```python
config = TaskConfig.from_task_type("audit", sparse_topology_k=2)
# Each expert sees only 2 peers instead of all N-1 → 2-3.3× token reduction
```

### 🪝 Hooks System

- **UserPromptSubmit** - Keyword detection for analysis tasks
- **PreToolUse** - Validate ai-delegate commands
- **PostToolUse** - Suggest an audit after a sensitive file changes
- **SubagentStart/Stop** - Context injection + quality gates
- **Stop** - Log finding counts to stderr
- **PostCompact** - Restore debate context

---

## Installation

### Option 1: CLI Commands (Recommended)

```bash
# Add marketplace
claude plugin marketplace add wasikarn/ai-delegate-plugin

# Install plugin
claude plugin install ai-delegate
```

### Option 2: Manual Settings

Add to your `~/.claude/settings.json`:

```json
{
  "plugins": {
    "marketplaces": [
      "https://github.com/wasikarn/ai-delegate-plugin.git"
    ]
  }
}
```

Then restart Claude Code.

### Option 3: Local Development

```json
{
  "plugins": {
    "marketplaces": [
      "/path/to/ai-delegate-plugin"
    ]
  }
}
```

### Python Package Setup

One-time installation (required for CLI commands):

```bash
# Core package
pip install -e /path/to/ai-delegate-plugin --break-system-packages

# Anthropic SDK, required for Ollama models (the default)
pip install -e '/path/to/ai-delegate-plugin[sdk]' --break-system-packages

# For development with test dependencies
pip install -e '/path/to/ai-delegate-plugin[dev]'
```

> **Note:** The SessionStart hook was removed to reduce overhead when used alongside other plugins (like OMC). Run the installation command once manually instead.

Verify:

```bash
ai-delegate --version
```

### Ollama Setup (for GLM/Kimi cloud models)

The plugin calls Ollama via the Anthropic SDK (not subprocess), so you need:

```bash
# Start Ollama server
ollama serve
```

Cloud models (`:cloud` suffix — `glm-5:cloud`, `kimi-k2.5:cloud`) are proxied to the cloud and do **not** require `ollama pull`. They use a 180s timeout; local models use 60s.

---

## Quick Start

### CLI Usage

```bash
# Security audit (--tier fast returns the findings, see Known Limitations)
ai-delegate audit --tier fast --file src/auth.py

# Performance analysis
ai-delegate analyze --tier fast --file src/api.py

# Architecture review
ai-delegate architecture --tier fast --file src/architecture.md

# Override model
ai-delegate audit --tier fast --model kimi-k2.5:cloud --file src/auth.py

# Use deep tier explicitly
ai-delegate audit --tier deep --file src/auth.py

# Version info
ai-delegate --version
```

### Python API

```python
from ai_delegate import BackendClient, ComplexityAssessor, DebateOrchestrator, TaskConfig

content = open("src/auth.py").read()

# Rule-based size and keyword score, no AI call
score = ComplexityAssessor.assess(content, "auth.py")
print(score.level, score.domains)  # "low" | "medium" | "high"

# BackendClient uses the Anthropic SDK against the local Ollama server
config = TaskConfig.from_task_type("audit")
client = BackendClient(model=config.default_model)
verdict = DebateOrchestrator(client=client, task_config=config).analyze(content, tier="fast")

print(verdict.tier_used, verdict.consensus_score)
for finding in verdict.findings:
    print(finding.severity, finding.issue)
```

---

## Known Limitations

- `standard` and `deep` return `findings: []` and `consensus_score: 0.0` from the CLI; the adjudicated text is only in
  `Verdict.raw_output` (Python API). `audit`, `architecture` and `migrate` use `deep` under `--tier auto`, so pass
  `--tier fast` to get findings from the CLI.
- `review` has no experts configured, so it reports nothing.
- `--file` takes one file. A directory fails.
- `--no-adaptive` is accepted but has no effect.
- The CLI prints a `Using: ...` line before the JSON.

---

## Configuration

The package reads no environment variables. Pass the model with `--model` or `BackendClient(model=...)`.

### Token Optimization

```json
// ~/.claude/settings.json
{
  "env": {
    "MAX_THINKING_TOKENS": "8000",
    "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE": "75",
    "CLAUDE_CODE_SUBAGENT_MODEL": "haiku"
  }
}
```

### .claudeignore

Create `.claudeignore` in your project root:

```gitignore
# Dependencies
node_modules/
__pycache__/
.venv/

# Build outputs
dist/
build/
*.egg-info/

# Generated files
*.generated.*

# Test fixtures
tests/fixtures/
**/__snapshots__/

# Lock files
package-lock.json
poetry.lock
```

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  CLI: task type → default model → BackendClient             │
│  Example: "audit" → glm-5:cloud via Ollama                 │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                 DebateOrchestrator                           │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐ │
│  │              ExpertRunner (Parallel)                   │ │
│  │                                                        │ │
│  │  OWASP Expert ───┐                                    │ │
│  │  Auth Expert ────┼──► DebatePhase                     │ │
│  │  Input Expert ───┘         │                          │ │
│  │                             ▼                          │ │
│  │                      Adjudicator                       │ │
│  │                             │                          │ │
│  │                             ▼                          │ │
│  │                     Consensus + Verdict               │ │
│  └────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

---

## Hooks

| Hook | Event | Action |
|------|-------|--------|
| `detect-analysis-task.sh` | UserPromptSubmit | Detect keywords, suggest skill |
| `validate-ai-command.sh` | PreToolUse/Bash | Validate ai-delegate commands |
| `expert-context.sh` | SubagentStart | Inject domain context |
| `expert-gate.sh` | SubagentStop | Quality gate for expert outputs |
| `auto-audit.sh` | PostToolUse/Write | Suggest an audit for sensitive files |
| `analysis-summary.sh` | Stop | Log finding counts to stderr |
| `restore-debate-context.sh` | PostCompact | Restore debate context |

---

## Domain Experts

| Domain | Experts | Focus |
|--------|---------|-------|
| **Security** | OWASP, Auth, Input | Vulnerabilities, secrets, OWASP Top 10 |
| **Performance** | Complexity, Database, Memory | Bottlenecks, queries, caching |
| **Architecture** | Patterns, SOLID, Scalability | Design, coupling, cohesion |
| **Refactor** | Simplification, Patterns | Code improvements |
| **Migrate** | API, Dependencies | Migration risks |

---

## Quality Tiers

| Consensus | Tier | Process |
|-----------|------|---------|
| ≥ 90% | FAST | Output consensus immediately |
| 70-90% | STANDARD | Debate + adjudication |
| < 70% | DEEP | Judge evaluation |

**Defaults:** `audit/architecture/migrate` → DEEP, others → consensus-based

---

## Complexity Detection

`ComplexityAssessor` (CLI: `ai-delegate assess --file <path>`) scores content by rule:

| Level | Rule |
|-------|------|
| **low** | <100 lines |
| **medium** | 100-499 lines, or more than 5 security terms |
| **high** | ≥500 lines |

`ModelAssigner` uses the level to choose an execution path per agent. The CLI analysis tasks do not use it.

---

## Constants API

All configuration values are centralized in `constants.py`:

```python
from ai_delegate.constants import (
    Models,               # Model name constants
    TokenLimits,          # Token limits (2000, 4000, 8000)
    ComplexityThresholds, # Line thresholds (100, 500)
    QualityThresholds,    # Consensus thresholds (70, 90, 80%)
    RetryConfig,          # Retry/timeout constants
    TimeoutConfig,        # Per-backend timeouts (SDK_CLOUD=180s, SUBPROCESS=60s)
    WorkerConstants,      # Worker configuration
    CLIPriority,          # Fallback priority (1-3)
    TaskTypes,            # Task type constants
    ExpertDomains,        # Expert domain constants
    DEFAULT_MODELS,       # Task-to-model mapping
    CLI_STRENGTHS,        # CLI capability mapping
)

# Example usage
model = Models.GLM_5_CLOUD
max_tokens = TokenLimits.MEDIUM_MAX_TOKENS  # 4000
task = TaskTypes.AUDIT
threshold = QualityThresholds.CONSENSUS_PERCENTAGE  # 80
max_workers = WorkerConstants.DEFAULT_MAX_WORKERS  # 4
```

---

## Test Coverage

```bash
python -m pytest tests/ -v --cov=ai_delegate
```

---

## Project Structure

```
ai-delegate-plugin/
├── ai_delegate/
│   ├── __init__.py          # Public API
│   ├── cli.py                # CLI entry point
│   ├── client.py             # AI client implementations
│   ├── config.py             # Task configurations
│   ├── constants.py          # Centralized constants
│   ├── models.py             # Data models
│   ├── complexity.py         # Rule-based complexity score
│   ├── model_assigner.py     # Agent → execution path and model
│   └── debate/
│       └── orchestrator.py   # Debate orchestration
├── agents/                   # Domain expert agents
│   ├── security-expert.md
│   ├── performance-expert.md
│   └── architecture-expert.md
├── commands/                 # Slash commands
│   └── ai-delegate.md
├── skills/
│   └── ai-delegate/
│       ├── SKILL.md          # Skill definition
│       └── references/       # Reference documentation
├── hooks/
│   ├── hooks.json           # Hook configuration
│   ├── detect-analysis-task.sh
│   ├── validate-ai-command.sh
│   ├── expert-context.sh
│   ├── expert-gate.sh
│   ├── auto-audit.sh
│   ├── analysis-summary.sh
│   └── restore-debate-context.sh
├── tests/
│   ├── test_client.py
│   └── test_orchestrator.py
├── docs/
│   ├── architecture-flow.md
│   └── research-application.md
├── .claudeignore
├── CLAUDE.md                 # Claude Code instructions
├── CONTRIBUTING.md
├── LICENSE
├── CHANGELOG.md
├── README.md
└── pyproject.toml
```

---

## Documentation

- [Architecture Flow](docs/architecture-flow.md) - How components interact
- [Research Application](docs/research-application.md) - Token optimization research (April 2026 record)

---

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'feat: add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## License

MIT License - see [LICENSE](LICENSE) for details.

---

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for version history.

---

## Acknowledgments

- Research from Claude Code Optimization, Multi-Agent Systems, Token Efficiency
- Inspired by multi-agent debate frameworks
- Built for Claude Code plugin ecosystem
