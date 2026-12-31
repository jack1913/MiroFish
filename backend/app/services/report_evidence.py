"""What accounts really said, and a check that a report quotes nothing else.

The writer sees numbered statements and cites the numbers. Quotations are then
compared with the stored text, so a report cannot contain words nobody wrote.
"""

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from ..utils.locale import t

# Long enough for a post; an interview answer has to be quoted in part.
MAX_INSERTED_CHARS = 600
# Shorter passages in quotation marks are names, terms or single words.
MIN_QUOTE_CHARS = 25
MIN_QUOTE_CHARS_CJK = 10

_CITATION = re.compile(r"\s*\[((?:P|I)\d+(?:\s*[,;、，]\s*(?:P|I)\d+)*)\]")
_NUMBER = re.compile(r"[PI]\d+")
# Models often close „ with a straight mark; read alone, that mark would open a false quote.
_INLINE_QUOTE = re.compile(
    r"„([^„”“\n]+)[”“]|„([^„”“\"\n]+)\"|“([^“”\n]+)”|「([^「」\n]+)」|«([^«»\n]+)»|\"([^\"\n]+)\"")
_PERCENTAGE = re.compile(r"\d+(?:[.,]\d+)?\s?%")
_KINDS = {"CREATE_POST": "post", "QUOTE_POST": "quote", "CREATE_COMMENT": "comment"}
_REACTIONS = {
    "LIKE_POST", "DISLIKE_POST", "LIKE_COMMENT", "DISLIKE_COMMENT", "REPOST", "FOLLOW", "MUTE",
}


def _plain(text: str) -> str:
    """Letters and digits only: punctuation and spacing may differ in a quotation."""
    return re.sub(r"[\W_]+", "", text).casefold()


def _is_cjk(text: str) -> bool:
    return bool(re.search(r"[\u3400-\u9fff]", text))


def _is_passage(text: str) -> bool:
    """Whether text in quotation marks is long enough to be somebody's words."""
    return len(text) >= (MIN_QUOTE_CHARS_CJK if _is_cjk(text) else MIN_QUOTE_CHARS)


def _split_quotes(content: str) -> List[str]:
    """Writers put several quotes into one block; each needs its own source."""
    citations = list(_CITATION.finditer(content))
    # The number stands before the quote or after it.
    number_first = bool(citations) and not content[:citations[0].start()].strip() \
        and bool(_INLINE_QUOTE.search(content))
    cuts = [match.start() if number_first else match.end() for match in citations]
    quotes: List[str] = []
    for start, end in zip([0, *cuts], [*cuts, len(content)]):
        piece = content[start:end].strip()
        if not piece:
            continue
        marked = _INLINE_QUOTE.search(piece)
        numbers = set(_NUMBER.findall(" ".join(_CITATION.findall(piece))))
        if not quotes:
            quotes.append(piece)
            continue
        new_number = numbers - set(_NUMBER.findall(" ".join(_CITATION.findall(quotes[-1]))))
        has_text = bool(_CITATION.sub("", piece).strip())
        only_number_before = not _CITATION.sub("", quotes[-1]).strip()
        if new_number and (has_text or only_number_before) \
                or marked and _is_passage(next(filter(None, marked.groups()))):
            quotes.append(piece)
        else:  # the author's name, or a second number for the same quote
            quotes[-1] += f" {piece}"
    return quotes or [content]


_PROGRESS = (
    "interviews_asked", "interviewed", "checked_quotes", "unsupported_quotes", "unsupported_figures")


@dataclass
class Statement:
    number: str
    author: str
    text: str
    kind: str  # post, quote, comment, interview
    round_num: Optional[int] = None
    replies_to: Optional[str] = None
    likes: int = 0
    plain: str = field(init=False)

    def __post_init__(self) -> None:
        self.plain = _plain(self.text)

    def contains(self, passage: str) -> bool:
        """Whether every part of the passage occurs here, in the same order."""
        position = 0
        parts = [_plain(part) for part in re.split(r"\.{3}|…", passage)]
        parts = [part for part in parts if part]
        for part in parts:
            position = self.plain.find(part, position)
            if position < 0:
                return False
            position += len(part)
        return bool(parts)

    def source(self) -> str:
        if self.kind == "interview":
            return t("report.sourceInterview", author=self.author)
        return t(f"report.source_{self.kind}", author=self.author, round=self.round_num)


