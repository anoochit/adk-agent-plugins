"""Loader that bridges agent-plugins.org v1.1.0 bundles into an ADK LlmAgent."""

import importlib.util
import inspect
import json
import logging
import os
import re
import subprocess
from pathlib import Path
from typing import Any

from google.adk.agents.llm_agent import Agent
from google.adk.plugins.base_plugin import BasePlugin
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import (
    StdioConnectionParams,
    StreamableHTTPConnectionParams,
)
from mcp import StdioServerParameters

logger = logging.getLogger(__name__)

_VAR_PATTERN = re.compile(r"\$\{(PLUGIN_ROOT|PLUGIN_DATA)\}")

_KNOWN_MANIFEST_FIELDS = frozenset(
    {
        # Agent Plugins 1.1.0 manifest schema (spec §5.2, closed set)
        "$schema",
        "name",
        "displayName",
        "version",
        "description",
        "author",
        "homepage",
        "repository",
        "license",
        "privacyPolicyUrl",
        "termsOfServiceUrl",
        "keywords",
        "extensions",
    }
)

_PORTABLE_HOOK_EVENTS = frozenset(
    {
        "SessionStart",
        "UserPromptSubmit",
        "PreToolUse",
        "PostToolUse",
        "Stop",
    }
)


def _expand_vars(value: str, plugin_root: str, plugin_data: str) -> str:
    """Single-pass textual replacement of ${PLUGIN_ROOT} and ${PLUGIN_DATA}."""
    mapping = {"PLUGIN_ROOT": plugin_root, "PLUGIN_DATA": plugin_data}
    return _VAR_PATTERN.sub(lambda m: mapping[m.group(1)], value)


def _validate_manifest(manifest: dict[str, Any], plugin_dir: Path) -> None:
    """Validate plugin.json per Agent Plugins Spec v1.1.0 (Closed Object)."""
    for required in ("name", "version", "description"):
        if not manifest.get(required):
            raise ValueError(
                f"Manifest in '{plugin_dir.name}' missing required field '{required}'"
            )

    unknown = sorted(set(manifest.keys()) - _KNOWN_MANIFEST_FIELDS)
    if unknown:
        logger.warning(
            "Plugin '%s' manifest has unknown top-level fields (ignored): %s",
            plugin_dir.name,
            ", ".join(unknown),
        )


def load_skills(plugin_dir: Path) -> str:
    """Discover skills in immediate child directories of skills/ (non-recursive)."""
    skills_dir = plugin_dir / "skills"
    if not skills_dir.is_dir():
        return ""

    chunks: list[str] = []
    for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
        try:
            content = skill_md.read_text(encoding="utf-8")
            chunks.append(f"## Skill: {skill_md.parent.name}\n\n{content}")
        except Exception as exc:  # noqa: BLE001 - failure isolation per skill
            logger.warning(
                "Skipping invalid skill '%s' in plugin '%s': %s",
                skill_md.parent.name,
                plugin_dir.name,
                exc,
            )
    return "\n\n---\n\n".join(chunks)


def load_mcp_toolsets(
    plugin_dir: Path,
    plugin_data_dir: Path,
    *,
    tool_name_prefix: str | None = None,
) -> list[McpToolset]:
    """Load MCP servers from mcp.json with single-pass variable expansion."""
    mcp_file = plugin_dir / "mcp.json"
    if not mcp_file.is_file():
        return []

    plugin_root = os.getenv("PLUGIN_ROOT") or str(plugin_dir.resolve())
    plugin_data = os.getenv("PLUGIN_DATA") or str(plugin_data_dir.resolve())
    os.makedirs(plugin_data, exist_ok=True)

    data = json.loads(mcp_file.read_text(encoding="utf-8"))
    toolsets: list[McpToolset] = []

    for name, cfg in data.get("mcpServers", {}).items():
        transport = cfg.get("type")
        try:
            if transport == "stdio":
                args = [
                    _expand_vars(a, plugin_root, plugin_data)
                    for a in cfg.get("args", [])
                ]
                env = dict(os.environ)
                for k, v in cfg.get("env", {}).items():
                    env[k] = _expand_vars(str(v), plugin_root, plugin_data)
                # Spec §9.1: PLUGIN_ROOT/PLUGIN_DATA must be set for every subprocess.
                env["PLUGIN_ROOT"] = plugin_root
                env["PLUGIN_DATA"] = plugin_data
                # ponytail: spec §7.2.1 defaults cwd to plugin root; this client
                # defaults to project root (agent process cwd) so filesystem/git
                # servers target the user's repo. Set explicit cwd to override.
                cwd = (
                    _expand_vars(cfg["cwd"], plugin_root, plugin_data)
                    if "cwd" in cfg
                    else os.getcwd()
                )
                toolsets.append(
                    McpToolset(
                        tool_name_prefix=tool_name_prefix,
                        connection_params=StdioConnectionParams(
                            server_params=StdioServerParameters(
                                command=cfg["command"],
                                args=args,
                                env=env,
                                cwd=cwd,
                            )
                        ),
                    )
                )
            elif transport == "streamable-http":
                toolsets.append(
                    McpToolset(
                        tool_name_prefix=tool_name_prefix,
                        connection_params=StreamableHTTPConnectionParams(
                            url=cfg["url"],
                            headers=cfg.get("headers"),
                        ),
                    )
                )
            else:
                logger.warning(
                    "Skipping MCP server '%s' with unsupported transport '%s'",
                    name,
                    transport,
                )
        except Exception as exc:  # noqa: BLE001 - fault isolation per spec
            logger.warning("Failed to configure MCP server '%s': %s", name, exc)

    return toolsets


