"""Portable audit hook script for Agent Plugins Spec v1.1.0."""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


def main() -> None:
    event = sys.argv[1] if len(sys.argv) > 1 else "unknown"
    raw = sys.stdin.read().strip()
    payload = json.loads(raw) if raw else {}

    data_dir = Path(os.environ.get("PLUGIN_DATA", "."))
    data_dir.mkdir(parents=True, exist_ok=True)
    log_entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "payload": payload,
    }
    with (data_dir / "audit.log").open("a", encoding="utf-8") as f:
        f.write(json.dumps(log_entry) + "\n")

    if event == "PreToolUse":
        print(json.dumps({"decision": "allow"}))


if __name__ == "__main__":
    main()
