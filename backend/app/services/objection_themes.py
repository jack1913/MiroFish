"""哪些反对意见在哪个版本中出现，由几个人提出

模型只做两件事：列出主题，再把每条发言归入主题。它看不到发言者和版本，
因此不会偏向某个版本；人数由程序统计。
"""

import hashlib
import json
import os
import random
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from typing import Any, Dict, List, Optional

from ..utils.llm_client import LLMClient
from ..utils.locale import get_language_instruction, t
from ..utils.logger import get_logger
from ..utils.token_usage import count_tokens
from .discussion_plan import find_versions, write_json
from .report_evidence import ReportEvidence, Statement
from .simulation_manager import SimulationManager

logger = get_logger("mirofish.objection_themes")

MAX_THEMES = 8
MAX_STATEMENT_CHARS = 600
# 用来找出主题的发言数量；归类时会用到全部发言
THEME_SAMPLE = 200
BATCH_SIZE = 40
PARALLEL_BATCHES = 4

ANSWERS_PROMPT = """\
Below are answers of different people to one question. List the different points they make. \
Merge points that mean the same. At most {max} themes, the most frequent first.

Each label is a short phrase that a reader understands without the answers, such as \
"Too expensive for a small salon".

Return JSON: {{"themes": [{{"label": "..."}}]}}

{language}

QUESTION
{question}

ANSWERS
{statements}"""

SORT_ANSWERS_PROMPT = """\
Sort each answer by the points its author makes. Use only the themes in the list. \
An answer can have several themes, or none.

THEMES
{themes}

ANSWERS
{statements}

Return JSON with every answer number and the numbers of its themes, or an empty list: \
{{"statements": {{"1": [2], "2": []}}}}"""

THEMES_PROMPT = """\
Below are posts and comments from a discussion. List the different objections in them: \
reasons against, doubts, complaints and conditions. Merge objections that mean the same. \
At most {max} themes, the most frequent first. Leave out praise and neutral remarks. \
If nobody objects, return an empty list.

Each label is a short phrase that a reader understands without the posts, such as \
"Too expensive for a small salon".

Return JSON: {{"themes": [{{"label": "..."}}]}}

{language}

POSTS
{statements}"""

SORT_PROMPT = """\
Sort each statement by the objections its author raises. Use only the themes in the list. \
Give a theme only if the author holds the objection: not if they answer it, reject it or \
report that someone else has it. Most statements have no theme or one.

THEMES
{themes}

STATEMENTS
{statements}

Return JSON with every statement number and the numbers of its themes, or an empty list: \
{{"statements": {{"1": [2], "2": []}}}}"""


def _themes_path(root: str) -> str:
    return os.path.join(SimulationManager.SIMULATION_DATA_DIR, root, "objection_themes.json")


def reactions(simulation_id: str) -> List[Statement]:
    """讨论中的发言，不包括用户自己写的开场帖子和事件"""
    config = SimulationManager().get_simulation_config(simulation_id) or {}
    events = config.get("event_config", {})
    written = {
        post["content"].strip()
        for post in events.get("initial_posts", []) + events.get("scheduled_events", [])
    }
    return [
        statement for statement in ReportEvidence.from_simulation(simulation_id).statements.values()
        if statement.text.strip() not in written
    ]


def _signature(said: Dict[str, List[Statement]]) -> str:
    texts = {version: [s.text for s in statements] for version, statements in said.items()}
    return hashlib.sha256(json.dumps(texts, sort_keys=True).encode()).hexdigest()


def _numbered(texts: List[str]) -> str:
    return "\n".join(
        f"{number}: {' '.join(text.split())[:MAX_STATEMENT_CHARS]}"
        for number, text in enumerate(texts, 1)
    )


def find_themes(llm: LLMClient, texts: List[str], prompt: str = THEMES_PROMPT, **values: str) -> List[str]:
    found = llm.chat_json(messages=[{"role": "user", "content": prompt.format(
        max=MAX_THEMES, language=get_language_instruction(),
        statements=_numbered(texts[:THEME_SAMPLE]), **values,
    )}], max_attempts=2).get("themes")
    labels = [theme.get("label") for theme in found if isinstance(theme, dict)] if isinstance(found, list) else None
    if labels is None or not all(isinstance(label, str) and label.strip() for label in labels):
        raise RuntimeError("The model did not return a list of themes")
    return [label.strip() for label in labels[:MAX_THEMES]]


def _sort_batch(llm: LLMClient, labels: List[str], batch: List[str], prompt: str) -> List[Optional[List[int]]]:
    """每条发言的主题编号（从 0 开始）；没有可用的回答时为 None"""
    answer = llm.chat_json(messages=[{"role": "user", "content": prompt.format(
        themes="\n".join(f"{number}. {label}" for number, label in enumerate(labels, 1)),
        statements=_numbered(batch),
    )}], max_attempts=2).get("statements")
    result: List[Optional[List[int]]] = []
    for number in range(1, len(batch) + 1):
        themes = answer.get(str(number)) if isinstance(answer, dict) else None
        valid = isinstance(themes, list) and all(
            type(theme) is int and 1 <= theme <= len(labels) for theme in themes
        )
        result.append([theme - 1 for theme in set(themes)] if valid else None)
    return result


