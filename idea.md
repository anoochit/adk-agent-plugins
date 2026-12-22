There is an important distinction between **Agent Plugins (`agent-plugins.org`)** as a cross-client **packaging format** and **ADK Runtime Plugins (`BasePlugin`)** inside Google's Agent Development Kit (ADK).

Google joined the Agent Plugins Technical Steering Committee (TSC) as a core maintainer in August 2026 and publishes official plugins in that format (such as `google-agents-cli` for scaffolding, developing, evaluating, and deploying ADK agents, and plugins in `GoogleCloudPlatform/data-agent-kit`). However, **the `agent-plugins.org` directory specification is primarily consumed by compatible agent clients/CLIs/IDEs** (like Google Antigravity, Gemini CLI, or other compatible clients), rather than being a direct drop-in replacement for ADK's programmatic `BasePlugin` lifecycle hooks.

---

### 1. What `agent-plugins.org` Actually Defines (The Packaging Layer)

An **Agent Plugin** (`agent-plugins.org`) is an open, vendor-neutral **directory layout** designed to bundle reusable components that belong together:

```text
plugins/
└── my-plugin/
   ├── plugin.json          # Required manifest (name, version, description, $schema)
   ├── skills/              # Optional: Agent Skills (SKILL.md, scripts/, references/)
   │   └── <skill-name>/
   │       └── SKILL.md
   ├── mcp.json             # Optional: MCP server definitions (stdio, Streamable HTTP, etc.)
   └── com.example.client/  # Optional: Reverse-domain namespace for client-specific extensions

```

Key design rules of the spec:

* **Fixed locations, no custom path remapping** — clients look in standard places (`plugin.json`, `skills/`, `mcp.json`).
* **Fault isolation** — if an MCP server entry fails to start, skills in `skills/` can still load independently.
* **Client escape hatch** — client-specific hooks or extras live under a reverse-domain folder (e.g., `com.example.client/`) and are ignored by clients that do not recognize them.

---

### 2. How It Relates to Google ADK

| Aspect | `agent-plugins.org` Package | Google ADK Runtime `Plugin` (`BasePlugin`) |
| --- | --- | --- |
| **Primary job** | **Portable distribution & packaging** of `SKILL.md` instructions and `mcp.json` tool servers across agent clients. | **In-process runtime interception & observability** across a `Runner` / `App` lifecycle. |
| **Where it lives** | A folder on disk / repo (`plugin.json`, `skills/`, `mcp.json`). | Code class extending `BasePlugin` registered on `Runner` or `App` (or `--extra_plugins` in `adk web`). |
| **Execution model** | Loaded by compatible agent clients/toolchains (e.g., scaffolding/CLI/IDE workflows that work with ADK or data tools). | Hooks (`on_user_message_callback`, `before_model_callback`, `after_tool_callback`, error callbacks, etc.) that can **observe**, **amend** context, or **intervene** (short-circuit). |

In practice, when working with Google ADK:

1. **Using ADK-focused `agent-plugins.org` packages** (like `google-agents-cli`) gives the **coding/agent client** standardized skills and MCP configurations for building, evaluating, or deploying ADK projects.
2. **Inside an ADK application runtime**, cross-cutting runtime behavior (logging, caching, guardrails, retries, or analytics) is implemented via ADK's `BasePlugin` hooks on the `Runner` or `App` rather than `plugin.json`.

---

### 3. Bridging an `agent-plugins.org` Bundle into an ADK App

Because `agent-plugins.org` packages are just directories containing standard **Agent Skills** (`skills/*/SKILL.md`) and **MCP configs** (`mcp.json`), you can reuse their contents in an ADK setup by:

* **Extracting `skills/`** into your ADK agent's skill/instruction loading workflow.
* **Mapping `mcp.json` entries** into your ADK agent's MCP toolset configuration (matching the transport type declared in `mcp.json`, such as `stdio` or HTTP).

----

Here is a concrete, end-to-end example of taking a portable **Agent Plugin** (`agent-plugins.org`) directory—containing `plugin.json`, `skills/`, and `mcp.json`—and consuming its skills and MCP servers inside a **Google ADK (Python)** application.

---

### 1. The `agent-plugins.org` Bundle Layout

Suppose you have an Agent Plugin folder on disk called `release-notes-plugin/`:

```text
release-notes-plugin/
├── plugin.json
├── mcp.json
└── skills/
    └── changelog-writer/
        └── SKILL.md

```

#### `plugin.json`

Identifies the plugin and targets the Agent Plugins schema:

```json
{
  "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
  "name": "release-notes-plugin",
  "version": "1.0.0",
  "description": "Generates structured release notes from repository activity."
}

```

#### `skills/changelog-writer/SKILL.md`

Follows the Agent Skills format (`skills/<skill-name>/SKILL.md`):

```markdown
---
name: changelog-writer
description: Draft concise release notes grouped by Features, Fixes, and Breaking Changes.
---

# Changelog Writer

When asked to write release notes:
1. Group changes under **Features**, **Fixes**, and **Breaking Changes** (omit empty sections).
2. Keep each bullet to one clear sentence focused on user impact.
3. Call MCP repository tools first rather than guessing commit details.

```

#### `mcp.json`

Declares MCP servers using `stdio` and/or `streamable-http`, along with `${PLUGIN_ROOT}` and `${PLUGIN_DATA}` placeholders:

