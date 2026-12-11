# Machine Tag and File Reveal

A Claude Code plugin with three features: a machine tag in the session title, a list of the files Claude changed with their folders opened, and an instruction ledger that keeps Claude working until your tasks are done. It works in English and Japanese.

## Features

### 1. Machine tag in the session title

When a session has a title, the plugin adds a short machine tag in square brackets to the start of it, for example `[Win] Fix login bug`, `[MacBookPro] Fix login bug` or `[MacStudio] Fix login bug`. This makes it easy to tell which computer a session runs on.

- Windows: `Win`
- macOS: the model name from `system_profiler SPHardwareDataType` with spaces removed (`MacBookPro`, `MacBookAir`, `MacStudio`, `Macmini`, `iMac`, `MacPro`)
- Linux: `Linux`

You can set your own tag with the `pc_label` option. The plugin never replaces a title. When a title exists, the plugin adds the prefix only if the title does not already start with the tag. When a session has no title yet, the plugin builds one from the tag and the first 30 characters of your first prompt, for example `[Win] Fix the login bug on the`. The title is set with the documented `sessionTitle` hook output of the `SessionStart` and `UserPromptSubmit` events.

### 2. Show and open changed files when a turn ends

While Claude works, the plugin records the path of every file changed by the `Write`, `Edit`, `MultiEdit` and `NotebookEdit` tools. When Claude finishes the turn, the plugin shows the full path of each created or updated file and the folders that contain them. It then opens each folder once: in File Explorer (`explorer.exe`) on Windows, in Finder (`open`) on macOS, and with `xdg-open` on Linux if it is installed. Turn off folder opening with the `open_folders` option. The paths are still shown.

### 3. Instruction ledger and keep working until tasks are done

Each prompt you send is added, word for word, to a ledger file for the session. Claude is told where the ledger is and how many instructions it holds, so it checks its work against all of them, not only the latest one.

When Claude tries to end its turn, the plugin checks these things in order:

1. **Claude may stop** when your last prompt asks it to stop or wait (for example `stop`, `wait`, `cancel`, `止めて`, `待って`, `中止`), or when the hourly limit is reached.
2. **Once after each new prompt**, Claude is asked to go through every ledger item and do what is left before it ends the turn.
3. **Claude may stop** when its reply ends with a question for you (`?` or `？`).
4. **Claude keeps working** when a task in its task list is still pending or in progress, when its reply has a table row marked `Not done` or `未済`, or when its reply says work is left (for example `not verified yet`, `Next, I will`, `未検証`, `次に〜します`). Words inside quotes, code blocks and tables are skipped. So are sentences that say nothing is left, such as `There is no remaining work` or `残りはありません`.

To prevent endless loops, one prompt can push Claude at most 3 times, and one session at most 6 times an hour. This feature needs Python 3. Without Python 3 it does nothing, and the other features still work.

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
| `task_ledger` | boolean | `true` | Turn the instruction ledger on or off |
| `end_of_turn_check` | boolean | `true` | Ask Claude once after each prompt to check every ledger item |
| `max_continues` | number | `3` | Pushes per prompt for unfinished tasks or leftover words. `0` turns them off |
| `max_per_hour` | number | `6` | Upper limit of pushes in one hour for one session |
| `extra_stop_words` | string | empty | Extra words, separated by commas, that let Claude stop |
| `extra_leftover_words` | string | empty | Extra words, separated by commas, that mean work is left |

### Adjusting the ledger

Set the options when you enable the plugin, or later in the `/plugin` menu.

- **Claude keeps going too often.** Lower `max_continues` (for example `1`), or set `end_of_turn_check` to `false`.
- **Claude stops too early.** Raise `max_continues` and `max_per_hour`.
- **You use other words to stop Claude.** Add them to `extra_stop_words`, for example `enough, そこまで`.
- **Claude reports leftovers in other words.** Add them to `extra_leftover_words`, for example `TODO, pending, 保留`.
- **You do not want this feature.** Set `task_ledger` to `false`.

Matching ignores letter case. The built-in words are in `STOP_RE` and `LEFTOVER_RE` at the top of `scripts/task_ledger.py`. You can edit them in your own copy.

## What the plugin runs, stores and sends

- Runs only the scripts in `scripts/`, started by the hooks in `hooks/hooks.json`: four Bash scripts and one Python 3 script (`task_ledger.py`). On Windows they run in the Git Bash that Claude Code uses.
- Commands it calls: `sed`, `awk`, `tr`, `dirname`, `uname`, `cygpath` (Windows), `system_profiler` (macOS, to read the model name), `explorer.exe` (Windows), `open` (macOS), `xdg-open` (Linux).
- Stores one text file per session, `changed-<session id>.txt`, in the plugin data folder (`CLAUDE_PLUGIN_DATA`). It holds the changed file paths and is deleted at the end of each turn. The ledger feature also stores `ledger-<session id>.md`, which holds your prompts, and `continue-<session id>.json`, which counts the pushes. It reads the session transcript to find the task list and the last reply.
- Sends nothing over the network. It makes no HTTP requests and reads no credentials.

## Requirements

Claude Code with plugin support. On Windows, Git for Windows (Git Bash), which Claude Code already requires. Python 3 for the instruction ledger.

## License

MIT. See `LICENSE`.
