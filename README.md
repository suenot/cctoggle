# cctoggle

Turn **all Claude Code plugins** and **user-scope MCP servers** off and back on —
without restarting the app — from a single global slash command `/cctoggle`.

Useful when the loaded plugins + MCP tools bloat your context/token budget and you
want a clean session, then a one-command restore.

## What it touches

| Thing | Where | How it's toggled |
|------|-------|------------------|
| Plugins | `~/.claude/settings.json` → `enabledPlugins` | flag flipped to `false` (reversible by name) |
| User MCP servers | `~/.claude.json` → top-level `mcpServers` | definition **moved** into a local stash, restored on `on` |

Every run backs up both config files to `backups/` first. State lives in
`cctoggle.state.json`. **Both are gitignored** — they hold your private MCP
definitions, so they never leave your machine.

## What it can't touch

MCP servers that `claude mcp get <name>` reports as **"Dynamic config (from command
line)"** (e.g. `claude_design`) are injected when `claude` launches and live in no
config file. cctoggle detects and reports them, but they can only be removed by
changing your launch command/flags and starting a new session.

## Apply semantics (important)

- **Plugins** apply to the current session only after you type **`/reload-plugins`**.
- **MCP** config changes apply on your **next `claude` session** — there is no
  supported live MCP disconnect. `/clear` and `/compact` do **not** drop MCP
  connections (same process keeps the child servers alive).

## Install

```bash
git clone https://github.com/suenot/cctoggle.git ~/projects/claude
~/projects/claude/install.sh
```

`install.sh` symlinks the slash command into `~/.claude/commands/` and (best-effort)
puts a `cctoggle` CLI wrapper on your PATH.

## Use

In Claude Code:

```
/cctoggle status          # what's on/off, what's stashed, what's dynamic
/cctoggle off             # disable everything (then: /reload-plugins)
/cctoggle off --keep superpowers,caveman   # keep some plugins enabled
/cctoggle off context7 resend              # disable only these
/cctoggle on              # restore everything cctoggle disabled
/cctoggle restore-backup  # roll both config files back to the last backup
```

Or from a terminal: `cctoggle status`, `cctoggle off`, `cctoggle on`.

## How `off` / `on` round-trips

`off` records only the plugins that were *currently enabled* and the MCP servers it
*actually moved*, so `on` restores exactly that set — it won't re-enable things you
had already turned off yourself.

## License

MIT
