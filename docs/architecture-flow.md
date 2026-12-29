# Architecture Flow

Claude Code as main orchestrator with ai-delegate-plugin as enhancement layer.

## Flow Diagram

```
User
  │
  ▼
┌─────────────────────────────────────────────────────────────┐
│                      Claude Code                              │
│                   (Main Orchestrator)                         │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │                    Plugins                            │   │
│  │  ┌─────────────────────────────────────────────┐    │   │
│  │  │         ai-delegate-plugin                  │    │   │
│  │  │                                              │    │   │
│  │  │  Skills:                                     │    │   │
│  │  │  - ai-delegate (auto-trigger on keywords)   │    │   │
│  │  │                                              │    │   │
│  │  │  Agents:                                     │    │   │
│  │  │  - security-expert                          │    │   │
│  │  │  - performance-expert                       │    │   │
│  │  │  - architecture-expert                       │    │   │
│  │  │                                              │    │   │
│  │  │  Hooks:                                      │    │   │
│  │  │  - UserPromptSubmit → keyword detection      │    │   │
│  │  │  - SubagentStart → context injection         │    │   │
│  │  │  - etc.                                      │    │   │
│  │  └─────────────────────────────────────────────┘    │   │
│  └──────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
  │
  │ (when user says: "audit this file" or "security review")
  │
  ▼
┌─────────────────────────────────────────────────────────────┐
│                ai-delegate (Python Package)                  │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │              Model Selection                          │   │
│  │                                                       │   │
│  │  "audit" → glm-5:cloud via Ollama                    │   │
│  └──────────────────────────────────────────────────────┘   │
  │
  ▼
┌─────────────────────────────────────────────────────────────┐
│              Ollama server (localhost:11434)                 │
│                  (External AI Service)                        │
│                                                              │
│  Called through the Anthropic SDK                           │
└─────────────────────────────────────────────────────────────┘
```

## Component Roles

| Component | Role | Responsibility |
|-----------|------|----------------|
| **User** | Initiator | Sends requests to Claude Code |
| **Claude Code** | Main Orchestrator | Conversation, decides when to invoke plugins |
| **ai-delegate-plugin** | Enhancement Layer | Skills, Agents, Hooks for code analysis |
| **Python Package** | Implementation | Model selection, Debate Orchestrator, Experts |
| **Ollama** (Claude fallback) | External AI | Delegated analysis tasks |

## Trigger Flow

### 1. User Request

```
User: "ช่วย audit ไฟล์นี้หน่อย src/auth.py"
```

### 2. Hook Detection (UserPromptSubmit)

```bash
# hooks/detect-analysis-task.sh
# Detects: "audit", "security", "vulnerability"
# Suggests: "ai-delegate audit --file <path>"
```

### 3. Claude Code Decision

Claude Code recognizes the task and invokes:

- Skill: `ai-delegate`
- Or Agent: `security-expert`

### 4. Python Package Execution

```python
from ai_delegate import DEFAULT_MODELS, BackendClient

client = BackendClient(model=DEFAULT_MODELS["audit"])  # glm-5:cloud
```

### 5. External AI Call

`BackendClient` sends each prompt through the Anthropic SDK to `http://localhost:11434`.

### 6. Debate Process

```
ExpertRunner (parallel)
    │
    ├── OWASP Expert ─────┐
    ├── Auth Expert ──────┼──► DebatePhase
    └── Input Expert ─────┘        │
                                   ▼
                            Adjudicator
                                   │
                                   ▼
                            Consensus + Verdict
```

### 7. Result Return

```
Claude Code receives findings → Presents to user
```

## Hook Events

| Event | When | Action |
|-------|------|--------|
| `UserPromptSubmit` | User sends prompt | Detect analysis keywords |
| `PreToolUse/Bash` | Before Bash command | Validate ai-delegate commands |
| `PostToolUse/Write` | After file edit | Suggest an audit for sensitive files |
| `SubagentStart` | Expert spawns | Inject domain context |
| `SubagentStop` | Expert finishes | Validate output format |
| `Stop` | Claude finishes | Log finding counts to stderr |

## Agent Orchestration

```
Claude Code
    │
    ├─► Spawns Agent (security-expert)
    │       │
    │       ├─► Hook: SubagentStart → inject context
    │       │
    │       └─► Analyzes code
    │               │
    │               └─► Hook: SubagentStop → validate output
    │
    └─► Receives findings from all experts
            │
            └─► Synthesizes final response to user
```

## Data Flow

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Claude    │────►│ ai-delegate │────►│   Ollama    │
│    Code     │     │   Plugin    │     │   server    │
└─────────────┘     └─────────────┘     └─────────────┘
       │                   │                    │
       │                   │                    │
       ▼                   ▼                    ▼
  Conversation        Analysis           Expert Debates
    Context          Request              + Verdict
       │                   │                    │
       │                   │                    │
       └───────────────────┴────────────────────┘
                           │
                           ▼
                    Final Response
                    to User
```

## Fallback Chain

```
Ollama (task default model)
    │
    └─► Still rate limited after 3 tries → Claude CLI (sonnet)
```

## Key Points

1. **Claude Code is always the entry point** - User interacts with Claude Code
2. **Plugin enhances capabilities** - ai-delegate adds domain expertise
3. **Each task has a default model** - `--model` overrides it
4. **Hooks automate** - Detect keywords, inject context, validate output
5. **Agents parallelize** - Multiple experts analyze simultaneously
6. **External AIs do the heavy lifting** - Ollama models run the analysis