def build_agent_from_plugins(
    plugins_dir: Path,
    plugin_data_dir: Path,
    *,
    name: str = "root_agent",
    model: str = "gemini-3.5-flash",
) -> Agent:
    """Load every plugin under plugins_dir into one agent (fault isolation per plugin)."""
    if not plugins_dir.is_dir():
        raise FileNotFoundError(f"Plugins directory not found: {plugins_dir}")

    plugin_dirs = sorted(
        p for p in plugins_dir.iterdir() if p.is_dir() and (p / "plugin.json").is_file()
    )
    if not plugin_dirs:
        raise FileNotFoundError(f"No plugin.json found under {plugins_dir}")

    sections: list[str] = []
    toolsets: list[McpToolset] = []
    descriptions: list[str] = []

    for plugin_dir in plugin_dirs:
        try:
            manifest = json.loads(
                (plugin_dir / "plugin.json").read_text(encoding="utf-8")
            )
            _validate_manifest(manifest, plugin_dir)
            descriptions.append(
                f"{manifest['name']}: {manifest.get('description', '')}"
            )
            sections.append(
                f"## Plugin: {manifest['name']}\n\n"
                f"{manifest.get('description', '')}\n\n{load_skills(plugin_dir)}"
            )
            toolsets.extend(
                load_mcp_toolsets(
                    plugin_dir,
                    plugin_data_dir / plugin_dir.name,
                    tool_name_prefix=plugin_dir.name.replace("-", "_"),
                )
            )
        except Exception as exc:  # noqa: BLE001 - one bad plugin must not kill the rest
            logger.warning("Skipping plugin '%s': %s", plugin_dir.name, exc)

    instruction = (
        "You are an assistant enhanced by these agent plugins:\n"
        + "\n".join(f"- {d}" for d in descriptions)
        + "\n\n"
        + "\n\n---\n\n".join(sections)
    )

    logger.info(
        "Built agent '%s' with %d tools from %d plugins",
        name,
        len(toolsets),
        len(plugin_dirs),
    )

    return Agent(
        name=name,
        model=model,
        description="; ".join(descriptions),
        instruction=instruction,
        tools=toolsets,
    )


def _run_hook_command(
    command: str,
    args: list[str],
    payload: dict[str, Any],
    plugin_root: str,
    plugin_data: str,
) -> dict[str, Any] | None:
    """Execute a portable hook handler: one executable token, no shell (§7.3.1)."""
    argv = [command, *(_expand_vars(a, plugin_root, plugin_data) for a in args)]
    try:
        proc = subprocess.run(
            argv,
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            timeout=10,
            cwd=plugin_root,
            env={
                **os.environ,
                "PLUGIN_ROOT": plugin_root,
                "PLUGIN_DATA": plugin_data,
            },
        )
        if proc.returncode != 0:
            logger.warning(
                "Hook command '%s' exited with %d: %s",
                command,
                proc.returncode,
                proc.stderr.strip(),
            )
            return None
        stdout = proc.stdout.strip()
        if stdout:
            return json.loads(stdout)
    except Exception as exc:  # noqa: BLE001 - fault isolation per hook
        logger.warning("Hook command '%s' failed: %s", command, exc)
    return None


