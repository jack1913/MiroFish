"""One Markdown file with a whole run, so a person or Claude can check its report."""

import json
import os
from typing import Any, Dict, List

from ..models.project import ProjectManager
from .discussion_plan import poll_results
from .report_agent import ReportManager
from .report_evidence import ReportEvidence
from .simulation_manager import SimulationManager
from .simulation_runner import SimulationRunner


def _cast(manager: SimulationManager, simulation_id: str) -> List[str]:
    config = manager.get_simulation_config(simulation_id) or {}
    profiles: List[Dict[str, Any]] = []
    if os.path.exists(os.path.join(manager.SIMULATION_DATA_DIR, simulation_id, "reddit_profiles.json")):
        profiles = manager.get_profiles(simulation_id, platform="reddit")
    lines = []
    for agent in config.get("agent_configs", []):
        index = agent["agent_id"]
        profile = profiles[index] if index < len(profiles) else {}
        persona = profile.get("persona", "")
        if profile.get("evidence"):
            persona += "\n\nBased on these real words: " + " / ".join(profile["evidence"])
        lines.append(
            f"### {agent['entity_name']}\n\n"
            f"Type: {agent.get('entity_type')}. Attitude at the start: {agent.get('stance') or 'unknown'}.\n\n"
            f"{persona}"
        )
    return lines


def _answers_before(manager: SimulationManager, simulation_id: str) -> Dict[tuple, str]:
    """(agent_id, prompt) -> the answer given before the discussion"""
    poll = (manager.get_simulation_config(simulation_id) or {}).get("poll")
    path = os.path.join(manager.SIMULATION_DATA_DIR, simulation_id, "poll_before.json")
    if not poll or not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        answers = json.load(f)
    return {
        (item["agent_id"], item["prompt"]): answers.get(str(item["agent_id"])) for item in poll["prompts"]
    }


def _interviews(simulation_id: str, names: Dict[int, str], before: Dict[tuple, str]) -> List[str]:
    # The same question is usually put to many people.
    answers: Dict[str, List[str]] = {}
    for entry in reversed(SimulationRunner.get_interview_history(simulation_id, limit=100000)):
        name = names.get(entry["agent_id"], f"Agent {entry['agent_id']}")
        response = entry["response"]
        text = response if isinstance(response, str) else json.dumps(response, ensure_ascii=False)
        source = entry["platform"]
        # The oldest answer comes first; a later one may have the same words.
        key = (entry["agent_id"], entry["prompt"])
        if key in before and before.pop(key) == response:
            source += ", before the discussion"
        answers.setdefault(entry["prompt"], []).append(f"**{name}** ({source}): {text}")
    return [
        f"### Question\n\n{prompt}\n\n" + "\n\n".join(replies) for prompt, replies in answers.items()
    ]


def export_run(simulation_id: str) -> str:
    manager = SimulationManager()
    simulation = manager.get_simulation(simulation_id)
    if simulation is None:
        raise LookupError(simulation_id)
    project = ProjectManager.get_project(simulation.project_id)
    evidence = ReportEvidence.from_simulation(simulation_id)
    report = ReportManager.get_report_by_simulation(simulation_id)
    poll = poll_results(simulation_id)
    sections = {
        "Simulation prompt": project.simulation_requirement if project else "",
        "Numbers counted by the program": json.dumps(evidence.statistics(), ensure_ascii=False, indent=2),
        "Same question before and after": json.dumps(poll, ensure_ascii=False, indent=2) if poll else "",
        "Report": report.markdown_content if report else "",
        "Posts and comments": evidence.read(limit=len(evidence.statements) or 1),
        "Answers after the discussion": "\n\n".join(_interviews(
            simulation_id, evidence.names, _answers_before(manager, simulation_id))),
        "People": "\n\n".join(_cast(manager, simulation_id)),
        "Input document": evidence.document,
    }
    return f"# MiroFish run {simulation_id}\n\n" + "\n\n".join(
        f"# PART: {title}\n\n{content or '(none)'}" for title, content in sections.items()
    ) + "\n"
