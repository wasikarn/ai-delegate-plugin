---
name: ai-delegate
description: Multi-agent code analysis with domain experts. Use for security audits, performance analysis, architecture reviews, refactoring and migration analysis. Analyzes code through multiple expert perspectives and synthesizes findings.
argument-hint: <task> [--file <path>] [--model <model>] [--tier <tier>]
allowed-tools: ["Read", "Grep", "Glob", "Bash"]
---

# AI Delegate Command

Multi-agent code analysis with domain expert debate system.

## Tasks

| Task | Description | Domains |
|------|-------------|---------|
| `audit` | Security audit | OWASP, Auth, Input |
| `analyze` | Performance analysis | Complexity, Database, Memory |
| `architecture` | Design review | Patterns, SOLID, Scalability |
| `review` | Code review | No experts configured yet |
| `refactor` | Refactoring analysis | Simplification, Patterns |
| `migrate` | Migration risks | API, Dependencies |

## Options

```
--file <path>      File to analyze (not a directory)
--model <model>    Override model selection
--tier <tier>      Quality tier: auto, fast, standard, deep
```

## Examples

```bash
# Security audit
ai-delegate audit --tier fast --file src/auth.py

# Performance analysis with specific model
ai-delegate analyze --tier fast --file src/api.py --model kimi-k2.5:cloud

# Architecture review
ai-delegate architecture --tier fast --file src/service.py
```

## How It Works

1. **Task type** sets the default model; `--model` overrides it
2. **Expert Runner** spawns domain experts in parallel
3. **Debate Phase** experts discuss findings
4. **Adjudicator** synthesizes final verdict

## Quality Tiers

| Consensus | Tier | Process |
|-----------|------|---------|
| ≥ 90% | FAST | Output immediately |
| 70-90% | STANDARD | Debate + adjudication |
| < 70% | DEEP | Judge evaluation |

## References

Known limits are in `skills/ai-delegate/SKILL.md`. See `skills/ai-delegate/references/` for detailed documentation on:

- Setup and CLI options
- Domain experts and model selection
- Quality tiers
- Python API usage
