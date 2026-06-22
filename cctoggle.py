#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cctoggle — turn Claude Code plugins + user-scope MCP servers off/on.

What it touches
---------------
* Plugins        -> ~/.claude/settings.json  ("enabledPlugins" map)
* User MCP        -> ~/.claude.json           (top-level "mcpServers" map)

Why a stash
-----------
Disabling a plugin = flip its flag to false (reversible by name).
Disabling a user MCP server = there is no "disabled" flag, so we *move* the
server definition out of the config into a local state file and put it back on
`on`. Nothing is lost.

What it can NOT touch
---------------------
MCP servers shown by `claude mcp get` as "Dynamic config (from command line)"
(e.g. claude_design) are injected at launch, not stored in any config file.
They can only be removed by changing how `claude` is launched, then restarting.
cctoggle reports them but cannot toggle them.

Live apply
----------
Plugin changes apply mid-session only after you type `/reload-plugins`.
MCP config changes apply on the next `claude` session (no live disconnect exists).

Usage
-----
  cctoggle.py status
  cctoggle.py off  [--keep superpowers,caveman] [name ...]
  cctoggle.py on   [name ...]
  cctoggle.py restore-backup        # roll both config files back to last backup
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

HOME = Path.home()
SETTINGS = HOME / ".claude" / "settings.json"
CLAUDE_JSON = HOME / ".claude.json"
BASE = Path(__file__).resolve().parent
STATE = BASE / "cctoggle.state.json"
BACKUP_DIR = BASE / "backups"


