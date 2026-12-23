from __future__ import annotations


CONTROL_ARROW_BUTTON_WIDTH = 26
CONTROL_ARROW_WIDTH = 8.0
CONTROL_ARROW_HEIGHT = 4.0
CONTROL_ARROW_STROKE_WIDTH = 1.5


# --- Shared visual constants -------------------------------------------------
# One small, named set of spacing levels for the Jana2020 Wizard, so its page
# code asks for a level instead of carrying unrelated pixel values. The main
# Phase Studio GUI keeps its own established rhythm; only the Wizard's section
# padding is tightened (QGroupBox#wizardSection in the stylesheet), because the
# Wizard stacks several configuration sections in one screen-safe window where
# the main GUI has a whole scrollable panel per page.
PHASE_STUDIO_SPACING = {
    "page_margin": 14,
    "section_gap": 8,
    "heading_gap": 6,
    "row_gap": 6,
    "inline_gap": 8,
    "control_height": 26,
    "numeric_editor_width": 230,
}

# Existing main-GUI roles, shared by compact document surfaces as well.
PHASE_STUDIO_COLORS = dict(navy='#001170', accent='#2264b8', cyan='#44b7ff',
                          text='#14204a', secondary='#52658b', border='#cbd7ea',
                          surface='#f2f4f9', selected='#f3f8ff')


def apply_standard_dialog_style(dialog, extra=''):
    """Use the actual main-GUI rules locally, without changing scientific UI."""
    from .ui_branding import standard_ui_font
    font = standard_ui_font()
    dialog.setFont(font)
    dialog.setStyleSheet(_SHARPED_QSS.replace('"Segoe UI", "Arial"', '"' + font.family() + '"') + extra)

