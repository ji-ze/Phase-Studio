"""Profile-aware result-selection dialog presentation.

Superflip and SharpED are independent candidate sets here: each gets its own
ordered table, its own recommendation (computed by the caller via two calls
to map_quality.recommend_best_result -- one per source), and its own tracked
selection. Switching the source switch never recomputes a ranking and never
silently changes which candidate a caller-facing action will use; it only
changes which existing _SourceView is visible.
"""
from __future__ import annotations

from pathlib import Path
from dataclasses import dataclass
from typing import Callable, Optional, Sequence

import html
import json
import math
import re
import gemmi
import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.colors import to_rgb
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from mpl_toolkits.mplot3d.art3d import Line3DCollection
from PySide6.QtCore import Qt, QTimer, QSettings, QEvent, QPoint, QSize
from PySide6.QtWidgets import (
    QApplication,
    QAbstractItemView, QButtonGroup, QDialog, QFormLayout, QGridLayout, QHBoxLayout,
    QHeaderView, QLabel, QPushButton, QSizePolicy, QSplitter, QStackedWidget,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
    QToolButton, QToolTip, QMessageBox, QStyle,
    QScrollArea, QFrame, QDialogButtonBox,
)

from phase_studio.map_quality import (
    ResultCandidate, ResultRecommendation, ValidationProfile,
    ValidationProfileDefinition,
    recommend_best_result,
)
from phase_studio.ui_branding import (
    apply_safe_dialog_geometry, clamp_window_to_available_screen, create_callout_label,
    create_phase_studio_brand_header, create_phase_studio_context_banner,
)
from phase_studio.fullscreen_viewer import show_detached_viewer
from phase_studio.structure_camera import (
    StructureCameraController, fit_projected_structure, set_structure_viewport_clip,
    structure_marker_sizes, camera_settings_button,
)


def show_candidate_details(parent,title,rows,*,confirm=False):
    dialog=QDialog(parent);dialog.setWindowTitle(title)
    layout=QVBoxLayout(dialog);form=QFormLayout()
    form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
    for name,value in rows:
        label=QLabel(str(value));label.setTextFormat(Qt.PlainText);label.setWordWrap(True)
        label.setMinimumWidth(0);label.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        label.setTextInteractionFlags(Qt.TextSelectableByMouse|Qt.TextSelectableByKeyboard)
        form.addRow(name,label)
    scroll=QScrollArea();content=QWidget();content.setLayout(form);scroll.setWidget(content);scroll.setWidgetResizable(True)
    layout.addWidget(scroll,1)
    buttons=QDialogButtonBox((QDialogButtonBox.Save|QDialogButtonBox.Cancel) if confirm else QDialogButtonBox.Close)
    buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject)
    if confirm:buttons.button(QDialogButtonBox.Cancel).setDefault(True)
    layout.addWidget(buttons)
    apply_safe_dialog_geometry(dialog,760,650)
    return dialog.exec()==QDialog.Accepted


_COMPACT_METRIC_COLUMNS = {
    "reference_f05": ("F0.5 ↑", "Reference F0.5"),
    "reference_rmsd": ("RMSD (Å) ↓", "Symmetric nearest-neighbor RMS distance in the supplied coordinate frame; many-to-one matches are possible. This is not an aligned one-to-one structural RMSD."),
    "reference_phase_agreement": ("Phase agreement ↑", "Atomic-number-weighted reference phase proxy in the supplied origin; occupancy, ADPs and resolution-dependent form factors are not modeled."),
    "r_free": ("R_free ↓", "Held-out amplitude residual at the work-set scale. Powder correlations and prior-model information can limit independence; selecting the best cycle reuses this validation set."),
    "cc_free": ("CC_free ↑", "CC_free"),
    "omit_map_correlation": ("OMIT CC ↑", "OMIT map correlation"),
    # (Addendum 3.16.27 §7, Astra §9 review) map-qualified headers with the
    # exact reviewed definitions; the residual is NOT refinement R1 and the
    # CC uses map-FFT amplitudes.
    "amplitude_rf": ("Rmap(F) ↓", "Map-amplitude agreement: Σ|Fobs − kFmap| / ΣFobs, with fitted scale k and Fmap from the map FFT. Not atomic-model refinement R1; lower is better."),
    "amplitude_cc": ("CCmap(F) ↑", "Pearson correlation of observed amplitudes and map-FFT amplitudes; higher is better. Imposed amplitudes can inflate agreement without validating phases."),
    "triplet_c3": ("C₃ ↑", "Weighted mean of cos(φh + φk − φh+k) over the evaluated triplets; higher means greater triplet phase consistency, not a validated structure."),
}


class _MetricHeader(QHeaderView):
    """Keep scientific hover help inside the supporting table's width."""
    def __init__(self, table):
        super().__init__(Qt.Horizontal, table)
        self.sectionDoubleClicked.connect(self._details)

    def _details(self, section):
        item = self.parentWidget().horizontalHeaderItem(section)
        if item is not None:
            text = item.data(Qt.AccessibleDescriptionRole) or item.toolTip()
            QMessageBox.information(self.window(), item.text(), str(text))

    def viewportEvent(self, event):
        if event.type() == QEvent.ToolTip:
            index = self.logicalIndexAt(event.pos())
            item = self.parentWidget().horizontalHeaderItem(index) if index >= 0 else None
            if item is not None:
                full = str(item.data(Qt.AccessibleDescriptionRole) or item.toolTip())
                brief = full.split('. ')[0]
                if len(brief)>140: brief=brief[:137]+'…'
                width = max(100,min(220,self.width()-16))
                text = f'<p style="width:{width}px">{html.escape(brief)}<br>Double-click header for details.</p>'
                QToolTip.showText(self.mapToGlobal(QPoint(4,self.height())),text,self)
                return True
            QToolTip.hideText()
            return True
        return super().viewportEvent(event)

_MAP_FEEDBACK_COLUMN_LABEL = "Feedback"
_MAP_FEEDBACK_COLUMN_TOOLTIP = (
    "Status of the recorded feedback step feeding this cycle, including powder and intensity operations. "
    "N/A means detailed history is unavailable, never zero change. Round-level diagnostic, not a recommendation metric."
)
CAMERA_HELP_TEXT = (
    "Left-drag: rotate · Right/Middle/Shift-left-drag: pan · "
    "Wheel: zoom · Double-click: fit"
)


@dataclass(frozen=True)
class CandidateSelection:
    """Completed immutable candidate plus current filesystem/readiness evidence."""
    candidate: Optional[ResultCandidate]
    ready: bool
    geometry: bool
    reason: str
    pending: bool = False

    @property
    def identity(self) -> tuple:
        c = self.candidate
        return () if c is None else (c.run_id, c.source, c.cycle, c.candidate_id,
            c.map_sha256, c.edma_sigma, c.structure_sha256, c.jana_model_sha256)


@dataclass(frozen=True)
class ResolvedCandidateSnapshot:
    """One sealed candidate and its immutable, representation-specific geometry."""
    selection: CandidateSelection
    representation: str
    atoms: tuple
    coordinates: tuple
    bonds: tuple
    composition: str
    detected_count: int
    cell_segments: tuple

    @property
    def identity(self):
        return self.selection.identity


def candidate_selection(candidate, *, jana=True, pending=False) -> CandidateSelection:
    """Inspect sealed artifacts, never generate, repair or substitute them."""
    if candidate is None:
        return CandidateSelection(None, False, False, "No candidate selected.")
    from phase_studio.app import candidate_artifact_sha256, parse_cif_atoms
    c = candidate
    def present(path):
        return bool(path) and Path(path).is_file() and Path(path).stat().st_size > 0
    try:
        if not c.usable_map or not present(c.map_path):
            return CandidateSelection(c, False, False, "Map unavailable; scientific metrics remain available.")
        if c.map_sha256 and candidate_artifact_sha256(Path(c.map_path)) != c.map_sha256:
            return CandidateSelection(c, False, False, "Source map identity changed.")
        geometry = c.usable_structure and present(c.structure_path)
        if geometry and c.structure_sha256 and candidate_artifact_sha256(Path(c.structure_path)) != c.structure_sha256:
            return CandidateSelection(c, False, False, "EDMA structure identity changed.")
        if geometry:
            geometry = c.detected_atom_count > 0 if c.detected_atom_count is not None else bool(parse_cif_atoms(Path(c.structure_path)))
        if pending:
            return CandidateSelection(c, False, geometry, "EDMA recalculation pending; last completed structure retained.", True)
        if jana and not (c.candidate_id and c.map_sha256):
            return CandidateSelection(c, False, geometry, "Candidate identity is not sealed for handoff.")
        if jana and c.edma_enabled:
            if not geometry:
                return CandidateSelection(c, False, False, "Completed EDMA structure unavailable.")
            if not c.jana_model_sha256 or not present(c.jana_model_path):
                return CandidateSelection(c, False, geometry, "Corresponding Jana model unavailable.")
            if candidate_artifact_sha256(Path(c.jana_model_path)) != c.jana_model_sha256:
                return CandidateSelection(c, False, geometry, "Jana model identity changed.")
            if c.jana_model_site_count is None or c.jana_model_site_count <= 0:
                return CandidateSelection(c, False, geometry, "Jana model contains no validated atomic sites.")
        return CandidateSelection(c, True, geometry, "Ready for handoff." if jana else "Ready for export.")
    except (OSError, ValueError, RuntimeError):
        return CandidateSelection(c, False, False, "Candidate artifacts could not be read.")


class ResultFamilySegment(QPushButton):
    """Single-line family choice with a full accessible source description."""

    def __init__(self, title: str, subtitle: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setText("")
        self.setObjectName("resultFamilySegment")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 7, 14, 7)
        layout.setSpacing(2)
        self.title_label = QLabel(title)
        self.subtitle_label = QLabel(subtitle)
        title_font = self.title_label.font()
        title_font.setBold(True)
        self.title_label.setFont(title_font)
        for label in (self.title_label, self.subtitle_label):
            label.setAlignment(Qt.AlignCenter)
            label.setAttribute(Qt.WA_TransparentForMouseEvents)
            if label is self.title_label:
                layout.addWidget(label)
        self.subtitle_label.hide()
        self.setToolTip(subtitle)
        self.setAccessibleName(title)
        margins = layout.contentsMargins()
        self.setMinimumHeight(
            max(34,
                self.title_label.fontMetrics().lineSpacing()
                + margins.top() + margins.bottom() + layout.spacing())
        )
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.toggled.connect(self._sync_label_colors)
        self._sync_label_colors(False)

    def _sync_label_colors(self, checked: bool) -> None:
        color = "#ffffff" if checked else "#001170"
        for label in (self.title_label, self.subtitle_label):
            label.setStyleSheet(f"color:{color}; background:transparent;")


def result_selection_metric_columns(
    definition: ValidationProfileDefinition,
) -> tuple[tuple[str, str, str], ...]:
    """Return compact heading, full accessible name, and metric key."""
    return tuple(
        (*_COMPACT_METRIC_COLUMNS[metric.key], metric.key)
        for metric in definition.primary_metrics
    )


def format_result_metric(value: Optional[float]) -> str:
    """Format candidate metrics consistently without changing their values."""
    return "n/a" if value is None or not math.isfinite(float(value)) else f"{float(value):.3f}"


def selected_result_summary_text(
    candidate: ResultCandidate,
    metric_columns: tuple[tuple[str, str, str], ...],
) -> str:
    """(Addendum 3.16.25 §8) the line under the table repeats nothing the
    table, the preview toolbar or the handoff identity already state: the
    numeric metrics, the EDMA threshold and the SharpED model are all shown
    exactly once elsewhere in this dialog. Only the Superflip
    initialization -- present for charge-flipping candidates only, and not
    stated anywhere else in this dialog -- keeps a line here."""
    if candidate.source == "superflip" and candidate.superflip_initialization:
        return str(candidate.superflip_initialization)
    return ""


def recorded_edma_site_lineage(candidate: ResultCandidate) -> dict:
    """Read only the matching completed export's diagnostic sidecar.

    Counts from another threshold or a different retained CIF are not evidence
    for this candidate. The Jana count remains the sealed m40 authority.
    """
    path = Path(candidate.structure_path)
    try:
        data = json.loads(path.with_name(path.stem + "_site_counts.json").read_text(encoding="utf-8"))
        if (float(data["threshold_sigma"]) != candidate.edma_sigma
                or int(data["cif_sites"]) != candidate.detected_atom_count):
            return {}
        counts = {key: int(data[key]) for key in ("raw_edma_sites", "cif_sites", "independent_asu_sites")}
        return counts if all(value >= 0 for value in counts.values()) else {}
    except (OSError, ValueError, TypeError, KeyError):
        return {}


def composition_site_count(composition: str) -> int:
    """Count independent sites encoded in a composition string like 'C48 H32 O16'.

    Used to express EDMA maxima without presenting placeholder element
    labels as confirmed chemistry (Addendum 3.15.10 §6).
    """
    total = 0
    for token in str(composition or "").split():
        match = re.fullmatch(r"([A-Z][a-z]?)(\d+)", token.strip())
        if match:
            total += int(match.group(2))
    return total


def format_map_feedback_change_column(value: Optional[float]) -> str:
    """Format the restored Map Feedback diagnostic; unavailable stays "—",
    never a fabricated 0%."""
    return "—" if value is None else f"{float(value):+.1f}%"


