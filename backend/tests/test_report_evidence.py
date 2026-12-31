import pytest

from app.services.report_evidence import ReportEvidence
from app.services.simulation_runner import AgentAction


def _action(name, kind, args, *, round_num=1, platform="reddit", agent_id=0, second=0):
    return AgentAction(
        round_num=round_num, timestamp=f"2027-03-01T10:00:{second:02d}", platform=platform,
        agent_id=agent_id, agent_name=name, action_type=kind, action_args=args)


ACTIONS = [
    _action("Anna Nowak", "CREATE_POST", {"content": "Is 49 zloty a month worth it?", "post_id": 1},
            round_num=0, second=1),
    _action("Ewa Lis", "CREATE_COMMENT", {
        "content": "Not for me. I rent one chair, and January is empty.", "comment_id": 5,
        "post_id": 1, "post_content": "Is 49 zloty a month worth it?",
        "post_author_name": "Anna Nowak"}, agent_id=1, second=2),
    _action("Piotr Maj", "QUOTE_POST", {
        "quoted_id": 1, "new_post_id": 9, "quote_content": "Ask for a yearly price first.",
        "original_content": "Is 49 zloty a month worth it?", "original_author_name": "Anna Nowak",
    }, platform="twitter", agent_id=2, round_num=2, second=3),
    _action("Piotr Maj", "LIKE_COMMENT", {"comment_id": 5}, agent_id=2, second=4),
    _action("Marta Z", "DO_NOTHING", {}, agent_id=3, second=5),
]
NAMES = {0: "Anna Nowak", 1: "Ewa Lis", 2: "Piotr Maj", 3: "Marta Z"}


def _evidence(document="The new price is 49 zloty. Terminarz Plus costs 29% less."):
    # The simulation log is read newest first.
    return ReportEvidence(list(reversed(ACTIONS)), NAMES, document)


def test_statements_are_numbered_in_the_order_they_were_made():
    text = _evidence().read()

    assert text.index("[P1] Anna Nowak") < text.index("[P2] Ewa Lis") < text.index("[P3] Piotr Maj")
    assert '"Not for me. I rent one chair, and January is empty."' in text
    assert "LIKE" not in text


def test_a_statement_shows_what_it_answers_and_how_it_was_received():
    line = next(line for line in _evidence().read().splitlines() if line.startswith("[P2]"))

    assert "Anna Nowak" in line and "1" in line.split('"')[0]


def test_a_limited_reading_prefers_matches_and_says_what_is_missing():
    text = _evidence().read(query="yearly price", limit=1)

    assert "[P3]" in text and "[P1]" not in text
    assert "1/3" in text


def test_reading_one_author():
    text = _evidence().read(author="ewa lis")

    assert "[P2]" in text and "[P1]" not in text


def test_a_cited_statement_is_printed_with_its_author():
    text = _evidence().check("She is clear about it.\n\n> [P2]\n\nThat is all.")

    assert '> "Not for me. I rent one chair, and January is empty."' in text
    assert text.splitlines()[3].endswith("[P2]") and "Ewa Lis" in text
    assert text.endswith("That is all.")


def test_an_exact_part_of_a_statement_may_be_quoted():
    text = _evidence().check('> "I rent one chair, and January is empty" [P2]')

    assert '> "I rent one chair, and January is empty"' in text
    assert "Not for me" not in text


def test_a_correct_quote_without_a_number_gets_its_author():
    text = _evidence().check('> "Ask for a yearly price first."')

    assert "Piotr Maj" in text


def test_a_reworded_quote_is_replaced_by_the_real_words():
    text = _evidence().check('> "I will never pay, my January is dead" [P2]')

    assert "never pay" not in text
    assert '> "Not for me. I rent one chair, and January is empty."' in text


def test_an_invented_quote_loses_its_quotation_form():
    evidence = _evidence()
    text = evidence.check('> "Every salon in Radom is leaving Kwitek this week." [P77]')

    assert not text.startswith(">") and '"' not in text and "P77" not in text
    assert "Every salon in Radom is leaving" in text
    assert evidence.unsupported_quotes == 1


def test_an_invented_quote_inside_a_sentence_loses_its_marks():
    evidence = _evidence()
    text = evidence.check(
        'Ewa said "January is empty" but also “everyone I know is going back to paper now”.')

    assert '"January is empty"' in text
    assert "“" not in text and "going back to paper now" in text
    assert evidence.unsupported_quotes == 1


def test_words_of_the_document_are_not_presented_as_a_voice():
    text = _evidence("Anna Nowak would accept 49 zloty if reminders worked on Sundays.").check(
        '> "Anna Nowak would accept 49 zloty if reminders worked on Sundays."')

    assert not text.startswith(">")