_SHARPED_QSS = """
QWidget {
    background-color: #ffffff;
    color: #14204a;
    selection-background-color: #44b7ff;
    selection-color: #001170;
    font-family: "Segoe UI", "Arial";
    font-size: 10pt;
}
QMainWindow, QDialog, QSplashScreen {
    background-color: #ffffff;
}
QGroupBox {
    border: none;
    border-top: 1px solid #dce5f2;
    border-radius: 0;
    margin-top: 1.25em;
    padding: 12px 8px 8px 8px;
    background-color: #ffffff;
}
QGroupBox#wizardSection {
    /* The Wizard stacks several configuration sections inside one
       screen-safe window, so it uses a tighter vertical rhythm than the main
       GUI's scrollable settings panels. Same border, title and colours --
       only the padding differs, which is what keeps Map feedback on one
       screen at 1080p instead of scrolling. */
    margin-top: 1.05em;
    padding: 8px 8px 6px 8px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 0;
    padding: 0 8px 0 0;
    color: #001170;
    background-color: #ffffff;
    font-size: 10pt;
    font-weight: 600;
}
QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: #ffffff;
    color: #14204a;
    border: none;
    border-bottom: 1px solid #cbd7ea;
    border-radius: 0;
    padding: 4px 6px;
    min-height: 22px;
    selection-background-color: #44b7ff;
}
QLineEdit:hover, QTextEdit:hover, QPlainTextEdit:hover,
QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {
    border-bottom-color: #8fb6da;
}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border: none;
    border-bottom: 2px solid #2264b8;
}
QSpinBox, QDoubleSpinBox {
    padding-right: 29px;
}
QSpinBox::up-button, QDoubleSpinBox::up-button {
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 25px;
    background-color: #f2f4f9;
    border: none;
    border-left: 1px solid #cbd7ea;
    border-bottom: 1px solid #cbd7ea;
}
QSpinBox::down-button, QDoubleSpinBox::down-button {
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 25px;
    background-color: #f2f4f9;
    border: none;
    border-left: 1px solid #cbd7ea;
}
QSpinBox::up-button:hover, QSpinBox::down-button:hover,
QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {
    background-color: #e2f4ff;
}
QSpinBox::up-button:pressed, QSpinBox::down-button:pressed,
QDoubleSpinBox::up-button:pressed, QDoubleSpinBox::down-button:pressed {
    background-color: #c8eaff;
}
QComboBox {
    padding-right: 29px;
}
QComboBox::drop-down {
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 25px;
    background-color: #f2f4f9;
    border: none;
    border-left: 1px solid #cbd7ea;
}
QComboBox::drop-down:hover {
    background-color: #e2f4ff;
}
QComboBox::drop-down:pressed, QComboBox::drop-down:on {
    background-color: #c8eaff;
}
QWidget#phaseStudioArrowOverlay {
    background-color: transparent;
    border: none;
}
QWidget#settingsPage QLineEdit,
QWidget#settingsPage QSpinBox,
QWidget#settingsPage QDoubleSpinBox,
QWidget#settingsPage QComboBox {
    min-height: 21px;
    padding-top: 3px;
    padding-bottom: 3px;
}
QWidget#settingsPage QLineEdit[metadataInvalid="true"] {
    border-bottom: 2px solid #001170;
    background-color: #e2f4ff;
}
QWidget#settingsPage QSpinBox,
QWidget#settingsPage QDoubleSpinBox {
    min-height: 22px;
    max-height: 22px;
    padding-top: 2px;
    padding-bottom: 3px;
    padding-right: 29px;
}
QWidget#settingsPage QComboBox {
    padding-right: 29px;
}
QWidget#settingsPage QPushButton {
    min-height: 21px;
    padding: 3px 10px;
}
QPushButton#pathBrowseButton {
    min-height: 21px;
    padding: 3px 0;
    color: #001170;
    background-color: #f2f4f9;
    border: none;
    border-left: 1px solid #cbd7ea;
    border-bottom: 1px solid #cbd7ea;
}
QPushButton#pathBrowseButton:hover {
    color: #2264b8;
    background-color: #e2f4ff;
    border-left-color: #cbd7ea;
    border-bottom-color: #8fb6da;
}
QPushButton#pathBrowseButton:pressed {
    color: #001170;
    background-color: #c8eaff;
}
QPushButton#pathBrowseButton:disabled {
    color: #8794ad;
    background-color: #e7ecf3;
    border-left-color: #cbd7ea;
    border-bottom-color: #cbd7ea;
}
QPushButton {
    background-color: #ffffff;
    color: #001170;
    border: 1px solid #2264b8;
    border-radius: 0;
    padding: 5px 12px;
    min-height: 24px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #44b7ff;
    border-color: #2264b8;
}
QPushButton:pressed {
    background-color: #2264b8;
    color: #ffffff;
}
QPushButton:disabled {
    color: #7183a6;
    background-color: #f5f7fa;
    border-color: #cbd7ea;
}
/* (Addendum 3.16.29 §8) dropdown menus share the application palette:
   compact rows, readable hover, clean separators and a proper check
   column for toggle items. No header inside the menu itself. */
QMenu {
    background-color: #ffffff;
    border: 1px solid #cbd7ea;
    padding: 4px 0;
}
QMenu::item {
    color: #14204a;
    padding: 6px 26px 6px 14px;
    font-size: 10pt;
}
QMenu::item:selected {
    background-color: #eaf2ff;
    color: #001170;
}
QMenu::item:disabled {
    color: #7183a6;
}
QMenu::separator {
    height: 1px;
    background: #e3eaf5;
    margin: 4px 8px;
}
QMenu::indicator {
    width: 16px;
    height: 16px;
    margin-left: 6px;
}
QLineEdit:disabled, QTextEdit:disabled, QPlainTextEdit:disabled,
QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {
    /* A disabled control must still be READABLE: the Map feedback page shows
       real configured values ("1", "0.000") in controls that are disabled
       until their feature is switched on, and at the previous #8794ad they
       washed out against the light field (~2.9:1). This muted navy reaches
       ~4.9:1 on the same background while staying clearly lighter than the
       enabled #001170, so the control still reads as disabled. */
    color: #5a6b8c;
    background-color: #f1f4f8;
    border-bottom-color: #cbd7ea;
}
QLabel:disabled, QCheckBox:disabled {
    color: #5a6b8c;
}
QLineEdit[configurationLocked="true"]:disabled,
QTextEdit[configurationLocked="true"]:disabled,
QPlainTextEdit[configurationLocked="true"]:disabled,
QSpinBox[configurationLocked="true"]:disabled,
QDoubleSpinBox[configurationLocked="true"]:disabled,
QComboBox[configurationLocked="true"]:disabled {
    /* A locked-during-RUNNING value must stay comfortably readable -- this
       is the configuration actively being used, not a genuinely irrelevant
       field -- while remaining clearly lower-contrast than an enabled
       control. Medium-muted navy rather than the near-invisible gray a
       plain :disabled state would give it. */
    color: #3d4d73;
    background-color: #edf2f8;
    border-bottom-color: #aebdd2;
}
QLabel[configurationLocked="true"]:disabled,
QCheckBox[configurationLocked="true"]:disabled {
    color: #4f5f87;
}
QSpinBox:disabled::up-button, QSpinBox:disabled::down-button,
QDoubleSpinBox:disabled::up-button, QDoubleSpinBox:disabled::down-button,
QComboBox:disabled::drop-down {
    background-color: #e7ecf3;
    border-left-color: #cbd7ea;
}
QTabWidget::pane {
    border: none;
    border-radius: 0;
    background-color: #ffffff;
}
QTabBar::tab {
    background-color: #f2f4f9;
    color: #001170;
    border: none;
    border-bottom: 1px solid #cbd7ea;
    padding: 6px 12px;
    margin-right: 1px;
    border-top-left-radius: 0;
    border-top-right-radius: 0;
}
QTabBar::tab:selected {
    background-color: #ffffff;
    color: #001170;
    border-bottom: 3px solid #2264b8;
    font-weight: 700;
}
#sectionTabs > QTabBar::tab {
    padding: 3px 12px;
}
#categoryTabs > QTabBar::tab {
    background-color: #f7f9fc;
    color: #14204a;
    border: 1px solid #cbd7ea;
    padding: 7px 24px;
    font-weight: 700;
}
#categoryTabs > QTabBar::tab:selected {
    background-color: #001170;
    color: #ffffff;
    border: 1px solid #001170;
}
QGroupBox#settingsGroup {
    border-top: 1px solid #dce5f2;
    margin-top: 1.05em;
    padding: 8px 8px 6px 8px;
}
QGroupBox#guidedSettingsGroup {
    border-top: 1px solid #dce5f2;
    margin-top: 0;
    padding: 6px 8px 6px 8px;
}
QGroupBox#settingsGroup[tightTop="true"] {
    margin-top: 0.6em;
}
QHeaderView::section {
    background-color: #f2f4f9;
    color: #001170;
    border: 1px solid #cbd7ea;
    padding: 7px;
    font-weight: 700;
}
QTableWidget, QTreeWidget, QListWidget {
    background-color: #ffffff;
    alternate-background-color: #ffffff;
    gridline-color: #dce5f2;
    border: 1px solid #cbd7ea;
}
QToolTip {
    background-color: #f7f7f7;
    color: #263344;
    border: 1px solid #b8c0cb;
    padding: 2px 4px;
}
QProgressBar {
    border: none;
    border-bottom: 1px solid #cbd7ea;
    border-radius: 0;
    text-align: center;
    background-color: #f2f4f9;
    min-height: 14px;
    max-height: 18px;
    font-weight: 600;
}
QProgressBar::chunk {
    background-color: #2264b8;
    border-radius: 0;
}
QLabel#progressSectionLabel {
    color: #14204a;
    font-size: 8.5pt;
    font-weight: 600;
    letter-spacing: 0;
    padding: 0;
}
QLabel#progressStageCounter {
    color: #52658b;
    font-size: 8pt;
    font-weight: 700;
}
QLabel#currentCycleDetail {
    color: #52658b;
    background-color: transparent;
    border: none;
    padding: 1px 0;
    font-size: 8.5pt;
    font-weight: 600;
}
QProgressBar#currentCycleProgress {
    min-height: 7px;
    max-height: 7px;
    border: none;
    background-color: #f2f4f9;
}
QProgressBar#currentCycleProgress::chunk {
    background-color: #44b7ff;
}
QWidget#brandHeader {
    background-color: #f2f4f9;
    border: none;
    border-bottom: 2px solid #2264b8;
    border-radius: 0;
}
QLabel#brandTitle {
    font-family: "Science Gothic";
    background-color: #f2f4f9;
    color: #001170;
    font-size: 17pt;
    font-weight: 400;
}
QLabel#brandSubtitle {
    background-color: #f2f4f9;
    color: #52658b;
    font-size: 9pt;
    font-weight: 600;
}
QLabel#brandLogo {
    background-color: #f2f4f9;
}
QLabel#versionBadge {
    color: #ffffff;
    background-color: #2264b8;
    border-radius: 0;
    padding: 3px 8px;
    font-size: 9pt;
    font-weight: 700;
}
QWidget#dashboardHeader {
    background-color: #001170;
    border-radius: 0;
}
QLabel#dashboardTitle {
    background-color: #001170;
    color: #ffffff;
    font-size: 13pt;
    font-weight: 800;
    letter-spacing: 1px;
}
QLabel#dashboardSubtitle {
    background-color: #001170;
    color: #44b7ff;
    font-size: 9pt;
    font-weight: 600;
}
QLabel#statusBadge {
    color: #001170;
    background-color: #f2f4f9;
    border: 1px solid #8fb6da;
    border-radius: 0;
    padding: 3px 9px;
    font-size: 9pt;
    font-weight: 800;
}
QLabel#statusBadge[runState="running"] {
    color: #ffffff;
    background-color: #2264b8;
    border-color: #44b7ff;
}
QLabel#statusBadge[runState="stopping"] {
    color: #001170;
    background-color: #44b7ff;
    border-color: #ffffff;
}
QLabel#statusBadge[runState="complete"], QLabel#statusBadge[runState="transferred"] {
    color: #2264b8;
    background-color: #f2f4f9;
    border: 2px solid #2264b8;
}
QLabel#statusBadge[runState="stopped"] {
    /* A graceful stop after a completed cycle: finished early but valid, so it
       reads like a muted COMPLETE rather than the solid ERROR/CANCELLED mark. */
    color: #001170;
    background-color: #e6eef8;
    border: 2px solid #44b7ff;
}
QLabel#statusBadge[runState="error"], QLabel#statusBadge[runState="cancelled"] {
    color: #ffffff;
    background-color: #001170;
    border: 2px solid #44b7ff;
}
QLabel#sectionLabel {
    color: #2264b8;
    font-size: 9pt;
    font-weight: 800;
    letter-spacing: 1px;
    padding: 2px 0 1px 0;
}
QLabel#structureRotationHint {
    color: #7183a6;
    font-size: 8pt;
    padding: 0 3px 0 0;
}
QWidget#resultSection {
    border: none;
    background-color: #ffffff;
}
QWidget#metricsCanvas, QWidget#structureCanvas {
    border: none;
    border-radius: 0;
    background-color: #ffffff;
}
QTextEdit#executionLog {
    border: none;
    border-top: 1px solid #cbd7ea;
    border-radius: 0;
    padding: 8px 11px;
    background-color: #ffffff;
    color: #14204a;
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 9pt;
}
QPushButton#primaryButton {
    color: #ffffff;
    background-color: #001170;
    border: 1px solid #001170;
    min-height: 31px;
    font-size: 11pt;
}
QPushButton#primaryButton:hover {
    background-color: #2264b8;
    border-color: #2264b8;
}
QPushButton#primaryButton:disabled {
    /* Without this, a disabled primary action looked exactly like an
       enabled one (e.g. Autosolve's "Pass to Jana2020" before any
       completed result exists). */
    color: #7183a6;
    background-color: #e7ecf3;
    border-color: #cbd7ea;
}
QPushButton#handoffButton {
    color: #2264b8;
    background-color: #ffffff;
    border: 1px solid #2264b8;
    min-height: 31px;
}
QPushButton#handoffButton:hover {
    background-color: #44b7ff;
    color: #001170;
}
QPushButton#handoffButton:disabled {
    color: #5a6b8c;
    background-color: #f7f9fc;
    border-color: #cbd7ea;
}
QPushButton#continueButton {
    color: #2264b8;
    background-color: #ffffff;
    border: 1px solid #2264b8;
    min-height: 31px;
}
QPushButton#continueButton:hover {
    background-color: #44b7ff;
    color: #001170;
}
QPushButton#continueButton:disabled {
    color: #5a6b8c;
    background-color: #f7f9fc;
    border-color: #cbd7ea;
}
QPushButton#stopAfterButton {
    color: #52658b;
    background-color: #ffffff;
    border-color: #aebdd2;
    font-weight: 600;
}
QPushButton#stopAfterButton:hover {
    color: #001170;
    background-color: #f2f4f9;
    border-color: #8fb6da;
}
QPushButton#stopNowButton:enabled {
    color: #001170;
    background-color: #edf3fa;
    border-color: #2264b8;
    font-weight: 700;
}
QPushButton#stopNowButton:enabled:hover {
    color: #ffffff;
    background-color: #2264b8;
}
QPushButton#clearButton {
    color: #7183a6;
    background-color: #ffffff;
    border-color: #cbd7ea;
    font-weight: 500;
}
QPushButton#clearButton:hover {
    color: #14204a;
    background-color: #f7f9fc;
    border-color: #8fb6da;
}
QWidget#runStatusPanel {
    background-color: #f8fafc;
    border: 1px solid #dce5f2;
}
QWidget#runStatusPanel QLabel {
    background-color: transparent;
}
QWidget#runStatusPanel QProgressBar {
    background-color: #edf2f8;
}
/* Superflip's own repeat counter is subordinate to the stage bar above it:
   thinner and lighter, with a small muted caption. Without an explicit rule
   the generic QProgressBar min-height (14px) overrode its fixed 6px height,
   making the sub-progress the heaviest bar in the panel. */
QWidget#runStatusPanel QProgressBar#superflipRepeatProgress {
    min-height: 4px;
    max-height: 4px;
    border-bottom: none;
}
QWidget#runStatusPanel QProgressBar#superflipRepeatProgress::chunk {
    background-color: #8fb6da;
}
QLabel#superflipRepeatDetail {
    color: #7183a6;
    background-color: transparent;
    font-size: 8pt;
    font-weight: 600;
    padding: 0;
}
QLabel#runStatusTitle {
    color: #001170;
    background-color: transparent;
    font-size: 8.5pt;
    font-weight: 800;
    letter-spacing: 1px;
}
QToolButton {
    background-color: #ffffff;
    border: 1px solid #cbd7ea;
    border-radius: 0;
    padding: 2px;
}
QToolButton:hover {
    background-color: #44b7ff;
    border-color: #2264b8;
}
QToolButton#disclosureToggle {
    background-color: #ffffff;
    border: 1px solid #cbd7ea;
    padding: 4px 8px;
    color: #001170;
    font-weight: 600;
    text-align: left;
}
QToolButton#disclosureToggle:hover {
    background-color: #f2f4f9;
    border-color: #2264b8;
}
QToolButton#disclosureToggle:checked {
    background-color: #edf3fa;
    border-color: #2264b8;
}
/* Autosolve structure-view toolbar: one shared button geometry (same
   border, radius, padding, font) for Fit / Reset view / Auto rotate and the
   two view-mode segments, so the row reads as one control family. */
QToolButton#viewToolButton, QToolButton#viewToggleButton,
QToolButton#viewModeSegmentLeft, QToolButton#viewModeSegmentRight {
    background-color: #ffffff;
    border: 1px solid #cbd7ea;
    border-radius: 3px;
    padding: 3px 10px;
    color: #33456e;
    font-weight: 600;
}
QToolButton#viewToolButton:hover, QToolButton#viewToggleButton:hover {
    background-color: #edf3fa;
    border-color: #2264b8;
    color: #001170;
}
QToolButton#viewToolButton:pressed {
    background-color: #dceaf8;
    border-color: #14509a;
}
QToolButton#viewToolButton:focus, QToolButton#viewToggleButton:focus,
QToolButton#viewModeSegmentLeft:focus, QToolButton#viewModeSegmentRight:focus {
    border-color: #2264b8;
}
/* Toggle: the ON state is a light blue fill with a blue border (clearly
   "engaged"), lighter than the solid fill used for the selected segment. */
QToolButton#viewToggleButton:checked {
    background-color: #dceaf8;
    border-color: #2264b8;
    color: #001170;
}
/* Auto rotate "Off" must still read as an ordinary enabled button (same
   text colour as Fit / Reset view), not a dimmed/disabled one -- checked
   is what carries the "engaged" signal, via the light-blue fill above. */
/* Segmented control: adjoining halves share the middle border line. */
QToolButton#viewModeSegmentLeft {
    border-top-right-radius: 0;
    border-bottom-right-radius: 0;
    border-right: none;
}
QToolButton#viewModeSegmentRight {
    border-top-left-radius: 0;
    border-bottom-left-radius: 0;
}
QToolButton#viewModeSegmentLeft:hover, QToolButton#viewModeSegmentRight:hover {
    background-color: #edf3fa;
    color: #001170;
}
QToolButton#viewModeSegmentLeft:checked, QToolButton#viewModeSegmentRight:checked {
    background-color: #2264b8;
    border-color: #2264b8;
    color: #ffffff;
}
QLabel#autosolveFormula {
    color: #33456e;
    background-color: transparent;
    font-size: 11.5pt;
    font-weight: 600;
    padding: 0;
}
QLabel#autosolveEdmaThreshold {
    color: #7183a6;
    background-color: transparent;
    font-size: 8.5pt;
    padding: 0;
}
QLabel#elementLegend {
    color: #33456e;
    background-color: transparent;
    font-size: 9pt;
    padding: 0;
}
QFrame#workflowCard {
    background-color: #ffffff;
    border: 1px solid #cbd7ea;
    border-radius: 3px;
}
QFrame#workflowCard:hover {
    background-color: #f5f9ff;
}
QFrame#workflowCard[selected="true"] {
    background-color: #edf3fa;
    border: 1px solid #2264b8;
}
QFrame#workflowCard[selected="true"]:hover {
    background-color: #edf3fa;
}
QFrame#workflowCard QLabel {
    background-color: transparent;
}
QLabel#workflowCardDescription {
    color: #52658b;
}
/* Action tiles: 1px margin + 1px border normally, 0 margin + 2px border on
   focus -- the same 2px total inset either way (TILE_FRAME_INSET in
   jana_superflip.py), so gaining focus never shifts the tile's text. Rule
   order sets precedence: hover < focus < pressed. */
QFrame#actionTile {
    background-color: #ffffff;
    border: 1px solid #cbd7ea;
    border-radius: 4px;
    margin: 1px;
}
QFrame#actionTile[workflowTier="secondary"] {
    background-color: #f7f9fc;
    border-color: #d7e0ee;
}
QFrame#actionTile[workflowTier="secondary"] QLabel#actionTileTitle {
    color: #33456e;
    font-size: 11pt;
}
QLabel#workflowGroupLabel {
    color: #7183a6;
    font-size: 8pt;
    font-weight: 800;
    letter-spacing: 1px;
    padding-top: 4px;
}
QFrame#actionTile:hover {
    background-color: #edf3fa;
    border: 1px solid #2264b8;
}
QFrame#actionTile[recommended="true"] {
    background-color: #f3f8ff;
    border-color: #8fb6da;
}
QFrame#actionTile[recommended="true"]:hover {
    background-color: #edf3fa;
    border-color: #2264b8;
}
QFrame#actionTile:focus {
    border: 2px solid #2264b8;
    margin: 0px;
    background-color: #f5f9ff;
}
QFrame#actionTile[pressed="true"] {
    background-color: #dceaf8;
    border: 2px solid #14509a;
    margin: 0px;
}
QFrame#actionTile QLabel {
    background-color: transparent;
}
QLabel#actionTileTitle {
    color: #001170;
    font-size: 13pt;
    font-weight: 700;
}
QLabel#actionTileSubtitle {
    color: #33456e;
    font-size: 10pt;
}
QLabel#actionTileSecondary {
    color: #7183a6;
    font-size: 9pt;
}
QLabel#actionTileSecondary[placeholder="true"] {
    color: transparent;
}
QLabel#actionTileChevron {
    color: #8fa3c4;
    font-size: 16pt;
    font-weight: 600;
}
QPushButton#wizardSecondaryAction {
    color: #33456e;
    background-color: #f7f9fc;
    border: 1px solid #d7e0ee;
    border-radius: 4px;
    font-size: 9pt;
    font-weight: 600;
    padding: 5px 12px;
}
QPushButton#wizardSecondaryAction:hover {
    color: #001170;
    background-color: #edf3fa;
    border-color: #8fb6da;
}
QPushButton#wizardSecondaryAction:pressed {
    background-color: #dceaf8;
    border-color: #2264b8;
}
QPushButton#wizardSecondaryAction:focus {
    border: 2px solid #2264b8;
    padding: 4px 11px;
}
QScrollBar:vertical {
    background: #f2f4f9;
    width: 5px;
    margin: 1px;
}
QScrollBar::handle:vertical {
    background: #2264b8;
    border-radius: 0;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: #44b7ff;
}
QScrollBar::handle:vertical:pressed { background: #001170; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
    border: none;
}
QScrollBar:horizontal {
    background: #f2f4f9;
    height: 5px;
    margin: 1px;
}
QScrollBar::handle:horizontal {
    background: #2264b8;
    border-radius: 0;
    min-width: 28px;
}
QScrollBar::handle:horizontal:hover {
    background: #44b7ff;
}
QScrollBar::handle:horizontal:pressed { background: #001170; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: none;
    border: none;
}
QTextEdit#executionLog QScrollBar::handle:horizontal {
    background: #ffffff;
    border: 1px solid #cbd7ea;
}
QTextEdit#executionLog QScrollBar::handle:horizontal:hover {
    background: #44b7ff;
    border-color: #2264b8;
}
QTextEdit#executionLog QScrollBar::handle:horizontal:pressed {
    background: #2264b8;
    border-color: #001170;
}
QSplitter::handle {
    background-color: #cbd7ea;
}
QSplitter::handle:hover {
    background-color: #8fb6da;
}
QSplitter#mainSplitter::handle {
    background-color: #cbd7ea;
}
QSplitter#mainSplitter::handle:hover {
    background-color: #8fb6da;
}
QScrollArea {
    border: none;
    background-color: #ffffff;
}
QCheckBox {
    spacing: 7px;
    padding: 2px 0;
}
QWidget#settingsPage QCheckBox {
    padding: 1px 0;
}
QLabel#secondaryHelp {
    color: #52658b;
    font-size: 9pt;
    padding: 1px 0 2px 0;
}
QTextEdit#helpBody {
    border: none;
    border-left: 2px solid #cbd7ea;
    padding: 8px 10px;
    color: #14204a;
}
QGroupBox#helpSection {
    border-top: 1px solid #cbd7ea;
    margin-top: 1.55em;
    padding: 13px 8px 8px 8px;
}
QGroupBox#helpSection::title {
    color: #001170;
    font-size: 12pt;
    font-weight: 700;
    padding: 0 8px 2px 0;
}
QLabel#helpSectionBody {
    color: #14204a;
    background-color: #ffffff;
    padding: 2px 4px 4px 4px;
    font-size: 10pt;
}
QLabel#helpCallout, QLabel#settingsCallout, QLabel#configurationLockHint {
    color: #14204a;
    background-color: #f2f4f9;
    border: none;
    border-left: 3px solid #8fb6da;
    padding: 8px 10px;
}
QLabel#helpCallout[calloutKind="warning"], QLabel#settingsCallout[calloutKind="warning"] {
    background-color: #e7f0fb;
    border-left: 4px solid #2264b8;
}
QLabel#helpCallout[calloutKind="tip"], QLabel#settingsCallout[calloutKind="tip"] {
    background-color: #f7f9fc;
    border-left: 2px solid #b7cbe8;
}
QWidget#metadataErrorPanel {
    background-color: #faf3e8;
    border: none;
    border-left: 3px solid #9c5d10;
}
QLabel#metadataErrorText {
    color: #6b4a12;
    background-color: transparent;
    font-size: 9pt;
}
QToolButton#metadataErrorDetails {
    color: #2264b8;
    background-color: transparent;
    border: none;
    border-bottom: 1px solid #cbd7ea;
    padding: 1px 3px;
}
QLabel#settingsCallout {
    padding: 6px 8px;
}
QLabel#settingsCallout[compactPadding="true"] {
    padding: 3px 8px;
}
QLabel#configurationLockHint {
    font-size: 9pt;
    padding: 5px 8px;
}
QLabel#pageHeading {
    color: #001170;
    font-size: 12pt;
    font-weight: 700;
    background-color: #ffffff;
}
QPushButton#restoreAutomaticLink {
    color: #001170;
    border: none;
    background: transparent;
    padding: 3px 5px;
    min-height: 20px;
}
QPushButton#restoreAutomaticLink:hover {
    color: #1fa5ff;
    text-decoration: underline;
}
QPushButton#restoreAutomaticLink:focus {
    border: 1px solid #1fa5ff;
}
QFrame#configurationValidation {
    background: #f3f6fb;
    border: 1px solid #dce5f2;
    border-radius: 4px;
}
QFrame#configurationValidation QLabel {
    background: transparent;
    border: none;
    color: #52658b;
}
QLabel#configurationValidationHeading {
    color: #001170;
    font-weight: 600;
}
QFrame#pageHeadingRule {
    background-color: #2264b8;
    border: none;
}
QLabel#inlineGroupTitle {
    color: #001170;
    font-size: 10pt;
    font-weight: 600;
    background-color: #ffffff;
}
QLabel#helpContentsLabel {
    color: #001170;
    font-size: 9pt;
    font-weight: 800;
    padding: 2px 8px 2px 0;
}
QToolButton#helpNavLink, QToolButton#guideLink, QToolButton#settingsNavLink {
    color: #2264b8;
    background-color: #ffffff;
    border: none;
    border-bottom: 1px solid #f2f4f9;
    padding: 2px 6px;
    font-weight: 600;
}
QToolButton#externalLink {
    background-color: transparent;
    border: none;
    padding: 2px;
}
QToolButton#externalLink:hover {
    background-color: #f2f4f9;
    border: none;
}
QToolButton#externalLink:pressed {
    background-color: #e2f4ff;
    border: none;
}
QToolButton#helpNavLink:hover, QToolButton#guideLink:hover, QToolButton#settingsNavLink:hover {
    color: #001170;
    background-color: #f2f4f9;
    border-bottom: 1px solid #44b7ff;
}
QWidget#diagnosticHeader {
    background-color: #001170;
    border: none;
    border-bottom: 1px solid #8fb6da;
}
QLabel#diagnosticTitle {
    color: #ffffff;
    background-color: #001170;
    font-size: 13pt;
    font-weight: 800;
    letter-spacing: 1px;
}
QLabel#diagnosticSubtitle {
    color: #b9dcf3;
    background-color: #001170;
    font-size: 9pt;
    font-weight: 600;
}
QLabel#diagnosticStatus {
    color: #001170;
    background-color: #f2f4f9;
    border: 1px solid #8fb6da;
    padding: 4px 10px;
    min-width: 58px;
    font-size: 9pt;
    font-weight: 800;
}
QGroupBox#diagnosticSection {
    border-top: 1px solid #cbd7ea;
    margin-top: 1.25em;
    padding: 10px 6px 5px 6px;
}
QGroupBox#diagnosticSection[summaryDensity="compact"] {
    margin-top: 1.05em;
    padding: 3px 4px 1px 4px;
}
QGroupBox#diagnosticSection::title,
QLabel#diagnosticSectionTitle {
    color: #2264b8;
    background-color: #ffffff;
    font-size: 9pt;
    font-weight: 800;
    letter-spacing: 1px;
}
QLabel#diagnosticSummaryValue {
    color: #001170;
    background-color: #ffffff;
}
QToolButton#diagnosticTextAction {
    color: #2264b8;
    background-color: transparent;
    border: none;
    border-bottom: 1px solid #f2f4f9;
    padding: 2px 4px;
    font-size: 9pt;
}
QToolButton#diagnosticTextAction:hover {
    color: #001170;
    background-color: #f2f4f9;
    border-bottom: 1px solid #44b7ff;
}
QWidget#diagnosticMetric {
    background-color: #f7f9fc;
    border: none;
    border-top: 1px solid #8fb6da;
}
QLabel#diagnosticMetricValue {
    color: #001170;
    background-color: #f7f9fc;
    font-size: 12pt;
    font-weight: 800;
}
QLabel#diagnosticMetricLabel {
    color: #52658b;
    background-color: #f7f9fc;
    font-size: 8.5pt;
    font-weight: 600;
}
QWidget#diagnosticMetric[metricDensity="compact"] {
    background-color: #fbfcfe;
    border-top: 1px solid #cbd7ea;
}
QWidget#diagnosticMetric[metricDensity="compact"] QLabel#diagnosticMetricValue {
    background-color: #fbfcfe;
    font-size: 11pt;
}
QWidget#diagnosticMetric[metricDensity="compact"] QLabel#diagnosticMetricLabel {
    background-color: #fbfcfe;
    color: #52658b;
    font-size: 8pt;
}
QLabel#diagnosticMeta {
    color: #52658b;
    font-size: 8.5pt;
}
QTableWidget#diagnosticTable {
    border: 1px solid #f2f4f9;
    gridline-color: #f2f4f9;
    alternate-background-color: #f7f9fc;
    /* (Addendum 3.16.27 §7) softer selected-row highlight: light tint with
       the dark navy text keeps WCAG-grade contrast without the aggressive
       saturated blue. */
    selection-background-color: #cfe4ff;
    selection-color: #001170;
}
QTableWidget#diagnosticTable QHeaderView::section {
    background-color: #f2f4f9;
    color: #001170;
    border: none;
    border-bottom: 1px solid #cbd7ea;
    padding: 6px;
}
QPushButton#diagnosticSecondaryButton {
    background-color: #ffffff;
    color: #2264b8;
    border-color: #8fb6da;
    font-weight: 600;
}
QPushButton#diagnosticSecondaryButton:hover {
    background-color: #f2f4f9;
    color: #001170;
}
QPushButton#metricsControlButton {
    background-color: #ffffff;
    color: #2264b8;
    border: 1px solid #cbd7ea;
    border-radius: 0;
    padding: 1px 8px;
    min-height: 17px;
    font-size: 7.7pt;
    font-weight: 600;
}
QPushButton#metricsControlButton:hover {
    background-color: #f2f4f9;
    border-color: #2264b8;
    color: #001170;
}
QPushButton#metricsViewToggle {
    background-color: #ffffff;
    color: #52658b;
    border: 1px solid #cbd7ea;
    border-radius: 0;
    padding: 1px 8px;
    min-height: 17px;
    font-size: 7.7pt;
    font-weight: 600;
}
QPushButton#metricsViewToggle:hover {
    border-color: #2264b8;
    color: #001170;
}
QPushButton#metricsViewToggle:checked {
    background-color: #edf3fa;
    border-color: #2264b8;
    color: #001170;
}
QPushButton#metricsViewToggle:disabled {
    color: #5a6b8c;
    border-color: #cbd7ea;
    background-color: #f7f9fc;
}
QLabel#metricsHintLabel {
    color: #9aa8c2;
    font-size: 7.3pt;
    font-style: italic;
}
QSplitter#diagnosticSplitter::handle {
    background-color: #cbd7ea;
}
QDialog#phaseStudioErrorDialog {
    background-color: #ffffff;
}
QWidget#errorDialogHeader {
    background-color: #001170;
    border-bottom: 1px solid #8fb6da;
}
QLabel#errorDialogEyebrow {
    color: #b9dcf3;
    background-color: #001170;
    font-size: 8pt;
    font-weight: 700;
    letter-spacing: 1px;
}
QLabel#errorDialogTitle {
    color: #ffffff;
    background-color: #001170;
    font-size: 13pt;
    font-weight: 800;
}
QWidget#errorDialogBody {
    background-color: #ffffff;
}
QLabel#errorDialogSectionLabel {
    color: #52658b;
    background-color: transparent;
    font-size: 8pt;
    font-weight: 800;
    letter-spacing: 1px;
}
QLabel#errorDialogSummary, QLabel#errorDialogGuidance {
    color: #14204a;
    background-color: transparent;
}
QPlainTextEdit#errorDialogDetails {
    color: #14204a;
    background-color: #f7f9fc;
    border: 1px solid #cbd7ea;
    padding: 7px;
    font-size: 8.5pt;
}
QPushButton#errorPrimaryAction {
    color: #ffffff;
    background-color: #001170;
    border-color: #001170;
}
QPushButton#errorAction, QPushButton#errorDetailsButton,
QPushButton#errorCopyButton, QPushButton#errorCloseButton {
    color: #52658b;
    background-color: #ffffff;
    border-color: #cbd7ea;
    font-weight: 600;
}
QSplashScreen#phaseStudioSplash {
    background-color: #ffffff;
    border: 1px solid #cbd7ea;
    border-radius: 4px;
}
QLabel#splashTitle {
    color: #001170;
    background-color: transparent;
    font-size: 19pt;
    font-weight: 400;
}
QLabel#splashSubtitle {
    color: #52658b;
    background-color: transparent;
    font-size: 9.5pt;
    font-weight: 600;
}
QLabel#splashStatus {
    color: #14204a;
    background-color: transparent;
    font-size: 9.5pt;
}
QLabel#splashFooter {
    color: #8794ad;
    background-color: transparent;
    font-size: 8.5pt;
}
QLabel#splashLogo {
    background-color: transparent;
}
QProgressBar#splashProgress {
    min-height: 4px;
    max-height: 4px;
    background-color: #edf2f8;
    border: none;
}
QProgressBar#splashProgress::chunk {
    background-color: #2264b8;
}
a { color: #2264b8; }
"""


