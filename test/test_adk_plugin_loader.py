"""Unit tests for my_agent.adk_plugin_loader (Agent Plugins Spec v1.1.0)."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from my_agent.adk_plugin_loader import (
    PortableHooksPlugin,
    _expand_vars,
    build_agent_from_plugins,
    load_hook_plugins,
    load_mcp_toolsets,
    load_portable_hooks,
    load_skills,
)


class TestAdkPluginLoader(unittest.TestCase):
    def test_single_pass_var_expansion(self) -> None:
        # If plugin_root itself contains ${PLUGIN_DATA}, single-pass must not re-expand it.
        res = _expand_vars(
            "${PLUGIN_ROOT}/bin:${PLUGIN_DATA}/db",
            "/tmp/${PLUGIN_DATA}",
            "/var/data",
        )
        self.assertEqual(res, "/tmp/${PLUGIN_DATA}/bin:/var/data/db")

    def test_load_skills_fault_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plugin_dir = Path(tmp) / "p1"
            (plugin_dir / "skills" / "good-skill").mkdir(parents=True)
            (plugin_dir / "skills" / "good-skill" / "SKILL.md").write_text(
                "Good skill content", encoding="utf-8"
            )
            (plugin_dir / "skills" / "bad-skill").mkdir(parents=True)
            # Invalid UTF-8 bytes
            (plugin_dir / "skills" / "bad-skill" / "SKILL.md").write_bytes(b"\xff\xfe")

            out = load_skills(plugin_dir)
            self.assertIn("good-skill", out)
            self.assertNotIn("bad-skill", out)

    def test_mcp_unknown_transport_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad-plugin"
            bad.mkdir()
            (bad / "mcp.json").write_text(
                '{"mcpServers": {"x": {"type": "carrier-pigeon"}}}',
                encoding="utf-8",
            )
            self.assertEqual(load_mcp_toolsets(bad, Path(tmp) / "data2"), [])

    def test_build_agent_from_plugins_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            multi = build_agent_from_plugins(Path("plugins"), Path(tmp) / "multi-data")
            self.assertIn("commit-message-writer", multi.instruction)
            for skill in (
                "branch-workflow",
                "release-tagging",
                "conflict-resolution",
                "changelog-writer",
            ):
                self.assertIn(skill, multi.instruction)
            self.assertEqual(len(multi.tools), 2)

    def test_manifest_unknown_top_level_fields_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plugins_dir = Path(tmp) / "plugins"
            p = plugins_dir / "custom-plugin"
            p.mkdir(parents=True)
            (p / "plugin.json").write_text(
                json.dumps(
                    {
                        "name": "custom-plugin",
                        "version": "1.0.0",
                        "description": "Test plugin",
                        "unknownTopLevel": {"foo": "bar"},
                    }
                ),
                encoding="utf-8",
            )
            with self.assertLogs("my_agent.adk_plugin_loader", level="WARNING") as cm:
                agent = build_agent_from_plugins(plugins_dir, Path(tmp) / "data")
            self.assertIn("custom-plugin", agent.description)
            self.assertTrue(any("unknownTopLevel" in m for m in cm.output))

    def test_portable_hooks_pre_tool_use_deny_wins(self) -> None:
        plugin = PortableHooksPlugin(
            {
                "PreToolUse": [
                    {"command": "allow_cmd", "plugin_root": ".", "plugin_data": "."},
                    {"command": "deny_cmd", "plugin_root": ".", "plugin_data": "."},
                ]
            }
        )
        with patch(
            "my_agent.adk_plugin_loader._run_hook_command",
            side_effect=[{"decision": "allow"}, {"decision": "deny"}],
        ):
            self.assertEqual(plugin.evaluate_pre_tool_use("bash", {"cmd": "rm"}), "deny")

    def test_load_portable_hooks_from_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plugins_dir = Path(tmp) / "plugins"
            p = plugins_dir / "hooked-plugin"
            p.mkdir(parents=True)
            (p / "hooks.json").write_text(
                json.dumps(
                    {
                        "hooks": {
                            "SessionStart": [{"command": "echo", "args": ["start"]}],
                            "UnknownEvent": [{"command": "echo", "args": ["nope"]}],
                        }
                    }
                ),
                encoding="utf-8",
            )
            with self.assertLogs("my_agent.adk_plugin_loader", level="WARNING") as cm:
                portable = load_portable_hooks(plugins_dir, Path(tmp) / "data")
            self.assertIsNotNone(portable)
            self.assertIn("SessionStart", portable.hooks_by_event)
            self.assertNotIn("UnknownEvent", portable.hooks_by_event)
            self.assertTrue(any("UnknownEvent" in m for m in cm.output))

    def test_load_hook_plugins_workspace(self) -> None:
        hooks = load_hook_plugins(Path("plugins"))
        self.assertEqual(len(hooks), 2)
        names = {h.name for h in hooks}
        self.assertEqual(names, {"portable-hooks", "audit-hooks"})
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(load_hook_plugins(Path(tmp)), [])


if __name__ == "__main__":
    unittest.main()
