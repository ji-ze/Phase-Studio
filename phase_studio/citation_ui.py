"""Explicit component selection; no inference that all components were used.

(Addendum 3.16.29 §6) the citation selection, preview and export live directly
in the About dialog's How to cite tab -- the separate citation dialog step is
gone. The bibliographic source of truth (scientific_citations / CITATION.cff)
and the generated citations are unchanged; only the presentation is. Internal
verification wording stays out of the UI: each row shows the component and its
reference type (journal articles carry a DOI, software references do not).
"""
from html import escape
from pathlib import Path
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QFileDialog,
    QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget)
from .about_ui import DocumentDialog, _restore_focus
from .scientific_citations import references
from .ui_branding import activate_owned_dialog, create_info_panel
from .version import display_version


def reference_type(reference) -> str:
    """User-facing reference type: journal articles carry a DOI; software
    references do not. No verification state is exposed in the UI."""
    return 'Journal article' if reference.doi else 'Software'


class CitationSelector(QWidget):
    """Component list with checkboxes, a CITATION PREVIEW panel for the
    currently selected record, and the record/bulk copy-export actions."""

    def __init__(self, owner=None):
        super().__init__()
        self.owner = owner
        self.references = references(display_version())
        self.original_viewer = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        guidance = QLabel('Cite the components actually used in your work.')
        guidance.setObjectName('aboutDescription')
        guidance.setWordWrap(True)
        layout.addWidget(guidance)
        self.list = QTableWidget(len(self.references), 3, self)
        self.list.setAccessibleName('Component references; check those actually used')
        self.list.setHorizontalHeaderLabels(['', 'Component', 'Reference type'])
        self.list.verticalHeader().setVisible(False)
        self.list.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list.setEditTriggers(QAbstractItemView.NoEditTriggers)
        # Compact rows: four fixed entries, single-line content.
        self.list.verticalHeader().setDefaultSectionSize(26)
        for row, reference in enumerate(self.references):
            check = QTableWidgetItem()
            check.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
            check.setCheckState(Qt.Unchecked)
            self.list.setItem(row, 0, check)
            for column, value in ((1, reference.name), (2, reference_type(reference))):
                item = QTableWidgetItem(value)
                item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                self.list.setItem(row, column, item)
        header = self.list.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        # Four rows: fit the table to its content so no scrollbar appears
        # (Addendum 3.16.29 §9); row heights already follow the font metrics.
        self.list.setMaximumHeight(self.list.verticalHeader().length()
                                   + self.list.horizontalHeader().sizeHint().height() + 4)
        layout.addWidget(self.list)
        self.preview_panel = create_info_panel('CITATION PREVIEW')
        self.preview = QLabel()
        self.preview.setTextFormat(Qt.RichText)
        self.preview.setWordWrap(True)
        self.preview.setTextInteractionFlags(Qt.TextBrowserInteraction)
        self.preview.linkActivated.connect(self.open_target)
        self.preview_panel.layout().addWidget(self.preview)
        layout.addWidget(self.preview_panel)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.copy_button = QPushButton('Copy citation')
        self.copy_button.clicked.connect(lambda: QApplication.clipboard().setText(self.current().citation))
        actions.addWidget(self.copy_button)
        self.source_button = QPushButton('Open reference')
        self.source_button.setToolTip('Open the DOI or official software source')
        self.source_button.clicked.connect(self.open_source)
        actions.addWidget(self.source_button)
        self.raw_button = QPushButton('View CITATION.cff')
        self.raw_button.setToolTip('Read the complete original project citation metadata')
        self.raw_button.clicked.connect(self.open_original)
        actions.addWidget(self.raw_button)
        actions.addStretch(1)
        self.copy_selected = QPushButton('Copy selected')
        self.copy_selected.clicked.connect(lambda: QApplication.clipboard().setText(
            '\n\n'.join(r.citation for r in self.selected())))
        actions.addWidget(self.copy_selected)
        self.export_button = QPushButton('Export BibTeX…')
        self.export_button.clicked.connect(self.export_bibtex)
        actions.addWidget(self.export_button)
        layout.addLayout(actions)
        self.list.currentItemChanged.connect(self._row_changed)
        self.list.itemChanged.connect(self.sync_selection)
        self.list.setCurrentCell(0, 1)
        self.display(0)
        self.sync_selection()

    def current(self):
        return self.references[max(0, self.list.currentRow())]

    def selected(self):
        return [reference for i, reference in enumerate(self.references)
                if self.list.item(i, 0).checkState() == Qt.Checked]

    def sync_selection(self):
        selected = self.selected()
        enabled = bool(selected)
        self.copy_selected.setEnabled(enabled)
        self.export_button.setEnabled(enabled)
        self.copy_selected.setToolTip(
            ', '.join(reference.name for reference in selected)
            or 'Check the components actually used')

    def _row_changed(self, current_item, _previous_item):
        if current_item is not None:
            self.display(current_item.row())

    def display(self, row):
        reference = self.references[max(0, row)]
        self.preview.setText(
            '<p><b>' + escape(reference.name) + '</b> · ' + reference_type(reference) + '</p>'
            + escape(reference.citation))

    def open_target(self, target):
        url = QUrl(target)
        if url.scheme() in ('https', 'mailto'):
            QDesktopServices.openUrl(url)

    def open_source(self):
        url = QUrl(self.current().url)
        if url.scheme() == 'https':
            QDesktopServices.openUrl(url)

    def open_original(self):
        if self.original_viewer is not None and self.original_viewer.isVisible():
            activate_owned_dialog(self.original_viewer)
            return
        owner = self.owner if self.owner is not None else self
        previous = QApplication.focusWidget()
        self.original_viewer = DocumentDialog(owner, 'CITATION.cff')
        self.original_viewer.finished.connect(
            lambda _result: (_restore_focus(previous),))
        self.original_viewer.open()

    def export_bibtex(self):
        selected = self.selected()
        if not selected:
            return
        filename, _filter = QFileDialog.getSaveFileName(
            self, 'Export selected references', '', 'BibTeX (*.bib)')
        if filename:
            Path(filename).write_text(
                '\n\n'.join(r.bibtex() for r in selected) + '\n', encoding='utf8')
