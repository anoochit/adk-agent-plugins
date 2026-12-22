---
name: commit-message-writer
description: Draft conventional commit messages from staged changes and recent history.
---

# Commit Message Writer

All git MCP tools require `repo_path` = the git work-tree root (directory containing `.git`). Use the current working directory; if it has no `.git`, walk up to nearest ancestor that does. Never pass subdirectories.

When asked to write a commit message:
1. Check `git_status` first, then `git_diff_staged` — never guess the diff.
2. Nothing staged? Review `git_diff_unstaged`, then `git_add` only the files belonging to this change (never `git_add` everything blindly).
3. Use Conventional Commits format: `type(scope): summary` (types: feat, fix, docs, refactor, test, chore).
4. Summary line ≤ 72 chars, imperative mood, no trailing period.
5. Add a body only when the "why" is not obvious from the summary.
6. Match the tone and scope style of the last 5 commit messages (`git_log`) in the repository.
7. Commit only after `git_status` confirms staged content matches the requested change.