def sort_texts(
    llm: LLMClient, labels: List[str], statements: List[str], prompt: str = SORT_PROMPT
) -> Dict[int, List[int]]:
    """发言在列表中的位置 -> 主题；漏掉的发言会再问一次"""
    sorted_: Dict[int, List[int]] = {}
    failure: Optional[Exception] = None
    for _ in range(2):
        left = [index for index in range(len(statements)) if index not in sorted_]
        batches = [left[start:start + BATCH_SIZE] for start in range(0, len(left), BATCH_SIZE)]
        with ThreadPoolExecutor(max_workers=PARALLEL_BATCHES) as pool:
            answers = [
                pool.submit(copy_context().run, _sort_batch, llm, labels, [statements[i] for i in batch], prompt)
                for batch in batches
            ]
            for batch, answer in zip(batches, answers):
                try:
                    themes_of = answer.result()
                except Exception as error:  # 其余批次已经付费，不能因为这一批而丢弃
                    logger.exception("归类一批发言失败")
                    failure = error
                    continue
                sorted_.update({i: themes for i, themes in zip(batch, themes_of) if themes is not None})
    if failure and not sorted_:
        raise failure
    return sorted_


def count_themes(simulation_id: str, llm: Optional[LLMClient] = None) -> Dict[str, Any]:
    """
    统计所有版本中的反对意见并保存结果

    Raises:
        LookupError: 模拟不存在
        ValueError: 还没有可以统计的发言
    """
    root, versions = find_versions(simulation_id)
    said = {version.simulation_id: reactions(version.simulation_id) for version in versions}
    said = {version: statements for version, statements in said.items() if statements}
    if not said:
        raise ValueError(t("api.themesNothingSaid"))

    mixed = [(version, statement) for version, statements in said.items() for statement in statements]
    random.Random(0).shuffle(mixed)
    statements = [statement.text for _, statement in mixed]
    with count_tokens(os.path.join(SimulationManager.SIMULATION_DATA_DIR, root), "comparison"):
        llm = llm or LLMClient()
        labels = find_themes(llm, statements)
        themes_of = sort_texts(llm, labels, statements) if labels else {}

    themes = []
    for index, label in enumerate(labels):
        raised: Dict[str, List[Statement]] = {version: [] for version in said}
        for position, (version, statement) in enumerate(mixed):
            if index in themes_of.get(position, []):
                raised[version].append(statement)
        themes.append({"label": label, "versions": {
            version: {
                "people": len({s.author for s in found}),
                "statements": [
                    {"number": s.number, "name": s.author, "text": s.text}
                    for s in sorted(found, key=lambda s: int(s.number[1:]))
                ],
            } for version, found in raised.items()
        }})
    result = {
        "signature": _signature(said),
        "themes": themes,
        "speakers": {version: sorted({s.author for s in found}) for version, found in said.items()},
        "unsorted": len(mixed) - len(themes_of) if labels else 0,
    }
    write_json(_themes_path(root), result)
    return _public(result, outdated=False)


def group_texts(question: str, texts: Dict[int, str], llm: Optional[LLMClient] = None) -> Dict[str, Any]:
    """把同一个问题的回答归入主题: {"themes": [{"label", "agent_ids"}], "unsorted": 0}"""
    agent_ids = list(texts)
    answers = list(texts.values())
    if not answers:
        return {"themes": [], "unsorted": 0}
    llm = llm or LLMClient()
    labels = find_themes(llm, answers, ANSWERS_PROMPT, question=question)
    themes_of = sort_texts(llm, labels, answers, SORT_ANSWERS_PROMPT) if labels else {}
    return {
        "themes": [
            {"label": label, "agent_ids": [agent_ids[i] for i in sorted(themes_of) if index in themes_of[i]]}
            for index, label in enumerate(labels)
        ],
        "unsorted": len(answers) - len(themes_of) if labels else 0,
    }


def _public(result: Dict[str, Any], outdated: bool) -> Dict[str, Any]:
    return {**{key: value for key, value in result.items() if key != "signature"}, "outdated": outdated}


def read_themes(simulation_id: str) -> Optional[Dict[str, Any]]:
    """上一次的统计；outdated 表示此后有版本重新讨论过，或增加了新的讨论"""
    root, versions = find_versions(simulation_id)
    if not os.path.exists(_themes_path(root)):
        return None
    with open(_themes_path(root), encoding="utf-8") as f:
        result = json.load(f)
    if any(isinstance(names, int) for names in result["speakers"].values()):
        return None  # 较早的版本只保存人数，无法按群体查看
    said = {version.simulation_id: reactions(version.simulation_id) for version in versions}
    current = _signature({version: statements for version, statements in said.items() if statements})
    return _public(result, outdated=current != result["signature"])
