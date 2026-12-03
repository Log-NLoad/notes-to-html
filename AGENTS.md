## Agent skills

### Issue tracker

Issues and specs live as local markdown files under `.scratch/<feature-slug>/`. See `docs/agents/issue-tracker.md`.

### Triage labels

Default canonical triage labels (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context repo (`GLOSSARY.md` and `docs/adr/` at the repo root). See `docs/agents/domain.md`.

### Local skill install

The installed `notes-to-html` skill in this harness (`~/.gemini/antigravity-cli/skills/notes-to-html`) is a symlink to this repository, so edits here take effect immediately without copying files.

### Implementation gate

Wait for explicit user approval (e.g., `/implement` or a direct go-ahead) before modifying repository files; never begin implementing automatically after planning or grilling. Whenever implementing—whether triggered by `/implement` or plain-text approval—read and follow `~/.gemini/antigravity-cli/skills/implement/SKILL.md` end-to-end.
