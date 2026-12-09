#!/bin/bash
# SessionStart / UserPromptSubmit hook.
# Adds "[<machine tag>] " to the start of the current session title.
# When a title exists (input field "session_title") it only prefixes it.
# When there is none, the first prompt's first 30 characters become the title.
# No network access. Reads stdin JSON, writes one JSON object to stdout.

input=$(cat | tr -d '\r\n')

# JSON string value of a top-level key, still JSON-escaped.
json_str() {
  printf '%s' "$input" | sed -nE 's/.*"'"$1"'"[[:space:]]*:[[:space:]]*"(([^"\\]|\\.)*)".*/\1/p'
}

event=$(json_str hook_event_name)
title=$(json_str session_title)
if [ -z "$title" ]; then
  # Untitled session: on the first prompt, build a title from its first
  # 30 characters, so the session still gets "[tag] ...".
  [ "$event" = "UserPromptSubmit" ] || exit 0
  export LC_ALL=C.UTF-8
  prompt=$(json_str prompt | sed -E 's/\\u[0-9a-fA-F]{4}/ /g; s/\\./ /g; s/[[:space:]]+/ /g; s/^ //')
  title="${prompt:0:30}"
  title="${title% }"
  [ -z "$title" ] && title="New session"
fi

tag="$CLAUDE_PLUGIN_OPTION_PC_LABEL"
if [ -z "$tag" ]; then
  case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*|Windows_NT) tag="Win" ;;
    Darwin)
      model=$(system_profiler SPHardwareDataType 2>/dev/null | sed -nE 's/^[[:space:]]*Model Name:[[:space:]]*//p' | head -n 1)
      tag=$(printf '%s' "${model:-Mac}" | tr -d ' ')
      ;;
    Linux) tag="Linux" ;;
    *) tag="PC" ;;
  esac
fi
# Keep the tag JSON-safe.
tag=$(printf '%s' "$tag" | tr -d '"\\[]')
[ -z "$tag" ] && exit 0

case "$title" in
  "[$tag]"*) exit 0 ;;
esac

printf '{"hookSpecificOutput":{"hookEventName":"%s","sessionTitle":"[%s] %s"}}\n' "$event" "$tag" "$title"
exit 0