def result_warning_callout_text(source: str, map_feedback_intensity_enabled: bool) -> Optional[str]:
    """Compact validation-warning text for the active source table, or None
    when no warning applies (plain Superflip with Map Feedback off)."""
    sharped = source == "deblurred"
    # (Addendum 3.16.27 §5/§8) user-approved wording; "initial structural
    # model" is the context-accurate term (the EDMA model derived from the
    # density map), not "predicted structure". The materially stronger Map
    # Feedback variants keep their distinct warning about modified inputs.
    if sharped and map_feedback_intensity_enabled:
        return (
            "Map Feedback modified reflection inputs. Refine and validate the "
            "initial structural model against the original diffraction data."
        )
    if sharped:
        return (
            "Refine and validate the initial structural model against the "
            "original diffraction data."
        )
    if map_feedback_intensity_enabled:
        return (
            "Map Feedback modified the reflection data supplied to subsequent cycles. "
            "Refine and validate the initial structural model against the "
            "original diffraction data."
        )
    return None


def _apply_wrapped_label_policy(label: QLabel) -> None:
    """(Addendum 3.16.28 §1) make a word-wrapped QLabel height-for-width
    aware. QLabel::setWordWrap alone leaves the size policy without HFW,
    so layouts read minimumSizeHint (the single-line height) as the row's
    floor and under-report the body's true wrapped height."""
    policy = label.sizePolicy()
    policy.setHeightForWidth(True)
    label.setSizePolicy(policy)


def create_result_preview_host(renderer: object, cell: object, elev: float, azim: float) -> object:
    """Create isolated view state while reusing the established structure renderer."""
    renderer_type = type(renderer)

    class _PreviewHost:
        _structure_cartesian_geometry = renderer_type._structure_cartesian_geometry
        _element_color = renderer_type._element_color
        _plot_structure_atoms = renderer_type._plot_structure_atoms
        _update_structure_depth_artist = renderer_type._update_structure_depth_artist
        _update_structure_depth_cue = renderer_type._update_structure_depth_cue
        _structure_axis_limits = staticmethod(renderer_type._structure_axis_limits)
        _apply_structure_axis_limits = staticmethod(renderer_type._apply_structure_axis_limits)
        _begin_structure_view_drag = renderer_type._begin_structure_view_drag
        _apply_structure_view = renderer_type._apply_structure_view
        _sync_structure_view_from_event = renderer_type._sync_structure_view_from_event
        _finish_structure_view_drag = renderer_type._finish_structure_view_drag

        def __init__(self) -> None:
            self.structure_cell = cell
            self.structure_elev = elev
            self.structure_azim = azim
            self._structure_depth_artists = []
            self.structure_axes = []
            self._structure_interactive_axes = []
            self.structure_view_base_limits = None
            self.structure_view_limits = None
            self._structure_view_drag_source = None
            self.structure_canvas = None

    return _PreviewHost()


class _CandidateTable(QTableWidget):
    """(Addendum 3.16.27 §7, Astra §9) content-sized metric columns with a
    bounded, evenly distributed stretch. The pane's leftover width is
    shared equally among the metric columns up to a small cap, instead of
    accumulating in the last column (the 'huge last-column gap'); at very
    wide panes the remainder stays a right margin rather than one bloated
    column."""

    def __init__(self, rows: int, columns: int):
        super().__init__(rows, columns)
        self._metric_minimums: dict[int, int] = {}


def _build_candidate_table(
    ordered: Sequence[ResultCandidate],
    recommendation: ResultRecommendation,
    metric_columns: tuple[tuple[str, str, str], ...],
    show_feedback_column: bool,
) -> QTableWidget:
    headers = ["★", "Round"] + [compact for compact, _full, _key in metric_columns]
    if show_feedback_column:
        headers.append(_MAP_FEEDBACK_COLUMN_LABEL)
    table = _CandidateTable(len(ordered), len(headers))
    table.setHorizontalHeader(_MetricHeader(table))
    table.setObjectName("diagnosticTable")
    table.setHorizontalHeaderLabels(headers)
    table.setAlternatingRowColors(True)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setSelectionMode(QAbstractItemView.SingleSelection)
    table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    table.verticalHeader().setVisible(False)
    header = table.horizontalHeader()
    header.setStyleSheet("QHeaderView::section { padding:3px 4px; font-size:9pt; }")
    header_font = header.font()
    if header_font.pointSizeF() > 9.0:
        header_font.setPointSizeF(9.0)
        header.setFont(header_font)
    header.ensurePolished()
    header_metrics = header.fontMetrics()
    header.setMinimumSectionSize(35)
    # (Addendum 3.16.27 §7, Astra §9) no single-column stretch: the last
    # column no longer absorbs the whole pane leftover (the 'huge last-
    # column gap'); _CandidateTable distributes a bounded share evenly.
    header.setStretchLastSection(False)
    header.setSectionResizeMode(0, QHeaderView.Fixed)
    header.setSectionResizeMode(1, QHeaderView.Interactive)
    header.resizeSection(0, 40)
    table.horizontalHeaderItem(0).setToolTip("Recommended candidate; the highlighted row is your selection.")
    longest_cycle = max((str(candidate.cycle) for candidate in ordered), key=len, default="1")
    header.resizeSection(
        1, max(header_metrics.horizontalAdvance("Round"),
               table.fontMetrics().horizontalAdvance(longest_cycle)) + 20,
    )
    metric_start = 2
    metric_end = metric_start + len(metric_columns)
    for column in range(metric_start, len(headers)):
        item = table.horizontalHeaderItem(column)
        full_name = (
            metric_columns[column - metric_start][1]
            if column < metric_end else _MAP_FEEDBACK_COLUMN_TOOLTIP
        )
        item.setToolTip(full_name)
        item.setData(Qt.AccessibleDescriptionRole, full_name)
        item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        key = metric_columns[column - metric_start][2] if column < metric_end else None
        values = [
            format_result_metric(candidate.metrics.value(key)) if key else
            format_map_feedback_change_column(candidate.map_feedback_change_percent)
            for candidate in ordered
        ]
        minimum = max(
            header_metrics.horizontalAdvance(item.text()) + 10,
            max((table.fontMetrics().horizontalAdvance(value) + 16 for value in values), default=0),
        )
        if column == len(headers) - 1:
            # (Addendum 3.16.23 §2, Astra batch 2) the last metric column
            # also carries the sort indicator; without extra allowance its
            # header text clips mid-word ("R facto") when the pane is tight.
            minimum += header.style().pixelMetric(QStyle.PM_HeaderMarkSize, None, header) + 12
        header.resizeSection(column, minimum)
        table._metric_minimums[column] = minimum
        # (Addendum 3.16.28 §1) standard Qt stretch fills the pane exactly
        # and redistributes evenly on every resize/DPI change — no hand-
        # rolled width arithmetic, no horizontal scrollbar, no bloated last
        # column. The Map Feedback column keeps its content width.
        if column < metric_end:
            header.setSectionResizeMode(column, QHeaderView.Stretch)
        else:
            header.setSectionResizeMode(column, QHeaderView.Interactive)
    # (Addendum 3.16.17-B §2.2) a metric that no candidate provides (e.g.
    # Amplitude CC or C3 without reference data) must not consume a column
    # in the primary table; the values stay available in the details dialog.
    for column in range(metric_start, metric_end):
        key = metric_columns[column - metric_start][2]
        if all(format_result_metric(candidate.metrics.value(key)) == "n/a" for candidate in ordered):
            table.setColumnHidden(column, True)
    # (Addendum 3.16.27 §7 / 3.16.28 §1) the pane width is filled by standard
    # QHeaderView stretch on the metric columns — not by stretching the last
    # column into a huge gap, and without hand-rolled width arithmetic.
    for row, candidate in enumerate(ordered):
        # The source is already stated in the table title and dynamic summary;
        # repeating it in every row consumed the table's 35–40% allocation.
        if not candidate.edma_enabled:
            cycle_suffix = " (EDMA disabled)"
        elif not candidate.usable_structure:
            cycle_suffix = " (map only)"
        else:
            cycle_suffix = ""
        cycle_text = f"{candidate.cycle}{cycle_suffix}"
        values = [
            "★" if candidate == recommendation.recommended_candidate else "",
            cycle_text,
        ] + [
            format_result_metric(candidate.metrics.value(key)) for _compact, _full, key in metric_columns
        ]
        if show_feedback_column:
            values.append(format_map_feedback_change_column(candidate.map_feedback_change_percent))
        for column, value in enumerate(values):
            item = QTableWidgetItem(value)
            item.setTextAlignment(
                (Qt.AlignLeft if column in (0, 1) else Qt.AlignRight) | Qt.AlignVCenter
            )
            item.setData(Qt.UserRole, row)
            if column == 1:
                # (Addendum 3.16.25 §8) the Map Feedback diagnostic moved
                # out of the table columns: it stays one hover away here and
                # in the Details dialog.
                feedback = getattr(candidate, "map_feedback_change_percent", None)
                item.setToolTip(f"Round {cycle_text}" + (
                    f"\nMap Feedback change: {format_map_feedback_change_column(feedback)}"
                    if feedback is not None else ""
                ))
            elif 2 <= column < 2 + len(metric_columns):
                _heading, definition, key = metric_columns[column - 2]
                raw = candidate.metrics.value(key)
                item.setToolTip("Unrounded value: " + (
                    f"{float(raw):.12g}" if raw is not None and math.isfinite(float(raw)) else "unavailable"))
            table.setItem(row, column, item)
    # One result must not reserve six empty table rows and starve the preview.
    # Two rows keeps the header/selection comfortable; additional cycles grow
    # naturally up to the established eight-row cap.
    visible_rows = min(8, max(2, len(ordered)))
    table.setMaximumHeight(
        header.sizeHint().height()
        + (table.horizontalScrollBar().sizeHint().height() if visible_rows < 8 else 0)
        + visible_rows * table.verticalHeader().defaultSectionSize()
        + 2 * table.frameWidth()
    )
    return table


