"""Download of the Claude skill that prepares input documents."""

import io
import zipfile
from pathlib import Path

from flask import send_file

from . import skill_bp

SKILL_DIR = Path(__file__).resolve().parents[3] / "skills" / "mirofish-brief"


@skill_bp.route('/mirofish-brief.<any(skill, zip):extension>', methods=['GET'])
def download_skill(extension):
    """Return the skill as Claude expects it: a ZIP with the skill folder at its root.

    Claude Desktop opens the same archive directly when it is named ``.skill``.
    """
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(SKILL_DIR.rglob('*.md')):
            bundle.write(path, path.relative_to(SKILL_DIR.parent).as_posix())
    archive.seek(0)
    return send_file(
        archive,
        # Some browsers unpack anything they are told is a ZIP.
        mimetype='application/zip' if extension == 'zip' else 'application/octet-stream',
        as_attachment=True,
        download_name=f'mirofish-brief.{extension}',
    )