```json
{
  "$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json",
  "mcpServers": {
    "git-inspector": {
      "type": "stdio",
      "command": "uvx",
      "args": ["mcp-server-git", "--repository", "${PLUGIN_DATA}/repo"],
      "cwd": "${PLUGIN_ROOT}",
      "env": {
        "PLUGIN_ROOT": "${PLUGIN_ROOT}",
        "PLUGIN_DATA": "${PLUGIN_DATA}"
      }
    },
    "docs-api": {
      "type": "streamable-http",
      "url": "https://mcp.example.internal/docs"
    }
  }
}

```

---

### 2. Loading the Bundle into a Google ADK Agent (Python)

Because ADK configures tools in Python via `McpToolset` (with `StdioConnectionParams` / `StdioServerParameters` or `StreamableHTTPConnectionParams`), you can write a small loader that:

1. Validates `plugin.json` and expands `${PLUGIN_ROOT}` and `${PLUGIN_DATA}` in `mcp.json`.
2. Reads `skills/*/SKILL.md` to inject skill instructions into your `LlmAgent`.
3. Converts each supported `mcp.json` server entry into an `McpToolset` while isolating per-server errors.

#### `adk_plugin_loader.py`

```python
import json
import os
from pathlib import Path
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import (
    StdioConnectionParams,
    StreamableHTTPConnectionParams,
)
from mcp import StdioServerParameters


def _expand_vars(value: str, plugin_root: str, plugin_data: str) -> str:
    # Single-pass textual replacement of Agent Plugins 1.0 placeholders
    return value.replace("${PLUGIN_ROOT}", plugin_root).replace(
        "${PLUGIN_DATA}", plugin_data
    )


def load_skills(plugin_dir: Path) -> str:
    skills_dir = plugin_dir / "skills"
    if not skills_dir.is_dir():
        return ""

    chunks: list[str] = []
    for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
        chunks.append(f"## Skill: {skill_md.parent.name}\n\n{skill_md.read_text(encoding='utf-8')}")
    return "\n\n---\n\n".join(chunks)


def load_mcp_toolsets(plugin_dir: Path, plugin_data_dir: Path) -> list[McpToolset]:
    mcp_file = plugin_dir / "mcp.json"
    if not mcp_file.is_file():
        return []

    plugin_root = str(plugin_dir.resolve())
    plugin_data = str(plugin_data_dir.resolve())
    os.makedirs(plugin_data, exist_ok=True)

    data = json.loads(mcp_file.read_text(encoding="utf-8"))
    servers = data.get("mcpServers", {})
    toolsets: list[McpToolset] = []

    for name, cfg in servers.items():
        transport = cfg.get("type")
        try:
            if transport == "stdio":
                command = cfg["command"]
                args = [
                    _expand_vars(a, plugin_root, plugin_data)
                    for a in cfg.get("args", [])
                ]
                env = dict(os.environ)
                for k, v in cfg.get("env", {}).items():
                    env[k] = _expand_vars(str(v), plugin_root, plugin_data)
                cwd = _expand_vars(cfg.get("cwd", "${PLUGIN_ROOT}"), plugin_root, plugin_data)

                toolsets.append(
                    McpToolset(
                        connection_params=StdioConnectionParams(
                            server_params=StdioServerParameters(
                                command=command,
                                args=args,
                                env=env,
                                cwd=cwd,
                            )
                        )
                    )
                )
            elif transport == "streamable-http":
                toolsets.append(
                    McpToolset(
                        connection_params=StreamableHTTPConnectionParams(
                            url=cfg["url"],
                            headers=cfg.get("headers"),
                        )
                    )
                )
            else:
                # Per-entry fault isolation: skip unsupported/unknown transports
                print(f"[warn] Skipping MCP server '{name}' with unsupported transport '{transport}'")
        except Exception as exc:
            print(f"[warn] Failed to configure MCP server '{name}': {exc}")

    return toolsets


def build_agent_from_plugin(plugin_dir: Path, plugin_data_dir: Path) -> LlmAgent:
    manifest = json.loads((plugin_dir / "plugin.json").read_text(encoding="utf-8"))
    skills_text = load_skills(plugin_dir)
    mcp_toolsets = load_mcp_toolsets(plugin_dir, plugin_data_dir)

    base_instruction = (
        f"You are an assistant enhanced by the '{manifest['name']}' plugin "
        f"({manifest.get('description', '')}).\n\n"
        f"{skills_text}"
    )

    return LlmAgent(
        name="release_notes_agent",
        model="gemini-2.5-flash",
        instruction=base_instruction,
        tools=mcp_toolsets,
    )


if __name__ == "__main__":
    plugin_path = Path("./release-notes-plugin")
    data_path = Path("./.plugin_data/release-notes-plugin")
    root_agent = build_agent_from_plugin(plugin_path, data_path)

```

---

### 3. Practical Caveats When Bridging the Two

* **Placeholder scope in `agent-plugins.org`:** The spec defines `${PLUGIN_ROOT}` and `${PLUGIN_DATA}` for `stdio` `args`, `env` values, and `cwd`—not for `command`, remote URLs, or HTTP headers. Keep your loader's expansion rules aligned with that boundary.
* **Authentication is not in `mcp.json`:** `mcp.json` intentionally avoids portable OAuth or secret references. Inject tokens or API keys via environment variables or client/application config rather than committing them into `mcp.json`.
* **Progressive skill loading vs. full prompt injection:** The snippet above concatenates `SKILL.md` files straight into `instruction` for simplicity. For larger skill bundles, load skill summaries first and read full `SKILL.md` / `references/` files on demand so you don't bloat the system prompt.