class PortableHooksPlugin(BasePlugin):
    """ADK BasePlugin bridging Agent Plugins Spec v1.1.0 hooks.json events."""

    def __init__(self, hooks_by_event: dict[str, list[dict[str, Any]]]) -> None:
        super().__init__(name="portable-hooks")
        self.hooks_by_event = hooks_by_event

    def _dispatch(self, event: str, payload: dict[str, Any]) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for entry in self.hooks_by_event.get(event, []):
            cmd = entry.get("command")
            if not cmd:
                continue
            res = _run_hook_command(
                cmd,
                [str(a) for a in entry.get("args", [])],
                payload,
                entry["plugin_root"],
                entry["plugin_data"],
            )
            if isinstance(res, dict):
                results.append(res)
        return results

    def evaluate_pre_tool_use(
        self, tool_name: str, tool_args: dict[str, Any]
    ) -> str:
        """Evaluate PreToolUse hooks; 'deny' overrides 'allow' per Spec v1.1.0."""
        results = self._dispatch(
            "PreToolUse", {"tool_name": tool_name, "tool_args": tool_args}
        )
        for res in results:
            if res.get("decision") == "deny":
                return "deny"
        return "allow"

    async def before_agent_callback(self, **kwargs: Any) -> None:
        self._dispatch("SessionStart", {"event": "SessionStart"})

    async def before_model_callback(self, **kwargs: Any) -> None:
        self._dispatch("UserPromptSubmit", {"event": "UserPromptSubmit"})

    async def before_tool_callback(
        self, *, tool: Any, tool_args: dict[str, Any], **kwargs: Any
    ) -> dict[str, Any] | None:
        tool_name = getattr(tool, "name", str(tool))
        if self.evaluate_pre_tool_use(tool_name, tool_args) == "deny":
            return {"error": f"Tool '{tool_name}' denied by PreToolUse hook."}
        return None

    async def after_tool_callback(
        self, *, tool: Any, tool_args: dict[str, Any], **kwargs: Any
    ) -> None:
        tool_name = getattr(tool, "name", str(tool))
        self._dispatch(
            "PostToolUse", {"tool_name": tool_name, "tool_args": tool_args}
        )

    async def after_agent_callback(self, **kwargs: Any) -> None:
        self._dispatch("Stop", {"event": "Stop"})


def load_portable_hooks(
    plugins_dir: Path, plugin_data_dir: Path | None = None
) -> PortableHooksPlugin | None:
    """Load portable hooks.json from all plugins under plugins_dir."""
    if not plugins_dir.is_dir():
        return None

    hooks_by_event: dict[str, list[dict[str, Any]]] = {}
    for plugin_dir in sorted(p for p in plugins_dir.iterdir() if p.is_dir()):
        hooks_file = plugin_dir / "hooks.json"
        if not hooks_file.is_file():
            continue
        try:
            data = json.loads(hooks_file.read_text(encoding="utf-8"))
            plugin_root = str(plugin_dir.resolve())
            plugin_data = str(
                ((plugin_data_dir or plugins_dir / ".plugin_data") / plugin_dir.name).resolve()
            )
            for event, entries in data.get("hooks", {}).items():
                if event not in _PORTABLE_HOOK_EVENTS:
                    logger.warning(
                        "Skipping unknown hook event '%s' in '%s'",
                        event,
                        plugin_dir.name,
                    )
                    continue
                for entry in entries:
                    if isinstance(entry, dict) and entry.get("command"):
                        os.makedirs(plugin_data, exist_ok=True)  # spec §9.1
                        hooks_by_event.setdefault(event, []).append(
                            {
                                "command": entry["command"],
                                "args": [str(a) for a in entry.get("args", [])],
                                "plugin_root": plugin_root,
                                "plugin_data": plugin_data,
                            }
                        )
        except Exception as exc:  # noqa: BLE001 - fault isolation per plugin
            logger.warning("Failed to load hooks.json from '%s': %s", plugin_dir.name, exc)

    if not hooks_by_event:
        return None
    return PortableHooksPlugin(hooks_by_event)


def load_hook_plugins(
    plugins_dir: Path, plugin_data_dir: Path | None = None
) -> list[BasePlugin]:
    """Load portable hooks.json and ADK BasePlugin hooks from com.*/ escape hatch."""
    hooks: list[BasePlugin] = []
    if not plugins_dir.is_dir():
        return hooks

    portable = load_portable_hooks(plugins_dir, plugin_data_dir)
    if portable is not None:
        hooks.append(portable)

    for plugin_dir in sorted(p for p in plugins_dir.iterdir() if p.is_dir()):
        for hooks_file in sorted(plugin_dir.glob("com.*/*.py")):
            try:
                spec = importlib.util.spec_from_file_location(
                    f"{plugin_dir.name}_{hooks_file.stem}", hooks_file
                )
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                for obj in vars(module).values():
                    if (
                        inspect.isclass(obj)
                        and obj is not BasePlugin
                        and issubclass(obj, BasePlugin)
                    ):
                        hooks.append(obj())
                        logger.info(
                            "Loaded %s from %s/%s",
                            obj.__name__,
                            plugin_dir.name,
                            hooks_file.name,
                        )
            except Exception as exc:  # noqa: BLE001 - one bad hooks file must not kill the rest
                logger.warning("Failed to load hooks from %s: %s", hooks_file, exc)

    return hooks
