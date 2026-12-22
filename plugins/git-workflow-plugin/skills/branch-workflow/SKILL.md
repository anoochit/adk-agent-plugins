---
name: branch-workflow
description: Create, name, merge, and clean up git branches for feature and fix work.
---

# Branch Workflow

All git MCP tools require `repo_path` = the git work-tree root (directory containing `.git`). Use the current working directory; if it has no `.git`, walk up to nearest ancestor that does. Never pass subdirectories.

When asked to start, merge, or clean up work on a branch:

1. Check current state first: `git_status`, then `git_branch` to list existing branches.
2. Name branches `<type>/<short-kebab-summary>`:
   - `feature/` — new capability
   - `fix/` — bug fix
   - `chore/` — maintenance, deps, tooling
   - `docs/` — documentation only
3. Base new branches on the default branch (`main` here) unless told otherwise.
4. Merge preference: fast-forward when possible; ask before `--no-ff` merge commits.
5. Never merge or checkout with uncommitted changes — commit or `git_reset` first (`git_status` to confirm clean).
6. After merge, offer to delete the merged branch (`git_checkout` to default branch first).
