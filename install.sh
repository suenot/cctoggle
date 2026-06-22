#!/usr/bin/env bash
# Install cctoggle: register the /cctoggle slash command and put `cctoggle` on PATH.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CMD_DIR="$HOME/.claude/commands"

# 1) global slash command  ->  /cctoggle
mkdir -p "$CMD_DIR"
ln -sf "$REPO/commands/cctoggle.md" "$CMD_DIR/cctoggle.md"
echo "linked $CMD_DIR/cctoggle.md -> $REPO/commands/cctoggle.md"

# 2) optional CLI wrapper on PATH (best-effort)
chmod +x "$REPO/cctoggle.py"
for BIN in "$HOME/.local/bin" "/usr/local/bin"; do
  if [ -d "$BIN" ] && [ -w "$BIN" ]; then
    ln -sf "$REPO/cctoggle.py" "$BIN/cctoggle"
    echo "linked $BIN/cctoggle -> $REPO/cctoggle.py"
    break
  fi
done

echo
echo "Done. In Claude Code:  /cctoggle status   (then off | on)"
echo "After 'off'/'on' type  /reload-plugins  to apply plugins to the live session."
