"""Self-check: plugin.json manifests validate against Agent Plugins 1.1.0 constraints."""

import json
import re
from pathlib import Path

ALLOWED = {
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
NAME = re.compile(r"^(?:[a-z0-9]|[a-z0-9][a-z0-9.-]*[a-z0-9])$")

for f in sorted(Path("plugins").glob("*/plugin.json")):
    m = json.loads(f.read_text(encoding="utf-8"))
    assert {"$schema", "name"} <= m.keys(), f
    assert m["$schema"] == "https://agent-plugins.org/schemas/1.1.0/plugin.schema.json", f
    assert 1 <= len(m["name"]) <= 64 and NAME.match(m["name"]), m["name"]
    assert "--" not in m["name"] and ".." not in m["name"], m["name"]
    assert set(m) <= ALLOWED, set(m) - ALLOWED
    assert set(m["author"]) <= {"name", "email", "url"}, f
    assert isinstance(m.get("keywords"), list), f
    print("OK", f, m["version"])

print("manifests valid for 1.1.0")