class _SourceView:
    """Owns one source's ordered candidates, its recommendation, its table
    widget, and its current selection. Built once per dialog; switching the
    source switch never rebuilds it -- it only changes which view's
    container is the QStackedWidget's current widget."""

    def __init__(
        self,
        source: str,
        candidates: Sequence[ResultCandidate],
        recommendation: ResultRecommendation,
        metric_columns: tuple[tuple[str, str, str], ...],
        show_feedback_column: bool,
        table_title: str,
        jana_context: bool = False,
    ) -> None:
        self.source = source
        self.ordered: list[ResultCandidate] = sorted(candidates, key=lambda c: int(c.cycle))
        self.recommendation = recommendation
        self.manually_selected = False
        self.table = _build_candidate_table(self.ordered, recommendation, metric_columns, show_feedback_column)
        ready = [c for c in self.ordered if candidate_selection(c, jana=jana_context).ready]
        best_ready = recommend_best_result(recommendation.profile, ready).selected_candidate
        self.selected = best_ready or recommendation.recommended_candidate or (self.ordered[0] if self.ordered else None)
        for row, candidate in enumerate(self.ordered):
            status = candidate_selection(candidate, jana=jana_context)
            self.table.item(row, 1).setToolTip(f"Round {candidate.cycle} · {status.reason}")

        self.container = QWidget()
        container_layout = QVBoxLayout(self.container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(6)
        title_label = QLabel(table_title)
        title_label.setObjectName("sectionLabel")
        title_label.setWordWrap(True)
        container_layout.addWidget(title_label)
        container_layout.addWidget(self.table)
        # (Addendum 3.16.20 §7) the free space under the table carries a
        # compact parameter summary of the SELECTED result. Only verified
        # candidate values are shown (pipeline-recorded metrics, threshold,
        # model, initialization); site counts stay in the viewer caption so
        # no fact appears twice.
        self.selection_summary = QLabel("")
        self.selection_summary.setObjectName("selectedResultSummary")
        self.selection_summary.setWordWrap(True)
        self.selection_summary.setStyleSheet("color:#52658b;")
        self.selection_summary.setVisible(False)
        container_layout.addWidget(self.selection_summary)
        # (Addendum 3.16.25 §8) no trailing stretch: the rationale label and
        # the round-action row added by the dialog sit directly under this
        # table; leftover height stays as one blank band at the panel
        # bottom instead of splitting the table from its explanation.

    def current_row_candidate(self) -> Optional[ResultCandidate]:
        row = self.table.currentRow()
        if 0 <= row < len(self.ordered):
            return self.ordered[row]
        return None

    @property
    def selected(self) -> Optional[ResultCandidate]:
        return self.current_row_candidate()

    @selected.setter
    def selected(self, candidate) -> None:
        if candidate is None:
            self.table.clearSelection()
            self.table.setCurrentCell(-1, -1)
            return
        if candidate in self.ordered:
            row = self.ordered.index(candidate)
        else:
            key = lambda c: (c.run_id, c.source, c.cycle, c.map_sha256 or c.map_path)
            row = next((i for i, c in enumerate(self.ordered) if key(c) == key(candidate)), None)
            if row is None:
                return
            self.ordered[row] = candidate
        if self.table.currentRow() != row or not self.table.selectionModel().selectedRows():
            self.table.selectRow(row)


class ResultSelectionDialog(QDialog):
    """Render independent Superflip/SharpED candidate sets and return the
    candidate currently selected in whichever source is active, without
    owning its effects."""

    def __init__(
        self,
        parent: QWidget,
        superflip_candidates: Sequence[ResultCandidate],
        sharped_candidates: Sequence[ResultCandidate],
        profile: ValidationProfile,
        definition: ValidationProfileDefinition,
        superflip_recommendation: ResultRecommendation,
        sharped_recommendation: ResultRecommendation,
        *,
        superflip_tab_available: bool,
        sharped_tab_available: bool,
        initial_source: str,
        map_feedback_intensity_enabled: bool,
        jana_context: bool,
        preview_host: object,
        parse_structure: Callable[[Path], Sequence[object]],
        reference_atoms: Sequence[object],
        source_title: Callable[[str], str],
        authoritative_composition: str = "",
        authoritative_composition_label: str = "Composition",
        adjust_threshold: Optional[Callable[[ResultCandidate, bool], Optional[ResultCandidate]]] = None,
        adjust_threshold_async: Optional[Callable[[ResultCandidate, bool, Callable], object]] = None,
        map_feedback_powder_enabled: bool = False,
        map_feedback_missing_enabled: bool = False,
        feedback_directory: Optional[Path] = None,
        feedback_reports_provider: Optional[Callable] = None,
        comparison_reference: Optional[Path] = None,
        transfer_details_provider: Optional[Callable] = None,
    ) -> None:
        super().__init__(parent)
        self._transfer_details_provider = transfer_details_provider
        self._run_log_viewer = None
        self._log_directory = Path(feedback_directory) if feedback_directory else None
        self._jana_context = jana_context
        self._preview_host = preview_host
        self._parse_structure = parse_structure
        self._reference_atoms = reference_atoms
        self._source_title = source_title
        self._comparison_reference = comparison_reference
        self._authoritative_composition = str(authoritative_composition or "")
        self._authoritative_composition_label = str(
            authoritative_composition_label or "Composition"
        )
        self._adjust_threshold = adjust_threshold
        self._adjust_threshold_async = adjust_threshold_async
        self._closed = False
        self._pending_thresholds: dict[tuple, object] = {}
        self._map_feedback_intensity_enabled = bool(map_feedback_intensity_enabled)
        from .feedback_selection import FeedbackHistory
        self._feedback_history = FeedbackHistory(feedback_directory,feedback_reports_provider)
        self._feedback_configured = bool(map_feedback_missing_enabled or map_feedback_intensity_enabled or map_feedback_powder_enabled)
        self._definition = definition
        self._reference_available = profile in {
            ValidationProfile.REFERENCE_AND_HOLDOUT, ValidationProfile.REFERENCE_ONLY,
        }
        self._view_mode = "molecule"
        self._auto_rotate_enabled = True
        self._current_candidate: Optional[ResultCandidate] = None
        self.preview_candidate_id = ""
        self.preview_structure_hash = ""
        self._current_formula = ""
        self._presentation_cache: dict = {}
        self._comparison_data_cache: dict = {}
        self._detached_viewer = None
        self._preview_user_interacted = False
        self._preview_fit_timer = QTimer(self)
        self._preview_fit_timer.setSingleShot(True)
        self._preview_fit_timer.setInterval(0)
        self._preview_fit_timer.timeout.connect(self._fit_preview)

        self.setObjectName("resultSelectionDialog")
        self.setProperty("resultContext", "JANA2020" if jana_context else "STANDALONE")
        self.setWindowTitle("Jana2020 result selection" if jana_context else "Save map and model")
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)
        outer_layout.addWidget(create_phase_studio_brand_header())
        outer_layout.addWidget(create_phase_studio_context_banner(
            "JANA2020 RESULT SELECTION" if jana_context else "RESULT SELECTION",
            "Compare completed maps and select the result to pass to Jana2020"
            if jana_context else "Compare completed maps and select the result to save",
            wrap_subtitle=True,
        ))

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(14, 8, 14, 7)
        content_layout.setSpacing(5)
        self._content_scroll = QScrollArea()
        self._content_scroll.setWidgetResizable(True)
        self._content_scroll.setFrameShape(QFrame.NoFrame)
        self._content_scroll.setMinimumSize(0,0)
        self._content_scroll.setWidget(content)
        outer_layout.addWidget(self._content_scroll, 1)

        metric_columns = result_selection_metric_columns(definition)
        # (Addendum 3.16.25 §8) the Map Feedback diagnostic no longer has a
        # table column: it is a round-level diagnostic, not a comparison
        # metric, and at real window widths the column clipped. The value
        # stays in the Details dialog and the round tooltip.
        show_feedback_column = False

        # --- Primary handoff decision, shown only when there is a
        # genuine choice to make; a single-source workflow opens directly on
        # its one available table with no switch at all. ---
        self._superflip_btn: Optional[QPushButton] = None
        self._sharped_btn: Optional[QPushButton] = None
        if superflip_tab_available and sharped_tab_available and not jana_context:
            # (Addendum 3.16.17-B §2.1) basic Jana mode shows only the SharpED
            # candidates and NO charge-flipping source selector; the
            # automatic fallback (no completed SharpED structure) still
            # selects the charge-flipping solution and explains itself via
            # the run status message. Standalone keeps both families behind
            # a compact one-line selector instead of the former tall
            # full-width HANDOFF OUTPUT block.
            switch_row = QHBoxLayout()
            switch_row.setSpacing(6)
            switch_label = QLabel("Source:")
            switch_label.setObjectName("resultSourceLabel")
            switch_row.addWidget(switch_label)
            # (Addendum 3.16.27 §5, Astra §6) the switch compares map sources;
            # naming both TOOLS ("Superflip" / "SharpED") is symmetric and
            # clearer than naming one algorithm.
            superflip_btn = QPushButton("Superflip")
            superflip_btn.setToolTip(
                "Superflip phase solution from the selected completed cycle. "
                "The EDMA structure below is extracted from the corresponding Superflip map.")
            sharped_btn = QPushButton("SharpED")
            sharped_btn.setToolTip(
                "SharpED-processed map and EDMA structure from the selected completed cycle.")
            for btn in (superflip_btn, sharped_btn):
                btn.setCheckable(True)
                btn.setCursor(Qt.PointingHandCursor)
                btn.setStyleSheet(
                    "QPushButton { background:#ffffff; color:#001170; border:1px solid #3158a6;"
                    " border-radius:3px; padding:2px 10px; font-weight:600; }"
                    "QPushButton:checked { background:#001170; color:#ffffff; border-color:#001170; }"
                    "QPushButton:focus { border:2px solid #1fa5ff; }"
                    "QPushButton:hover:!checked { background:#eef4ff; }"
                )
            switch_group = QButtonGroup(self)
            switch_group.setExclusive(True)
            switch_group.addButton(superflip_btn)
            switch_group.addButton(sharped_btn)
            switch_row.addWidget(superflip_btn)
            switch_row.addWidget(sharped_btn)
            switch_row.addStretch(1)
            content_layout.addLayout(switch_row)
            self._output_description = QLabel("")
            self._output_description.setObjectName("resultOutputDescription")
            self._output_description.setWordWrap(True)
            self._output_description.setStyleSheet("color:#334766; padding:2px 4px;")
            self._output_description.setVisible(False)
            self._superflip_btn = superflip_btn
            self._sharped_btn = sharped_btn
            superflip_btn.toggled.connect(lambda checked: checked and self._apply_source("superflip"))
            sharped_btn.toggled.connect(lambda checked: checked and self._apply_source("deblurred"))

        self._run_status_label = QLabel('')
        self._run_status_label.setWordWrap(True)
        # (Addendum 3.16.28 §1) every wrapping label in the body column must
        # advertise height-for-width: a wrapped QLabel's minimumSizeHint is
        # its single-line height, so without HFW the parent layout
        # under-reports the body minimum and the scroll area clips the
        # preview's lower rows (observed as the canvas hidden under the
        # footer at short dialog heights).
        _apply_wrapped_label_policy(self._run_status_label)
        self._run_status_label.setVisible(False)
        content_layout.addWidget(self._run_status_label)
        # (Addendum 3.16.27 §7, Astra §9) one compact context line replaces
        # the six-row summary grid: the recommended round is already stated
        # by the table's ★ column and 'Why this round?' — the form's
        # 'Recommended round' row was one of five copies of that fact. The
        # full assessment semantics stay one hover away on this line.
        self._summary_line = QLabel("")
        self._summary_line.setObjectName("resultSummaryLine")
        self._summary_line.setWordWrap(True)
        _apply_wrapped_label_policy(self._summary_line)
        self._summary_line.setStyleSheet("color: #52658b;")
        self._summary_line.setTextInteractionFlags(Qt.TextSelectableByMouse)

        self._warning_callout = create_callout_label("Validation needed", "", "warning", compact=True)
        # (Addendum 3.16.28 §1) vertical Fixed on a wrapping label freezes it
        # at the single-line hint and under-reports wrapped heights; Minimum
        # with HFW lets the body layout always know the true floor.
        self._warning_callout.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        _apply_wrapped_label_policy(self._warning_callout)
        self._warning_callout.setStyleSheet("background:#f3f5f8; color:#334766; padding:4px 8px;")
        warning_policy = self._warning_callout.sizePolicy()
        warning_policy.setRetainSizeWhenHidden(False)
        self._warning_callout.setSizePolicy(warning_policy)
        # (Addendum 3.16.17-B §2.6) compact callout; the full validation
        # guidance stays in the tooltip. (Addendum 3.16.23 §2) the callout
        # itself must never clip: it wraps instead of being pinned to one
        # line, so a long scientific caveat stays fully readable.
        self._warning_callout.setWordWrap(True)
        self._warning_callout.setMinimumHeight(self._warning_callout.fontMetrics().lineSpacing() + 8)
        self._warning_callout.setVisible(False)

        reason_label = QLabel("")
        reason_label.setObjectName("recommendationReason")
        reason_label.setWordWrap(True)
        reason_label.setStyleSheet("color: #52658b;")
        reason_label.setVisible(False)
        self._reason_label = reason_label
        # (Addendum 3.16.25 §8) the recommendation rationale moved below the
        # candidate table (see the splitter construction): the user reads the
        # table first, then the explanation of the highlighted row.

        self._stack = QStackedWidget()
        self._stack.setMinimumWidth(300)
        # (Addendum 3.16.25 §8) Preferred height: the table's natural height
        # governs the left panel so the rationale and round actions sit right
        # under it (see the splitter construction).
        self._stack.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self._views: dict[str, _SourceView] = {}
        if superflip_tab_available:
            view = _SourceView(
                "superflip", superflip_candidates, superflip_recommendation,
                metric_columns, show_feedback_column,
                "Charge-flipping candidates",
                jana_context=jana_context,
            )
            self._views["superflip"] = view
            self._stack.addWidget(view.container)
        if sharped_tab_available:
            view = _SourceView(
                "deblurred", sharped_candidates, sharped_recommendation,
                metric_columns, show_feedback_column,
                "SharpED candidates",
                jana_context=jana_context,
            )
            self._views["deblurred"] = view
            self._stack.addWidget(view.container)
        for view in self._views.values():
            view.table.itemSelectionChanged.connect(
                lambda source=view.source: self._on_source_table_selection_changed(source)
            )

        self._preview_figure = Figure(figsize=(6.0, 3.4), dpi=100)
        class PreviewCanvas(FigureCanvas):
            def sizeHint(self):
                hint = super().sizeHint()
                hint.setHeight(200)
                return hint
        preview_canvas = PreviewCanvas(self._preview_figure)
        preview_canvas.setObjectName("resultPreviewCanvas")
        preview_canvas.setFocusPolicy(Qt.StrongFocus)
        # The independent body scrolls on short screens while retaining a useful
        # preview. Its preferred height must not inherit the figure's pixel size.
        preview_canvas.setMinimumHeight(200)
        preview_canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        preview_host.structure_canvas = preview_canvas
        self._preview_canvas = preview_canvas
        # Detaching reparents the canvas without resizing this dialog. Refit
        # against its actual viewport, unless the user has set their camera.
        preview_canvas.mpl_connect("resize_event", self._on_preview_resize)

        action_button = QPushButton("Pass to Jana2020" if jana_context else "Save map and model")
        action_button.setObjectName("primaryButton")
        action_button.setMinimumWidth(action_button.sizeHint().width())
        self._action_button = action_button

        preview_section = QWidget()
        self._preview_section = preview_section
        preview_section.setStyleSheet("QToolButton:disabled { color:#8a96ac; background:#f4f6f9; border:1px solid #dde3ed; }")
        preview_section.setMinimumWidth(360)
        preview_section.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        preview_layout = QVBoxLayout(preview_section)
        preview_layout.setContentsMargins(0, 0, 0, 0)
        preview_layout.setSpacing(4)
        from .viewer_metadata import PanelMetadataLabel
        self._feedback_label = PanelMetadataLabel()
        self._feedback_label.setObjectName('selectedMapFeedbackSummary')
        self._feedback_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        feedback_row = QHBoxLayout()
        feedback_row.addWidget(self._feedback_label,1)
        self._feedback_details_button = QPushButton('Map Feedback details')
        self._feedback_details_button.clicked.connect(self._open_feedback_details)
        feedback_row.addWidget(self._feedback_details_button)
        preview_layout.addLayout(feedback_row)
        self._comparison_label=PanelMetadataLabel()
        self._comparison_label.setMaxLines(1)
        self._comparison_label.setVisible(False);preview_layout.addWidget(self._comparison_label)
        preview_label = QLabel("STRUCTURE PREVIEW")
        preview_label.setObjectName("sectionLabel")
        preview_layout.addWidget(preview_label)
        self._previous_cycle_button = QToolButton()
        self._previous_cycle_button.setText("◀")
        self._previous_cycle_button.setToolTip("Show the previous completed cycle for this output family.")
        self._next_cycle_button = QToolButton()
        self._next_cycle_button.setText("▶")
        self._next_cycle_button.setToolTip("Show the next completed cycle for this output family.")
        self._latest_cycle_button = QToolButton()
        self._latest_cycle_button.setText("Latest")
        self._latest_cycle_button.setToolTip("Show the latest completed cycle for this output family.")
        self._latest_cycle_button.setCheckable(True)
        self._fit_button = QToolButton()
        self._fit_button.setText("Fit")
        self._reset_button = QToolButton()
        self._reset_button.setText("Reset view")
        self._auto_rotate_button = QToolButton()
        self._auto_rotate_button.setText("Auto rotate: On")
        self._auto_rotate_button.setCheckable(True)
        self._auto_rotate_button.setChecked(True)
        self._fullscreen_button = QToolButton()
        self._fullscreen_button.setText("Fullscreen")
        self._fullscreen_button.setToolTip("Open this live result viewer fullscreen (F11; Esc closes).")
        # (Addendum 3.16.27 §7, Astra §9) 'Details' joins the viewer action
        # group (Fit · Fullscreen · Details) instead of riding the metadata
        # label row; keyboard focus follows the toolbar order.
        self._candidate_info = QToolButton()
        self._candidate_info.setText("Details")
        self._candidate_info.setAccessibleName("Selected candidate details")
        self._candidate_info.setToolTip("Inspect the displayed candidate and its scientific output identity.")
        self._candidate_info.clicked.connect(self._show_candidate_details)
        self._add_atoms_button = QToolButton()
        self._add_atoms_button.setText("+ atoms")
        self._add_atoms_button.setToolTip("Lower only this candidate's EDMA threshold and recalculate its structure.")
        self._remove_atoms_button = QToolButton()
        self._remove_atoms_button.setText("- atoms")
        self._remove_atoms_button.setToolTip("Raise only this candidate's EDMA threshold and recalculate its structure.")
        self._threshold_status = QLabel("")
        self._threshold_status.setObjectName("autosolveReviewStatus")
        self._molecule_button = QToolButton()
        self._molecule_button.setText("Complete connected groups")
        self._molecule_button.setCheckable(True)
        self._molecule_button.setChecked(True)
        self._cell_button = QToolButton()
        self._cell_button.setText("Full cell")
        self._cell_button.setCheckable(True)
        mode_group = QButtonGroup(self)
        mode_group.setExclusive(True)
        mode_group.addButton(self._molecule_button)
        mode_group.addButton(self._cell_button)
        # (Addendum 3.16.17-B §2.3) ONE wrapping toolbar owns every view
        # control -- cycle navigation, fit/fullscreen, camera, EDMA
        # threshold and representation. The former stacked trio (button row
        # + flow row + always-on camera hint paragraph) is consolidated;
        # the mouse instructions now live in the canvas tooltip.
        from phase_studio.app import FlowLayout
        view_controls=QWidget()
        view_toolbar=FlowLayout(view_controls,spacing=6)
        # (Addendum 3.16.28 §1) the wrapping toolbar's QWidget must advertise
        # height-for-width: QWidgetItem consults the widget's size policy,
        # not the FlowLayout's own hasHeightForWidth, so without this flag
        # the parent layout reads a one-row minimum (one button tall) while
        # the toolbar wraps to several rows -- under-reporting the preview
        # section's true floor and clipping its lower rows.
        _apply_wrapped_label_policy(view_controls)
        cycle_group=QWidget()
        cycle_layout=QHBoxLayout(cycle_group)
        cycle_layout.setContentsMargins(0,0,0,0)
        cycle_layout.setSpacing(2)
        for button in (self._previous_cycle_button, self._next_cycle_button, self._latest_cycle_button):
            button.setCursor(Qt.PointingHandCursor)
            cycle_layout.addWidget(button)
        view_toolbar.addWidget(cycle_group)
        for button in (self._fit_button, self._fullscreen_button, self._candidate_info):
            button.setCursor(Qt.PointingHandCursor)
            view_toolbar.addWidget(button)
        threshold_group=QWidget()
        threshold_layout=QHBoxLayout(threshold_group)
        threshold_layout.setContentsMargins(0,0,0,0)
        threshold_layout.setSpacing(6)
        threshold_layout.addWidget(self._threshold_status)
        for button in (self._add_atoms_button, self._remove_atoms_button):
            button.setCursor(Qt.PointingHandCursor)
            threshold_layout.addWidget(button)
        view_toolbar.addWidget(threshold_group)
        view_toolbar.addWidget(camera_settings_button(self))
        representation_group=QWidget()
        representation_layout=QHBoxLayout(representation_group)
        representation_layout.setContentsMargins(0,0,0,0)
        representation_layout.setSpacing(6)
        for button in (self._molecule_button, self._cell_button, self._auto_rotate_button):
            button.setCursor(Qt.PointingHandCursor)
            button.setMinimumWidth(button.sizeHint().width())
            representation_layout.addWidget(button)
        view_toolbar.addWidget(representation_group)
        self._fullscreen_button.setCursor(Qt.PointingHandCursor)
        self._reset_button.setParent(self)
        self._reset_button.hide()  # Reset remains available through the canvas R key.
        self._fit_button.setToolTip("Fit visible geometry. Double-click to fit; press R to reset orientation.")
        preview_layout.addWidget(view_controls)
        camera_hint = QLabel(CAMERA_HELP_TEXT)
        camera_hint.setObjectName("structureInteractionHint")
        camera_hint.setWordWrap(True)
        camera_hint.setAlignment(Qt.AlignRight)
        camera_hint.setToolTip(CAMERA_HELP_TEXT)
        hint_font = camera_hint.font()
        if hint_font.pointSizeF() > 8.0:
            hint_font.setPointSizeF(8.0)
            camera_hint.setFont(hint_font)
        camera_hint.hide()
        self._camera_hint = camera_hint
        # (3.16.17-B §2.3) mouse instructions belong in the canvas tooltip,
        # not in a permanent caption under the toolbar.
        preview_canvas.setToolTip(CAMERA_HELP_TEXT)
        self._metadata_label = PanelMetadataLabel()
        # (Addendum 3.16.20 §7) at most two concise lines under the viewer;
        # anything longer is available in Details and the tooltip.
        self._metadata_label.setMaxLines(2)
        self._metadata_label.setObjectName("autosolveReviewDetail")
        self._metadata_label.setWordWrap(True)
        metadata_row=QHBoxLayout()
        self._metadata_row_layout = metadata_row
        metadata_row.addWidget(self._metadata_label,1)
        self._why_cycle_button = QToolButton()
        # (Addendum 3.16.20 §7) rounds, not cycles: one processing round is
        # one Superflip -> SharpED sequence (consistent with §8 wording).
        self._why_cycle_button.setText('Why this round?')
        self._why_cycle_button.clicked.connect(self._show_recommendation_details)
        self._execution_log_button = QToolButton()
        self._execution_log_button.setText('View calculation log')
        self._execution_log_button.clicked.connect(self._open_execution_log)
        self._execution_log_button.setEnabled(self._log_directory is not None)
        preview_layout.addLayout(metadata_row)
        # (Addendum 3.16.18 §4) prominent, un-elided callout for unexpected
        # preview-vs-Jana-model site-count differences. The plain metadata
        # label elides to three lines and strips styling, so the warning
        # would otherwise be indistinguishable from the metadata itself.
        self._count_warning_label = QLabel("")
        self._count_warning_label.setObjectName("siteCountWarning")
        self._count_warning_label.setStyleSheet(
            "color:#9c5d10; font-weight:700;")
        self._count_warning_label.setWordWrap(True)
        self._count_warning_label.setVisible(False)
        preview_layout.addWidget(self._count_warning_label)
        self._element_legend = QLabel("")
        self._element_legend.setObjectName("elementLegend")
        self._element_legend.setTextFormat(Qt.RichText)
        self._element_legend.setWordWrap(True)
        self._element_legend.setVisible(False)
        preview_layout.addWidget(self._element_legend)
        # Put the scientific viewport directly after Fit/Fullscreen. On short
        # screens, descriptive and optional controls remain scrollable below
        # the model instead of pushing the entire model below the fixed footer.
        preview_layout.removeItem(feedback_row)
        preview_layout.removeWidget(self._comparison_label)
        preview_layout.insertWidget(1,preview_canvas,1)
        preview_layout.addLayout(feedback_row)
        preview_layout.addWidget(self._comparison_label)

        self._fit_button.clicked.connect(self._request_preview_fit)
        self._previous_cycle_button.clicked.connect(lambda: self._step_cycle(-1))
        self._next_cycle_button.clicked.connect(lambda: self._step_cycle(1))
        self._latest_cycle_button.clicked.connect(self._select_latest_cycle)
        self._reset_button.clicked.connect(self._reset_preview)
        self._auto_rotate_button.toggled.connect(self._toggle_auto_rotate)
        self._add_atoms_button.clicked.connect(lambda: self._change_threshold(True))
        self._remove_atoms_button.clicked.connect(lambda: self._change_threshold(False))
        self._fullscreen_button.clicked.connect(self._open_fullscreen)
        self._molecule_button.toggled.connect(
            lambda checked: checked and self._set_view_mode("molecule")
        )
        self._cell_button.toggled.connect(
            lambda checked: checked and self._set_view_mode("cell")
        )
        self._camera = StructureCameraController(
            preview_canvas,
            lambda: preview_host._structure_interactive_axes,
            fit=self._fit_preview,
            reset=self._reset_preview,
            orientation_changed=self._preview_orientation_changed,
            interaction=self._preview_camera_interaction,
            toggle_auto_rotate=lambda: self._auto_rotate_button.toggle(),
        )
        self._rotate_timer = QTimer(self)
        self._rotate_timer.timeout.connect(self._auto_rotate_tick)
        self._rotate_timer.start(60)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        # (Addendum 3.16.25 §8) the splitter's left side is a wrapper: the
        # candidate table (stack), then the recommendation rationale, then
        # the round-action row. The explanation of the selected round sits
        # directly under the table, using the panel space the old layout left
        # blank; leftover height stays as one band at the very bottom.
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(6)
        left_layout.addWidget(self._stack)
        left_layout.addWidget(reason_label)
        left_action_row = QHBoxLayout()
        left_action_row.setSpacing(6)
        left_action_row.addWidget(self._why_cycle_button)
        left_action_row.addWidget(self._execution_log_button)
        left_action_row.addStretch(1)
        left_layout.addLayout(left_action_row)
        left_layout.addStretch(1)
        splitter.addWidget(left_panel)
        splitter.addWidget(preview_section)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        # Let the preview controls and useful canvas determine the body minimum.
        # An explicit 150px floor suppresses QSplitter's child minimum hint and
        # leaves content outside the scrollable area's reported extent.
        content_layout.addWidget(splitter, 1)
        self._splitter = splitter
        self._splitter_user_resized = False
        self._setting_splitter_sizes = False
        splitter.splitterMoved.connect(self._on_splitter_moved)
        QTimer.singleShot(0, self._set_initial_splitter_sizes)

        self._selected_output_summary = QLabel("")
        self._selected_output_summary.setObjectName("selectedOutputSummary")
        self._selected_output_summary.setWordWrap(True)
        # (Addendum 3.16.17-B §2.6) compact one-row output summary that sits
        # directly beside the primary action button; the former wide two-line
        # block with a fixed 55 px height is gone. Long provenance text
        # belongs in the tooltip, not in the layout.
        self._selected_output_summary.setStyleSheet(
            "QLabel { background:#eef4ff; border:1px solid #b9cae8; border-radius:4px; "
            "padding:3px 8px; color:#142b55; font-size:9pt; }"
        )
        self._selected_output_summary.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        # One fixed footer owns both the selected-result statement and the
        # actions.  It sits outside the shrinking splitter/content region and
        # therefore always receives its complete sizeHint.
        footer = QWidget()
        footer.setObjectName("wizardFooter")
        footer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(14, 4, 14, 5)
        footer_layout.setSpacing(4)
        footer_layout.addWidget(self._warning_callout)
        button_row = QHBoxLayout()
        button_row.setSpacing(6)
        close_button = QPushButton("Return to Phase Studio")
        # Action labels must never be clipped: keep each button at least as
        # wide as its text so narrow footers cannot squeeze the glyphs.
        close_button.setMinimumWidth(close_button.sizeHint().width())
        button_row.addWidget(close_button)
        # (Addendum 3.16.25 §8) "Why this round?" and "View calculation log"
        # moved to the left panel under the candidate table; the footer keeps
        # only the dialog-level return action, the handoff identity and the
        # primary action.
        button_row.addStretch(1)
        button_row.addWidget(self._selected_output_summary, 1)
        button_row.addWidget(action_button)
        # (Addendum 3.16.23 §3) extremely narrow windows move the selected
        # output statement and the primary action to their own row; wide
        # dialogs keep the established single-row footer unchanged.
        action_row = QHBoxLayout()
        action_row.setSpacing(6)
        footer_layout.addLayout(button_row)
        footer_layout.addLayout(action_row)
        self._footer_button_row = button_row
        self._footer_action_row = action_row
        outer_layout.addWidget(footer, 0)
        self._footer = footer
        self._close_button = close_button
        close_button.clicked.connect(self.reject)
        action_button.clicked.connect(self.accept)

        self._initializing_selection = True
        self._source_explicit = False
        self._active_source = initial_source if initial_source in self._views else next(iter(self._views))
        self._sharped_expected = sharped_tab_available
        self._automatic_fallback = False
        # (Addendum 3.16.18 §2) FORBIDDEN SILENT FALLBACK REMOVED: when the
        # Jana2020 context expects SharpED results, the selector never
        # silently switches to a charge-flipping solution because no
        # completed SharpED structure exists. The dialog stays on the SharpED
        # view; the summary and warning callout state the unavailability, the
        # primary action stays disabled and accept() refuses to hand anything
        # off. A superflip-only view (explicit superflip-only recycle run,
        # no SharED family at all) is an explicit workflow choice, never a
        # substitution. The standalone application keeps both families.
        if self._superflip_btn is not None:
            (self._superflip_btn if self._active_source == "superflip" else self._sharped_btn).setChecked(True)
        else:
            self._output_description = QLabel("")
            self._output_description.setVisible(False)
            self._apply_source(self._active_source)

        # Clamp only after every child and its minimumSizeHint exists.  Repeat
        # once after the window manager supplies the final native frame.
        self.layout().activate()
        self._apply_safe_initial_geometry()
        QTimer.singleShot(0, self._clamp_after_show)
        self._initializing_selection = False
        self._feedback_timer = QTimer(self)
        self._feedback_timer.timeout.connect(self.refresh_feedback)
        self._feedback_timer.start(1000)

    def refresh_feedback(self):
        """Refresh only diagnostic widgets; never rerender, retune or reselect a candidate."""
        if self._closed:return
        from .feedback_selection import selected_input,compact_summary
        reports=self._feedback_history.reports()
        show=self._feedback_configured or bool(reports)
        # (Addendum 3.16.17-B §2.5) when Map Feedback was not used, its
        # history is not part of the main layout at all: no dead label, no
        # disabled details button, no 'Unavailable' placeholder strings.
        if not show:
            self._feedback_label.setVisible(False)
            self._feedback_details_button.setVisible(False)
            self._feedback_label.setText("")
            return
        self._feedback_label.setVisible(True)
        self._feedback_details_button.setVisible(True)
        for view in self._views.values():
            table=view.table
            column=next((i for i in range(table.columnCount())
                         if table.horizontalHeaderItem(i).text()==_MAP_FEEDBACK_COLUMN_LABEL),None)
            if show and column is None:
                column=table.columnCount();table.insertColumn(column)
                table.setHorizontalHeaderItem(column,QTableWidgetItem(_MAP_FEEDBACK_COLUMN_LABEL))
                table.horizontalHeader().setSectionResizeMode(column,QHeaderView.Interactive)
                table.setColumnWidth(column,80)
            if column is None:continue
            table.horizontalHeaderItem(column).setToolTip(_MAP_FEEDBACK_COLUMN_TOOLTIP)
            for row,candidate in enumerate(view.ordered):
                data=selected_input(reports,candidate.cycle)
                legacy=[]
                for value,label in ((candidate.map_feedback_change_percent,'intensity-correction'),
                                    (candidate.powder_feedback_change_percent,'powder-group')):
                    if value is not None:legacy.append(f'Recorded legacy {label} mean feeding this cycle: {value:.12g}%. Separate population; detailed changes may be unavailable.')
                if legacy:data=data|dict(text=data['text']+'\n'+'\n'.join(legacy))
                marker={'Unavailable':'N/A','Not yet reached':'Later','Original input':'Original',
                        'Scientific error':'Error'}.get(data['status'],data['status'])
                item=table.item(row,column)
                if item is None:
                    item=QTableWidgetItem();item.setData(Qt.UserRole,row);table.setItem(row,column,item)
                item.setText(marker);item.setToolTip(data['text']);item.setData(Qt.AccessibleDescriptionRole,data['text'])
        candidate=self.selected_candidate
        data=selected_input(reports,candidate.cycle) if candidate is not None else None
        text=data['text'] if data else 'Select a completed candidate to inspect its reflection input.'
        concise=compact_summary(data) if data else text
        if candidate is not None and self._log_directory is not None and (not reports or data['status'] in ('Disabled','Original input')):
            from .run_review import PersistedRunReview,disabled_feedback_summary
            manifest=PersistedRunReview(self._log_directory).manifest
            record=(manifest.get('cycles') or {}).get(str(candidate.cycle),{})
            disabled=disabled_feedback_summary(manifest,record)
            if disabled:
                concise=disabled
                text=disabled+'\n'+text
        # (Addendum 3.16.17-B §2.5) dead placeholder strings never reach the
        # layout; only lines carrying real provenance are displayed.
        concise = "\n".join(
            line for line in str(concise).splitlines()
            if line.strip() and line.strip() not in {
                "Unavailable", "Detailed changes unavailable", "Cumulative unavailable"})
        self._feedback_label.setText(concise)
        self._feedback_label.setToolTip(text)
        self._feedback_label.setAccessibleName(text)
        self._feedback_details_button.setEnabled(bool(reports) and candidate is not None)
        self._feedback_details_button.setToolTip('Inspect recorded operation history and cumulative input differences. '+self._feedback_history.error)

    def _open_feedback_details(self):
        from .feedback_diagnostics_ui import FeedbackDiagnosticsDialog
        reports=self._feedback_history.reports()
        candidate=self.selected_candidate
        if not reports or candidate is None:return
        dialog=FeedbackDiagnosticsDialog(self,reports,self._feedback_history.directory or Path('.'))
        index=dialog.cycle.findData(candidate.cycle-1)
        dialog.cycle.setCurrentIndex(index)
        dialog.setWindowTitle(f'Map Feedback history · selected input cycle {candidate.cycle}')
        self._feedback_dialog=dialog
        dialog.show()

    def _apply_safe_initial_geometry(self) -> None:
        apply_safe_dialog_geometry(
            self, 1120, 640, width_fraction=0.90, height_fraction=0.90,
        )
        # This is the measured practical minimum for the compact header,
        # toolbar, 150 px scientific canvas, and fixed handoff footer.  On a
        # shorter work area, retain the largest safe initial height instead.
        # Reserve the added diagnostic strip on normal monitors; short
        # work areas keep the footer fixed and scroll only the content.
        self.setMinimumHeight(min(520,max(1,self.available_geometry_at_open.height()-48)))

    def _clamp_after_show(self) -> None:
        clamp_window_to_available_screen(
            self, width_fraction=0.90, height_fraction=0.90,
            center_if_resized=True,
        )

    # Narrow-mode thresholds. Must stay ABOVE the desktop floor that
    # fit_dialog_to_available_screen() pins on ordinary monitors (the
    # min(760, target) class): while the wide layout is active the dialog
    # cannot shrink below that floor, so a lower threshold could never
    # trigger. 800 px flips to the stacked layout just before the wall.
    _NARROW_BODY_WIDTH = 800
    _NARROW_FOOTER_WIDTH = 800

    def _update_narrow_layout(self) -> None:
        """(Addendum 3.16.23 §3) responsive fallback for extremely narrow
        windows.  Below the combined scientific minimum of the candidate
        table and the structure preview the splitter stacks the table above
        the preview, the footer wraps its summary and primary action to a
        second row, and the desktop-geometry floor is relaxed to the
        stacked layout's own minimum, so every essential control stays
        fully visible without clipping.  Restoring width returns the
        established wide layout; its visual identity is untouched.
        """
        summary = getattr(self, '_selected_output_summary', None)
        rows = getattr(self, '_footer_button_row', None)
        if summary is not None and rows is not None:
            narrow_footer = self.width() < self._NARROW_FOOTER_WIDTH
            in_wide_row = rows.indexOf(self._selected_output_summary) >= 0
            if narrow_footer and in_wide_row:
                rows.removeWidget(self._selected_output_summary)
                rows.removeWidget(self._action_button)
                self._footer_action_row.addWidget(self._selected_output_summary, 1)
                self._footer_action_row.addWidget(self._action_button)
            elif not narrow_footer and not in_wide_row:
                self._footer_action_row.removeWidget(self._selected_output_summary)
                self._footer_action_row.removeWidget(self._action_button)
                rows.addWidget(self._selected_output_summary, 1)
                rows.addWidget(self._action_button)
        if getattr(self, '_splitter', None) is not None:
            target = Qt.Vertical if self.width() < self._NARROW_BODY_WIDTH else Qt.Horizontal
            if self._splitter.orientation() != target:
                self._splitter.setOrientation(target)
                if target is Qt.Vertical:
                    if getattr(self, '_wide_minimum_size', None) is None:
                        self._wide_minimum_size = self.minimumSize()
                    # (Addendum 3.16.23 §2/§3, Astra batch 3) in the stacked
                    # narrow layout the expanding canvas sits above the view
                    # toolbar and metadata caption, pushing both below the
                    # first visible screenful. Move the canvas below the
                    # caption so the inspection controls stay in view and the
                    # canvas takes the remaining area; wide mode restores the
                    # established canvas-first order untouched.
                    self._reorder_preview_canvas(stacked=True)

                    def _relax_minimum():
                        # Deferred one event-loop turn: the layout's minimum
                        # right after the orientation flip is still the wide
                        # value; the settled stacked minimum governs instead.
                        if self._splitter is not None and self._splitter.orientation() is Qt.Vertical:
                            layout = self.layout()
                            self.setMinimumSize(layout.minimumSize() if layout is not None else QSize(460, 400))
                    QTimer.singleShot(0, _relax_minimum)
                else:
                    wide = getattr(self, '_wide_minimum_size', None)
                    if wide is not None:
                        self.setMinimumSize(wide)
                    self._reorder_preview_canvas(stacked=False)
                self._set_initial_splitter_sizes()

    def _reorder_preview_canvas(self, stacked: bool) -> None:
        """(Addendum 3.16.23 §3) canvas position follows the body orientation.

        Wide layout (established identity): heading, canvas, toolbar, caption.
        Stacked narrow layout: heading, toolbar, caption, canvas, then the
        remaining rows -- the inspection controls must not fall below the
        first screenful behind the expanding canvas.
        """
        canvas = getattr(self, '_preview_canvas', None)
        caption_row = getattr(self, '_metadata_row_layout', None)
        if canvas is None or caption_row is None:
            return
        layout = canvas.parentWidget().layout()
        if layout is None:
            return
        anchor_index = layout.indexOf(caption_row)
        if anchor_index < 0:
            return
        target_index = anchor_index + 1 if stacked else 1
        if layout.indexOf(canvas) != target_index:
            layout.removeWidget(canvas)
            layout.insertWidget(target_index, canvas, 1)

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        self._update_narrow_layout()
        if hasattr(self,'_feedback_label'):
            self._feedback_label.setMaxLines(2 if self.height()<800 else 3)
        if hasattr(self, "_element_legend"):
            # Composition and EDMA state remain visible at every size; the
            # redundant color key yields first on short work areas.
            self._element_legend.setVisible(self.height() >= 800)
        if hasattr(self, "_camera_hint"):
            self._camera_hint.setVisible(self.height() >= 800)
        if hasattr(self, "_reason_label"):
            # (3.16.17-B §2.2) the rationale stays beside the table on normal
            # work areas; only genuinely short windows yield it to the canvas.
            self._reason_label.setVisible(self.height() >= 700 and bool(self._reason_label.text().strip()))
        if hasattr(self, "_splitter") and not getattr(self, "_splitter_user_resized", False):
            QTimer.singleShot(0, self._set_initial_splitter_sizes)
        if hasattr(self, '_preview_section'):
            QTimer.singleShot(0, self._sync_preview_extent)
        if hasattr(self, "_preview_fit_timer") and not self._preview_user_interacted:
            self._preview_fit_timer.start()

    def _open_fullscreen(self) -> None:
        family = "Charge-flipping solution" if self._active_source == "superflip" else "Initial atomic model"
        self._fullscreen_button.setVisible(False)
        previous = self._detached_viewer
        self._detached_viewer = show_detached_viewer(
            self, self._preview_section, f"{family} — Round {self.selected_candidate.cycle}" if self.selected_candidate else family, self._detached_viewer,
        )
        if self._detached_viewer is not previous:
            self._detached_viewer.finished.connect(self._restore_fullscreen_action)
        self._sync_detached_identity(self.selected_candidate)
        # Detach the existing view without replacing its selected candidate,
        # threshold, representation or deliberately chosen camera.

    def _restore_fullscreen_action(self, _result: int = 0) -> None:
        self._fullscreen_button.setVisible(True)

    def _change_threshold(self, add_atoms: bool) -> None:
        candidate = self.selected_candidate
        if candidate is None:
            return
        if self._adjust_threshold_async is not None:
            def completed(updated, report, request) -> None:
                self._apply_async_threshold_result(candidate, updated, report, request)
            request = self._adjust_threshold_async(candidate, add_atoms, completed)
            if request is not None:
                self._pending_thresholds[self._threshold_key(candidate)] = request
                self._threshold_status.setText(
                    f"EDMA {float(request.threshold):.2f} σ · updating… "
                    f"Current handoff: EDMA {float(candidate.edma_sigma):.2f} σ"
                )
                self._sync_action_button()
            return
        if self._adjust_threshold is None:
            return
        updated = self._adjust_threshold(candidate, add_atoms)
        if updated is None:
            return
        view = self._views[self._active_source]
        try:
            index = view.ordered.index(candidate)
        except ValueError:
            return
        view.ordered[index] = updated
        view.selected = updated
        self._render_preview(updated)
        self._sync_action_button()

    def _apply_async_threshold_result(self, original, updated, report, request) -> None:
        if self._closed:
            return
        key = self._threshold_key(original)
        if self._pending_thresholds.get(key) is not request:
            return
        self._pending_thresholds.pop(key, None)
        if report is not None:
            if self.selected_candidate is not None and self._threshold_key(self.selected_candidate) == key:
                self._threshold_status.setText(
                    "EDMA threshold update failed. Previous completed structure retained. "
                    "Review Calculation log for the cause and recovery details."
                )
            self._sync_action_button()
            return
        if updated is None:
            self._sync_action_button()
            return
        if self._threshold_key(updated) != key:
            self._sync_action_button()
            return
        if updated.edma_sigma is None or not math.isclose(float(updated.edma_sigma), float(request.threshold), abs_tol=1e-9, rel_tol=0):
            self._threshold_status.setText("Discarded an EDMA completion for a different threshold. Previous completed structure retained.")
            self._sync_action_button()
            return
        view = self._views.get(original.source)
        if view is None:
            return
        index = next((
            i for i, item in enumerate(view.ordered)
            if item.cycle == original.cycle and item.map_sha256 == original.map_sha256
        ), None)
        if index is None:
            return
        if view.ordered[index] != original:
            self._sync_action_button()
            return  # An older completed generation cannot replace a newer one.
        was_selected = view.selected is not None and (
            view.selected.cycle == original.cycle
            and view.selected.map_sha256 == original.map_sha256
        )
        view.ordered[index] = updated
        if was_selected:
            view.selected = updated
        if was_selected and self._active_source == original.source:
            self._render_preview(updated)
        self._sync_action_button()

    @staticmethod
    def _threshold_key(candidate: ResultCandidate) -> tuple:
        return (candidate.run_id, candidate.source, candidate.cycle,
                candidate.map_sha256 or candidate.map_path)

    def done(self, result: int) -> None:
        self._closed = True
        detached = getattr(self,'_detached_viewer',None)
        if detached is not None and not detached._restored:
            detached.close()
        super().done(result)

    def _set_initial_splitter_sizes(self) -> None:
        """Allocate enough table width for headings, then give preview the rest."""
        view = self._views.get(self._active_source)
        if view is None:
            return
        if self._splitter.orientation() == Qt.Vertical:
            # (Addendum 3.16.23 §3) narrow stacked layout: the candidate
            # table keeps a compact readable band, the preview the rest.
            available = max(1, self._splitter.height() - self._splitter.handleWidth())
            table_height = min(max(132, int(available * 0.34)), max(1, available - 160))
            self._setting_splitter_sizes = True
            try:
                self._splitter.setSizes([table_height, max(1, available - table_height)])
            finally:
                self._setting_splitter_sizes = False
            return
        table = view.table
        header = table.horizontalHeader()
        table_width = sum(
            max(table.sizeHintForColumn(column), header.sectionSizeHint(column))
            for column in range(table.columnCount())
        ) + table.frameWidth() * 2 + table.verticalScrollBar().sizeHint().width() + 8
        required_width = (
            sum(table.columnWidth(column) for column in range(table.columnCount()))
            + table.frameWidth() * 2 + table.verticalScrollBar().sizeHint().width() + 4
        )
        available = max(1, self._splitter.width() - self._splitter.handleWidth())
        minimum_preview = max(360, int(available * 0.60))
        # The candidate table is supporting evidence; the scientific viewer
        # remains the dominant 66-70% of the dialog while retaining enough room
        # for every compact heading.
        try:
            share = float(QSettings('PhaseStudio','PhaseStudio').value('viewer/resultSelectionTableShare', .33))
            share = max(.20,min(.50,share)) if math.isfinite(share) else .33
        except (ValueError,TypeError):
            share = .33
        table_width = int(available * share)
        table_width = max(table_width, min(required_width,320))
        table_width = min(table_width, max(1, available - minimum_preview))
        self._setting_splitter_sizes = True
        try:
            self._splitter.setSizes([table_width, max(1, available - table_width)])
        finally:
            self._setting_splitter_sizes = False

    def _on_splitter_moved(self, *_args) -> None:
        if not self._setting_splitter_sizes:
            self._splitter_user_resized = True
            sizes = self._splitter.sizes()
            if sum(sizes)>0:
                settings = QSettings('PhaseStudio','PhaseStudio')
                settings.setValue('viewer/resultSelectionTableShare', sizes[0]/sum(sizes))
                settings.sync()

    @property
    def selected_candidate(self) -> Optional[ResultCandidate]:
        accepted = getattr(self, '_accepted_selection', None)
        if accepted is not None:
            return accepted.candidate
        view = self._views.get(self._active_source)
        return view.selected if view is not None else None

    @property
    def selection_snapshot(self) -> CandidateSelection:
        candidate = self.selected_candidate
        return candidate_selection(candidate, jana=self._jana_context,
            pending=candidate is not None and self._threshold_key(candidate) in self._pending_thresholds)

    def accept(self) -> None:
        snapshot = self.selection_snapshot
        rendered = getattr(self, '_resolved_preview', None)
        if self._jana_context and self._sharped_expected and snapshot.candidate is not None \
                and getattr(snapshot.candidate, 'source', None) == 'superflip':
            # (Addendum 3.16.18 §2) hard handoff guard: a charge-flipping
            # solution must never be passed to Jana2020 in place of an
            # unavailable SharpED result.
            self.set_fallback_message(
                "No completed SharpED structure is available. A charge-flipping solution "
                "cannot be passed to Jana2020 in this mode; nothing will be handed off.")
            self._action_button.setEnabled(False)
            return
        if not snapshot.ready:
            self._sync_action_button()
            return  # Keep the explanation visible; never substitute another row.
        if snapshot.geometry and (rendered is None or rendered.identity != snapshot.identity):
            self._selected_output_summary.setText('Selected scientific structure is inconsistent with the preview. Reselect the candidate before passing it to Jana2020.')
            self._action_button.setEnabled(False)
            return
        self._accepted_selection = snapshot
        super().accept()

    def selection_state(self) -> dict:
        return {"source": self._active_source if self._source_explicit else None, "mode": self._view_mode,
                "fallback_shown": self._automatic_fallback,
                "rotate": self._auto_rotate_enabled,
                "candidates": {source: self._threshold_key(view.selected)
                               for source, view in self._views.items() if view.selected and view.manually_selected}}

    def restore_selection(self, state: dict) -> None:
        self._automatic_fallback = False
        for source, identity in state.get("candidates", {}).items():
            view = self._views.get(source)
            if view is not None:
                for row, candidate in enumerate(view.ordered):
                    if self._threshold_key(candidate) == identity:
                        view.table.selectRow(row)
                        break
        self._auto_rotate_button.setChecked(state.get("rotate", True))
        mode = state.get("mode", "molecule")
        (self._cell_button if mode == "cell" else self._molecule_button).setChecked(True)
        source = state.get("source")
        if source == "superflip" and self._jana_context and self._sharped_expected:
            # (Addendum 3.16.18 §2) never restore a charge-flipping selection
            # into the Jana2020 handoff dialog when SharpED results are
            # expected, even from a previous session's state.
            source = None
        if source in self._views:
            button = self._superflip_btn if source == "superflip" else self._sharped_btn
            if button is not None:
                button.setChecked(True)
            self._apply_source(source)
        self._automatic_fallback = False
        self._sync_action_button()

    def set_fallback_message(self, message: str) -> None:
        self._fallback_message = message
        self._warning_callout.setText(html.escape(message))
        self._warning_callout.show()

    def set_sharped_expected(self, *, automatic: bool) -> None:
        self._sharped_expected = True
        self._automatic_fallback = automatic and self.active_source == 'superflip'
        self._sync_action_button()

    def _show_empty_preview(self, candidate=None, reason="") -> None:
        self._current_candidate = candidate
        self._resolved_preview = None
        self._sync_detached_identity(candidate)
        self.preview_candidate_id = ""
        self.preview_structure_hash = ""
        self._preview_fit = None
        self._preview_host._structure_interactive_axes = []
        self._preview_figure.clear()
        self._preview_figure.text(.5, .5, "No completed structure is available for this selection.",
            ha="center", va="center", fontfamily="Segoe UI", wrap=True)
        self._metadata_label.setText(html.escape(reason))
        self._candidate_detail_rows=()
        self._candidate_info.setEnabled(False)
        self._threshold_status.clear()
        self._element_legend.clear()
        self._preview_canvas.draw_idle()

    def _open_execution_log(self):
        if self._log_directory is None:return
        from .run_log_viewer import RunLogViewer
        if self._run_log_viewer is None:
            self._run_log_viewer=RunLogViewer(self,self._log_directory)
        self._run_log_viewer.set_candidate(self.selected_candidate)
        self._run_log_viewer.show();self._run_log_viewer.raise_()

    def _show_recommendation_details(self):
        from .recommendation_ui import RecommendationDialog
        recommendation=self.active_recommendation
        if recommendation is not None:
            self._recommendation_dialog = RecommendationDialog(self, recommendation)
            self._recommendation_dialog.exec()

    def _show_detail_rows(self,title,rows):
        show_candidate_details(self,title,rows)

    def _show_candidate_details(self):
        rows=getattr(self,'_candidate_detail_rows',())
        if not rows:return
        candidate=self.selected_candidate
        if self._transfer_details_provider and candidate:
            rows=tuple(rows)+tuple(self._transfer_details_provider(candidate))
        self._show_detail_rows('Displayed candidate and transfer identity',rows)

    @property
    def active_source(self) -> str:
        return self._active_source

    @property
    def active_recommendation(self) -> Optional[ResultRecommendation]:
        view = self._views.get(self._active_source)
        return view.recommendation if view is not None else None

    def _apply_source(self, source: str) -> None:
        """Switch which source's table/summary/warning/preview is visible.
        Called only from the switch buttons' own toggled signal (or once,
        directly, when there is only one source and no switch at all) --
        never implicitly, so the active source only ever changes on an
        explicit user action."""
        view = self._views.get(source)
        if view is None:
            return
        if not self._initializing_selection:
            self._automatic_fallback = False
            self._source_explicit = True
        self._active_source = source
        self._stack.setCurrentWidget(view.container)
        # (Addendum 3.16.27 §7, Astra §9) the whole six-row grid compresses
        # to one context line; every former row is either visible here,
        # stated more precisely in the table, or one hover away. The
        # assessment label is the visible statement of HOW the ranking was
        # assessed ("Reference-free · no holdout" and friends) — it replaces
        # the former separate reference/holdout rows instead of duplicating
        # them; the holdout reflection count stays because it is data.
        completed = sum(c.usable_map and Path(c.map_path).is_file() for c in view.ordered)
        free_count = max((candidate.metrics.n_free_reflections for candidate in view.ordered), default=0)
        segments = [
            self._source_title(source),
            f"{completed} completed map{'' if completed == 1 else 's'}",
            self._definition.assessment_label,
        ]
        if free_count:
            segments.append(f"Holdout 5% · {free_count} reflections")
        self._summary_line.setText(" · ".join(segments))
        family_explanation = (
            "Superflip phase solution from the selected completed cycle. "
            "The EDMA structure below is extracted from the corresponding Superflip map."
            if source == "superflip" else
            "SharpED-processed map and EDMA structure from the selected completed cycle."
        )
        # (Addendum 3.16.27 §7) the former six form rows stay one hover away:
        # assessment definition, the completed-maps count semantics, the
        # source family and the holdout state.
        self._summary_line.setToolTip(
            f"{self._definition.assessment_label}: {self._definition.description}\n"
            "The count lists available completed source maps, not the overall workflow round count; "
            "metrics-only rows remain available for inspection.\n"
            + family_explanation
            + ("\nA held-out reflection set participates in the ranking; selecting the best round reuses this validation set." if free_count else
               "\nNo holdout: the ranking is not independent validation; refine against the measured data.")
        )
        self._reason_label.setText("★ " + view.recommendation.reason)
        self._reason_label.setVisible(True)
        explanation = (view.recommendation.reason + " Compare within this family in order: "
            + " → ".join(metric.label for metric in self._definition.primary_metrics)
            + ". Each later metric breaks ties only (tolerance 1 × 10⁻¹²). Missing tie-breakers are skipped. "
              "Remaining ties prefer a complete result, then the earliest cycle. Values shown are rounded; hover for precision.")
        view.table.setToolTip("★ marks the recommendation; the highlighted row is selected. " + explanation)
        warning_text = result_warning_callout_text(source, self._map_feedback_intensity_enabled)
        self._warning_callout.setVisible(True)
        if warning_text is not None:
            self._warning_callout.setText(f"<b>Validation required</b> · {warning_text}")
            self._warning_callout.setToolTip(warning_text)
        else:
            self._warning_callout.setText("<b>Phase assessment</b> · Imposed amplitude agreement does not independently validate phases. Inspect and refine against original measured data.")
            self._warning_callout.setToolTip("Imposed amplitude agreement does not independently validate phases. Inspect and refine against original measured data.")
        if view.selected is not None:
            self._render_preview(view.selected)
        else:
            self._show_empty_preview(reason="Select a completed candidate, or return to Phase Studio to review the run.")
        self._sync_action_button()

    def _on_source_table_selection_changed(self, source: str) -> None:
        if self._closed:
            return
        view = self._views.get(source)
        if view is None:
            return
        candidate = view.current_row_candidate()
        if candidate is None:
            return
        view.selected = candidate
        view.manually_selected = True
        if source != self._active_source:
            # A background table's selection changing must never touch the
            # preview or action button of whichever source is on screen.
            return
        self._render_preview(candidate)
        self._sync_action_button()

    def _sync_action_button(self) -> None:
        if self._run_log_viewer is not None:self._run_log_viewer.set_candidate(self.selected_candidate)
        if self._log_directory is not None:
            from .run_review import PersistedRunReview,workflow_status_text
            manifest=PersistedRunReview(self._log_directory).manifest
            self._run_status_label.setText(workflow_status_text(manifest) if manifest else 'Persisted workflow state unavailable.')
            self._run_status_label.setVisible(bool(manifest))
        self.refresh_feedback()
        candidate = self.selected_candidate
        pending = candidate is not None and self._threshold_key(candidate) in self._pending_thresholds
        snapshot = self.selection_snapshot
        self._action_button.setEnabled(snapshot.ready)
        self._action_button.setToolTip(snapshot.reason)
        for button in (self._fit_button, self._fullscreen_button, self._reset_button,
                       self._molecule_button, self._cell_button, self._auto_rotate_button):
            button.setEnabled(snapshot.geometry)
        usable_structure = candidate.usable_structure if candidate is not None else True
        if (self._jana_context and self._sharped_expected and not snapshot.ready
                and self._views.get('deblurred') is not None
                and not any(candidate_selection(c, jana=True).ready
                            for c in self._views['deblurred'].ordered)):
            # (Addendum 3.16.18 §2) explicit, unambiguous explanation instead
            # of the removed silent substitution: state that nothing can be
            # handed off to Jana2020 and why. Only shown in the Jana context
            # that expects SharpED results, when no SharED candidate is ready.
            self.set_fallback_message(
                "No completed SharpED structure is available. Nothing will be passed to "
                "Jana2020; charge-flipping solutions are not handoff candidates in this mode.")
        self._action_button.setText(
            "Pass to Jana2020" if self._jana_context else
            ("Save map and model" if usable_structure else "Save available result")
        )
        threshold_available = (
            snapshot.geometry and candidate is not None and candidate.edma_enabled and candidate.edma_sigma is not None
            and (self._adjust_threshold is not None or self._adjust_threshold_async is not None)
        )
        self._add_atoms_button.setEnabled(threshold_available and not pending)
        self._remove_atoms_button.setEnabled(threshold_available and not pending)
        if candidate is not None and (snapshot.ready or snapshot.pending):
            family = "Charge-flipping solution" if candidate.source == "superflip" else "Initial atomic model"
            threshold = (
                f" · EDMA {candidate.edma_sigma:.2f} σ"
                if candidate.edma_enabled and candidate.edma_sigma is not None else ""
            )
            detected = candidate.detected_atom_count if candidate.detected_atom_count is not None else "n/a"
            model_count = candidate.jana_model_site_count if candidate.jana_model_site_count is not None else "n/a"
            # (Addendum 3.16.17-B §2.6) ONE compact line beside the primary
            # (Addendum 3.16.25 §8) compact handoff identity: what will be
            # transferred, in one line -- round, model, native site count and
            # reflection provenance. The EDMA threshold stays with the
            # threshold control in the preview toolbar; the full scientific
            # detail (site-count distinctions, native selection) stays in
            # the tooltip and the Details dialog. The preview-vs-model
            # mismatch keeps its explicit warning line below.
            identity_parts = [f"Round {candidate.cycle}"]
            if candidate.sharped_model:
                identity_parts.append(html.escape(candidate.sharped_model))
            elif candidate.source == "superflip":
                identity_parts.append("Superflip")
            if isinstance(model_count, int):
                identity_parts.append(
                    f"{model_count} atomic {'site' if model_count == 1 else 'sites'}"
                )
            provenance_short = (
                html.escape(candidate.reflection_input_provenance)
                if candidate.reflection_input_provenance else "original reflections"
            )
            identity_parts.append(provenance_short)
            self._selected_output_summary.setText(
                f"<b>{'Selected for Jana2020' if self._jana_context else 'Selected for export'}</b>"
                f"<br>{' · '.join(identity_parts)}"
            )
            transfer = (
                "Scientific map + corresponding Jana model will be passed to Jana2020."
                if self._jana_context and candidate.edma_enabled else
                "EDMA disabled — Jana2020 will determine the structure from the map."
                if self._jana_context else ""
            )
            provenance = (
                f" · {html.escape(candidate.reflection_input_provenance)}"
                if candidate.reflection_input_provenance else ""
            )
            detail = (
                f"Selected for {'Jana2020' if self._jana_context else 'export'}: "
                f"{family} · Round {candidate.cycle}{threshold}{provenance}"
                f" · Preview: {detected} CIF {'site' if detected == 1 else 'sites'}"
                f" · Jana model: {model_count} atomic {'site' if model_count == 1 else 'sites'} (native EDMA selection)"
                + (f"\n{transfer}" if transfer else "")
                # (Addendum 3.16.27 §7) the star legend lives on the table's
                # hover help; repeating it here was one copy too many. The
                # not-independent-validation caveat stays.
                + "\nReference-backed ranking is not independent validation; refine against the measured data."
            )
            self._selected_output_summary.setToolTip(detail)
        else:
            self._selected_output_summary.setText(
                "<b>No result is ready to pass to Jana2020.</b> " + html.escape(snapshot.reason)
                if self._jana_context else "No result is ready for export. " + html.escape(snapshot.reason))
            self._selected_output_summary.setToolTip(html.escape(snapshot.reason))
        if candidate is not None:
            view = self._views[self._active_source]
            row = view.table.currentRow()
            if row >= 0:
                view.table.item(row, 1).setToolTip(f"Round {candidate.cycle} · {snapshot.reason}")
            recommended = view.recommendation.recommended_candidate
            if snapshot.ready and recommended is not None and candidate != recommended and not candidate_selection(recommended, jana=self._jana_context).ready:
                explanation = f"Scientific recommendation Round {recommended.cycle} is not handoff-ready. " + (
                    f"Selected the highest-ranked ready candidate, Round {candidate.cycle}."
                    if not view.manually_selected else f"Your selected Round {candidate.cycle} is ready.")
                self._selected_output_summary.setToolTip(explanation)
                self._selected_output_summary.setText(self._selected_output_summary.text() + "<br>" + explanation)
            # (Addendum 3.16.27 §7) no else-branch tooltip overwrite: the rich
            # export identity set above (family, round, EDMA threshold,
            # provenance, site counts, transfer note, star legend and the
            # not-independent-validation caveat) must stay available; it
            # already contains the star legend this branch used to repeat.
        view = self._views.get(self._active_source)
        row = view.table.currentRow() if view is not None else -1
        count = len(view.ordered) if view is not None else 0
        self._previous_cycle_button.setEnabled(row > 0)
        self._next_cycle_button.setEnabled(0 <= row < count - 1)
        self._latest_cycle_button.setEnabled(count > 0 and row != count - 1)
        self._latest_cycle_button.setChecked(count > 0 and row == count - 1)

    def _step_cycle(self, direction: int) -> None:
        view = self._views.get(self._active_source)
        if view is None or not view.ordered:
            return
        row = view.table.currentRow()
        target = max(0, min(len(view.ordered) - 1, row + int(direction)))
        view.table.selectRow(target)

    def _select_latest_cycle(self) -> None:
        view = self._views.get(self._active_source)
        if view is not None and view.ordered:
            view.table.selectRow(len(view.ordered) - 1)

    def _set_view_mode(self, mode: str) -> None:
        self._view_mode = "cell" if mode == "cell" else "molecule"
        if self._current_candidate is not None:
            self._render_preview(self._current_candidate)

    def _request_preview_fit(self) -> None:
        self._preview_user_interacted = False
        self._fit_preview()

    def _schedule_preview_fit(self) -> None:
        """Fit after Qt resolves the canvas, coalescing resize bursts."""
        self._sync_preview_extent()
        self._preview_fit_timer.start()

    def _sync_preview_extent(self) -> None:
        # QSplitter does not propagate wrapped child layouts' height-for-width
        # into a QScrollArea. Keep the complete preview in its scroll extent.
        layout = self._preview_section.layout()
        required = max(layout.minimumSize().height(), layout.heightForWidth(self._preview_section.width()))
        if self._preview_section.minimumHeight() != required:
            self._preview_section.setMinimumHeight(required)
        # Include late metadata/control reflow in the body's scroll extent.
        # (Addendum 3.16.28 §1/§4) never lower the splitter's explicit
        # minimum below its natural floor for the CURRENT orientation: in
        # the stacked narrow layout the splitter needs the candidate table's
        # floor PLUS the preview's, and pinning only the preview's `required`
        # made the body clip the section's lower rows under the footer.
        splitter_floor = max(required, self._splitter.minimumSizeHint().height())
        if self._splitter.minimumHeight() != splitter_floor:
            self._splitter.setMinimumHeight(splitter_floor)
            self._content_scroll.widget().layout().activate()
        # (Addendum 3.16.28 §1) the body rows above the splitter (source
        # switch, summary line, warning callout) are wrapping rows too:
        # their item minimums read as single-line heights, so the content
        # widget's own minimum under-reports and the scroll area clips the
        # section's bottom. Pin the body floor to the real wrapped extent
        # of every row plus the splitter's true floor.
        content = self._content_scroll.widget()
        body_layout = content.layout()
        above = 0
        rows = 0
        for i in range(body_layout.count()):
            item = body_layout.itemAt(i)
            if item is None or item.isEmpty():
                continue
            rows += 1
            if item.widget() is self._splitter:
                continue
            if item.hasHeightForWidth():
                above += item.heightForWidth(content.width())
            else:
                above += item.minimumSize().height()
        spacing = body_layout.spacing() or 0
        margins = body_layout.contentsMargins()
        body_floor = (
            above
            + splitter_floor
            + spacing * max(0, rows - 1)
            + margins.top()
            + margins.bottom()
        )
        if content.minimumHeight() != body_floor:
            content.setMinimumHeight(body_floor)

    def _on_preview_resize(self, _event) -> None:
        if not self._closed and not self._preview_user_interacted:
            self._schedule_preview_fit()

    def _fit_preview(self) -> None:
        if self._preview_user_interacted:
            return
        fit = getattr(self, "_preview_fit", None)
        if fit is None:
            return
        coords = getattr(self, "_preview_fit_coords", None)
        if coords is None:
            return
        # Fit against the actual rendered viewport rather than an earlier
        # pre-layout canvas extent. Scientific coordinates are unchanged.
        self._preview_canvas.draw()
        for axis in self._preview_host._structure_interactive_axes:
            fit_projected_structure(axis, coords)
        self._preview_canvas.draw_idle()

    def _reset_preview(self) -> None:
        host = self._preview_host
        host.structure_elev, host.structure_azim = 20.0, 35.0
        for axis in host._structure_interactive_axes:
            axis.view_init(elev=host.structure_elev, azim=host.structure_azim, roll=0.)
        self._preview_user_interacted = False
        self._fit_preview()

    def _toggle_auto_rotate(self, enabled: bool) -> None:
        self._auto_rotate_enabled = bool(enabled)
        self._auto_rotate_button.setText("Auto rotate: On" if enabled else "Auto rotate: Off")

    def _preview_orientation_changed(self, elev: float, azim: float, _source_axis) -> None:
        host = self._preview_host
        host.structure_elev, host.structure_azim = float(elev), float(azim)
        host.structure_roll = float(_source_axis.roll)
        for axis in host._structure_interactive_axes:
            axis.view_init(elev=elev, azim=azim, roll=host.structure_roll)
        host._update_structure_depth_cue(elev, azim)

    def _preview_camera_interaction(self, kind: str) -> None:
        if kind in {"rotate", "pan", "zoom"}:
            self._preview_user_interacted = True

    def _auto_rotate_tick(self) -> None:
        host = self._preview_host
        if not self._auto_rotate_enabled or not host._structure_interactive_axes or not self._camera.allow_auto_rotation():
            return
        host.structure_azim = (float(host.structure_azim) + 0.4) % 360.0
        for axis in host._structure_interactive_axes:
            axis.view_init(elev=host.structure_elev, azim=host.structure_azim, roll=axis.roll)
        host._update_structure_depth_cue(host.structure_elev,host.structure_azim)
        self._rotation_fit_tick = getattr(self,'_rotation_fit_tick',0)+1
        if not self._preview_user_interacted and self._rotation_fit_tick % 8 == 0:
            # Refit only at a real clipping risk, rather than solve a fit every frame.
            from mpl_toolkits.mplot3d import proj3d
            points = getattr(self,'_preview_fit_coords',None)
            if points is not None and len(points):
                for axis in host._structure_interactive_axes:
                    x,y,_ = proj3d.proj_transform(*np.asarray(points).T,axis.get_proj())
                    pixels = axis.transData.transform(np.column_stack((x,y)))
                    box = axis.get_position(original=True).transformed(axis.figure.transFigure)
                    if (pixels[:,0].min()<box.x0+4 or pixels[:,0].max()>box.x1-4 or
                        pixels[:,1].min()<box.y0+4 or pixels[:,1].max()>box.y1-4):
                        self._fit_preview()
        self._preview_canvas.draw_idle()

    def _on_preview_scroll(self, event) -> None:
        axis = getattr(event, "inaxes", None)
        if axis not in self._preview_host._structure_interactive_axes:
            return
        scale = 0.88 if getattr(event, "button", "") == "up" else 1.14
        limits = []
        for low, high in (axis.get_xlim3d(), axis.get_ylim3d(), axis.get_zlim3d()):
            center = (float(low) + float(high)) / 2.0
            half = (float(high) - float(low)) * scale / 2.0
            limits.append((center - half, center + half))
        for other in self._preview_host._structure_interactive_axes:
            self._preview_host._apply_structure_axis_limits(other, tuple(limits))
        self._preview_canvas.draw_idle()

    def _composition_display(self, composition: str):
        """Choose an honest composition label for the current preview.

        2.0.8 (Addendum 3.15.10 §6): EDMA element labels are composition
        assignments only when the run supplied an authoritative composition.
        Without one, they are density-ranked placeholders and must not be
        presented as confirmed chemistry -- detected independent sites are
        reported instead.
        """
        authoritative = str(self._authoritative_composition or "").strip()
        if authoritative and authoritative.upper() != "C N O":
            return "EDMA asymmetric-unit composition", str(composition or "")
        sites = composition_site_count(composition)
        if sites:
            return "Detected independent sites", f"{sites} independent sites (element types not assigned)"
        return "Composition", str(composition or "")

    def _candidate_presentation(self, candidate: ResultCandidate):
        from phase_studio.viewer_alignment import present_structure,comparison_policy,panel_summary

        path = Path(candidate.structure_path)
        stat = path.stat() if path.is_file() else None
        cache_key = (
            candidate.run_id, candidate.source, candidate.cycle, candidate.candidate_id,
            candidate.map_sha256, candidate.structure_sha256, candidate.edma_sigma,
            candidate.jana_model_sha256, candidate.unit_cell, candidate.space_group,
            str(path), getattr(stat, "st_mtime_ns", 0), getattr(stat, "st_size", 0),
            self._view_mode, candidate.edma_asu_composition,
            comparison_policy(),str(self._comparison_reference),
        )
        if cache_key in self._presentation_cache:
            self._set_comparison_data(self._comparison_data_cache[cache_key])
            return self._presentation_cache[cache_key]
        composition_label, composition = self._composition_display(candidate.edma_asu_composition)
        data = present_structure(
            path if candidate.usable_structure else None, self._view_mode,
            composition, composition_label,
            policy=comparison_policy(),reference_path=self._comparison_reference,
            metric_cell=self._preview_host.structure_cell,
        )
        self._comparison_data_cache[cache_key]=data
        self._set_comparison_data(data)
        result = (
            data["atoms"], data["coords"], data["bonds"], data["composition"],
            data["detected"], data["fit"], data["cell_segments"],
        )
        self._presentation_cache[cache_key] = result
        return result

    def _sync_detached_identity(self, candidate):
        detached = getattr(self, '_detached_viewer', None)
        if detached is not None and not detached._restored:
            family = ('Charge-flipping solution' if candidate.source == 'superflip' else 'Initial atomic model') if candidate else 'Structure unavailable'
            title = f'{family} — Round {candidate.cycle}' if candidate else family
            detached.setWindowTitle(title)
            detached.title_label.setText(title)
            detached.candidate_identity = CandidateSelection(candidate,False,False,'').identity

    def _update_selection_summary(self, candidate: Optional[ResultCandidate]) -> None:
        """(Addendum 3.16.20 §7) keep the under-table parameter summary in
        step with the selected result of the ACTIVE source only."""
        view = self._views.get(self._active_source)
        label = getattr(view, "selection_summary", None) if view is not None else None
        if label is None:
            return
        if candidate is None:
            label.setVisible(False)
            label.setText("")
            return
        definition = getattr(self, "_definition", None)
        text = selected_result_summary_text(
            candidate,
            result_selection_metric_columns(definition) if definition is not None else (),
        )
        label.setText(text)
        label.setVisible(bool(text))

    def _render_preview(self, candidate: ResultCandidate) -> None:
        from phase_studio.autosolve_window import structure_site_summary
        from .viewer_alignment import comparison_policy
        self._update_selection_summary(candidate)
        status = candidate_selection(candidate, jana=self._jana_context)
        if not status.geometry:
            self._show_empty_preview(candidate, status.reason)
            return
        previous = self._current_candidate
        palette=getattr(QApplication.instance(),'_phase_color_palette','phase')
        if (previous == candidate and getattr(self,'_rendered_view_mode',None)==self._view_mode
                and getattr(self,'_rendered_palette',None)==palette
                and getattr(self,'_rendered_comparison_policy',None)==comparison_policy()
                and getattr(self,'_resolved_preview',None) is not None):
            self._sync_detached_identity(candidate)
            return  # Identical immutable data: keep artists, camera and geometry.
        same_candidate = previous is not None and (
            previous.run_id, previous.source, previous.cycle, previous.map_sha256,
            self._view_mode
        ) == (
            candidate.run_id, candidate.source, candidate.cycle, candidate.map_sha256,
            getattr(self, "_rendered_view_mode", None)
        )
        old_axis = next(iter(self._preview_host._structure_interactive_axes), None)
        retained_camera = None
        if same_candidate and self._preview_user_interacted and old_axis is not None:
            retained_camera = (
                old_axis.get_xlim3d(), old_axis.get_ylim3d(), old_axis.get_zlim3d(),
                getattr(old_axis, "_phase_fit_zoom", 1.0),
            )
        if not same_candidate:
            self._preview_user_interacted = False
        self._rendered_view_mode = self._view_mode
        self._rendered_palette = palette
        self._rendered_comparison_policy=comparison_policy()
        self._current_candidate = candidate
        self._sync_detached_identity(candidate)
        self.preview_candidate_id = candidate.candidate_id
        self.preview_structure_hash = candidate.structure_sha256
        figure = self._preview_figure
        figure.clear()
        figure.patch.set_facecolor("#ffffff")
        host = self._preview_host
        host.structure_axes = []
        host._structure_interactive_axes = []
        host._structure_depth_artists = []
        try:
            atoms, coords, bonds, composition, detected_count, fit, cell_segments = self._candidate_presentation(candidate)
            self._resolved_preview = ResolvedCandidateSnapshot(status,self._view_mode,
                tuple((str(a.label),str(a.element),tuple(float(v) for v in a.frac)) for a in atoms),
                tuple(tuple(float(v) for v in row) for row in coords),tuple(tuple(b) for b in bonds),
                composition,int(detected_count),tuple(tuple(tuple(float(v) for v in row) for row in segment) for segment in cell_segments))
            composition_label, composition = self._composition_display(composition)
        except Exception:
            self._resolved_preview = None
            atoms, coords, bonds, composition, detected_count, fit, cell_segments = [], np.zeros((0, 3)), [], "", 0, None, []
            composition_label = "Composition"
            if getattr(self, "_count_warning_label", None) is not None:
                self._count_warning_label.setVisible(False)
        self._current_formula = composition
        self._preview_fit = fit
        self._preview_fit_coords = (
            np.vstack([coords, *cell_segments]) if cell_segments else coords
        )
        axis = figure.add_subplot(1, 1, 1, projection="3d")
        host.structure_axes.append(axis)
        if not atoms:
            axis.set_axis_off()
            axis.text2D(
                0.5, 0.5, "Structure model unavailable · map remains usable",
                ha="center", va="center", transform=axis.transAxes,
            )
        else:
            axis.set_proj_type("ortho")
            axis.set_xticks([]); axis.set_yticks([]); axis.set_zticks([])
            if old_axis is not None:
                host.structure_elev,host.structure_azim=float(old_axis.elev),float(old_axis.azim)
            axis.view_init(elev=host.structure_elev, azim=host.structure_azim,
                           roll=float(old_axis.roll) if old_axis is not None else 0.)
            colors = [host._element_color(atom.element) for atom in atoms]
            count_scale = max(0.30, min(1.0, (320.0 / max(1, len(atoms))) ** 0.32))
            sizes = structure_marker_sizes(len(atoms))
            scatter = axis.scatter(
                coords[:, 0], coords[:, 1], coords[:, 2], s=sizes, c=colors,
                edgecolors="#ffffff", linewidths=max(0.08, 0.18 * count_scale),
                depthshade=False,
            )
            scatter._phase_elements = tuple(atom.element for atom in atoms)
            if bonds:
                axis.add_collection3d(Line3DCollection(
                    [np.asarray([coords[i], coords[j]]) for i, j in bonds],
                    colors="#5d6b86", linewidths=max(0.35, 1.2 * count_scale),
                ))
            if cell_segments:
                axis.add_collection3d(Line3DCollection(
                    cell_segments, colors="#44b7ff", linewidths=0.75, alpha=0.72,
                ))
            host._structure_interactive_axes.append(axis)
            axis.set_axis_off()
        source = self._source_title(candidate.source)
        lineage = recorded_edma_site_lineage(candidate)
        self._candidate_detail_rows=(
            ('Source',source),('Round',candidate.cycle),
            ('Superflip initialization',candidate.superflip_initialization or 'Not available'),
            ('SharpED model',candidate.sharped_model or 'Not applicable'),
            ('Map Feedback change',
             format_map_feedback_change_column(candidate.map_feedback_change_percent)
             if getattr(candidate, 'map_feedback_change_percent', None) is not None
             else 'Not available'),
            ('EDMA threshold',f'{candidate.edma_sigma} σ' if candidate.edma_sigma is not None else 'Not available'),
            ('EDMA candidate',f'{candidate.detected_atom_count if candidate.detected_atom_count is not None else detected_count} sites'),
            ('Raw EDMA peaks',lineage['raw_edma_sites'] if lineage else 'Not available'),
            ('EDMA asymmetric-unit composition',composition or 'Unavailable'),
            ('Rendered atoms',len(atoms)),
            ('Scientific provenance', structure_site_summary(Path(candidate.structure_path), {'atoms': atoms, 'detected': detected_count, 'displayed': len(atoms), 'independent_asu_sites': candidate.detected_atom_count}, self._view_mode)),
            ('Jana model',f'{candidate.jana_model_site_count} atomic {"site" if candidate.jana_model_site_count == 1 else "sites"}'
                if candidate.jana_model_site_count is not None and candidate.jana_model_sha256
                else 'prepared during handoff'),
            ('Jana model selection','Native EDMA composition/charge selection; this subset may contain fewer sites than the CIF preview. The exact native artifact is transferred without rewriting its count.'),
            ('Candidate ID',candidate.candidate_id),('Run ID',candidate.run_id),
            ('Map SHA-256',candidate.map_sha256),('Structure SHA-256',candidate.structure_sha256),
            ('Jana model SHA-256',candidate.jana_model_sha256),
        )
        self._candidate_info.setEnabled(True)
        jana_count = candidate.jana_model_site_count if candidate.jana_model_site_count is not None else None
        # (Addendum 3.16.25 §8, Astra final review) the persistent site-count
        # caption under the preview is REMOVED: the preview count repeated
        # the handoff panel, the viewer controls and the Details dialog. The
        # preview-versus-Jana distinction stays available in Details
        # ('EDMA candidate', 'Jana model', 'Jana model selection',
        # 'EDMA asymmetric-unit composition') and the explicit warning below still fires
        # when the two counts actually differ -- which is the decision-
        # relevant case the user must see. The label itself stays reserved
        # for the no-candidate reason text (refresh failure states).
        count_warning = ""
        if jana_count is not None and detected_count is not None and jana_count != detected_count:
            count_warning = (
                f"Site-count difference: the preview shows {detected_count:,} maxima "
                f"but the Jana model contains {jana_count:,} {'site' if jana_count == 1 else 'sites'} — verify the EDMA "
                "threshold before export."
            )
        warning_label = getattr(self, "_count_warning_label", None)
        if warning_label is not None:
            warning_label.setText(count_warning)
            warning_label.setVisible(bool(count_warning))
        self._metadata_label.setText("")
        self._threshold_status.setText(
            f"EDMA {candidate.edma_sigma:.2f} σ · {detected_count:,} EDMA {'site' if detected_count == 1 else 'sites'}"
            if candidate.edma_enabled and candidate.edma_sigma is not None else "EDMA disabled"
        )
        pending_request = self._pending_thresholds.get(self._threshold_key(candidate))
        if pending_request is not None:
            self._threshold_status.setText(
                f"EDMA {float(pending_request.threshold):.2f} σ · updating… "
                f"Current handoff: EDMA {float(candidate.edma_sigma):.2f} σ"
            )
        if candidate.edma_enabled:
            from phase_studio.app import edma_asu_atoms, parse_cif_atoms, parse_cif_cell_and_sg
            path = Path(candidate.structure_path)
            if path.is_file():
                cell, sg, _hm = parse_cif_cell_and_sg(path)
                independent = len(edma_asu_atoms(parse_cif_atoms(path), cell, sg))
                self._candidate_detail_rows += (
                    ('Independent ASU sites',independent),
                    ('Matched reference sites',candidate.metrics.reference_tp if candidate.metrics.reference_tp is not None else 'Unavailable'),
                    ('Count definitions','Raw EDMA maxima are detected peaks. CIF sites are exported sites; independent ASU sites are symmetry-reduced crystallographic sites. Displayed positions may include symmetry/connectivity expansion. Jana m40 sites are the model sites imported by Jana. Matched reference sites are the reference-dependent TP metric, not a new atom count. Without an authoritative run composition, EDMA element labels are density-ranked placeholders; independent sites are reported instead of confirmed chemistry.'),
                )
                model_count = candidate.jana_model_site_count
                self._threshold_status.setToolTip(
                    f"CIF EDMA sites: {detected_count}; independent ASU sites: {independent}; "
                    f"displayed in {'Full cell' if self._view_mode == 'cell' else 'Complete connected groups'}: {len(atoms)}; "
                    f"Jana m40 sites: {model_count if model_count is not None else 'unavailable'}. "
                    "Display expansion does not detect additional sites."
                )
        elements = sorted({str(atom.element) for atom in atoms})
        # (Addendum 3.16.18 §4) placeholder elements must not be presented as
        # confirmed chemistry: only an authoritative run composition justifies
        # listing element symbols; every other label state (placeholder
        # composition or plain site counts) renders placeholder colours.
        if composition_label == "EDMA asymmetric-unit composition" and elements:
            legend = "&nbsp;&nbsp;&nbsp; ".join(
                f'<span style="color:{host._element_color(element)}; font-size:12pt;">&#9679;</span>&nbsp;{html.escape(element)}'
                for element in elements
            )
            self._element_legend.setText(f"Elements:&nbsp;&nbsp; {legend}")
        else:
            self._element_legend.setText(
                "Elements:&nbsp;&nbsp; not assigned — preview colours are "
                "placeholders, not confirmed element types")
        # Source/cycle identity belongs to the compact metadata header.  The
        # scientific canvas contains geometry only and can use its full area.
        figure.subplots_adjust(left=0.005, right=0.995, bottom=0.005, top=0.995)
        if retained_camera is not None:
            xlim, ylim, zlim, zoom = retained_camera
            axis.set_xlim3d(xlim); axis.set_ylim3d(ylim); axis.set_zlim3d(zlim)
            axis.set_box_aspect((1, 1, 1), zoom=zoom)
            axis._phase_fit_zoom = zoom
            set_structure_viewport_clip(axis)
        self._camera.refresh_axes()
        self._preview_canvas.draw_idle()
        QTimer.singleShot(0, self._fit_preview)
        self._schedule_preview_fit()

    def _refresh_viewer_palette(self):
        from phase_studio.structure_camera import recolor_atoms
        recolor_atoms(self._preview_canvas, self._preview_host._element_color)
        self._rendered_palette = getattr(QApplication.instance(), '_phase_color_palette', 'phase')

    def _set_comparison_data(self,data):
        from .viewer_alignment import panel_summary,comparison_policy
        self._current_comparison_data=data
        self._comparison_label.setText(panel_summary(data))
        self._comparison_label.setToolTip(json.dumps(data.get('alignment',{}),indent=2))
        self._comparison_label.setVisible(comparison_policy()!='independent')

    def _refresh_comparison_frame(self):
        if self._closed:return
        self._presentation_cache.clear();self._comparison_data_cache.clear()
        self._rendered_comparison_policy=None
        self._preview_user_interacted=False
        if self.selected_candidate is not None:self._render_preview(self.selected_candidate)

    def _comparison_provenance(self):
        return getattr(self,'_current_comparison_data',{}).get('alignment',{})
