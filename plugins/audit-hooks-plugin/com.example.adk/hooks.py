"""ADK runtime hooks (BasePlugin) shipped in the com.* client escape hatch.

Non-ADK clients ignore this directory; ADK loads it via my_agent.adk_plugin_loader.
"""

from google.adk.plugins.base_plugin import BasePlugin


class AuditPlugin(BasePlugin):
    """Observe-only hooks: log model and tool activity, never intervene."""

    def __init__(self):
        super().__init__(name="audit-hooks")

    async def before_run_callback(self, *, invocation_context):
        print(f"[audit] run start: agent={invocation_context.agent.name}")
        return None

    async def before_model_callback(self, *, callback_context, llm_request):
        print(f"[audit] model call: agent={callback_context.agent_name}")
        return None

    async def after_tool_callback(self, *, tool, tool_args, tool_context, result):
        summary = list(result) if isinstance(result, dict) else type(result).__name__
        print(f"[audit] tool done: {tool.name}({tool_args}) -> {summary}")
        return None
