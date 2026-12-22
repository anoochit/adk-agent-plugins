# ADK Agent Plugins Example

Example of bridging **agent-plugins.org** plugin bundles (portable packaging format) into a **Google ADK (Python)** agent.

## Layout

```text
plugins/
├── git-workflow-plugin/        # sample plugin 1: git workflow + file tools
│   ├── plugin.json             # manifest ($schema, name, version, description)
│   ├── mcp.json                # MCP servers: mcp-server-git (stdio), filesystem (stdio)
│   └── skills/
│       ├── commit-message-writer/SKILL.md
│       ├── branch-workflow/SKILL.md
│       ├── release-tagging/SKILL.md
│       ├── conflict-resolution/SKILL.md
│       └── changelog-writer/SKILL.md
└── audit-hooks-plugin/         # sample plugin 2: runtime hooks
    ├── plugin.json
    └── com.example.adk/hooks.py  # ADK BasePlugin in com.* escape hatch
my_agent/
├── __init__.py
├── agent.py                    # App(root_agent, plugins=hooks) built from plugins/
└── adk_plugin_loader.py        # plugin.json + skills/ + mcp.json + hooks -> ADK
test_adk_plugin_loader.py       # self-check
```

## How it works

`adk_plugin_loader.py`:

1. Reads `plugin.json` for name/description.
2. Concatenates `skills/*/SKILL.md` into the agent `instruction`.
3. Expands `${PLUGIN_ROOT}` / `${PLUGIN_DATA}` in `mcp.json` (stdio `args`, `env`, `cwd` only — per spec).
4. Converts each `mcp.json` entry into an `McpToolset`, skipping unknown transports and isolating per-server failures.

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

`my_agent/agent.py` wraps the agent in an `App` (ADK's `adk run`/`adk web` expect `app` for `App`-typed exports) and attaches runtime hooks discovered from each plugin's `com.*/hooks.py` — ADK `BasePlugin` classes (`before_run_callback`, `before_model_callback`, `after_tool_callback`, ...). Non-ADK clients ignore the `com.*` escape hatch per the agent-plugins spec; a broken hooks file is skipped without killing other plugins.

## Setup

```bash
pip install google-adk
```

MCP servers in `mcp.json` use `uvx` (e.g. `mcp-server-git`) and `npx` (e.g. `@modelcontextprotocol/server-filesystem`); install [uv](https://docs.astral.sh/uv/) and Node.js if missing.

## Test

```bash
python test_adk_plugin_loader.py
```

## Caveats

- **No secrets in `mcp.json`** — inject tokens/API keys via environment variables or app config.
- **Progressive skill loading** — full `SKILL.md` text is injected into the instruction; for large bundles, load summaries first and read full files on demand.
- **ADK runtime plugins (`BasePlugin`)** are a different thing: in-process lifecycle hooks on `Runner`/`App`, not this packaging format.
