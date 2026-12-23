# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.4.1] - 2026-12-23

### Features

- Upgrade plugin manifests, MCP, and hooks configurations to target `agent-plugins.org` Spec v1.1.0.
- Migrate portable hooks to a secure, shell-free execution model using separate commands and arguments to eliminate execution risks.
- Enforce environment variable compliance by automatically setting `PLUGIN_ROOT` and `PLUGIN_DATA` on all tool connection subprocesses.
- Ensure the `PLUGIN_DATA` directory is created automatically on hook initialization to guarantee robust event logging.
- Refactor default working directory behavior in the MCP tool loader to fall back to the agent process current working directory, enabling tools to target the active workspace.
- Modularize the repository structure to cleanly isolate plugins, agent loading modules, and unit tests.

### Fixes

- Remove environment-specific hardcoded absolute paths from default skill definitions, replacing them with dynamic instruction guidelines.

## [0.4.0] - 2025-01-24

### Features

- Implement a comprehensive loader that bridges `agent-plugins.org` Spec v1.1.0 bundles into Google's ADK (Python) `LlmAgent`.
- Support robust fault isolation where invalid skills or unsupported MCP servers are gracefully skipped without halting the plugin loader.
- Add standard `git-workflow-plugin` featuring structured skills for branch workflow, commit message writing, release tagging, conflict resolution, and changelog updates.
- Integrate `audit-hooks-plugin` to support runtime interception, auditing of tool/model execution, and security event evaluation via JSON-based subprocess commands.
- Provide a robust test suite covering single-pass variable expansion, hook decision overrides, and fallback scenarios.
- Include conceptual documentation (`idea.md`) outlining the key distinctions between packaging-layer specifications and Google ADK runtime hooks.