_TOOLTIP_WRAP_PREFIX = '<div style="max-width:'


def _wrap_tooltip_html(text: str, max_width: int = 380) -> str:
    """Cap a tooltip's rendered width. A plain-text QToolTip never wraps, so
    a single long sentence can otherwise span most of the screen; wrapping
    it as rich text inside a width-capped div fixes that regardless of how
    long the underlying sentence is. Blank-line-separated parts (e.g. a
    PathRow's description plus its live "Path: ..." line) become separate
    paragraphs; ordinary internal whitespace/newlines within each part
    collapse to a single space, matching plain-text tooltip conventions.
    Already-wrapped text (e.g. a tooltip copied from one widget to another
    via .toolTip()) is returned unchanged rather than wrapped again."""
    if text.startswith(_TOOLTIP_WRAP_PREFIX):
        return text
    import html as _html
    parts = [part.strip() for part in text.split("\n\n") if part.strip()]
    if not parts:
        return ""
    body = "<br><br>".join(_html.escape(" ".join(part.split())) for part in parts)
    return f'{_TOOLTIP_WRAP_PREFIX}{max_width}px;">{body}</div>'


def _install_tooltip_width_cap(app: object) -> None:
    """Monkey-patch QWidget.setToolTip once per process so every tooltip set
    anywhere in the app -- present call sites and any added later -- is
    automatically capped to a readable width, instead of auditing and
    wrapping each call site by hand. Idempotent: safe if
    apply_phase_studio_style() runs more than once in the same process."""
    from PySide6.QtWidgets import QWidget

    if getattr(QWidget.setToolTip, "_phase_studio_wraps_tooltips", False):
        return
    original_set_tooltip = QWidget.setToolTip

    def _phase_studio_set_tooltip(self, text=""):
        original_set_tooltip(self, _wrap_tooltip_html(str(text or "")))

    _phase_studio_set_tooltip._phase_studio_wraps_tooltips = True
    QWidget.setToolTip = _phase_studio_set_tooltip


