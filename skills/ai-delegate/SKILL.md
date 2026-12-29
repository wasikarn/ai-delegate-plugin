---
name: ai-delegate
description: |
  Multi-agent debate system for code analysis. Domain experts (security, performance, architecture, refactor, migrate) analyze in parallel, debate findings, and an adjudicator synthesizes the final verdict. Plugin agents also cover testing, database and code quality. Runs on Ollama cloud models, with Claude as fallback. TRIGGER on security audit, performance analysis, architecture review, refactoring, migration, testing analysis.
license: MIT
compatibility: Python 3.10+. Ollama server; Claude CLI for fallback.
metadata:
  author: KoBig
  version: "0.3.0"
---

# AI Delegation Framework

Multi-agent delegation with domain expert debate.

## Quick Start

```bash
# Security audit
ai-delegate audit --tier fast --file src/auth.py

# Performance analysis
ai-delegate analyze --tier fast --file src/api.py

# Architecture review
ai-delegate architecture --tier fast --file src/service.py

# Refactoring analysis
ai-delegate refactor --tier fast --file src/legacy.py

# Migration analysis
ai-delegate migrate --tier fast --file src/client.py
```

Known limits:

- `standard` and `deep` return `findings: []` and `consensus_score: 0.0` from the CLI; the adjudicated text is only in
  `Verdict.raw_output` (Python API). `audit`, `architecture` and `migrate` use `deep` under `--tier auto`, so pass
  `--tier fast` to get findings from the CLI.
- `review` has no experts configured, so it reports nothing.
- `--file` takes one file. A directory fails.
- `--no-adaptive` is accepted but has no effect.
- The CLI prints a `Using: ...` line before the JSON.

For testing, code quality and database analysis, use the plugin agents (`testing-expert`, `code-quality-expert`,
`database-expert`); the CLI has no task for them.

## Domain Experts

| Domain | Experts | Focus |
|--------|---------|-------|
| **Security** | OWASP, Auth, Input | Vulnerabilities, secrets, OWASP Top 10 |
| **Performance** | Complexity, Database, Memory | Bottlenecks, queries, caching |
| **Architecture** | Patterns, SOLID, Scalability | Design, coupling, cohesion |
| **Refactor** | Simplification, Patterns | Code improvements, complexity reduction |
| **Migrate** | API, Dependencies | Migration risks, breaking changes |
| **Testing** | Coverage, Quality, Mocking | Test gaps, quality issues |
| **Code Quality** | Smells, Maintainability | Readability, standards, debt |
| **Database** | Schema, Queries, Migrations | Schema design, query optimization |

## Models

| Task | Model (via Ollama) |
|------|--------------------|
| audit, analyze | glm-5:cloud |
| architecture, refactor, migrate, review | kimi-k2.5:cloud |

When Ollama stays rate limited after 3 tries, the prompt goes to the `claude` CLI with `sonnet`.

## Architecture

```
ai-delegate <task> → BackendClient (SDK → localhost:11434) → DebateOrchestrator
├── ExpertRunner (parallel)
├── ConsensusCalculator (80% agreement threshold)
└── Adjudicator (same model) → final verdict
```

The Python package also has `ModelAssigner`, which gives each catalog agent an execution path:

| Path | When | Default model |
|------|------|-------|
| SDK | Agent has no file tools | kimi-k2.5:cloud |
| CLI (`AgentPool`) | File tools, standard domain, low/medium complexity | kimi-k2.5:cloud |
| Agent (Claude Code Agent tool) | File tools + architecture/migration or high complexity | sonnet |

## Quality Tiers

| Consensus | Tier | Process |
|-----------|------|---------|
| ≥ 90% | FAST | Output immediately |
| 70-90% | STANDARD | Debate + adjudication |
| < 70% | DEEP | Judge evaluation |

## CLI Commands

| Command | Domain | Use Case |
|---------|--------|----------|
| `audit` | Security | OWASP Top 10, auth, crypto |
| `analyze` | Performance | Bottlenecks, queries, memory |
| `architecture` | Architecture | Patterns, SOLID, coupling |
| `refactor` | Refactor | Complexity, smells, patterns |
| `migrate` | Migrate | API changes, dependencies |
| `review` | Multi-domain | No experts configured yet |

## Python API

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

## References

- [Setup & CLI Details](references/setup.md)
- [Domain Experts & Model Selection](references/domain-experts.md)
- [Quality Tiers](references/quality-tiers.md)
- [Python API](references/python-api.md)
- [Architecture Details](references/architecture.md)
- [Model Guide](references/models.md)
- [CLI Reference](references/cli-reference.md)
