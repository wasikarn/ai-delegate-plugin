# Setup

One-time installation:

```bash
pip install -e "${CLAUDE_PLUGIN_ROOT}[sdk]" --break-system-packages
```

Verify: `ai-delegate --version`

## Backends

| Backend | Needs | Models | Use |
|---------|-------|--------|-----|
| Ollama | `ollama serve` on localhost:11434 | glm-5:cloud, kimi-k2.5:cloud, gemma4:31b-cloud | Default |
| Claude | `claude` CLI | haiku, sonnet, opus | Rate-limit fallback, or `--model sonnet` |

## Rate Limiting

Max retries: 3 (2s → 4s → 8s). Then the prompt goes to the `claude` CLI with `sonnet`.