def install_wheel_safety(app: object) -> object:
    """Stop the mouse wheel from silently changing configuration values.

    Scrolling a settings page used to alter whatever spin box or combo box the
    pointer happened to pass over, quietly changing a scientific setting the
    user never touched and never saw change.

    A value editor only accepts wheel input after it has been *explicitly
    clicked*. Keyboard focus alone is deliberately not enough: Tab, programmatic
    focus and restoring a page all set focus without the user ever pointing at
    the control. Clicking arms it; losing focus disarms it.

    When an editor is not armed the wheel event is forwarded to the nearest
    scroll area so the page scrolls as the user intended -- it is redirected,
    never swallowed.

    Deliberately untouched: scroll bars and scroll areas themselves, an open
    combo box popup (its list scrolls normally), and every canvas-style widget,
    so Matplotlib wheel zoom and the structure viewer keep working.

    Returns the installed filter (also stored on the application), so tests and
    a later re-style can find it.
    """
    from PySide6.QtCore import QEvent, QObject, Qt
    from PySide6.QtWidgets import (
        QAbstractScrollArea,
        QAbstractSlider,
        QAbstractSpinBox,
        QApplication,
        QComboBox,
        QScrollBar,
    )

    class WheelSafetyFilter(QObject):
        """Application-wide click-to-arm wheel guard for value editors."""

        def __init__(self, parent=None):
            super().__init__(parent)
            self._armed = None

        @staticmethod
        def is_value_editor(widget) -> bool:
            """Form/configuration editors whose value the wheel would change.

            QAbstractSlider covers QSlider, but QScrollBar is a slider too and
            must keep its normal wheel behaviour, so it is excluded explicitly.
            """
            if isinstance(widget, QScrollBar):
                return False
            return isinstance(widget, (QAbstractSpinBox, QComboBox, QAbstractSlider))

        def editor_for(self, widget):
            """The value editor that *widget* belongs to, if any.

            Spin boxes and combo boxes are compound widgets: the press and the
            wheel both land on an internal QLineEdit or button child, never on
            the editor itself, so the event has to be resolved back to the
            editor or clicking one would never arm it.
            """
            node = widget
            while node is not None:
                if self.is_value_editor(node):
                    return node
                try:
                    node = node.parentWidget()
                except Exception:
                    return None
            return None

        def is_armed(self, widget) -> bool:
            return self._armed is not None and self._armed is widget

        def arm(self, widget) -> None:
            self._armed = widget if self.is_value_editor(widget) else None

        def disarm(self, widget=None) -> None:
            if widget is None or self._armed is widget:
                self._armed = None

        @staticmethod
        def _popup_is_open(widget) -> bool:
            if not isinstance(widget, QComboBox):
                return False
            try:
                view = widget.view()
                return view is not None and view.isVisible()
            except Exception:
                return False

        @staticmethod
        def _scrollable_ancestor(widget):
            parent = widget.parentWidget() if widget is not None else None
            while parent is not None:
                if isinstance(parent, QAbstractScrollArea):
                    return parent
                parent = parent.parentWidget()
            return None

        def eventFilter(self, watched, event):  # noqa: N802 - Qt override
            try:
                event_type = event.type()
            except Exception:
                return False

            if event_type == QEvent.Type.MouseButtonPress:
                # Explicit pointer activation is the ONLY thing that arms an
                # editor. A press anywhere else disarms whatever was armed.
                # Qt delivers the same press to the editor AND to its
                # ancestors, so disarming whenever a press does not resolve to
                # an editor would immediately undo the arming that the very
                # same click just performed. Arming happens here; disarming is
                # left entirely to FocusOut, which fires as soon as the user
                # clicks or tabs anywhere else.
                editor = self.editor_for(watched)
                if editor is not None:
                    self.arm(editor)
                return False

            if event_type == QEvent.Type.FocusOut:
                editor = self.editor_for(watched)
                # Opening a combo box moves focus into its own popup, which is
                # not the user leaving the editor -- disarming there would undo
                # the arming that opening it just performed.
                if editor is not None and not self._popup_is_open(editor):
                    self.disarm(editor)
                return False

            if event_type != QEvent.Type.Wheel:
                return False
            editor = self.editor_for(watched)
            if editor is None:
                return False
            if self.is_armed(editor) or self._popup_is_open(editor):
                return False  # deliberate interaction: normal behaviour

            # Not armed: give the scroll the user actually meant to the page.
            scroll_area = self._scrollable_ancestor(editor)
            if scroll_area is not None:
                QApplication.sendEvent(scroll_area.viewport(), event)
            return True

    try:
        previous = getattr(app, "_phase_studio_wheel_filter", None)
        if previous is not None:
            app.removeEventFilter(previous)
        wheel_filter = WheelSafetyFilter(app)
        app._phase_studio_wheel_filter = wheel_filter
        app.installEventFilter(wheel_filter)
        return wheel_filter
    except Exception:
        return None


