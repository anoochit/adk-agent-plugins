---
name: release-tagging
description: Plan releases, draft release notes from commits, and create semver git tags.
---

# Release Tagging

All git MCP tools require `repo_path` = the git work-tree root (directory containing `.git`). Use the current working directory; if it has no `.git`, walk up to nearest ancestor that does. Never pass subdirectories.

When asked to cut a release or tag a version:

1. Find the last tag: `git_log` (scan recent entries) or ask the user; no prior tag = start at `v0.1.0`.
2. Collect changes since that tag with `git_log` (use `start_timestamp` when a release date is known).
3. Draft release notes grouped as **Features**, **Fixes**, **Breaking Changes** (omit empty sections), one user-impact sentence per bullet.
4. Choose semver:
   - patch `vX.Y.Z+1` — fixes only
   - minor `vX.Y+1.0` — new features, no breaking changes
   - major `vX+1.0.0` — breaking changes
5. Tag format: `v` + semver (e.g. `v1.2.0`), message = release notes summary line.
6. Create the tag with `git_commit`-style flow only if a tag tool exists; otherwise give the user the exact `git tag -a <tag> -m "<msg>" && git push origin <tag>` commands to run.
7. Working tree must be clean before tagging (`git_status`).
