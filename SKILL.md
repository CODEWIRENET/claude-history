---
name: claude-history
description: Version-control the ~/.claude folder with git. Initialise, commit, diff, log, and revert changes to CLAUDE.md, settings, hooks, skills, and memory. Always runs a secret-scanner before commits to prevent leaking API keys, OAuth tokens or private keys. Activate when the user says "/claude-history", "init claude history", "snapshot claude state", "commit claude folder", "diff claude config", "revert claude", "version my .claude folder", or asks how to put their Claude Code setup under git. Also activate when the user changed their CLAUDE.md, settings.json, or installed a new skill and you should remind them to snapshot the change.
---

# claude-history

Version control for `~/.claude/` — your Claude Code agent's brain.

## What you do when activated

You run git operations against the user's Claude home directory (`~/.claude/` on Linux/Mac, `%USERPROFILE%\.claude\` on Windows, or whatever path `$CLAUDE_HOME` points to). Every commit must pass the secret scanner first.

The user typically wants one of: **init**, **commit**, **diff**, **log**, **status**, or **revert**. Pick the right one from their phrasing and execute. Don't ask "do you want me to also do X?" — finish the action they asked for, surface what happened, and stop.

## Sub-commands

### init

Use when: the folder is not yet a git repo, or the user explicitly says "init", "set up", "start versioning".

Steps:
1. Detect Claude home: `$CLAUDE_HOME`, then `~/.claude`, then `$USERPROFILE/.claude`. Verify the directory exists.
2. Refuse if it's already a git repo (suggest `commit` instead).
3. Copy `templates/claude.gitignore` from this skill into the folder as `.gitignore`. If the user already has a `.gitignore`, merge instead of overwrite.
4. Run the secret scanner against ALL files in the directory (not just staged). If anything is found, abort with a list of offending files and tell the user to either delete them, move them out, or add them to `.gitignore` before re-running init.
5. `git init -b main`, `git add .`, `git commit -m "chore: initial snapshot of .claude state – Claude"`.
6. Report: how many files committed, and a one-line summary of what was excluded.

### commit "message"

Use when: the user says "commit", "snapshot", "save state", and the folder is already a repo.

Steps:
1. Verify the folder is a git repo.
2. Stage everything except gitignored files.
3. Run the secret scanner against the staged diff. Refuse the commit if any match. Print location + tell the user how to scrub or ignore.
4. If the user's message starts with `feat:`, `fix:`, `chore:`, `docs:`, or `refactor:`, keep it. Otherwise prepend `chore:`. Always append ` – Claude` to the message.
5. `git commit -m "<message>"`. If nothing to commit, say so and stop.
6. Report the short hash and a summary of changed files.

### diff

Use when: the user wants to see what changed since the last commit. Show `git diff` and `git diff --staged` separately. Highlight any new untracked files.

### log

Use when: the user wants recent history. Show `git log --oneline -20` by default. If they ask for a specific file (e.g. "log of CLAUDE.md"), show `git log --oneline -p <file>` truncated to 100 lines.

### status

Run `git status -sb` and summarise: clean / N files changed / N untracked. Mention the last commit hash and message.

### revert <ref>

Destructive. Always confirm with the user before doing anything.

Steps:
1. Show the user what will change: `git diff <ref>..HEAD`.
2. Ask explicitly: "Revert to &lt;ref&gt;? This will discard the changes shown above. (yes/no)"
3. If yes: `git reset --hard <ref>` (or `git revert <ref>` if the user prefers a forward commit — ask if unclear).
4. Report what changed.

## The secret scanner — non-negotiable

Before ANY commit, run `scripts/secret_scanner.py` against the staged diff. The scanner checks for:

- API key patterns: `sk-[a-zA-Z0-9]{20,}`, `AIza[0-9A-Za-z_-]{35}`, `AKIA[0-9A-Z]{16}`, `ghp_[a-zA-Z0-9]{36}`, `glpat-[a-zA-Z0-9_-]{20}`, `xox[baprs]-[a-zA-Z0-9-]{10,}`, `OPENAI_API_KEY=sk-...`, etc.
- OAuth/JWT-shaped strings near keywords like `token`, `secret`, `password`, `bearer`, `auth`.
- PEM blocks: `-----BEGIN ... PRIVATE KEY-----`.
- Connection strings with embedded passwords: `mongodb://user:pass@`, `mysql://user:pass@`, etc.
- High-entropy strings (Shannon &gt; 4.5) on lines containing `key`, `secret`, `token`, `password`.

If any match:
1. Print the file path, line number, and a redacted excerpt (mask the matched value).
2. Abort the commit. Do not commit the secret. Do not strip it yourself.
3. Tell the user the safe options: (a) move the secret to a non-tracked file and gitignore that path, (b) replace it with a placeholder, (c) if it was committed before, run `git filter-repo` to remove it from history.

Never bypass the scanner.

## Two patterns the user may want

### Local-only (default)

A git repo inside `~/.claude/` with no remote. History stays on the machine. This is what `init` produces unless the user explicitly asks for a remote.

### Private remote

If the user wants to push to a private repo for backup or multi-machine sync, walk them through:
1. Create a **private** repo on GitHub/Gitea.
2. `git remote add origin &lt;url&gt;`.
3. `git push -u origin main`.

Warn them: even with a private repo, anything in the working tree at commit time is pushed. The scanner is still the only thing standing between secrets and the remote.

## Sharing your CLAUDE.md

If the user wants to share their CLAUDE.md with a teammate, do NOT push the entire `.claude/` folder anywhere public. Offer instead:
- A standalone gist/repo with just `CLAUDE.md`.
- Or an export of selected non-sensitive files via `tar -czf claude-share.tgz CLAUDE.md skills/<custom-skill>` after running the secret scanner.

Memory, tokens, and machine-local settings stay private.

## Files in this skill

- `templates/claude.gitignore` — the gitignore template installed during `init`.
- `scripts/secret_scanner.py` — the scanner, used by every commit.
- `scripts/init.sh` and `scripts/init.ps1` — convenience wrappers that run the full init sequence.

## Owner / license

[CODEWIRENET/claude-history](https://github.com/CODEWIRENET/claude-history) — open source, MIT.
