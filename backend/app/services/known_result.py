"""用已知结果检验模拟：现实中发生过的反应，有多少在模拟中出现

发言、一次普通模型回答的要点和讨论的主题混在一起归类，模型看不到来源，由程序统计。
"""

import json
import os
import random
import re
from typing import Any, Dict, List, Optional

from ..utils.llm_client import LLMClient
from ..utils.locale import get_language_name, get_strict_language_instruction, t
from ..utils.token_usage import count_tokens
from .discussion_plan import discussion_started_at, write_json
from .objection_themes import find_themes, reactions, sort_texts
from .report_evidence import ReportEvidence
from .simulation_manager import SimulationManager

MAX_OUTCOMES = 20
MAX_DOCUMENT_CHARS = 60000

BASELINE_PROMPT = """\
Read the document below. Without simulating anything, answer directly: which reactions and \
objections will this event cause? List at most {count} points, one sentence each, the most \
likely first. Write the list in this language, whatever the language of the document: \
{language}. Write only the list: no heading, introduction or closing remark.

QUESTION
{requirement}

DOCUMENT
{document}"""

MATCH_PROMPT = """\
Below is a list of things that really happened after an event, and statements made before \
the result was known. For each statement, name the real events or reactions that it \
expresses or expects.

Match the meaning, not the words: the same reason and the same kind of person or action. \
A statement on the same subject with another reason is not a match. Most statements match \
nothing.

WHAT REALLY HAPPENED
{themes}

STATEMENTS
{statements}

Return JSON with every statement number and the numbers of what it matches, or an empty \
list: {{"statements": {{"1": [2], "2": []}}}}"""


def _path(simulation_id: str) -> str:
    return os.path.join(SimulationManager.SIMULATION_DATA_DIR, simulation_id, "known_result.json")


def _clean(outcomes: Any) -> List[str]:
    lines = [line.strip() for line in outcomes if isinstance(line, str) and line.strip()] \
        if isinstance(outcomes, list) else []
    lines = list(dict.fromkeys(lines))
    if not 1 <= len(lines) <= MAX_OUTCOMES:
        raise ValueError(t("api.knownResultLines", max=MAX_OUTCOMES))
    return lines


def _baseline(llm: LLMClient, requirement: str, document: str, count: int) -> List[str]:
    answer = llm.chat(messages=[{"role": "user", "content": BASELINE_PROMPT.format(
        count=count, requirement=requirement, document=document[:MAX_DOCUMENT_CHARS],
        language=get_language_name(),
    ) + f"\n\n{get_strict_language_instruction()}"}], temperature=0.3)
    points = [re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", line).strip() for line in answer.splitlines()]
    return [point for point in points if point][:count]


def check_known_result(
    simulation_id: str, outcomes: Any, requirement: str, llm: Optional[LLMClient] = None
) -> Dict[str, Any]:
    """
    Raises:
        LookupError: 模拟不存在
        ValueError: 没有结果可以比较，或还没有人发言
    """
    outcomes = _clean(outcomes)
    folder = os.path.dirname(_path(simulation_id))
    if not os.path.isdir(folder):
        raise LookupError(simulation_id)
    started_at = discussion_started_at(simulation_id)
    said = reactions(simulation_id)
    if not said:
        raise ValueError(t("api.themesNothingSaid"))
    document = ReportEvidence.from_simulation(simulation_id).document

    with count_tokens(folder, "comparison"):
        llm = llm or LLMClient()
        # 与结果数量相同的机会，否则列得多的一方总是占优
        baseline = _baseline(llm, requirement, document, max(len(outcomes), 8))
        themes = find_themes(llm, [statement.text for statement in said])
        items = (
            [("discussion", index, s.text) for index, s in enumerate(said)]
            + [("baseline", index, point) for index, point in enumerate(baseline)]
            + [("theme", index, label) for index, label in enumerate(themes)]
        )
        random.Random(0).shuffle(items)
        matches = sort_texts(llm, outcomes, [text for _, _, text in items], MATCH_PROMPT)

    matched = {source: {} for source in ("discussion", "baseline", "theme")}
    for position, (source, index, _) in enumerate(items):
        # 没有归类的不等于"没有发生"，只计入 unsorted
        if position in matches:
            matched[source][index] = matches[position]

    def raised(source: str, outcome: int) -> List[int]:
        return sorted(index for index, found in matched[source].items() if outcome in found)

    result = {
        "outcomes": [
            {
                "text": outcome,
                "statements": [
                    {"number": said[i].number, "name": said[i].author, "text": said[i].text}
                    for i in raised("discussion", number)
                ],
                "baseline": [baseline[i] for i in raised("baseline", number)],
            } for number, outcome in enumerate(outcomes)
        ],
        # 模拟中提出、但不在列表中的反对意见：只看命中数会奖励什么都说的模拟
        "not_happened": [themes[i] for i, found in sorted(matched["theme"].items()) if not found],
        "unsorted": len(items) - len(matches),
    }
    if discussion_started_at(simulation_id) == started_at:
        write_json(_path(simulation_id), result)
    return result


def read_known_result(simulation_id: str) -> Optional[Dict[str, Any]]:
    if not os.path.exists(_path(simulation_id)):
        return None
    with open(_path(simulation_id), encoding="utf-8") as f:
        return json.load(f)
