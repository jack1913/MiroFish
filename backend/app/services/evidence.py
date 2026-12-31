"""真实客户说过的话：把每一段交给一个人物，使其习惯和理由有真实依据"""

import re
from typing import Any, Dict, List, Optional

from ..utils.llm_client import LLMClient
from ..utils.locale import t

MAX_EXCERPTS = 60
MAX_EXCERPT_CHARS = 1500
MAX_SUMMARY_CHARS = 300

ASSIGN_PROMPT = """\
Real people said the excerpts below. Invented people will take part in a simulated \
discussion. Give each excerpt to the one invented person whose situation fits it best, so \
that this person can be based on real words.

- Compare the situation: role, size of the business, what they use, what went wrong.
- Give an excerpt to nobody if no person fits. Do not force it.
- Never give an excerpt to a company, medium or institution unless it speaks for one.

PEOPLE
{people}

EXCERPTS
{excerpts}

Return JSON with every excerpt number and the number of its person, or null: \
{{"excerpts": {{"1": 4, "2": null}}}}"""


def split_excerpts(text: str) -> List[str]:
    """每段之间空一行"""
    excerpts = [" ".join(part.split()) for part in re.split(r"\n\s*\n", text or "")]
    excerpts = [excerpt for excerpt in excerpts if excerpt]
    if len(excerpts) > MAX_EXCERPTS or any(len(excerpt) > MAX_EXCERPT_CHARS for excerpt in excerpts):
        raise ValueError(t("api.evidenceTooLong", count=MAX_EXCERPTS, chars=MAX_EXCERPT_CHARS))
    return excerpts


def assign_excerpts(entities: List[Any], excerpts: List[str], llm: Optional[LLMClient] = None) -> Dict[int, List[str]]:
    """
    人物的序号 -> 属于他的段落

    每段只给一个人：如果同一个人的话变成几个账号的观点，看起来就像几个人意见一致。
    """
    if not excerpts:
        return {}
    answer = (llm or LLMClient()).chat_json(messages=[{"role": "user", "content": ASSIGN_PROMPT.format(
        people="\n".join(
            f"{number}. {entity.name} ({entity.get_entity_type() or 'Entity'}): "
            f"{' '.join((entity.summary or '').split())[:MAX_SUMMARY_CHARS]}"
            for number, entity in enumerate(entities, 1)
        ),
        excerpts="\n".join(f"{number}: {excerpt}" for number, excerpt in enumerate(excerpts, 1)),
    )}], max_attempts=2).get("excerpts")
    if not isinstance(answer, dict):
        raise RuntimeError("The model did not assign the excerpts")
    assigned: Dict[int, List[str]] = {}
    for number, excerpt in enumerate(excerpts, 1):
        person = answer.get(str(number))
        if type(person) is int and 1 <= person <= len(entities):
            assigned.setdefault(person - 1, []).append(excerpt)
    return assigned


def evidence_prompt(excerpts: List[str]) -> str:
    if not excerpts:
        return ""
    quoted = "\n".join(f"- {excerpt}" for excerpt in excerpts)
    return f"""

A real person in this position said the following. Base the habits, costs, reasons, doubts \
and way of speaking on it. Do not contradict it and do not soften it. Where it is silent, \
stay close to it instead of inventing dramatic details. Do not copy names from it.
{quoted}"""
