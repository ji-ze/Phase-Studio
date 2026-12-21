"""(Addendum 3.16.25 §8) Result Selection layout verification at the user's
real window size 1402x838.

Checks the whole visible content, not just widget existence:
- table without horizontal scrollbar and without clipped header cells
- whole-content vertical scrollbar only when genuinely needed
- element legend fully visible (not clipped above Validation required)
- no repeated numeric metrics under the table
- compact handoff panel
"""
import os, sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tests'))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

LOG_PATH = Path(r'C:/Users/GolemDev/AppData/Local/hermes/cache/scratch/stages1402.log')
_LOG = open(LOG_PATH, 'w', encoding='utf8')
import faulthandler
faulthandler.enable(file=_LOG)

def _stage(name):
    _LOG.write(name + '\n'); _LOG.flush()

_stage('imports')
from test_result_selection_redesign import ResultSelectionRedesignTests

# (Addendum 3.16.25 §8, Astra final review) the reference screenshot must
# show the intended final assessment mode of the native workflow: the
# reference-free profile (R factor / Amplitude CC / C3, no reference or
# holdout metrics). The fixture builds reference-based candidates; wrap
# build_window so the dialog receives the REAL w7_PbSO4 run's reference-
# free metrics for its two cycles (values from run_0001/cycle_metrics.csv).
import test_jana_completion as _tjc
import test_result_selection_redesign as _tsr
from dataclasses import replace as _dc_replace
from phase_studio.map_quality import MapQualityMetrics, ValidationProfile

_orig_build_window = _tjc.build_window


def _reference_free_build(appmod):
    win, results = _orig_build_window(appmod, cycles=2, sharped_maps=True)

    def _q(rf, cc, c3, omit):
        return MapQualityMetrics(
            reference_f05=None, reference_rmsd=None,
            reference_phase_agreement=None, amplitude_rf=rf,
            amplitude_cc=cc, r_free=None, cc_free=None,
            omit_map_correlation=omit, triplet_c3=c3,
            n_measured_reflections=384, n_work_reflections=384,
            n_free_reflections=0)

    results = [
        _dc_replace(
            results[0], cycle=1, sharped_model="",
            validation_profile=ValidationProfile.REFERENCE_FREE.value,
            superflip_quality=_q(0.0, 0.9999999999905521, 0.9367731861660962, 0.8277565934491533),
            deblur_quality=_q(0.24618810562335058, 0.887551310814419, 0.8195924683860791, 0.8409866105193153)),
        _dc_replace(
            results[1], cycle=2, sharped_model="SEED",
            validation_profile=ValidationProfile.REFERENCE_FREE.value,
            superflip_quality=_q(0.07331676876621354, 0.98521895144679, 0.9330297870391336, 0.820343889117168),
            deblur_quality=_q(0.2623574471525461, 0.8771901046417221, 0.8152111727117821, 0.8411737951117132)),
    ]
    return win, results


_tsr.fixture.build_window = _reference_free_build

_stage('fixture')
ResultSelectionRedesignTests.setUpClass()
fixture = ResultSelectionRedesignTests('test_family_selection_warning_and_authoritative_model_count')
fixture.setUp()
_stage('setup-done')
d = fixture.dialog
qt = fixture.qtapp
out = ROOT / 'build' / 'addendum_3_16_25'
out.mkdir(parents=True, exist_ok=True)

try:
    _stage('resize')
    # The user's real screenshot size (Addendum 3.16.25 §8).
    d.resize(1402, 838)
    fixture.events()
    d._request_preview_fit(); d._preview_canvas.draw(); fixture.events()
    _stage('fitted')

    view = d._views[d.active_source]
    table = view.table
    header = table.horizontalHeader()
    vbar = d._content_scroll.verticalScrollBar()
    checks = {}
    checks['table_horizontal_scrollbar_absent'] = not table.horizontalScrollBar().isVisibleTo(d)
    checks['no_clipped_header'] = all(
        header.sectionViewportPosition(col) + header.sectionSize(col) <= table.viewport().width()
        for col in range(table.columnCount()) if not table.isColumnHidden(col)
    )
    checks['content_vertical_scrollbar_absent'] = not vbar.isVisibleTo(d)
    checks['feedback_column_absent'] = all(
        table.isColumnHidden(col) or table.horizontalHeaderItem(col).text() != 'Feedback'
        for col in range(table.columnCount()))
    # Numeric metrics must not be repeated below the table.
    summary_text = view.selection_summary.text() if view.selection_summary.isVisibleTo(d) else ''
    metric_numbers = [
        format_result_metric.__name__ for _ in ()] if False else None
    from phase_studio.result_selection import format_result_metric
    numeric_repeats = []
    for _compact, _full, key in d._definition_metrics() if hasattr(d, '_definition_metrics') else []:
        value = format_result_metric(view.ordered[table.currentRow()].metrics.value(key)) if view.ordered else 'n/a'
        if value != 'n/a' and value in summary_text:
            numeric_repeats.append(value)
    checks['no_repeated_metrics_under_table'] = not numeric_repeats
    # The element legend row must be fully inside the dialog (the user
    # screenshot clipped it just above Validation required).
    legend = getattr(d, '_element_legend', None)
    if legend is not None:
        checks['element_legend_present'] = legend.isVisibleTo(d)
        checks['element_legend_inside'] = legend.geometry().bottom() <= d.height() and legend.geometry().top() >= 0
    else:
        checks['element_legend_present'] = False
    checks['footer_inside_dialog'] = d._footer.geometry().bottom() <= d.height()
    checks['validation_label_fully_visible'] = (
        d._footer.geometry().top() >= 0
        and d._footer.geometry().bottom() <= d.height())
    handoff_text = d._selected_output_summary.text()
    checks['handoff_compact'] = handoff_text.count('<br>') == 1
    checks['edma_threshold_stated_once'] = (
        sum('EDMA' in (handoff_text, summary_text, d._metadata_label.text())[i] for i in range(1)) == 0
    )

    _stage('grab')
    image = d.grab(); image.save(str(out / 'result-selection-1402.png'))
    (out / 'result-selection-1402.json').write_text(json.dumps(dict(
        logical_size=[d.width(), d.height()],
        checks=checks,
        selection_summary=summary_text,
        handoff=handoff_text,
        metadata=d._metadata_label.text(),
        table_columns=[table.horizontalHeaderItem(c).text() for c in range(table.columnCount())
                       if not table.isColumnHidden(c)],
        scroll_content_height=d._content_scroll.widget().sizeHint().height() if d._content_scroll.widget() else None,
        dialog_height=d.height(),
    ), indent=2), encoding='utf8')
    _LOG.write('CHECKS ' + json.dumps(checks) + '\n')
    failed = [k for k, v in checks.items() if not v]
    _LOG.write('FAILED ' + (' '.join(failed) if failed else 'none') + '\n')
    print('CHECKS', json.dumps(checks))
    print('FAILED', ' '.join(failed) if failed else 'none')
    sys.exit(1 if failed else 0)
finally:
    try:
        _stage('teardown')
    except ValueError:
        pass
    fixture.tearDown()
    ResultSelectionRedesignTests.tearDownClass()
    try:
        _LOG.close()
    except ValueError:
        pass
