"""不经过讨论，直接比较几种说法或价格

每个人物对每个版本单独回答一次，看不到其他版本，也看不到别人的回答。
先写理由，再作选择；数量由程序统计。
"""

import json
import os
import random
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from typing import Any, Dict, List, Optional

from ..utils.llm_client import LLMClient
from ..utils.locale import get_locale, get_strict_language_instruction, set_locale, t
from ..utils.logger import get_logger
from ..utils.token_usage import count_tokens
from .discussion_plan import people_groups, write_json
from .objection_themes import find_themes, sort_texts
from .simulation_manager import SimulationManager

logger = get_logger("mirofish.message_comparison")

MAX_VERSIONS = 4
MAX_VERSION_CHARS = 3000
DECISIONS = ("accept", "ask", "refuse", "ignore")
PARALLEL_ANSWERS = 10

# 告诉人物"同一内容有几个版本"，否则模型会把价格差异解释成产品或对手也不同
REACT_PROMPT = """\
You are {name}. This is who you are:
{persona}

You come across the message below. Its author is trying out several versions of it; you see \
only this one. Everything else, such as rivals, your budget and the moment, is the same in \
every version. If the description above names another price or other terms for the same \
offer, forget them: what this message says is what applies.

MESSAGE
{message}

React as this person would in real life. Most messages leave most people indifferent, and \
that is a normal answer. Rely on the description above; do not invent past experience. \
Return JSON with these fields, in this order:
- "reason": two or three sentences in the first person: what this means for you, and what \
speaks for or against it
- "missing": what you would have to know or see first, or "" if nothing
- "decision": "accept" (you do what the message asks or offers), "ask" (interested, but \
something must be settled first), "refuse" (you decide against it) or "ignore" (it does \
not concern you)

{language}"""


def _path(simulation_id: str) -> str:
    return os.path.join(SimulationManager.SIMULATION_DATA_DIR, simulation_id, "message_test.json")


def _check(versions: Any) -> List[str]:
    texts = [v.strip() for v in versions if isinstance(v, str) and v.strip()] if isinstance(versions, list) else []
    if (
        not isinstance(versions, list)
        or len(texts) != len(versions)
        or not 2 <= len(texts) <= MAX_VERSIONS
        or len(set(texts)) != len(texts)
        or any(len(text) > MAX_VERSION_CHARS for text in texts)
    ):
        raise ValueError(t("api.messageVersions", max=MAX_VERSIONS, chars=MAX_VERSION_CHARS))
    return texts


def _react(llm: LLMClient, person: Dict[str, Any], message: str) -> Dict[str, str]:
    answer = llm.chat_json(messages=[{"role": "user", "content": REACT_PROMPT.format(
        name=person["name"], persona=person["persona"], message=message,
        language=get_strict_language_instruction(),
    )}], max_attempts=2)
    reason, missing, decision = (answer.get(key) for key in ("reason", "missing", "decision"))
    if decision not in DECISIONS or not isinstance(reason, str) or not reason.strip():
        raise ValueError(f"Unusable answer: {str(answer)[:200]}")
    return {"reason": reason.strip(), "missing": missing.strip() if isinstance(missing, str) else "",
            "decision": decision}


def _persona(profile: Dict[str, Any]) -> str:
    return profile.get("persona") or profile["user_char"]  # Twitter 的文件只有 user_char


def run_message_test(
    simulation_id: str, versions: Any, agent_ids: Any, llm: Optional[LLMClient] = None
) -> Dict[str, Any]:
    """
    Raises:
        LookupError: 模拟不存在或人物尚未准备好
        ValueError: 版本或人物不可用
        RuntimeError: 没有得到任何回答
    """
    texts = _check(versions)
    folder = os.path.dirname(_path(simulation_id))
    manager = SimulationManager()
    # 先检查目录，因为读取状态会创建它
    config = manager.get_simulation_config(simulation_id) if os.path.isdir(folder) else None
    if config is None:
        raise LookupError(simulation_id)
    profiles = manager.get_profiles(simulation_id)
    known = {
        person["agent_id"]: {**person, "persona": _persona(profiles[person["agent_id"]])}
        for person in people_groups({"agent_configs": [
            {**agent, "excluded": False} for agent in config["agent_configs"]]})
        if person["agent_id"] < len(profiles)
    }
    if not isinstance(agent_ids, list) or not agent_ids \
            or not all(type(i) is int and i in known for i in agent_ids):
        raise ValueError(t("api.askPeople"))
    people = [known[i] for i in dict.fromkeys(agent_ids)]

    locale = get_locale()

    def react(person: Dict[str, Any], message: str) -> Dict[str, str]:
        set_locale(locale)
        return _react(llm, person, message)

    with count_tokens(folder, "comparison"):
        llm = llm or LLMClient()
        answers: List[List[Dict[str, Any]]] = [[] for _ in texts]
        failure: Optional[Exception] = None
        with ThreadPoolExecutor(max_workers=PARALLEL_ANSWERS) as pool:
            waiting = [
                (index, person, pool.submit(copy_context().run, react, person, text))
                for index, text in enumerate(texts) for person in people
            ]
            for index, person, answer in waiting:
                try:
                    reaction = answer.result()
                except Exception as error:  # 其余回答已经付费，不能因为这一个而丢弃
                    logger.warning(f"{person['name']} 没有给出可用的回答: {error}")
                    failure = error
                    continue
                answers[index].append({
                    **{key: person[key] for key in ("agent_id", "name", "stance", "type")}, **reaction})
        if not any(answers):
            raise RuntimeError(str(failure))
        themes, unsorted, themes_error = None, 0, None
        try:
            themes, unsorted = _count_objections(llm, answers)
        except Exception as error:
            logger.exception("归类反对意见失败")
            themes_error = str(error)

    result = {
        "versions": [
            {
                "text": text,
                "answers": given,
                "counts": {d: Counter(a["decision"] for a in given)[d] for d in DECISIONS},
                "failed": len(people) - len(given),
            } for text, given in zip(texts, answers)
        ],
        "themes": themes,
        "unsorted": unsorted,
        "themes_error": themes_error,
    }
    write_json(_path(simulation_id), result)
    return result


def _count_objections(llm: LLMClient, answers: List[List[Dict[str, Any]]]) -> tuple[List[Dict[str, Any]], int]:
    """[{"label", "agent_ids": 每个版本中提出它的人}]；归类时模型看不到版本。以及没有归类的回答数量"""
    mixed = [(version, answer) for version, given in enumerate(answers) for answer in given]
    random.Random(0).shuffle(mixed)
    texts = [f"{answer['reason']} {answer['missing']}".strip() for _, answer in mixed]
    labels = find_themes(llm, texts)
    themes_of = sort_texts(llm, labels, texts) if labels else {}
    return [
        {"label": label, "agent_ids": [
            sorted(answer["agent_id"] for position, (version, answer) in enumerate(mixed)
                   if version == number and index in themes_of.get(position, []))
            for number in range(len(answers))
        ]} for index, label in enumerate(labels)
    ], len(mixed) - len(themes_of) if labels else 0


def read_message_test(simulation_id: str) -> Optional[Dict[str, Any]]:
    if not os.path.exists(_path(simulation_id)):
        return None
    with open(_path(simulation_id), encoding="utf-8") as f:
        return json.load(f)
