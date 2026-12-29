import io
import re
import zipfile

import pytest

from app import create_app
from app.api.skill import SKILL_DIR


@pytest.mark.parametrize("extension", ["skill", "zip"])
def test_download_is_an_archive_claude_accepts(extension):
    response = create_app().test_client().get(f"/api/skill/mirofish-brief.{extension}")

    assert response.status_code == 200
    assert f"mirofish-brief.{extension}" in response.headers["Content-Disposition"]
    with zipfile.ZipFile(io.BytesIO(response.data)) as bundle:
        names = bundle.namelist()
        text = bundle.read("mirofish-brief/SKILL.md").decode()
    # One folder at the root, named like the skill.
    assert {name.split("/")[0] for name in names} == {"mirofish-brief"}

    name, description = re.match(
        r"---\nname: (.+)\ndescription: (.+)\n---\n", text
    ).groups()
    assert name == SKILL_DIR.name
    assert len(description) <= 1024
    assert not set("<>") & set(description)
    for reference in re.findall(r"`(references/[^`]+)`", text):
        assert f"mirofish-brief/{reference}" in names


def test_example_paragraphs_fit_one_extraction_chunk():
    for path in (SKILL_DIR / "references").glob("example-*.md"):
        document = re.search(r"```markdown\n(.*?)```", path.read_text("utf-8"), re.S)[1]
        assert max(map(len, document.split("\n\n"))) <= 450