class ReportEvidence:
    def __init__(self, actions: List, names: Dict[int, str], document: str) -> None:
        """
        Args:
            actions: AgentAction 列表，顺序不限
            names: agent_id -> 名称，包括没有发言的账号
            document: 用户上传的文档
        """
        self._actions = sorted(actions, key=lambda action: action.timestamp)
        self.names = names
        self.document = document
        self._document_statement = Statement("", "", document, "document")
        self.interviews_asked = 0
        self.interviewed: List[int] = []  # agent_id
        self.checked_quotes = 0
        self.unsupported_quotes = 0
        self.unsupported_figures: List[str] = []
        self.statements: Dict[str, Statement] = {}
        self._interview_count = 0
        self._cite_interviews = True
        self._number_statements()

    @classmethod
    def from_simulation(cls, simulation_id: str) -> "ReportEvidence":
        from ..models.project import ProjectManager
        from .simulation_manager import SimulationManager
        from .simulation_runner import SimulationRunner

        manager = SimulationManager()
        simulation = manager.get_simulation(simulation_id)
        if simulation is None:
            raise ValueError(f"Simulation not found: {simulation_id}")
        config = manager.get_simulation_config(simulation_id) or {}
        return cls(
            SimulationRunner.get_all_actions(simulation_id),
            {agent["agent_id"]: agent["entity_name"] for agent in config.get("agent_configs", [])
             if not agent.get("excluded")},
            ProjectManager.get_extracted_text(simulation.project_id) or "",
        )

    def _number_statements(self) -> None:
        likes: Dict[tuple, int] = {}
        for action in self._actions:
            if action.action_type in ("LIKE_POST", "LIKE_COMMENT"):
                kind = "comment" if action.action_type == "LIKE_COMMENT" else "post"
                key = (action.platform, kind, action.action_args.get(f"{kind}_id"))
                likes[key] = likes.get(key, 0) + 1
        for action in self._actions:
            kind = _KINDS.get(action.action_type)
            args = action.action_args
            text = args.get("quote_content") if kind == "quote" else args.get("content")
            if not kind or not text:
                continue
            own_id = {"post": args.get("post_id"), "quote": args.get("new_post_id"),
                      "comment": args.get("comment_id")}[kind]
            liked = (action.platform, "comment" if kind == "comment" else "post", own_id)
            # Opening posts are published on both platforms.
            repeated = next((
                s for s in self.statements.values()
                if s.author == action.agent_name and s.text == text
            ), None)
            if repeated:
                repeated.likes += likes.get(liked, 0)
                continue
            number = f"P{len(self.statements) + 1}"
            self.statements[number] = Statement(
                number, action.agent_name, text, kind, action.round_num,
                {"quote": args.get("original_author_name"),
                 "comment": args.get("post_author_name")}.get(kind),
                likes.get(liked, 0),
            )

    # ----- reading -----

    def read(self, query: str = "", author: str = "", limit: int = 40) -> str:
        """Numbered statements for the writer, the best matches first to be kept."""
        found = [
            statement for statement in self.statements.values()
            if statement.kind != "interview"
            and author.strip().casefold() in statement.author.casefold()
        ]
        total = len(found)
        if total > limit:
            words = {word for word in re.findall(r"\w{3,}", query.casefold())}
            found.sort(key=lambda s: (
                -sum(word in s.text.casefold() for word in words), -s.likes))
            found = sorted(found[:limit], key=lambda s: int(s.number[1:]))
        if not found:
            return "没有找到符合条件的帖子或评论。"
        lines = [f"模拟中的帖子和评论原文（显示 {len(found)}/{total} 条）:"]
        for statement in found:
            details = [statement.author, statement.kind, f"round {statement.round_num}"]
            if statement.replies_to:
                details.append(f"to {statement.replies_to}")
            if statement.likes:
                details.append(f"{statement.likes} likes")
            lines.append(f'[{statement.number}] {", ".join(details)}: "{statement.text}"')
        return "\n".join(lines)

    def add_interview(self, author: str, answer: str) -> str:
        self._interview_count += 1
        number = f"I{self._interview_count}"
        self.statements[number] = Statement(number, author, answer, "interview")
        return number

    def statistics(self) -> Dict:
        said = [s for s in self.statements.values() if s.kind != "interview"]
        per_author: Dict[str, int] = {}
        for statement in said:
            per_author[statement.author] = per_author.get(statement.author, 0) + 1
        busiest = sorted(per_author.values(), reverse=True)[:5]
        return {
            "accounts": len(self.names),
            "speakers": len(per_author),
            "silent": [name for name in self.names.values() if name not in per_author],
            "statements": len(said),
            "reactions": sum(a.action_type in _REACTIONS for a in self._actions),
            "rounds": max((a.round_num for a in self._actions), default=0),
            "busiest_share": round(100 * sum(busiest) / len(said)) if said else 0,
            "interviewed": len({
                s.author for s in self.statements.values() if s.kind == "interview"
            }),
        }

    # ----- continuing an unfinished report -----

    def progress(self) -> Dict:
        """What the report has learned so far, beyond the discussion itself."""
        return {
            "said": self._said(),
            "interviews": [[s.author, s.text] for s in self.statements.values() if s.kind == "interview"],
            **{key: getattr(self, key) for key in _PROGRESS},
        }

    def restore(self, progress: Dict) -> None:
        """Raises ValueError if the discussion changed, because its numbers would point elsewhere."""
        if progress["said"] != self._said():
            raise ValueError(t("report.discussionChanged"))
        for author, answer in progress["interviews"]:
            self.add_interview(author, answer)
        for key in _PROGRESS:
            setattr(self, key, progress[key])

    def _said(self) -> List[List]:
        return [[s.number, s.author, s.text] for s in self.statements.values() if s.kind != "interview"]

    # ----- checking -----

    def sources(self) -> Dict[str, Dict]:
        """Every statement by its number, so that a reader can open what a report cites."""
        return {
            s.number: {
                "author": s.author, "text": s.text, "kind": s.kind, "round": s.round_num,
                "replies_to": s.replies_to, "likes": s.likes,
            } for s in self.statements.values()
        }

    def check(self, text: str, cite_interviews: bool = True) -> str:
        """Replace cited numbers with stored text and unmark words nobody wrote.

        cite_interviews: keep numbers such as I3. Only a report stores its interviews.
        """
        self._cite_interviews = cite_interviews
        paragraphs = []
        for block in re.split(r"\n{2,}", text.strip()):
            lines = block.split("\n")
            index = 0
            while index < len(lines):
                quoted = lines[index].lstrip().startswith(">")
                end = index
                while end < len(lines) and lines[end].lstrip().startswith(">") == quoted:
                    end += 1
                part = lines[index:end]
                if quoted:
                    content = " ".join(line.lstrip()[1:].strip() for line in part)
                    paragraphs.extend(self._check_blockquote(quote) for quote in _split_quotes(content))
                else:
                    paragraphs.append(self._check_prose("\n".join(part)))
                index = end
        result = "\n\n".join(part for part in paragraphs if part)
        self._check_figures(result)
        return result

    def _find(self, passage: str) -> Optional[Statement]:
        return next((s for s in self.statements.values() if s.contains(passage)), None)

    def _check_blockquote(self, content: str) -> str:
        cited = [
            self.statements.get(number)
            for group in _CITATION.findall(content) for number in _NUMBER.findall(group)
        ]
        cited = [statement for statement in cited if statement]
        content = _CITATION.sub("", content).strip()
        marked = _INLINE_QUOTE.search(content)
        passage = next(filter(None, marked.groups())) if marked else content

        self.checked_quotes += 1
        statement = None
        if _plain(passage):
            statement = next((s for s in cited if s.contains(passage)), None) or self._find(passage)
        if statement is None and cited and len(cited[0].text) <= MAX_INSERTED_CHARS:
            statement, passage = cited[0], cited[0].text
        if statement is None:
            self.unsupported_quotes += 1
            return _INLINE_QUOTE.sub(lambda m: next(filter(None, m.groups())), content)
        passage = re.sub(r"\s+", " ", passage).strip()
        number = f" [{statement.number}]" if self._citable(statement.number) else ""
        return f'> "{passage}"\n> — {statement.source()}{number}'

    def _citable(self, number: str) -> bool:
        return number in self.statements and (self._cite_interviews or number.startswith("P"))

    def _check_prose(self, text: str) -> str:
        def check(match: re.Match) -> str:
            passage = next(filter(None, match.groups()))
            if not _is_passage(passage):
                return match.group(0)
            self.checked_quotes += 1
            if self._find(passage) or self._document_statement.contains(passage):
                return match.group(0)
            self.unsupported_quotes += 1
            return passage

        def keep_posts(match: re.Match) -> str:
            numbers = [number for number in _NUMBER.findall(match.group(1)) if self._citable(number)]
            return f" [{', '.join(numbers)}]" if numbers else ""

        return _INLINE_QUOTE.sub(check, _CITATION.sub(keep_posts, text))

    def _check_figures(self, text: str) -> None:
        known = {
            figure.replace(" ", "")
            for source in [self.document, *(s.text for s in self.statements.values())]
            for figure in _PERCENTAGE.findall(source)
        }
        for figure in _PERCENTAGE.findall(text):
            figure = figure.replace(" ", "")
            if figure not in known and figure not in self.unsupported_figures:
                self.unsupported_figures.append(figure)
