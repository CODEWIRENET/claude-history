# claude-history

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A Claude Code skill that puts `~/.claude/` under git — with a built-in secret scanner that refuses to commit API keys, OAuth tokens, or private keys.

> Your AI assistant's brain lives in `.claude/`. CLAUDE.md, settings, hooks, skills, memory. Without git over it, every change is silent and irreversible.

## What it does

Five sub-commands against your Claude home directory:

| Command | What it does |
|---|---|
| `init` | `git init` your `.claude/` folder, install a sensible `.gitignore`, scan for existing secrets, make the initial commit |
| `commit "message"` | Scan staged diff for secrets, commit, structured message |
| `diff` | Show what changed since last commit |
| `log` | Recent history (whole folder or a single file) |
| `status` | Clean / dirty + last commit |
| `revert <ref>` | Roll back (with confirmation) |

Every commit runs `scripts/secret_scanner.py` first. If it finds an API key pattern, OAuth token, PEM block, connection string with embedded password, or a high-entropy string near `secret`/`token`/`password`/`key`, the commit is refused.

## Install

```bash
claude skill install CODEWIRENET/claude-history
```

Or clone it manually into your skills folder:

```bash
git clone https://github.com/CODEWIRENET/claude-history.git ~/.claude/skills/claude-history
```

## Use

In any Claude Code session:

```
/claude-history init
/claude-history commit "Add security-audit rule, tweak handoff format"
/claude-history diff
/claude-history log
/claude-history revert HEAD~1
```

Or just speak to it: *"snapshot my claude folder"*, *"diff my claude config"*, *"version control for ~/.claude"*.

## Why this exists

Read the full rationale in the [Codewire wiki article](https://codewire.net/wiki/claude-history.html).

Short version:
- **You can't roll back** silent changes to CLAUDE.md.
- **You can't diff** behavior shifts against config edits.
- **You can't share** your discipline with a teammate.
- **You can't audit** how your rules evolved.

Versioning the folder turns all four into one-liners.

## What the scanner catches

```
sk-[a-zA-Z0-9]{20,}                       OpenAI / Anthropic / Stripe-style
AIza[0-9A-Za-z_-]{35}                     Google API
AKIA[0-9A-Z]{16}                          AWS access key
ghp_[a-zA-Z0-9]{36}                       GitHub PAT
glpat-[a-zA-Z0-9_-]{20}                   GitLab PAT
xox[baprs]-[a-zA-Z0-9-]{10,}              Slack tokens
-----BEGIN ... PRIVATE KEY-----            PEM blocks
mongodb://user:pass@                       Connection strings with embedded passwords
mysql://user:pass@                         Same
postgres://user:pass@                      Same
high-entropy strings (Shannon > 4.5)       Generic high-entropy near secret keywords
   on lines mentioning secret/token/key
```

False positives can be silenced per-line with a trailing comment `# claude-history: allow` (only do this if you've verified the value is genuinely not sensitive).

## Default `.gitignore` installed in `.claude/`

```gitignore
# Transient
logs/
cache/
sessions/
*.log
*.tmp

# Local-only overrides
settings.local.json
*.local.json

# Secrets
keys/
tokens/
*.pem
*.key
.env
.env.*

# OS
.DS_Store
Thumbs.db
```

## Local-only vs. private remote

By default, `init` sets up a local-only repo (no remote). History stays on the machine.

If you want a private remote for backup or multi-machine sync, the skill walks you through `git remote add` + `git push -u origin main` after warning you that the secret scanner is the only thing between your tokens and the remote.

## License

MIT — see [LICENSE](LICENSE).

## Part of the Codewire wiki series

This skill is the practical companion to one of the rules in Codewire's [CLAUDE.md wiki](https://codewire.net/wiki/claude-md.html). Sister skill: [security-audit](https://github.com/CODEWIRENET/security-audit).