def test_polish_and_chinese_quotes_are_checked_too():
    evidence = _evidence()
    polish = evidence.check("Ewa mówi: „nikt już nie chce płacić za tę aplikację”.")
    chinese = evidence.check("她说：“所有的沙龙都在离开这个应用程序了”。")

    assert "„" not in polish and "“" not in chinese
    assert evidence.unsupported_quotes == 2


def test_interview_answers_can_be_quoted_in_part():
    evidence = _evidence()
    number = evidence.add_interview("Anna Nowak", "A long answer. I would stay for a trial. And more.")
    text = evidence.check(f'> "I would stay for a trial" [{number}]')

    assert '"I would stay for a trial"' in text and "Anna Nowak" in text


def test_a_long_answer_is_not_printed_whole_when_the_quote_is_wrong():
    evidence = _evidence()
    number = evidence.add_interview("Anna Nowak", "One sentence. " * 60)
    text = evidence.check(f'> "Something she never said at all" [{number}]')

    assert "One sentence" not in text and not text.startswith(">")


def test_percentages_without_a_source_are_listed():
    evidence = _evidence()
    evidence.check("About 68% will leave, and the rival is 29% cheaper.")

    assert evidence.unsupported_figures == ["68%"]


def test_statistics_count_people_once_across_platforms():
    stats = _evidence().statistics()

    assert (stats["accounts"], stats["speakers"], stats["statements"]) == (4, 3, 3)
    assert stats["silent"] == ["Marta Z"]
    assert stats["reactions"] == 1


def test_the_same_opening_post_on_both_platforms_is_one_statement():
    text = {"content": "The price is 49 now.", "post_id": 1}
    evidence = ReportEvidence([
        _action("Anna Nowak", "CREATE_POST", text, platform="twitter", round_num=0, second=1),
        _action("Anna Nowak", "CREATE_POST", text, platform="reddit", round_num=0, second=2),
        _action("Ewa Lis", "LIKE_POST", {"post_id": 1}, platform="twitter", second=3),
        _action("Ewa Lis", "LIKE_POST", {"post_id": 1}, platform="reddit", second=4),
    ], NAMES, "")

    assert list(evidence.statements) == ["P1"]
    assert evidence.statements["P1"].likes == 2


def test_references_in_a_sentence_stay_only_when_they_exist():
    text = _evidence().check("She doubts it [P1, P2]. He agrees [P3][P88]. Others [P77, P78] too.")

    assert text == "She doubts it [P1, P2]. He agrees [P3]. Others too."


def test_a_block_quote_may_cite_several_statements():
    text = _evidence().check('> "Ask for a yearly price first." [P1, P3]')

    assert text == '> "Ask for a yearly price first."\n> — ' + _evidence().statements["P3"].source() + " [P3]"


def test_a_report_can_cite_an_interview_but_an_answer_in_the_chat_cannot():
    evidence = _evidence()
    evidence.add_interview("Ewa Lis", "I would leave in January.")

    assert "[I1]" in evidence.check("She would leave [I1].")
    assert evidence.check("She would leave [I1].", cite_interviews=False) == "She would leave."
    assert "[I1]" not in evidence.check("> [I1]", cite_interviews=False)
    assert evidence.sources()["I1"]["text"] == "I would leave in January."
    assert evidence.sources()["P2"]["replies_to"] == "Anna Nowak"


@pytest.mark.parametrize("block", [
    '> "Is 49 zloty a month worth it?" [P1]\n> "I rent one chair, and January is empty" [P2]',
    '> "Is 49 zloty a month worth it?" [P1]\n>\n> "I rent one chair,\n> and January is empty" [P2]',
    '> "Is 49 zloty a month worth it?" [P1]\n>\n> "I rent one chair, and January is empty"',
    '> [P1] "Is 49 zloty a month worth it?"\n> [P2] "I rent one chair, and January is empty"',
    "> [P1]\n> [P2]",
])
def test_two_quotes_in_one_block_are_both_kept(block):
    evidence = _evidence()
    text = evidence.check(block)

    assert text.count("\n> — ") == 2 and evidence.checked_quotes == 2
    assert "Is 49 zloty a month worth it?" in text and "January is empty" in text


@pytest.mark.parametrize("block", [
    '> "I rent one chair, and January is empty" [P2]\n> — Ewa Lis',
    '> "I rent one chair, and January is empty"\n> — Ewa Lis [P2]',
    '> "I rent one chair, and January is empty" [P2]\n> — Ewa Lis [P2]',
    '> "I rent one chair, and January is empty" [P2] [P3]',
])
def test_one_quote_with_its_author_stays_one_quote(block):
    assert _evidence().check(block).count("\n> — ") == 1
