#!/bin/bash
# PostToolUse hook (Write, Edit, MultiEdit, NotebookEdit).
# Appends the changed file path to a per-session list in the plugin data folder.
# No network access. Prints nothing.

input=$(cat | tr -d '\r\n')

json_str() {
  printf '%s' "$input" | sed -nE 's/.*"'"$1"'"[[:space:]]*:[[:space:]]*"(([^"\\]|\\.)*)".*/\1/p'
}

session=$(json_str session_id | tr -cd 'A-Za-z0-9_-')
path=$(json_str file_path)
[ -z "$path" ] && path=$(json_str notebook_path)
[ -z "$session" ] || [ -z "$path" ] && exit 0
[ -z "$CLAUDE_PLUGIN_DATA" ] && exit 0

# Undo JSON escaping of backslashes and quotes (Windows paths use "\\").
path=$(printf '%s' "$path" | sed 's/\\\(.\)/\1/g')

mkdir -p "$CLAUDE_PLUGIN_DATA" 2>/dev/null || exit 0
printf '%s\n' "$path" >> "$CLAUDE_PLUGIN_DATA/changed-$session.txt"
exit 0
