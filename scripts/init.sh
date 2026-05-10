#!/usr/bin/env bash
# init.sh — bootstrap version control for ~/.claude/
#
# Used by the claude-history skill. Safe to run manually too.
#
# Steps:
#   1. Detect Claude home (CLAUDE_HOME env > ~/.claude > $USERPROFILE/.claude)
#   2. Refuse if already a git repo
#   3. Install templates/claude.gitignore as .gitignore (merging with any existing)
#   4. Run secret_scanner.py against ALL files
#   5. git init -b main && initial commit

set -euo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Detect Claude home
if [[ -n "${CLAUDE_HOME:-}" ]]; then
    CLAUDE_DIR="$CLAUDE_HOME"
elif [[ -d "$HOME/.claude" ]]; then
    CLAUDE_DIR="$HOME/.claude"
elif [[ -n "${USERPROFILE:-}" && -d "$USERPROFILE/.claude" ]]; then
    CLAUDE_DIR="$USERPROFILE/.claude"
else
    echo "error: no .claude directory found. Set CLAUDE_HOME or ensure ~/.claude exists." >&2
    exit 2
fi

echo "Claude home: $CLAUDE_DIR"

if [[ -d "$CLAUDE_DIR/.git" ]]; then
    echo "error: $CLAUDE_DIR is already a git repo. Use 'commit' instead of 'init'." >&2
    exit 2
fi

# Install / merge .gitignore
GITIGNORE_TEMPLATE="$SKILL_DIR/templates/claude.gitignore"
TARGET_GITIGNORE="$CLAUDE_DIR/.gitignore"

if [[ -f "$TARGET_GITIGNORE" ]]; then
    echo "Merging existing .gitignore with template..."
    {
        cat "$TARGET_GITIGNORE"
        echo ""
        echo "# ── Added by claude-history ──"
        cat "$GITIGNORE_TEMPLATE"
    } | awk '!seen[$0]++' > "$TARGET_GITIGNORE.tmp"
    mv "$TARGET_GITIGNORE.tmp" "$TARGET_GITIGNORE"
else
    cp "$GITIGNORE_TEMPLATE" "$TARGET_GITIGNORE"
    echo "Installed default .gitignore"
fi

# Pre-init secret scan against entire tree (not staged — repo doesn't exist yet)
echo ""
echo "Scanning $CLAUDE_DIR for existing secrets..."

# Build list of files honouring the just-installed .gitignore
cd "$CLAUDE_DIR"
mapfile -t FILES < <(find . -type f \
    -not -path './.git/*' \
    -not -path './logs/*' -not -path './cache/*' -not -path './sessions/*' \
    -not -path './keys/*' -not -path './tokens/*' \
    -not -name '*.log' -not -name '*.tmp' \
    -not -name 'settings.local.json' -not -name '*.local.json' \
    -not -name '*.pem' -not -name '*.key' -not -name '.env*')

PYTHON="${PYTHON:-python3}"
if ! command -v "$PYTHON" &>/dev/null; then
    PYTHON="python"
fi

if [[ ${#FILES[@]} -gt 0 ]]; then
    "$PYTHON" "$SKILL_DIR/scripts/secret_scanner.py" "${FILES[@]}"
fi

# git init + initial commit
git init -b main
git add .
git commit -m "chore: initial snapshot of .claude state – Claude"

echo ""
echo "Done. $CLAUDE_DIR is now under git."
echo "Next: 'claude-history commit \"...\"' to snapshot future changes."
