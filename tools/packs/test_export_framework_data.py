import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import export_framework_data as efd
import pack_doc


def test_standing_line_pluralises_and_omits_suffix_when_reviewed():
    data = {
        "frameworks": [
            {"label": "A", "status": "evaluated", "unreviewed_rows": 0},
            {"label": "B", "status": "evaluated", "unreviewed_rows": 1},
            {"label": "C", "status": "preview", "unreviewed_rows": 3},
        ]
    }
    line = efd.standing_line(data)
    assert f"A, B (1 row: {pack_doc.UNREVIEWED})" in line
    assert f"C (3 rows: {pack_doc.UNREVIEWED})" in line
    assert "A (" not in line
