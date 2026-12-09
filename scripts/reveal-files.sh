#!/bin/bash
# Stop hook. Runs when Claude finishes a turn.
# If files were created or edited during the turn, shows their full paths to the
# user (systemMessage) and opens each containing folder once:
#   Windows: explorer.exe   macOS: open (Finder)   Linux: xdg-open if present
# Then clears the list. No network access.

input=$(cat | tr -d '\r\n')

json_str() {
  printf '%s' "$input" | sed -nE 's/.*"'"$1"'"[[:space:]]*:[[:space:]]*"(([^"\\]|\\.)*)".*/\1/p'
}

session=$(json_str session_id | tr -cd 'A-Za-z0-9_-')
[ -z "$session" ] || [ -z "$CLAUDE_PLUGIN_DATA" ] && exit 0
list="$CLAUDE_PLUGIN_DATA/changed-$session.txt"
[ -s "$list" ] || exit 0

files=$(awk '!seen[$0]++' "$list")
rm -f "$list"

os=$(uname -s)
folders=""
while IFS= read -r f; do
  [ -z "$f" ] && continue
  case "$os" in
    MINGW*|MSYS*|CYGWIN*)
      d=$(dirname "$(cygpath -u "$f" 2>/dev/null || printf '%s' "$f")")
      d=$(cygpath -w "$d" 2>/dev/null || printf '%s' "$d") ;;
    *) d=$(dirname "$f") ;;
  esac
  folders="$folders$d"$'\n'
done <<EOF
$files
EOF
folders=$(printf '%s' "$folders" | awk 'NF && !seen[$0]++')

# Open only plain existing folders. Never hand the opener something it could
# run: an app or bundle folder, a URL, or a value that looks like an option.
safe_dir() {
  p="$1"
  case "$os" in MINGW*|MSYS*|CYGWIN*) p=$(cygpath -u "$1" 2>/dev/null || printf '%s' "$1") ;; esac
  case "$p" in -*|*://*) return 1 ;; esac
  [ -d "$p" ] && [ ! -L "$p" ] || return 1
  case "$p" in
    *.app|*.app/|*.bundle|*.bundle/|*.prefPane|*.prefPane/|*.saver|*.saver/|*.workflow|*.workflow/|*.plugin|*.plugin/|*.kext|*.kext/) return 1 ;;
  esac
  [ -e "$p/Contents/Info.plist" ] && return 1
  return 0
}

if [ "$CLAUDE_PLUGIN_OPTION_OPEN_FOLDERS" != "false" ]; then
  while IFS= read -r d; do
    [ -z "$d" ] && continue
    safe_dir "$d" || continue
    case "$os" in
      MINGW*|MSYS*|CYGWIN*) (explorer.exe "$d" >/dev/null 2>&1 &) ;;
      Darwin) (open "$d" >/dev/null 2>&1 &) ;;
      *) command -v xdg-open >/dev/null 2>&1 && (xdg-open "$d" >/dev/null 2>&1 &) ;;
    esac
  done <<EOF
$folders
EOF
fi

esc() { sed -e 's/\\/\\\\/g' -e 's/"/\\"/g' | awk '{printf "%s\\n", $0}'; }
msg="Files created or updated:\n$(printf '%s\n' "$files" | esc)Folders:\n$(printf '%s\n' "$folders" | esc)"
printf '{"systemMessage":"%s"}\n' "$msg"
exit 0
