"""(Addendum 3.16.28 §7) systematic geometry harness driver.

Runs the layout probe once per supported DPI scale in an isolated subprocess
(QT_SCALE_FACTOR is only readable at QApplication construction), following the
capture-tool subprocess pattern used by test_navigation_about.
"""
import os
from pathlib import Path
import subprocess
import sys
import pytest


@pytest.mark.parametrize('scale', ['1', '1.25', '1.5', '1.75', '2'])
def test_systematic_layout_probe(scale):
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, 'tests/layout_systematic_probe_316_28.py'],
        cwd=root,
        env=os.environ | {'QT_QPA_PLATFORM': 'offscreen', 'QT_SCALE_FACTOR': scale},
        capture_output=True, text=True, timeout=900,
    )
    assert result.returncode == 0, result.stdout + result.stderr
