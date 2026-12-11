# -*- coding: utf-8 -*-
"""Instruction ledger and keep-working check.

UserPromptSubmit: append the user's prompt, word for word, to a per-session
ledger file and tell Claude where it is and how many instructions it holds.

Stop, checked in this order:
0. Let Claude stop when the ledger is empty, when the user's last prompt asks
   it to stop or wait, or when the hourly limit of pushes is reached.
1. After each new prompt, block once and ask Claude to check every ledger item.
2. Let Claude stop when its reply ends with a question for the user.
3. Block when a task in the task list is still pending or in progress, when the
   reply has a table row marked "Not done", or when the reply says work is left.
   Words inside quotes, code, tables and negations are skipped.

Words are matched in English and Japanese. Reads only the hook input and the
session transcript. Writes only to the plugin data folder. No network access.
"""
import json
import os
import re
import sys
from datetime import datetime, timezone


def opt_int(name, default):
    try:
        v = int(float(str(os.environ.get(f"CLAUDE_PLUGIN_OPTION_{name}", "")).strip()))
        return v if v >= 0 else default
    except ValueError:
        return default


def opt_words(name):
    """Extra words from a comma-separated option, as one regex, or None."""
    words = [w.strip() for w in str(os.environ.get(f"CLAUDE_PLUGIN_OPTION_{name}", "")).split(",")]
    words = [re.escape(w) for w in words if w]
    return re.compile("|".join(words), re.I) if words else None


MAX_CONTINUES = opt_int("MAX_CONTINUES", 3)
MAX_LEFTOVER = 2
MAX_PER_HOUR = opt_int("MAX_PER_HOUR", 6)
EXTRA_STOP = opt_words("EXTRA_STOP_WORDS")
EXTRA_LEFTOVER = opt_words("EXTRA_LEFTOVER_WORDS")
OPEN = ("pending", "in_progress")
PLAN_TOOLS = ("TodoWrite", "mcp__ccd_turn__update_plan")
STOP_RE = re.compile(
    r"\b(stop|halt|cancel|pause|wait|that's all|done for now)\b"
    r"|止めて|止まれ|停止|中断|待って|やめて|中止|ストップ|終わり|終了|^\s*ok\s*$",
    re.I | re.M)
UNDONE_RE = re.compile(r"^\|.*(未済|not done|undone).*\|\s*$", re.I | re.M)
LEFTOVER_RE = re.compile(
    r"\b(not (yet )?(done|tested|verified|checked|finished)|remaining work|still to do|"
    r"next,? I will|I will .* next)\b"
    r"|未実施|未調査|未検証|未確認|未完了|未達|できていません|できませんでした|残作業|次に.*します|これから.*予定です",
    re.I)
NEGATED_RE = re.compile(
    r"\bno (remaining|work left)|nothing (is )?left|残りはありません|残っている作業はありません|ありません。?$",
    re.I)


def data_dir():
    d = os.environ.get("CLAUDE_PLUGIN_DATA")
    if not d:
        return None
    os.makedirs(d, exist_ok=True)
    return d


def safe_id(sid):
    return re.sub(r"[^A-Za-z0-9_-]", "", str(sid or ""))


def ledger_file(d, sid):
    return os.path.join(d, f"ledger-{sid}.md")


def count_items(path):
    try:
        with open(path, encoding="utf-8") as f:
            return sum(1 for line in f if line.startswith("## "))
    except OSError:
        return 0


def last_item(path):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return ""
    parts = re.split(r"^## .*$", text, flags=re.M)
    return parts[-1].strip() if len(parts) > 1 else ""


def on_prompt(data, d, sid):
    prompt = str(data.get("prompt") or "").strip()
    path = ledger_file(d, sid)
    if prompt and not prompt.startswith("<"):
        n = count_items(path) + 1
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        new = not os.path.exists(path)
        with open(path, "a", encoding="utf-8") as f:
            if new:
                f.write("# Instruction ledger (the user's prompts, word for word. "
                        "Every item is an instruction.)\n\n")
            f.write(f"## {n} ({ts})\n{prompt}\n\n")
    n = count_items(path)
    if not n:
        return
    msg = (f"Instruction ledger: this session has {n} user instruction(s) in {path}. "
           "Judge the work and its completion against all of them, not only the latest. "
           "Before you say the work is done, read the ledger and check every item.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                             "additionalContext": msg}}, ensure_ascii=False))


def read_transcript(path):
    entries = []
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    entries.append(json.loads(line))
                except ValueError:
                    pass
    except OSError:
        pass
    return entries


def tool_uses(entry):
    if entry.get("type") != "assistant":
        return []
    content = (entry.get("message") or {}).get("content") or []
    return [b for b in content if isinstance(b, dict) and b.get("type") == "tool_use"]


def apply_plan(state, name, inp):
    """Track the latest task list. Returns a list of (content, status)."""
    if name == "TodoWrite" and isinstance(inp.get("todos"), list):
        return [(str(t.get("content", "")), str(t.get("status", "pending"))) for t in inp["todos"]]
    if isinstance(inp.get("items"), list):
        return [(str(i.get("content", "")), str(i.get("status", "pending"))) for i in inp["items"]]
    state = list(state)
    st = [s for _, s in state]
    if inp.get("advance"):
        if "in_progress" in st:
            st[st.index("in_progress")] = "completed"
        if "pending" in st:
            st[st.index("pending")] = "in_progress"
    for k in inp.get("done") or []:
        if isinstance(k, int) and 1 <= k <= len(st):
            st[k - 1] = "completed"
    start = inp.get("start")
    if isinstance(start, int) and 1 <= start <= len(st):
        st[start - 1] = "in_progress"
    return [(c, s) for (c, _), s in zip(state, st)]


def last_text(entries):
    for entry in reversed(entries):
        if entry.get("type") != "assistant":
            continue
        content = (entry.get("message") or {}).get("content") or []
        texts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
        if texts:
            return "\n".join(texts).strip()
    return ""


def load_state(d, sid):
    try:
        with open(os.path.join(d, f"continue-{sid}.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_state(d, sid, st):
    with open(os.path.join(d, f"continue-{sid}.json"), "w", encoding="utf-8") as f:
        json.dump(st, f)


def leftover_lines(text):
    """Lines that say work is left. Quotes, code, tables and negations are skipped."""
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"`[^`]*`|「[^」]*」|\"[^\"]*\"", "", text)
    hits = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith(("|", ">")) or NEGATED_RE.search(s):
            continue
        if LEFTOVER_RE.search(s) or (EXTRA_LEFTOVER and EXTRA_LEFTOVER.search(s)):
            hits.append(s[:80])
    return hits


def block(reason, st, d, sid):
    st.setdefault("times", []).append(datetime.now(timezone.utc).timestamp())
    save_state(d, sid, st)
    print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))


