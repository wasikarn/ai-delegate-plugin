# Quality Tiers

Consensus-based processing levels.

## Tier Selection

| Consensus | Tier | Process |
|-----------|------|---------|
| ≥ 90% | FAST | Output consensus immediately |
| 70-90% | STANDARD | Debate + adjudication |
| < 70% | DEEP | Judge evaluation |

## Default Tiers by Task

| Task | Default Tier | Reason |
|------|--------------|--------|
| audit | DEEP | Security requires thoroughness |
| architecture | DEEP | Design decisions critical |
| migrate | DEEP | Migration risks high impact |
| review | Consensus-based | Balanced approach |
| analyze | Consensus-based | Performance varies |
| refactor | Consensus-based | Improvements incremental |
