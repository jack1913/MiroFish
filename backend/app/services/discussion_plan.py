"""讨论前由用户决定的内容，以及讨论后由程序统计的结果

- 计划：排除的账号、在某一轮发生的事件、讨论前后向所有人提出的同一个问题
- 版本：相同的人物，不同的开场帖子，用来比较几种说法
- 选择题：选项顺序因人而异，答案由程序统计，不由模型估计
"""

import csv
import json
import os
import random
import re
import shutil
from typing import Any, Dict, List, Optional

from ..utils.locale import t
from ..utils.logger import get_logger
from ..utils.token_usage import count_tokens
from .report_evidence import ReportEvidence
from .simulation_manager import SimulationManager, SimulationState, SimulationStatus

logger = get_logger("mirofish.discussion_plan")

LETTERS = "ABCDEFG"
MAX_OPTIONS = len(LETTERS) - 1  # 最后一个字母留给"不知道"
UNCLEAR = "unclear"  # 无法确定选了哪一项；None 表示选择了"不知道"
MOMENTS = ("before", "after")
MAX_PERSONA_CHARS = 5000


# ----- 选择题 -----

def option_order(options: List[str], agent_id: int) -> List[str]:
    """每个账号看到的顺序不同，但同一账号总是相同，因此前后两次可以比较"""
    return random.Random(agent_id).sample(options, len(options))


def check_options(question: Any, options: Any) -> List[str]:
    if not isinstance(question, str) or not question.strip():
        raise ValueError(t("api.planQuestionMissing"))
    if not isinstance(options, list) or not all(isinstance(option, str) for option in options):
        raise ValueError(t("api.planOptions", max=MAX_OPTIONS))
    cleaned = [option.strip() for option in options]
    if (
        not 2 <= len(cleaned) <= MAX_OPTIONS
        or not all(cleaned)
        or len({option.casefold() for option in cleaned}) != len(cleaned)
    ):
        raise ValueError(t("api.planOptions", max=MAX_OPTIONS))
    return cleaned


def choice_question(question: str, options: List[str], agent_id: int) -> str:
    listed = option_order(options, agent_id) + [t("report.pollUnsure")]
    lines = "\n".join(f"{letter}) {option}" for letter, option in zip(LETTERS, listed))
    return f"{question.strip()}\n\n{lines}\n\n{t('report.pollInstruction')}"


def read_choice(answer: Optional[str], ordered: List[str]) -> Optional[str]:
    """返回选中的选项；None 表示"不知道"，无法确定时返回 UNCLEAR"""
    first_line = (answer or "").strip().split("\n", 1)[0]
    # 字母后必须有标点或行尾，否则 "A yearly price..." 会被当作选项 A
    match = re.match(r"\W*(?:\w+\s*:\s*)?\W*([A-G])(?=\s*(?:$|[*_]*\s*[).:,;–—-]|[*_]+))", first_line)
    if match:
        index = LETTERS.index(match.group(1))
        if index < len(ordered):
            return ordered[index]
        return None if index == len(ordered) else UNCLEAR
    text = first_line.strip(" *_\"'").casefold()
    matches = [
        option for option in ordered
        if re.match(rf"{re.escape(option.casefold())}(?!\w)", text)
    ]
    # "Yes" 和 "Yes, but later" 都符合时，取较长的一个
    return max(matches, key=len) if matches else UNCLEAR


# ----- 计划 -----

def _config_path(simulation_id: str) -> str:
    return os.path.join(SimulationManager.SIMULATION_DATA_DIR, simulation_id, "simulation_config.json")


