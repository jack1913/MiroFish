"""Download of the Claude skill that prepares input documents."""

import io
import zipfile
from pathlib import Path

from flask import send_file

from . import skill_bp

SKILL_DIR = Path(__file__).resolve().parents[3] / "skills" / "mirofish-brief"


@skill_bp.route('/mirofish-brief.zip', methods=['GET'])
def download_skill():
    """Return the skill as Claude expects it: a ZIP with the skill folder at its root."""
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(SKILL_DIR.rglob('*.md')):
            bundle.write(path, path.relative_to(SKILL_DIR.parent).as_posix())
    archive.seek(0)
    return send_file(
        archive,
        mimetype='application/zip',
        as_attachment=True,
        download_name='mirofish-brief.zip',
    )
