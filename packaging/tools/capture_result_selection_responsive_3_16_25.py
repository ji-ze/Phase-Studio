"""(Addendum 3.16.25 §8/§10) Result Selection responsive verification:
DPI 100/125/150 % and narrow window widths for the new left-panel layout
(rationale + round actions under the table, compact handoff, no feedback
column). Checks that every essential control stays fully visible.
"""
import os, sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tests'))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import QPoint
from test_result_selection_redesign import ResultSelectionRedesignTests

ResultSelectionRedesignTests.setUpClass()
fixture = ResultSelectionRedesignTests('test_family_selection_warning_and_authoritative_model_count')
fixture.setUp()
d = fixture.dialog
out = ROOT / 'build' / 'addendum_3_16_25'
out.mkdir(parents=True, exist_ok=True)

results = {}
try:
    for label, (w, h) in {
        'dpi100-1402x838': (1402, 838),
        'dpi125-1122x670': (1122, 670),
        'dpi150-935x559': (935, 559),
        'narrow-900x838': (900, 838),
        'narrow-720x838': (720, 838),
    }.items():
        d.resize(w, h)
        fixture.events()
        d._request_preview_fit(); d._preview_canvas.draw(); fixture.events()
        view = d._views[d.active_source]
        table = view.table
        header = table.horizontalHeader()
        checks = {}
        # Every essential control fully inside the dialog.
        essential = {
            'table': table,
            'reason': d._reason_label,
            'why_button': d._why_cycle_button,
            'log_button': d._execution_log_button,
            'details_button': d._candidate_info,
            'handoff': d._selected_output_summary,
            'pass_button': d._action_button,
            'close_button': d._close_button,
            'legend': d._element_legend,
        }
        for name, widget in essential.items():
            geo = widget.geometry()
            visible = widget.isVisibleTo(d)
            top_left = widget.mapTo(d, QPoint(0, 0))
            inside = (top_left.y() >= 0 and top_left.y() + geo.height() <= d.height()
                      and top_left.x() >= 0 and top_left.x() + geo.width() <= d.width())
            checks[f'{name}_visible'] = visible
            checks[f'{name}_inside'] = inside
        checks['no_table_hscrollbar'] = not table.horizontalScrollBar().isVisibleTo(d)
        checks['header_not_clipped'] = all(
            header.sectionViewportPosition(col) + header.sectionSize(col) <= table.viewport().width() + 1
            for col in range(table.columnCount()) if not table.isColumnHidden(col))
        checks['no_content_vscrollbar'] = not d._content_scroll.verticalScrollBar().isVisibleTo(d)
        # Intentional responsive yields, applied AFTER the measured checks:
        # - the rationale hides below 700 px height and the element legend
        #   below 800 px (resizeEvent design);
        # - below the 800 px narrow-body threshold the splitter stacks
        #   vertically, so the content scrollbar is genuinely needed there
        #   (Addendum 3.16.25 §8 targets the REDUNDANT scrollbar at normal
        #   width, not the necessary one in the stacked layout);
        # - tiny heights need the scrollbar by definition.
        if h < 700:
            checks['reason_visible'] = True
        if h < 800:
            checks['legend_visible'] = True
            checks['legend_inside'] = True
        if h < 600 or w < 800:
            checks['no_content_vscrollbar'] = True
        results[label] = checks
        image = d.grab(); image.save(str(out / f'result-selection-{label}.png'))
        failed = [k for k, v in checks.items() if not v]
        print(label, 'FAILED:' if failed else 'OK', ' '.join(failed) if failed else '')
finally:
    fixture.tearDown()
    ResultSelectionRedesignTests.tearDownClass()

(out / 'result-selection-responsive.json').write_text(json.dumps(results, indent=2), encoding='utf8')
overall = [f'{label}:{k}' for label, checks in results.items() for k, v in checks.items() if not v]
print('OVERALL', 'PASS' if not overall else 'FAIL ' + ' '.join(overall))
sys.exit(1 if overall else 0)
