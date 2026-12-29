#!/bin/bash
# expert-context.sh - Inject the focus areas for domain expert agents
# The output format lives in agents/<name>.md only

set -euo pipefail

INPUT=$(cat)

AGENT_TYPE=$(echo "$INPUT" | jq -r '.agent_type // empty' 2>/dev/null || echo "")
CWD=$(echo "$INPUT" | jq -r '.cwd // empty' 2>/dev/null || echo "")

# Claude Code names a plugin agent "<plugin>:<agent>"
case "${AGENT_TYPE#ai-delegate:}" in
    security-expert)
        CONTEXT="You are analyzing code for security vulnerabilities.
Focus on OWASP Top 10, input validation, authentication, and secret detection." ;;
    performance-expert)
        CONTEXT="You are analyzing code for performance issues.
Focus on algorithm complexity, database queries, caching, and memory usage." ;;
    architecture-expert)
        CONTEXT="You are analyzing code architecture.
Focus on SOLID principles, design patterns, coupling, and cohesion." ;;
    refactor-expert)
        CONTEXT="You are analyzing code for refactoring opportunities.
Focus on complexity reduction, code smells, and refactoring patterns." ;;
    migrate-expert)
        CONTEXT="You are analyzing code migration risks.
Focus on API changes, dependency updates, and breaking changes." ;;
    testing-expert)
        CONTEXT="You are analyzing test coverage and quality.
Focus on coverage gaps, test quality, mocking patterns, and edge cases." ;;
    code-quality-expert)
        CONTEXT="You are analyzing code quality and maintainability.
Focus on code smells, readability, standards compliance, and technical debt." ;;
    database-expert)
        CONTEXT="You are analyzing database schema, queries, and migrations.
Focus on schema design, query optimization, index usage, and migration safety." ;;
    *)
        exit 0 ;;
esac

if [ -f "$CWD/pyproject.toml" ]; then
    CONTEXT="$CONTEXT

Project context: See $CWD/pyproject.toml for stack details."
fi

jq -n --arg ctx "$CONTEXT" '{
    hookSpecificOutput: {
        hookEventName: "SubagentStart",
        additionalContext: $ctx
    }
}'
