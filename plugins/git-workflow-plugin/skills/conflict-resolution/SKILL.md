---
name: conflict-resolution
description: Detect, inspect, and resolve git merge conflicts safely.
---

# Conflict Resolution

All git MCP tools require `repo_path` = the git work-tree root (directory containing `.git`). Use the current working directory; if it has no `.git`, walk up to nearest ancestor that does. Never pass subdirectories.

When asked to resolve conflicts (or a merge fails):

1. Confirm state: `git_status` — conflicts show as unmerged paths (`UU`, `AA`, `DD`).
2. Inspect each conflicted file: `git_diff` shows both sides; `git_show` can fetch either branch's version of a file.
3. Resolve per file:
   - Keep theirs: `git_show` their version, rewrite file (via filesystem tools), then `git_add`
   - Keep ours: keep working copy, `git_add`
   - Manual merge: edit file, remove conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`), `git_add`
4. After all conflicted paths are staged, verify with `git_status` — no unmerged paths left.
5. Finish merge with `git_commit`; do not start a new commit message unrelated to the merge.
6. Abort path: if the user wants to cancel, `git_reset` to unstage, then advise `git merge --abort` / `git rebase --abort` as a command to run (no MCP tool for abort exists).
7. Never resolve conflicts by discarding changes without explicit user confirmation — data loss risk.