def write_json(path: str, data: Any) -> None:
    with open(f"{path}.tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(f"{path}.tmp", path)


def _load(simulation_id: str) -> tuple[SimulationState, Dict[str, Any]]:
    manager = SimulationManager()
    # 先检查目录，因为读取状态会创建它
    if not os.path.exists(_config_path(simulation_id)):
        raise LookupError(simulation_id)
    state = manager.get_simulation(simulation_id)
    config = manager.get_simulation_config(simulation_id)
    if state is None:
        raise LookupError(simulation_id)
    return state, config


def _checked_events(events: Any, people: set, config: Dict[str, Any]) -> List[Dict[str, Any]]:
    time_config = config["time_config"]
    rounds = int(time_config["total_simulation_hours"] * 60 / time_config["minutes_per_round"])
    checked = []
    for event in events:
        content = event.get("content")
        if (
            type(event.get("round")) is not int
            or not 1 <= event["round"] <= rounds
            or event.get("poster_agent_id") not in people
            or not isinstance(content, str)
            or not content.strip()
        ):
            raise ValueError(t("api.planEvent", rounds=rounds))
        checked.append({
            "round": event["round"],
            "poster_agent_id": event["poster_agent_id"],
            "content": content.strip(),
        })
    return checked


def save_plan(
    simulation_id: str,
    excluded: List[int],
    events: List[Dict[str, Any]],
    poll: Optional[Dict[str, Any]],
    prepare_prompt=lambda prompt: prompt,
    add_to_graph: bool = False,
    token_limit: Optional[int] = None,
) -> None:
    """
    保存用户的计划，覆盖之前的计划

    Raises:
        LookupError: 模拟不存在或尚未准备好
        ValueError: 计划无法执行
    """
    state, config = _load(simulation_id)
    agents = config["agent_configs"]
    everyone = {agent["agent_id"] for agent in agents}
    people = everyone - set(excluded)
    if not set(excluded) <= everyone or len(people) < 2:
        raise ValueError(t("api.planExcluded"))
    authors = {post["poster_agent_id"] for post in config["event_config"].get("initial_posts", [])}
    if authors and not authors & people:
        # 被排除的账号不发帖；没有开场帖子就没有可以讨论的内容
        raise ValueError(t("api.planFirstPosts", names=", ".join(
            agent["entity_name"] for agent in agents if agent["agent_id"] in authors)))
    checked_events = _checked_events(events, people, config)
    if token_limit is not None and (type(token_limit) is not int or token_limit < 1):
        raise ValueError(t("api.planTokenLimit"))

    if poll:
        options = check_options(poll.get("question"), poll.get("options"))
        question = poll["question"].strip()
        config["poll"] = {
            "platform": state.get_default_platform(),
            "question": question,
            "options": options,
            "prompts": [
                {
                    "agent_id": agent_id,
                    "prompt": prepare_prompt(choice_question(question, options, agent_id)),
                }
                for agent_id in sorted(people)
            ],
        }
    else:
        config.pop("poll", None)
    for agent in agents:
        agent["excluded"] = agent["agent_id"] in excluded
    config["event_config"]["scheduled_events"] = checked_events
    config["add_to_graph"] = bool(add_to_graph)
    config["token_limit"] = token_limit
    write_json(_config_path(simulation_id), config)


def change_person(simulation_id: str, agent_id: int, persona: Any, stance: Any) -> None:
    """
    讨论开始前修改人物的描述和态度；两个平台使用同一份描述

    Raises:
        LookupError: 模拟不存在或尚未准备好
        ValueError: 修改无效，或人物已经参加过讨论
    """
    from .oasis_profile_generator import STANCES, user_char

    state, config = _load(simulation_id)
    folder = os.path.dirname(_config_path(simulation_id))
    talked = any(os.path.exists(os.path.join(folder, platform, "actions.jsonl")) for platform in ("reddit", "twitter"))
    if talked or state.status != SimulationStatus.READY:
        raise ValueError(t("api.personHasTalked"))
    if len(find_versions(simulation_id)[1]) > 1:
        raise ValueError(t("api.personHasVersions"))
    agent = next((agent for agent in config["agent_configs"] if agent["agent_id"] == agent_id), None)
    if agent is None or stance not in STANCES:
        raise ValueError(t("api.askPeople"))
    if not isinstance(persona, str) or not 0 < len(persona.strip()) <= MAX_PERSONA_CHARS:
        raise ValueError(t("api.personText", max=MAX_PERSONA_CHARS))
    persona = persona.strip()

    # 只启用一个平台时，另一个平台的文件不存在
    profiles = SimulationManager().get_profiles(simulation_id, platform="reddit")
    if profiles:
        if stance != agent.get("stance") and persona == profiles[agent_id]["persona"].strip():
            # Agent 按描述行动，只改标签不会有任何作用
            raise ValueError(t("api.personStanceOnly"))
        profiles[agent_id]["persona"] = persona
        write_json(os.path.join(folder, "reddit_profiles.json"), profiles)

    path = os.path.join(folder, "twitter_profiles.csv")
    if os.path.exists(path):
        with open(path, encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            rows, columns = list(reader), reader.fieldnames
        rows[agent_id]["user_char"] = user_char(rows[agent_id]["description"], persona)
        with open(f"{path}.tmp", "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, columns)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(f"{path}.tmp", path)

    agent["stance"] = stance
    write_json(_config_path(simulation_id), config)


def needs_both_platforms(config: Dict[str, Any]) -> bool:
    """单平台脚本不会执行这些设置"""
    return bool(
        config.get("poll")
        or config.get("token_limit")
        or config.get("event_config", {}).get("scheduled_events")
        or any(agent.get("excluded") for agent in config.get("agent_configs", []))
    )


def remove_token_limit(simulation_id: str) -> None:
    """讨论因达到上限而结束后，用户决定继续"""
    _, config = _load(simulation_id)
    config["token_limit"] = None
    write_json(_config_path(simulation_id), config)


def poll_results(simulation_id: str) -> Optional[Dict[str, Any]]:
    """讨论前后的答案数量，以及改变了选择的人；没有提问或尚未回答时返回 None"""
    config = SimulationManager().get_simulation_config(simulation_id) or {}
    poll = config.get("poll")
    if not poll:
        return None
    answers: Dict[str, Dict[str, Optional[str]]] = {}
    for moment in MOMENTS:
        path = os.path.join(os.path.dirname(_config_path(simulation_id)), f"poll_{moment}.json")
        if not os.path.exists(path):
            return None
        with open(path, encoding="utf-8") as f:
            answers[moment] = json.load(f)

    choices = {
        moment: {
            int(agent_id): read_choice(answer, option_order(poll["options"], int(agent_id)))
            for agent_id, answer in answers[moment].items()
        }
        for moment in MOMENTS
    }

    def counts(choice: Optional[str]) -> Dict[str, int]:
        return {moment: list(choices[moment].values()).count(choice) for moment in MOMENTS}

    names = {agent["agent_id"]: agent["entity_name"] for agent in config["agent_configs"]}
    changes = []
    for agent_id, before in choices["before"].items():
        after = choices["after"].get(agent_id, UNCLEAR)
        if before != after and UNCLEAR not in (before, after):
            changes.append({
                "name": names[agent_id],
                "before": before or t("report.pollUnsure"),
                "after": after or t("report.pollUnsure"),
                "reason": answers["after"][str(agent_id)],
            })
    return {
        "question": poll["question"],
        "options": [{"option": option, **counts(option)} for option in poll["options"]],
        "unsure": counts(None),
        "unclear": counts(UNCLEAR),
        "changes": changes,
    }


# ----- 版本 -----

def create_variant(simulation_id: str, name: str, posts: List[str]) -> SimulationState:
    """复制准备好的人物和设置，只替换开场帖子的内容；不复制任何讨论结果

    内容不变的副本用来重复同一次讨论，看出偶然因素的影响。
    """
    source, config = _load(simulation_id)
    initial_posts = config["event_config"]["initial_posts"]
    if not isinstance(name, str) or not name.strip():
        raise ValueError(t("api.variantName"))
    if (
        not isinstance(posts, list)
        or len(posts) != len(initial_posts)
        or not all(isinstance(post, str) and post.strip() for post in posts)
    ):
        raise ValueError(t("api.variantPosts"))
    posts = [post.strip() for post in posts]

    manager = SimulationManager()
    state = manager.create_simulation(
        source.project_id, source.graph_id, source.enable_twitter, source.enable_reddit
    )
    for field in ("entities_count", "profiles_count", "entity_types", "profiles_generated",
                  "config_generated", "config_reasoning"):
        setattr(state, field, getattr(source, field))
    folder = os.path.dirname(_config_path(simulation_id))
    copy = os.path.dirname(_config_path(state.simulation_id))
    for filename in ("reddit_profiles.json", "twitter_profiles.csv"):
        if os.path.exists(os.path.join(folder, filename)):
            shutil.copy2(os.path.join(folder, filename), copy)
    config["simulation_id"] = state.simulation_id
    for post, content in zip(initial_posts, posts):
        post["content"] = content
    write_json(_config_path(state.simulation_id), config)
    state.variant_of = source.variant_of or simulation_id
    state.variant_name = name.strip()
    state.status = SimulationStatus.READY
    manager._save_simulation_state(state)
    return state


def find_versions(simulation_id: str) -> tuple[str, List[SimulationState]]:
    """原始版本的编号，以及所有版本：原始版本在前，其余按创建时间排列"""
    manager = SimulationManager()
    # 先检查目录，因为读取状态会创建它
    if not os.path.isdir(os.path.dirname(_config_path(simulation_id))):
        raise LookupError(simulation_id)
    state = manager.get_simulation(simulation_id)
    if state is None:
        raise LookupError(simulation_id)
    root = state.variant_of or simulation_id
    return root, sorted(
        (s for s in manager.list_simulations(state.project_id)
         if s.simulation_id == root or s.variant_of == root),
        key=lambda s: (s.simulation_id != root, s.created_at),
    )


def people_groups(config: Dict[str, Any]) -> List[Dict[str, Any]]:
    """参加者及其态度和类型，用来按群体查看结果"""
    return [
        {"agent_id": agent["agent_id"], "name": agent["entity_name"],
         "stance": agent.get("stance"), "type": agent.get("entity_type")}
        for agent in config.get("agent_configs", []) if not agent.get("excluded")
    ]


def compare_versions(simulation_id: str) -> List[Dict[str, Any]]:
    """每个版本的帖子和统计；尚未讨论的版本没有统计"""
    from .report_agent import ReportManager

    manager = SimulationManager()
    _, versions = find_versions(simulation_id)
    result = []
    for version in versions:
        config = manager.get_simulation_config(version.simulation_id) or {}
        evidence = ReportEvidence.from_simulation(version.simulation_id)
        report = ReportManager.get_report_by_simulation(version.simulation_id)
        result.append({
            "simulation_id": version.simulation_id,
            "name": version.variant_name,
            "status": version.status.value,
            "posts": [post["content"] for post in config.get("event_config", {}).get("initial_posts", [])],
            "statistics": evidence.statistics() if evidence.statements else None,
            "poll": poll_results(version.simulation_id),
            "report_id": report.report_id if report else None,
            "people": people_groups(config),
        })
    return result


# ----- 调查 -----

def discussion_started_at(simulation_id: str) -> Optional[str]:
    """用来发现较长的工作进行期间讨论被重新开始：那时的结果属于旧的讨论"""
    from .simulation_runner import SimulationRunner

    state = SimulationRunner.get_run_state(simulation_id)
    return state.started_at if state else None


def _survey_path(simulation_id: str) -> str:
    return os.path.join(os.path.dirname(_config_path(simulation_id)), "survey.json")


def read_survey(simulation_id: str) -> Optional[Dict[str, Any]]:
    """最近一次调查的问题和回答"""
    if not os.path.exists(_survey_path(simulation_id)):
        return None
    with open(_survey_path(simulation_id), encoding="utf-8") as f:
        return json.load(f)


def ask_people(
    simulation_id: str,
    question: Any,
    options: List[str],
    agent_ids: List[int],
    prepare_prompt=lambda prompt: prompt,
    group_answers: bool = False,
    keep: bool = False,
) -> Dict[str, Any]:
    """讨论结束后向账号提问；有选项时统计答案。每个人只在一个平台上回答一次

    group_answers: 没有选项时，由模型把回答归入主题，再由程序统计人数
    keep: 保存为最近一次调查，刷新页面后仍可查看
    """
    from .simulation_runner import SimulationRunner

    state, config = _load(simulation_id)
    names = {
        agent["agent_id"]: agent["entity_name"]
        for agent in config["agent_configs"] if not agent.get("excluded")
    }
    if not agent_ids or not all(type(i) is int and i in names for i in agent_ids):
        raise ValueError(t("api.askPeople"))
    if options:
        options = check_options(question, options)
    elif not isinstance(question, str) or not question.strip():
        raise ValueError(t("api.planQuestionMissing"))
    started_at = discussion_started_at(simulation_id)
    platform = state.get_default_platform()
    response = SimulationRunner.interview_agents_batch(
        simulation_id=simulation_id,
        interviews=[{
            "agent_id": agent_id,
            "prompt": prepare_prompt(
                choice_question(question, options, agent_id) if options else question.strip()
            ),
        } for agent_id in agent_ids],
        platform=platform,
        timeout=max(180.0, 5.0 * len(agent_ids)),
    )
    if not response["success"]:
        raise RuntimeError(response["error"])
    replies = response["result"]["results"]
    answers = []
    for agent_id in agent_ids:
        text = (replies.get(f"{platform}_{agent_id}") or {}).get("response")
        choice = read_choice(text, option_order(options, agent_id)) if options else UNCLEAR
        answers.append({"agent_id": agent_id, "name": names[agent_id], "text": text, "choice": choice})
    counts = None
    if options:
        chosen = [answer["choice"] for answer in answers]
        counts = {
            "options": [{"option": option, "count": chosen.count(option)} for option in options],
            "unsure": chosen.count(None),
            "unclear": chosen.count(UNCLEAR),
        }
    for answer in answers:
        if answer["choice"] is None:
            answer["choice"] = t("report.pollUnsure")
        elif answer["choice"] == UNCLEAR:
            answer["choice"] = None
    themes = themes_error = None
    if group_answers and not options:
        from .objection_themes import group_texts
        
        with count_tokens(os.path.dirname(_config_path(simulation_id)), "questions"):
            try:
                themes = group_texts(question, {a["agent_id"]: a["text"] for a in answers if a["text"]})
            except Exception as error:  # 回答已经付费，不能因为归类失败而丢弃
                logger.exception("归类回答失败")
                themes_error = str(error)
    result = {
        "question": question.strip(), "options": options, "unsure": t("report.pollUnsure"),
        "answers": answers, "counts": counts, "themes": themes, "themes_error": themes_error,
    }
    if keep and discussion_started_at(simulation_id) == started_at:
        write_json(_survey_path(simulation_id), result)
    return result
