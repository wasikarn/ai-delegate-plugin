# Architecture Reference

## Component Architecture

```
DebateOrchestrator (thin coordinator)
├── ExpertRunner        # Parallel expert execution
│   └── ThreadPoolExecutor (shared pool)
├── ConsensusCalculator # Static consensus calculation
├── DebatePhase         # Expert debate rounds
└── Adjudicator         # Verdict synthesis + judge evaluation
```

## Design Patterns Used

| Pattern | Application |
|---------|-------------|
| Single Responsibility | Each class handles one concern |
| Composition | Components injected into orchestrator |
| Dependency Injection | Client and config via constructor |
| Object Pool | ThreadPoolExecutor shared across instances |
| Caching | ExpertResult.parsed_output property |

## Debate Flow

1. **Phase 1:** Experts analyze in parallel
2. **Phase 2:** Experts present & debate
3. **Phase 3:** Adjudicator synthesizes verdict
