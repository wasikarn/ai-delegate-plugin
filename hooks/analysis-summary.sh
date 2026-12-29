#!/bin/bash
# analysis-summary.sh - Log analysis session summary to stderr on session end
# Stop hook: must exit 0 silently (no hookSpecificOutput — invalid for Stop event)

set -euo pipefail

# Read hook input
INPUT=$(cat)

# Check for analysis-related transcript
TRANSCRIPT_PATH=$(echo "$INPUT" | jq -r '.transcript_path // empty' 2>/dev/null || echo "")

# If no transcript, exit silently
if [ -z "$TRANSCRIPT_PATH" ] || [ ! -f "$TRANSCRIPT_PATH" ]; then
    exit 0
fi

# Check if ai-delegate was used in session
if ! grep -q "ai-delegate" "$TRANSCRIPT_PATH" 2>/dev/null; then
    exit 0
fi

# Count findings by severity (rough estimation from transcript)
# Findings sit inside JSON strings there, so their quotes are escaped: \"severity\": \"high\"
count_severity() {
    { grep -oE "\"severity\\\\*\":[[:space:]]*\\\\*\"($1)\\\\*\"" "$TRANSCRIPT_PATH" || true; } | wc -l | tr -d ' '
}
HIGH_COUNT=$(count_severity "high|critical")
MEDIUM_COUNT=$(count_severity "medium")
LOW_COUNT=$(count_severity "low")

# Log to stderr (Stop hook must not write to stdout)
echo "[ai-delegate] Session summary: HIGH=${HIGH_COUNT} MEDIUM=${MEDIUM_COUNT} LOW=${LOW_COUNT}" >&2

exit 0