def apply_phase_studio_style(app: object) -> None:
    """Apply the SharpED logo palette and Phase Studio visual system."""
    # Windows' offscreen Qt plugin can start with an empty font database.
    # Register its existing UI fonts before a bundled display face becomes
    # the fallback for every unrelated control in generated previews.
    from .ui_branding import standard_ui_font
    app.setFont(standard_ui_font())
    try:
        _install_tooltip_width_cap(app)
    except Exception:
        pass
    try:
        install_wheel_safety(app)
    except Exception:
        pass
    try:
        from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt
        from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
        from PySide6.QtWidgets import QAbstractSpinBox, QComboBox, QProxyStyle, QStyle, QStyleFactory, QWidget

        class PhaseStudioStyle(QProxyStyle):
            """Keep Fusion behavior while drawing crisp, theme-independent arrows."""

            @staticmethod
            def _draw_chevron(painter, rect, *, up: bool, enabled: bool, hovered: bool, pressed: bool) -> None:
                logical_rect = QRectF(rect)
                center = logical_rect.center()
                half_width = CONTROL_ARROW_WIDTH / 2.0
                half_height = CONTROL_ARROW_HEIGHT / 2.0
                path = QPainterPath()
                if up:
                    path.moveTo(QPointF(center.x() - half_width, center.y() + half_height))
                    path.lineTo(QPointF(center.x(), center.y() - half_height))
                    path.lineTo(QPointF(center.x() + half_width, center.y() + half_height))
                else:
                    path.moveTo(QPointF(center.x() - half_width, center.y() - half_height))
                    path.lineTo(QPointF(center.x(), center.y() + half_height))
                    path.lineTo(QPointF(center.x() + half_width, center.y() - half_height))
                color = "#8794ad" if not enabled else ("#001170" if pressed else ("#2264b8" if hovered else "#001170"))
                pen = QPen(QColor(color), CONTROL_ARROW_STROKE_WIDTH)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                painter.save()
                painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(path)
                painter.restore()

            def drawPrimitive(self, element, option, painter, widget=None):  # type: ignore[override]
                up_elements = {QStyle.PE_IndicatorArrowUp, QStyle.PE_IndicatorSpinUp}
                down_elements = {QStyle.PE_IndicatorArrowDown, QStyle.PE_IndicatorSpinDown}
                if element in up_elements or element in down_elements:
                    enabled = bool(option.state & QStyle.State_Enabled)
                    hovered = bool(option.state & QStyle.State_MouseOver)
                    pressed = bool(option.state & (QStyle.State_Sunken | QStyle.State_On))
                    self._draw_chevron(
                        painter,
                        QRectF(option.rect),
                        up=element in up_elements,
                        enabled=enabled,
                        hovered=hovered,
                        pressed=pressed,
                    )
                    return
                super().drawPrimitive(element, option, painter, widget)

        base_style = QStyleFactory.create("Fusion")
        if base_style is not None:
            app.setStyle(PhaseStudioStyle(base_style))

        class ControlArrowOverlay(QWidget):
            """Paint one canonical vector chevron family above styled Qt subcontrols."""

            def __init__(self, owner) -> None:
                super().__init__(owner)
                self.hovered_part = ""
                self.pressed_part = ""
                self.setObjectName("phaseStudioArrowOverlay")
                self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
                self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
                self.setAutoFillBackground(False)

            @property
            def owner(self):
                # Qt already owns the parent relationship. A second Python
                # owner -> overlay -> owner cycle can be cleared while Qt still
                # dispatches paint events during dialog collection/shutdown.
                return self.parentWidget()

            def arrow_rects(self):
                full_rect = QRectF(0.0, 0.0, float(self.width()), float(self.height()))
                if isinstance(self.owner, QComboBox):
                    return (("down", full_rect, False),)
                half_height = full_rect.height() / 2.0
                return (
                    ("up", QRectF(0.0, 0.0, full_rect.width(), half_height), True),
                    ("down", QRectF(0.0, half_height, full_rect.width(), half_height), False),
                )

            def _background_for(self, part: str, enabled: bool) -> str:
                if not enabled:
                    return "#e7ecf3"
                if self.pressed_part == part:
                    return "#c8eaff"
                if self.hovered_part == part:
                    return "#e2f4ff"
                return "#f2f4f9"

            def paintEvent(self, event) -> None:  # type: ignore[override]
                del event
                owner = self.owner
                if owner is None or not hasattr(self, 'hovered_part'):
                    return
                painter = QPainter(self)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                enabled = owner.isEnabled()
                parts = self.arrow_rects()
                for part, rect, _up in parts:
                    painter.fillRect(rect, QColor(self._background_for(part, enabled)))
                separator_pen = QPen(QColor("#cbd7ea"), 1.0)
                painter.setPen(separator_pen)
                painter.drawLine(QPointF(0.5, 0.0), QPointF(0.5, float(self.height())))
                if len(parts) == 2:
                    midpoint = float(self.height()) / 2.0
                    painter.drawLine(QPointF(0.5, midpoint), QPointF(float(self.width()), midpoint))
                bottom_color = "#2264b8" if self.owner.hasFocus() else ("#8fb6da" if self.owner.underMouse() else "#cbd7ea")
                bottom_width = 2.0 if self.owner.hasFocus() else 1.0
                bottom_pen = QPen(QColor(bottom_color), bottom_width)
                painter.setPen(bottom_pen)
                painter.drawLine(
                    QPointF(0.0, float(self.height()) - bottom_width / 2.0),
                    QPointF(float(self.width()), float(self.height()) - bottom_width / 2.0),
                )
                for part, rect, up in parts:
                    PhaseStudioStyle._draw_chevron(
                        painter,
                        rect,
                        up=up,
                        enabled=enabled,
                        hovered=self.hovered_part == part,
                        pressed=self.pressed_part == part,
                    )

        class ControlArrowFilter(QObject):
            """Attach and synchronize transparent arrow overlays application-wide."""

            @staticmethod
            def _is_control(widget) -> bool:
                return isinstance(widget, (QComboBox, QAbstractSpinBox))

            def _ensure_overlay(self, owner):
                overlay = getattr(owner, "_phase_studio_arrow_overlay", None)
                if overlay is None or not hasattr(overlay, "hovered_part"):
                    overlay = ControlArrowOverlay(owner)
                    owner._phase_studio_arrow_overlay = overlay
                    owner.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
                    owner.setMouseTracking(True)
                button_width = min(CONTROL_ARROW_BUTTON_WIDTH, owner.width())
                overlay.setGeometry(owner.width() - button_width, 0, button_width, owner.height())
                overlay.setVisible(owner.isVisible())
                overlay.raise_()
                return overlay

            @staticmethod
            def _part_at(owner, position) -> str:
                if position.x() < owner.width() - CONTROL_ARROW_BUTTON_WIDTH:
                    return ""
                if isinstance(owner, QComboBox):
                    return "down"
                return "up" if position.y() < owner.height() / 2.0 else "down"

            def eventFilter(self, watched, event):  # type: ignore[override]
                if not self._is_control(watched):
                    return False
                event_type = event.type()
                if event_type in {
                    QEvent.Type.Polish,
                    QEvent.Type.Show,
                    QEvent.Type.Resize,
                    QEvent.Type.EnabledChange,
                    QEvent.Type.StyleChange,
                }:
                    self._ensure_overlay(watched).update()
                elif event_type in {QEvent.Type.HoverMove, QEvent.Type.MouseMove}:
                    overlay = self._ensure_overlay(watched)
                    position = event.position()
                    part = self._part_at(watched, position)
                    if overlay.hovered_part != part:
                        overlay.hovered_part = part
                        overlay.update()
                elif event_type == QEvent.Type.MouseButtonPress:
                    overlay = self._ensure_overlay(watched)
                    overlay.pressed_part = self._part_at(watched, event.position())
                    overlay.update()
                elif event_type == QEvent.Type.MouseButtonRelease:
                    overlay = self._ensure_overlay(watched)
                    overlay.pressed_part = ""
                    overlay.hovered_part = self._part_at(watched, event.position())
                    overlay.update()
                elif event_type in {QEvent.Type.Leave, QEvent.Type.Hide}:
                    overlay = self._ensure_overlay(watched)
                    overlay.hovered_part = ""
                    overlay.pressed_part = ""
                    overlay.update()
                return False

        previous_filter = getattr(app, "_phase_studio_control_arrow_filter", None)
        if previous_filter is not None:
            app.removeEventFilter(previous_filter)
        arrow_filter = ControlArrowFilter(app)
        app._phase_studio_control_arrow_filter = arrow_filter
        app.installEventFilter(arrow_filter)
        for existing_widget in app.allWidgets():
            if arrow_filter._is_control(existing_widget):
                arrow_filter._ensure_overlay(existing_widget)
    except Exception:
        pass

    app.setStyleSheet(_SHARPED_QSS)
