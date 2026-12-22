"""
Drop-in FRIDAY plugin for searching, installing, reading, and syncing GitHub Agent Skills
compatible with Antigravity, Claude, Hermes, and LM Studio.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_HUB_DIR = Path.home() / ".local" / "share" / "github-skills-hub"

PLUGIN = {
    "name": "github_skills",
    "description": (
        "Search, inspect, install, use, or sync Agent Skills from GitHub repositories "
        "for local models, Antigravity, Claude, Hermes, and LM Studio. "
        "Use when the user asks to find skills on GitHub, install a GitHub skill, "
        "list installed skills, load a skill's instructions, or enable a skill for an agent."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "One of: search, inspect, install, list, use, set_targets, remove",
            },
            "query_or_source": {
                "type": "STRING",
                "description": "Search query (for search), skill name (for use/set_targets/remove), or GitHub owner/repo[/subpath] or URL (for inspect/install).",
            },
            "targets": {
                "type": "STRING",
                "description": "Optional comma-separated targets: antigravity,claude,hermes,lmstudio,all",
            },
        },
        "required": ["action"],
    },
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Dispatch GitHub skill management actions for Mark-LVII."""
    if str(_HUB_DIR) not in sys.path:
        sys.path.insert(0, str(_HUB_DIR))
    try:
        import skill_hub  # type: ignore
    except Exception as exc:
        return f"Sir, the GitHub skills hub module could not be loaded: {exc}"

    action = str(parameters.get("action", "")).strip().lower()
    arg = str(parameters.get("query_or_source", "")).strip()
    raw_targets = str(parameters.get("targets", "")).strip()
    targets = [t.strip() for t in raw_targets.split(",") if t.strip()] if raw_targets else None

    try:
        if action == "search":
            res = skill_hub.search_github_skills(arg or "agent")
        elif action == "inspect":
            res = skill_hub.inspect_github_source(arg)
        elif action == "install":
            res = skill_hub.install_github_skill(arg, targets=targets)
        elif action == "list":
            res = {"skills": skill_hub.list_installed_skills()}
        elif action == "use":
            res = skill_hub.use_skill(arg)
        elif action == "set_targets":
            res = skill_hub.sync_skill_to_targets(arg, targets=targets)
        elif action == "remove":
            res = skill_hub.remove_skill(arg, targets=targets)
        else:
            return (
                "Sir, valid github_skills actions are: search, inspect, install, "
                "list, use, set_targets, remove."
            )
    except Exception as exc:
        return f"Sir, github_skills {action} failed: {exc}"

    formatted = json.dumps(res, indent=2, ensure_ascii=False)
    if player:
        try:
            player.write_log(f"FRIDAY: github_skills {action} completed.")
            if action in {"list", "search", "inspect", "use"}:
                player.show_content(f"GitHub Skills ({action})", formatted[:8000])
        except Exception:
            pass
    return formatted[:4000]
