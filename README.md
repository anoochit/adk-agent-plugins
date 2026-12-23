# ADK Agent Plugins Example

Example of bridging **agent-plugins.org** plugin bundles (portable packaging format, Spec **v1.1.0**) into a **Google ADK (Python)** agent.

## Layout

```text
plugins/
├── git-workflow-plugin/        # sample plugin 1: git workflow + file tools
│   ├── plugin.json             # manifest ($schema, name, version, description, ...)
│   ├── mcp.json                # MCP servers: mcp-server-git (stdio), filesystem (stdio)
│   └── skills/
│       ├── commit-message-writer/SKILL.md
│       ├── branch-workflow/SKILL.md
│       ├── release-tagging/SKILL.md
│       ├── conflict-resolution/SKILL.md
│       └── changelog-writer/SKILL.md
└── audit-hooks-plugin/         # sample plugin 2: portable hooks + ADK BasePlugin
    ├── plugin.json
    ├── hooks.json              # portable hooks (SessionStart, PreToolUse, PostToolUse, Stop)
    ├── scripts/audit_hook.py   # hook handler: stdin JSON payload -> audit.log
    └── com.example.adk/hooks.py  # ADK BasePlugin in com.* escape hatch
my_agent/
├── __init__.py
├── agent.py                    # App(root_agent, plugins=hooks) built from plugins/
└── adk_plugin_loader.py        # plugin.json + skills/ + mcp.json + hooks -> ADK
test/
├── test_adk_plugin_loader.py   # self-check (loader, expansion, hook decisions)
└── check_manifests.py          # self-check (plugin.json vs 1.1.0 closed schema)
CHANGELOG.md
```

## How it works

`adk_plugin_loader.py`:

1. Validates `plugin.json` against the Spec v1.1.0 closed field set (requires `name`/`version`/`description`; unknown top-level fields are logged and ignored).
2. Concatenates `skills/*/SKILL.md` (non-recursive) into the agent `instruction`, one section per plugin.
3. Expands `${PLUGIN_ROOT}` / `${PLUGIN_DATA}` in `mcp.json` (single pass, `args`/`env`/`cwd` only — per spec) and injects both variables into every subprocess env.
4. Converts each `mcp.json` entry into an `McpToolset` — `stdio` and `streamable-http` transports; unknown transports and per-server failures are skipped without killing other plugins.

```python
from pathlib import Path
from google.adk.apps import App
from my_agent.adk_plugin_loader import build_agent_from_plugins, load_hook_plugins

app = App(
    name="my_agent",
    root_agent=build_agent_from_plugins(Path("plugins"), Path(".plugin_data")),
    plugins=load_hook_plugins(Path("plugins")),
)
```

### Hooks — two layers

- **Portable `hooks.json` (Spec §7.3)** — `load_portable_hooks()` collects `SessionStart`, `UserPromptSubmit`, `PreToolUse`, `PostToolUse`, `Stop` entries into one `PortableHooksPlugin` (an ADK `BasePlugin`). Each hook runs as a shell-free subprocess (`command` + `args`, JSON payload on stdin, `PLUGIN_ROOT`/`PLUGIN_DATA` in env, 10s timeout); a `PreToolUse` handler returning `{"decision": "deny"}` blocks the tool call, `deny` overrides `allow`.
- **`com.*/hooks.py` escape hatch** — ADK `BasePlugin` classes (`before_run_callback`, `before_model_callback`, `after_tool_callback`, ...) discovered and instantiated directly. Non-ADK clients ignore `com.*` per the agent-plugins spec; a broken hooks file is skipped without killing other plugins.

## Setup

```bash
uv sync            # or: pip install "google-adk[mcp]>=2.17.1"
```

MCP servers in `mcp.json` use `uvx` (e.g. `mcp-server-git`) and `npx` (e.g. `@modelcontextprotocol/server-filesystem`); install [uv](https://docs.astral.sh/uv/) and Node.js if missing.

Run from the repo root — tests resolve `plugins/` relative to the working directory.

## Test

```bash
python test/test_adk_plugin_loader.py
python test/check_manifests.py
```

## Caveats

- **No secrets in `mcp.json`** — inject tokens/API keys via environment variables or app config.
- **Progressive skill loading** — full `SKILL.md` text is injected into the instruction; for large bundles, load summaries first and read full files on demand.
- **Hook cwd** — portable hook commands run with `cwd` = plugin root; MCP stdio servers default `cwd` to the agent process working directory (spec default is plugin root) so tools target your repo. Set `cwd` explicitly in `mcp.json` to override.
- **ADK runtime plugins (`BasePlugin`)** are a different thing: in-process lifecycle hooks on `Runner`/`App`, not this packaging format — this repo uses them only as the bridge for portable `hooks.json` and the `com.*` escape hatch.
