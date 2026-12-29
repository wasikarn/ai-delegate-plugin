# CLI Reference

## Task Types

| Task | Description | Default Model |
|------|-------------|---------------|
| `audit` | Security audit (OWASP, auth, input) | glm-5:cloud |
| `analyze` | Performance analysis | glm-5:cloud |
| `architecture` | Architecture review | kimi-k2.5:cloud |
| `refactor` | Refactoring analysis | kimi-k2.5:cloud |
| `migrate` | Migration analysis | kimi-k2.5:cloud |
| `review` | Code review (correctness, OWASP, complexity, SOLID) | kimi-k2.5:cloud |

## Options

| Option | Description |
|--------|-------------|
| `--tier <tier>` | Quality tier: auto, fast, standard, deep |
| `--model <model>` | Override default model |
| `--file <path>` | Read content from file |
| `--output <format>` | Output format: json (default), text |
| `--verbose, -v` | Enable verbose logging |
| `--format <format>` | json, adr, risk-matrix, playbook, perf-profile (overrides `--output`) |
| `--elicit <lens>` | pre-mortem, first-principles, inversion, red-team, constraint-removal, all |
| `--mode <mode>` | solo (default) or party |
| `--flow <preset>` | quick, standard, bmad, enterprise (overrides `--tier` and `--elicit`) |
| `--checkpoint` | Findings grouped by severity |
| `--show-cost` | Estimated token usage and cost |
| `--no-rating` | Skip the rating prompt |

Subcommands: `rate`, `search`, `catalog`, `assess`, `consensus`, `assign`, `memory check`. Run each with `--help`.

Known limits: see [SKILL.md](../SKILL.md).

## Input Methods

```bash
# Pipe via stdin (quick snippets)
echo "user_input = request.GET['id']" | ai-delegate audit

# Read from file
ai-delegate audit --file src/auth.py

# One file per run
ai-delegate architecture --file src/service.py
```

## Examples

### Security Audit

```bash
# Quick security audit
echo "password = request.POST['pwd']" | ai-delegate audit

# Full file audit with deep tier
ai-delegate audit --tier deep --file src/auth.py

# Custom model for security
ai-delegate audit --model glm-5:cloud --file src/auth.py
```

### Performance Analysis

```bash
# Performance analysis
ai-delegate analyze --file src/api.py

# Deep performance analysis
ai-delegate analyze --tier deep --file src/api.py
```

### Architecture Review

```bash
# Review architecture documentation
ai-delegate architecture --file ./docs/architecture.md

# Review a source file
ai-delegate architecture --file src/service.py
```

### Output Formats

```bash
# JSON (default, machine-readable)
ai-delegate audit --file src/auth.py

# Text (human-readable)
ai-delegate audit --output text --file src/auth.py

# Verbose logging
ai-delegate analyze -v --file src/api.py
```

## Output Format

**JSON (default)**, here with `--tier fast`. Stdout holds only the result; progress, cost and the rating prompt go to stderr:

```json
{
  "task_type": "audit",
  "consensus_score": 1.0,
  "tier_used": "fast",
  "findings": [
    {"severity": "high", "issue": "SQL injection"}
  ],
  "recommendations": [],
  "action_items": []
}
```

**Text:**

```
Task: audit
Tier: fast
Consensus: 100%

Findings:
  [high] SQL injection
```
