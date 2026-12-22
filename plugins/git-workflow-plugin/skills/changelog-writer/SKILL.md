---
name: changelog-writer
description: Create and update CHANGELOG.md from git history, grouped by Features, Fixes, and Breaking Changes.
---

# Changelog Writer

All git MCP tools require `repo_path` = the git work-tree root (directory containing `.git`). Use the current working directory; if it has no `.git`, walk up to nearest ancestor that does. Never pass subdirectories.

When asked to create or update a changelog file:

1. Gather changes with git tools first — never guess: `git_log` since the last tag (see `release-tagging` skill) or last changelog entry; `git_diff` / `git_show` for details.
2. Use [Keep a Changelog](https://keepachangelog.com/) format: newest release on top under `## [Unreleased]` or `## [X.Y.Z] - YYYY-MM-DD`.
3. Group bullets under **Features**, **Fixes**, **Breaking Changes** — omit empty sections.
4. Keep each bullet one clear sentence focused on user impact; imperative mood.
5. Writing the file:
   - New file: filesystem `write_file` at project root as `CHANGELOG.md` (write path = filesystem server's allowed root, i.e. the current working directory).
   - Existing file: filesystem `read_text_file` first, then `edit_file`/`append_file` — never overwrite history.
6. After writing, `read_text_file` to confirm content landed.