def on_stop(data, d, sid):
    path = ledger_file(d, sid)
    n = count_items(path)
    last = last_item(path)
    if not n or STOP_RE.search(last) or (EXTRA_STOP and EXTRA_STOP.search(last)):
        return
    st = load_state(d, sid)
    now = datetime.now(timezone.utc).timestamp()
    st["times"] = [t for t in st.get("times", []) if now - t < 3600]
    if len(st["times"]) >= MAX_PER_HOUR:
        print(json.dumps({"systemMessage": "Instruction ledger: reached the limit of "
                          f"{MAX_PER_HOUR} pushes in one hour, so Claude may stop."}))
        save_state(d, sid, st)
        return
    if st.get("prompt") != n:
        st.update(prompt=n, count=0, checked=False, leftover=0)
    # 1. A new instruction came in this turn: ask for one check against the whole ledger.
    if (os.environ.get("CLAUDE_PLUGIN_OPTION_END_OF_TURN_CHECK") != "false"
            and not st.get("checked") and not data.get("stop_hook_active")):
        st["checked"] = True
        try:
            with open(path, encoding="utf-8") as f:
                ledger = f.read()
        except OSError:
            ledger = ""
        block("End-of-turn check. Go through every instruction below one by one. If anything is "
              "left, do it now with tools before you write about it. Write \"cannot be done\" only "
              "when you tried it and the user's own action or decision is truly needed, and then "
              "name the one action you need from them. Call something done only with evidence.\n\n"
              + ledger[-6000:], st, d, sid)
        return
    entries = read_transcript(data.get("transcript_path") or "")
    plan = []
    for entry in entries:
        for use in tool_uses(entry):
            if use.get("name") in PLAN_TOOLS:
                plan = apply_plan(plan, use.get("name"), use.get("input") or {})
    text = last_text(entries)
    # 2. A question for the user may end the turn.
    if text.endswith(("?", "？")):
        save_state(d, sid, st)
        return
    # 3. Unfinished tasks, "Not done" rows, or words that say work is left.
    open_steps = [c for c, s in plan if s in OPEN]
    rows = [m.group(0).strip()[:80] for m in UNDONE_RE.finditer(text)]
    left = leftover_lines(text) if st.get("leftover", 0) < MAX_LEFTOVER else []
    if (not open_steps and not rows and not left) or st.get("count", 0) >= MAX_CONTINUES:
        save_state(d, sid, st)
        return
    st["count"] = st.get("count", 0) + 1
    if left and not open_steps and not rows:
        st["leftover"] = st.get("leftover", 0) + 1
    parts = []
    if open_steps:
        parts.append("Unfinished tasks: " + "; ".join(open_steps[:8]))
    if rows:
        parts.append("Rows marked not done: " + "; ".join(rows[:8]))
    if left:
        parts.append("Your reply says work is left: " + "; ".join(left[:5]))
    reason = (". ".join(parts) + f". Compare them with the instruction ledger ({path}) and keep working "
              "until they are done. Do not repeat your previous reply; write only what you did next. "
              "If you need the user's decision, ask it as a question at the end of your reply.")
    block(reason, st, d, sid)


def main():
    if os.environ.get("CLAUDE_PLUGIN_OPTION_TASK_LEDGER") == "false":
        return
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    data = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
    d, sid = data_dir(), safe_id(data.get("session_id"))
    if not d or not sid:
        return
    event = data.get("hook_event_name")
    if event == "UserPromptSubmit":
        on_prompt(data, d, sid)
    elif event == "Stop":
        on_stop(data, d, sid)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never block Claude because of a bug in this hook
        print(f"task_ledger: {e!r}", file=sys.stderr)