# ---------- low-level json helpers ----------
def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json_atomic(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".cctoggle.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def load_state() -> dict:
    if STATE.exists():
        return load_json(STATE)
    return {"plugins_disabled": {}, "mcp_stashed": {}}


def save_state(state: dict) -> None:
    save_json_atomic(STATE, state)


def backup(path: Path) -> Path | None:
    if not path.exists():
        return None
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = BACKUP_DIR / f"{path.name}.{stamp}.bak"
    shutil.copy2(path, dest)
    return dest


# ---------- dynamic MCP detection (informational) ----------
def dynamic_mcp_names() -> list[str]:
    """Servers `claude mcp list` shows that are NOT in config files.

    Best-effort: parse `claude mcp list` and subtract config + plugin servers.
    """
    import subprocess

    try:
        out = subprocess.run(
            ["claude", "mcp", "list"], capture_output=True, text=True, timeout=30
        ).stdout
    except Exception:
        return []
    live = []
    for line in out.splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        if line.startswith("plugin:"):  # plugin-provided servers, toggled via plugins
            continue
        name = line.split(":", 1)[0].strip()
        if not name or " " in name or name.lower().startswith("checking"):
            continue
        if name not in live:
            live.append(name)
    # plugin servers are prefixed "plugin:"; config servers are known below
    cfg = set()
    try:
        cj = load_json(CLAUDE_JSON)
        cfg |= set((cj.get("mcpServers") or {}).keys())
        for c in (cj.get("projects") or {}).values():
            cfg |= set((c.get("mcpServers") or {}).keys())
    except Exception:
        pass
    return [n for n in live if not n.startswith("plugin:") and n not in cfg]


# ---------- commands ----------
def cmd_status(_args) -> int:
    settings = load_json(SETTINGS) if SETTINGS.exists() else {}
    plugins = settings.get("enabledPlugins", {})
    on = sorted(k for k, v in plugins.items() if v)
    off = sorted(k for k, v in plugins.items() if not v)
    cj = load_json(CLAUDE_JSON) if CLAUDE_JSON.exists() else {}
    mcp = sorted((cj.get("mcpServers") or {}).keys())
    state = load_state()
    stashed = sorted(state.get("mcp_stashed", {}).keys())

    print(f"PLUGINS  enabled={len(on)}  disabled={len(off)}")
    for k in on:
        print(f"  [on ] {k}")
    for k in off:
        print(f"  [off] {k}")
    print(f"\nUSER MCP (in config, active next session): {mcp or '-'}")
    print(f"STASHED MCP (disabled by cctoggle):        {stashed or '-'}")
    dyn = dynamic_mcp_names()
    if dyn:
        print(f"\nDYNAMIC MCP (cannot toggle via config; launch-injected): {dyn}")
    return 0


def cmd_off(args) -> int:
    keep = set()
    if args.keep:
        keep |= {k.strip() for k in args.keep.split(",") if k.strip()}
    targets = set(args.names)  # specific plugin/mcp names, empty = all

    backup(SETTINGS)
    backup(CLAUDE_JSON)
    state = load_state()

    # --- plugins ---
    settings = load_json(SETTINGS)
    plugins = settings.setdefault("enabledPlugins", {})
    disabled = []
    for name, enabled in list(plugins.items()):
        if not enabled:
            continue
        short = name.split("@", 1)[0]
        if short in keep or name in keep:
            continue
        if targets and (short not in targets and name not in targets):
            continue
        plugins[name] = False
        state["plugins_disabled"][name] = True
        disabled.append(name)
    if disabled:
        save_json_atomic(SETTINGS, settings)

    # --- user-scope MCP (stash out of config) ---
    mcp_off = []
    if CLAUDE_JSON.exists():
        cj = load_json(CLAUDE_JSON)
        servers = cj.get("mcpServers") or {}
        for name in list(servers.keys()):
            if name in keep:
                continue
            if targets and name not in targets:
                continue
            state["mcp_stashed"][name] = servers.pop(name)
            mcp_off.append(name)
        if mcp_off:
            cj["mcpServers"] = servers
            save_json_atomic(CLAUDE_JSON, cj)

    save_state(state)

    print(f"DISABLED plugins ({len(disabled)}): {disabled or '-'}")
    print(f"STASHED  user MCP ({len(mcp_off)}): {mcp_off or '-'}")
    dyn = dynamic_mcp_names()
    if dyn:
        print(f"\n!! Cannot disable launch-injected MCP via config: {dyn}")
        print("   Remove its --mcp-config / launch flag and restart `claude`.")
    print("\nNEXT: type  /reload-plugins  to drop plugins from THIS session.")
    print("      User MCP changes take effect on your next `claude` session.")
    return 0


def cmd_on(args) -> int:
    targets = set(args.names)
    state = load_state()

    backup(SETTINGS)
    backup(CLAUDE_JSON)

    # --- plugins ---
    settings = load_json(SETTINGS) if SETTINGS.exists() else {}
    plugins = settings.setdefault("enabledPlugins", {})
    restored = []
    for name in list(state.get("plugins_disabled", {}).keys()):
        short = name.split("@", 1)[0]
        if targets and (short not in targets and name not in targets):
            continue
        plugins[name] = True
        del state["plugins_disabled"][name]
        restored.append(name)
    if restored:
        save_json_atomic(SETTINGS, settings)

    # --- MCP ---
    mcp_on = []
    if state.get("mcp_stashed"):
        cj = load_json(CLAUDE_JSON) if CLAUDE_JSON.exists() else {}
        servers = cj.get("mcpServers") or {}
        for name in list(state["mcp_stashed"].keys()):
            if targets and name not in targets:
                continue
            servers[name] = state["mcp_stashed"].pop(name)
            mcp_on.append(name)
        if mcp_on:
            cj["mcpServers"] = servers
            save_json_atomic(CLAUDE_JSON, cj)

    save_state(state)

    print(f"ENABLED plugins ({len(restored)}): {restored or '-'}")
    print(f"RESTORED user MCP ({len(mcp_on)}): {mcp_on or '-'}")
    print("\nNEXT: type  /reload-plugins  to load plugins into THIS session.")
    print("      User MCP changes take effect on your next `claude` session.")
    return 0


def cmd_restore_backup(_args) -> int:
    if not BACKUP_DIR.exists():
        print("no backups found")
        return 1
    for target in (SETTINGS, CLAUDE_JSON):
        baks = sorted(BACKUP_DIR.glob(f"{target.name}.*.bak"))
        if baks:
            shutil.copy2(baks[-1], target)
            print(f"restored {target} <- {baks[-1].name}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(prog="cctoggle", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="show current state").set_defaults(fn=cmd_status)

    po = sub.add_parser("off", help="disable plugins + user MCP")
    po.add_argument("names", nargs="*", help="specific names (default: all)")
    po.add_argument("--keep", help="comma-separated names to leave enabled")
    po.set_defaults(fn=cmd_off)

    pn = sub.add_parser("on", help="re-enable what cctoggle disabled")
    pn.add_argument("names", nargs="*", help="specific names (default: all stashed)")
    pn.set_defaults(fn=cmd_on)

    sub.add_parser("restore-backup",
                   help="roll config files back to last backup").set_defaults(fn=cmd_restore_backup)

    args = p.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
