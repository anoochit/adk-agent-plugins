from pathlib import Path

from google.adk.apps import App

from .adk_plugin_loader import build_agent_from_plugins, load_hook_plugins

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_PLUGINS_DIR = _PROJECT_ROOT / "plugins"
_PLUGINS_DATA = _PROJECT_ROOT / ".plugin_data"

app = App(
    name="my_agent",
    root_agent=build_agent_from_plugins(
        _PLUGINS_DIR, _PLUGINS_DATA
    ),
    plugins=load_hook_plugins(_PLUGINS_DIR),
)
