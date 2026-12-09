# Machine Tag and File Reveal

A Claude Code plugin with two small features for people who use Claude Code on more than one computer.

## Features

### 1. Machine tag in the session title

When a session has a title, the plugin adds a short machine tag in square brackets to the start of it, for example `[Win] Fix login bug`, `[MacBookPro] Fix login bug` or `[MacStudio] Fix login bug`. This makes it easy to tell which computer a session runs on.

- Windows: `Win`
- macOS: the model name from `system_profiler SPHardwareDataType` with spaces removed (`MacBookPro`, `MacBookAir`, `MacStudio`, `Macmini`, `iMac`, `MacPro`)
- Linux: `Linux`

You can set your own tag with the `pc_label` option. The plugin never replaces a title. When a title exists, the plugin adds the prefix only if the title does not already start with the tag. When a session has no title yet, the plugin builds one from the tag and the first 30 characters of your first prompt, for example `[Win] Fix the login bug on the`. The title is set with the documented `sessionTitle` hook output of the `SessionStart` and `UserPromptSubmit` events.

### 2. Show and open changed files when a turn ends

While Claude works, the plugin records the path of every file changed by the `Write`, `Edit`, `MultiEdit` and `NotebookEdit` tools. When Claude finishes the turn, the plugin shows the full path of each created or updated file and the folders that contain them. It then opens each folder once: in File Explorer (`explorer.exe`) on Windows, in Finder (`open`) on macOS, and with `xdg-open` on Linux if it is installed. Turn off folder opening with the `open_folders` option. The paths are still shown.

## Installation

In Claude Code 2.1.275 or later, run:

```
/plugin install machine-tag-file-reveal --marketplace mujikp/machine-tag-for-claude-code
```

To try it without installing, download or clone this repository. Then start Claude Code with the plugin folder:

```
claude --plugin-dir /path/to/machine-tag-file-reveal
```

Before you use it, check the plugin with this command:

```
claude plugin validate /path/to/machine-tag-file-reveal
```

## Options

| Option | Type | Default | Meaning |
| --- | --- | --- | --- |
| `pc_label` | string | empty (auto) | Tag placed inside `[ ]` |
| `open_folders` | boolean | `true` | Open the folders when a turn ends |

## What the plugin runs, stores and sends

- Runs only the three Bash scripts in `scripts/`, started by the hooks in `hooks/hooks.json`. On Windows they run in the Git Bash that Claude Code uses.
- Commands it calls: `sed`, `awk`, `tr`, `dirname`, `uname`, `cygpath` (Windows), `system_profiler` (macOS, to read the model name), `explorer.exe` (Windows), `open` (macOS), `xdg-open` (Linux).
- Stores one text file per session, `changed-<session id>.txt`, in the plugin data folder (`CLAUDE_PLUGIN_DATA`). It holds the changed file paths and is deleted at the end of each turn.
- Sends nothing over the network. It makes no HTTP requests and reads no credentials.

## Requirements

Claude Code with plugin support. On Windows, Git for Windows (Git Bash), which Claude Code already requires.

## License

MIT. See `LICENSE`.
