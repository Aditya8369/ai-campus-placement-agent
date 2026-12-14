import json
import os
import re
from typing import Any, Dict, List, Optional

DANGEROUS_LINUX_PATTERNS: List[Dict[str, str]] = [
    {
        "pattern": r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f[a-zA-Z]*\s+(?:/|\*|\.\.)(?:\s|$)",
        "rule": "Destructive Recursive Delete (`rm -rf`)",
        "message": (
            "Safety Alert (`rm -rf` on root/wildcard): Recursive forced deletion on `/` or `*` "
            "irreversibly wipes critical system or application directories without confirmation."
        ),
    },
    {
        "pattern": r"\bchmod\s+(?:-R\s+)?0?777\b",
        "rule": "World-Writable Permissions (`chmod 777`)",
        "message": (
            "Security Anti-Pattern (`chmod 777`): Grants read, write, and execute access to every local user "
            "and causes OpenSSH/daemons to reject keys/configs. Use least-privilege modes (`600`, `644`, or `755`)."
        ),
    },
    {
        "pattern": r"\bkill\s+-9\s+1(?:\s|$)",
        "rule": "Killing PID 1 (`kill -9 1`)",
        "message": (
            "Critical System Hazard (`kill -9 1`): PID 1 is `systemd`/`init` (or the container entrypoint); "
            "sending `SIGKILL` crashes the container or host."
        ),
    },
    {
        "pattern": r"\bdd\b.*\bof=/dev/(?:sd|nvme|hd|vd)",
        "rule": "Raw Block Device Overwrite (`dd of=/dev/...`)",
        "message": (
            "Disk Destruction Hazard (`dd of=/dev/...`): Writing directly to a raw block device overwrites "
            "the partition table and filesystem."
        ),
    },
]


class LinuxCliDrillError(Exception):
    """Raised when Linux CLI drill scenario lookup or command input fails validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_linux_cli_scenarios(dataset_path: Optional[str] = None) -> List[Dict[str, Any]]:
    path = dataset_path or os.path.join("data", "linux_cli_scenarios.json")
    if not os.path.exists(path):
        raise LinuxCliDrillError(
            f"Linux CLI scenario dataset not found at '{path}'.",
            status_code=500,
        )
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    return data.get("scenarios", [])


def get_linux_cli_scenario(
    scenario_id: str,
    dataset_path: Optional[str] = None,
) -> Dict[str, Any]:
    clean_id = (scenario_id or "port_8000_conflict").strip().lower()
    scenarios = load_linux_cli_scenarios(dataset_path)
    for sc in scenarios:
        if sc["id"] == clean_id:
            return sc
    raise LinuxCliDrillError(
        f"Unknown Linux incident scenario '{scenario_id}'. "
        f"Valid options: {', '.join(s['id'] for s in scenarios)}.",
        status_code=404,
    )


def sanitize_linux_scenario_for_client(scenario: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": scenario["id"],
        "title": scenario["title"],
        "category": scenario["category"],
        "difficulty": scenario["difficulty"],
        "incident_context": scenario["incident_context"],
        "simulated_terminal_output": scenario["simulated_terminal_output"],
        "hint": scenario.get("hint", ""),
    }


def normalize_shell_command(raw_cmd: str) -> str:
    cleaned = (raw_cmd or "").strip()
    if cleaned.startswith("$"):
        cleaned = cleaned[1:].strip()
    elif cleaned.startswith("#"):
        cleaned = cleaned[1:].strip()
    if cleaned.startswith("sudo "):
        cleaned = cleaned[5:].strip()
    return " ".join(cleaned.split())


def inspect_dangerous_linux_commands(normalized_cmd: str) -> List[Dict[str, str]]:
    warnings: List[Dict[str, str]] = []
    for item in DANGEROUS_LINUX_PATTERNS:
        if re.search(item["pattern"], normalized_cmd):
            warnings.append(
                {
                    "rule": item["rule"],
                    "message": item["message"],
                }
            )
    return warnings


def evaluate_linux_cli_submission(
    scenario_id: str,
    raw_command: str,
    dataset_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Deterministically evaluates a candidate's Linux incident-response command,
    checks for hazardous flags/anti-patterns (`rm -rf`, `chmod 777`, `kill -9 1`),
    and returns a flag-by-flag breakdown plus safe-practice explanation.
    """
    scenario = get_linux_cli_scenario(scenario_id, dataset_path=dataset_path)
    normalized = normalize_shell_command(raw_command)

    if not normalized:
        raise LinuxCliDrillError(
            "Please enter a Linux troubleshooting command (e.g., `ss -tulpn | grep :8000`)."
        )

    if len(normalized) > 350:
        raise LinuxCliDrillError("Command exceeds maximum allowed length of 350 characters.")

    safety_warnings = inspect_dangerous_linux_commands(normalized)
    patterns = scenario.get("accepted_patterns", [])
    is_match = (not safety_warnings) and any(re.match(pat, normalized) for pat in patterns)

    if is_match:
        feedback = (
            f"Incident Resolved! `{normalized}` accurately diagnoses the host state."
        )
    elif safety_warnings:
        feedback = (
            f"Hazardous Command Blocked (`{normalized}`): Review the safety alert and safe-practice notes below."
        )
    else:
        feedback = (
            f"Not quite (`{normalized}`). Review the flag-by-flag breakdown and recommended diagnostic command below."
        )

    return {
        "scenario_id": scenario["id"],
        "title": scenario["title"],
        "passed": is_match,
        "submitted_command": normalized,
        "canonical_command": scenario["canonical_command"],
        "feedback_message": feedback,
        "safety_warnings": safety_warnings,
        "simulated_terminal_output": scenario["simulated_terminal_output"],
        "flag_breakdown": scenario.get("flag_breakdown", []),
        "safe_practice_explanation": scenario.get("safe_practice_explanation", ""),
    }
