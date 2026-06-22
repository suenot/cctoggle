---
description: Toggle all Claude Code plugins + user MCP servers off/on (cctoggle)
argument-hint: "off | on | status | restore-backup [--keep a,b] [names...]"
allowed-tools: Bash(python3:*), Bash(cctoggle:*)
---

Run the cctoggle utility with the arguments below and report the result tersely.

Resolve the script path in this order: if `cctoggle` is on PATH use it, else use
`$HOME/projects/claude/cctoggle.py`. Command:

```
python3 "$HOME/projects/claude/cctoggle.py" $ARGUMENTS
```

Arguments passed: `$ARGUMENTS` (default to `status` if empty).

After running:
- Echo the script's summary (what was disabled/enabled/stashed).
- If the action was `off` or `on`, remind the user in one line: **type `/reload-plugins`** to apply the plugin change to the current session; user-scope MCP changes apply on the next `claude` session.
- If the script reports a launch-injected ("dynamic") MCP it cannot toggle, surface that line verbatim.

Do not edit config files by hand — only invoke the utility.
