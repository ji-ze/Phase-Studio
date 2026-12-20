"""Regression: no Jana Wizard text is cropped, before AND after the
deferred .inflip input-summary population, at 100/125/150% scale.

Root cause guarded here: the Wizard pins its page stack to the current
page's height; text filled in one event-loop turn later (two-line cell,
reflection counts, composition, "From .inflip" notes) can make a page
taller than the pinned height, so Qt squeezes compressible labels below
their own minimum and crops the glyphs. Each scale runs in its own child
process (QT_SCALE_FACTOR must be set before Qt starts). The 2.0.8 port
targets the single processing page (page2): the workflow tiles and the
Map Feedback page are gone and the Wizard opens directly on page2.

Plain Python test (no pytest dependency); run with
`python tests/test_wizard_text_clipping.py`.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCALES = ("1", "1.25", "1.5")
DESCENDERS = "Typography check: pgyjq — Qypgj"


def write_inflip(directory: Path) -> Path:
    """A Jana2020-style .inflip shaped like a real job (monoclinic P21/n cell,
    explicit symmetry, composition with H, embedded amplitude block)."""
    lines = [
        "title clipping_fixture_Superflip",
        "perform CF",
        "outputfile \"clipping_fixture_Superflip.m81\" \"clipping_fixture_Superflip.m80\"",
        "outputformat jana",
        "dimension 3",
        "cell 24.3524 35.5608 26.0322 90.00 91.02 90.00",
        "spacegroup P21/n",
        "centro yes",
        "centers", "0 0 0", "endcenters",
        "symmetry", "x1 x2 x3", "-x1+1/2 x2+1/2 -x3+1/2", "-x1 -x2 -x3", "x1+1/2 -x2+1/2 x3+1/2", "endsymmetry",
        "composition Ag124 S88 B768 H704 O40",
        "dataformat amplitude",
        "fbegin",
    ]
    for h in range(1, 9):
        for k in range(0, 9):
            for l in range(0, 6):
                lines.append(f"{h} {k} {l} {10.0 + h + k + l:.2f} 1.00")
    lines.append("endf")
    path = directory / "clipping_fixture_Superflip.inflip"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


CHILD = r'''
import os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from PySide6.QtWidgets import QApplication, QDialog
app = QApplication([sys.argv[0]])
import phase_studio.ui_style as ui_style
ui_style.apply_phase_studio_style(app)
import phase_studio.jana_superflip as js
QDialog.exec = lambda self: QDialog.Rejected
inflip = Path(sys.argv[2])
descenders = sys.argv[3]
jana_root = inflip.parent / "Jana Active"
scientific_dir = jana_root / "SUPERFLIP"
scientific_dir.mkdir(parents=True, exist_ok=True)
(scientific_dir / "superflip.exe").write_bytes(b"active scientific Superflip")
(scientific_dir / "EDMA.exe").write_bytes(b"active EDMA")
js.application_dir = lambda: jana_root

def label_problems(tag, labels):
    out = []
    for label in labels:
        if label is None:
            continue
        need = max(label.fontMetrics().height(), label.minimumSizeHint().height())
        if label.wordWrap() and label.width() > 1:
            need = max(need, label.heightForWidth(label.width()))
        if label.height() < need:
            out.append(f"{tag}: {label.objectName()} {label.text()!r} height {label.height()} < {need}")
    return out

w = js._JanaWorkflowWizard([str(inflip)], inflip)
w.run()
w.dialog.show()
app.processEvents()
problems = []
summary_labels = (w.reflections_value, w.data_type_value, w.format_value,
                  w.cell_value, w.spacegroup_value, w.composition_value)
# (Addendum 3.16.20 §3) the processing page was simplified: the old
# processing_progress / execution_summary labels no longer exist, and the
# catalogue availability line is now part of model_status; the page's
# free-text labels are the model status, the readiness notice and the
# context subtitle.
page_labels = (w.model_status, w.run_validation_label,
               w.context_subtitle_label)
problems += label_problems("processing page", page_labels)
for _ in range(30):
    app.processEvents()
populated = w.reflections_value.text() != "Not available"
# Descenders: set real descender-heavy text, re-fit, nothing may crop.
for label in page_labels:
    if label is not None:
        label.setText(descenders)
w.primary_button.setText(descenders)
for _ in range(5):
    app.processEvents()
w._adjust_dialog_size()
for _ in range(5):
    app.processEvents()
problems += label_problems("descenders", page_labels)
# 2.0.8: the Wizard opens directly on the single processing page.
opens_on_processing = w.stack.currentWidget() is w.page2
print("POPULATED", populated)
print("OPENS_ON_PROCESSING_PAGE", opens_on_processing)
for p in problems:
    print("PROBLEM", p)
print("DONE")
'''

results_log = []
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def check(name, cond):
    results_log.append((name, bool(cond)))
    print(("PASS" if cond else "FAIL") + " - " + name)


def main():
    with tempfile.TemporaryDirectory() as directory:
        inflip = write_inflip(Path(directory))
        child = Path(directory) / "child.py"
        child.write_text(CHILD, encoding="utf-8")
        for scale in SCALES:
            env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR=scale, PYTHONIOENCODING="utf-8")
            if os.name == "nt":
                env.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
            done = subprocess.run(
                [sys.executable, str(child), str(ROOT), str(inflip), DESCENDERS],
                capture_output=True, text=True, encoding="utf-8", env=env, timeout=300,
            )
            out = done.stdout
            tag = f"{float(scale) * 100:.0f}%"
            check(f"{tag}: child ran to completion", "DONE" in out)
            if "DONE" not in out:
                print(done.stderr[-2000:])
                continue
            check(f"{tag}: the .inflip input summary was really populated", "POPULATED True" in out)
            problems = [line for line in out.splitlines() if line.startswith("PROBLEM")]
            for line in problems:
                print("   " + line)
            check(f"{tag}: no processing-page text cropped (initial, descenders)", not problems)
            check(f"{tag}: the Wizard opens directly on the single processing page", "OPENS_ON_PROCESSING_PAGE True" in out)
    failures = [name for name, ok in results_log if not ok]
    print()
    if failures:
        print(f"{len(failures)} of {len(results_log)} checks FAILED:")
        for failure in failures:
            print("  - " + failure)
        return 1
    print(f"All {len(results_log)} checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
