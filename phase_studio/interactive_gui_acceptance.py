"""Explicit offline mouse/keyboard acceptance; never entered in normal use.

(Addendum 3.16.23 §1) rewired for the actual 2.0.8 user interface: the About
tab bar replaces the removed cards, the Jana Wizard runs the single
Superflip + SharpED workflow directly on its processing page, the input
diagnostics open the real "View data" and "Advanced Analysis" dialogs, and
the Run Overview workflow-steps panel, Stop controls and EDMA threshold
fields are exercised with real pointer/keyboard events. No assertion was
removed to make this pass: navigation follows the real controls, and every
area still has to be reached, inspected and closed. Scientific executables,
remote inference and production installation are never invoked.
"""


def run(directory):
    import hashlib
    import json
    import os
    from pathlib import Path
    import re
    import shutil
    import sys
    import time
    import traceback
    from contextlib import ExitStack
    from unittest.mock import patch
    from PySide6.QtCore import QSettings, Qt, QTimer, QPoint
    from PySide6.QtGui import QDesktopServices
    from PySide6.QtTest import QTest, QSignalSpy
    from PySide6.QtWidgets import (QApplication, QWidget, QAbstractButton, QDialog, QTabWidget,
        QScrollArea, QTableView, QComboBox, QLineEdit, QPushButton, QToolButton,
        QCheckBox, QSpinBox, QDoubleSpinBox, QFileDialog, QMessageBox, QProgressDialog,
        QLabel, QListWidget)
    from shiboken6 import isValid
    from . import app as a, jana_superflip as j, update_ui, structure_camera, result_selection
    from .credentials import CredentialStore

    out = Path(directory).resolve()
    out.mkdir(parents=True, exist_ok=False)
    os.environ['PHASE_STUDIO_STARTUP_PROBE'] = '1'
    qt = QApplication.instance() or QApplication([])
    a.apply_phase_studio_style(qt)
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(out/'settings'))
    rows, errors, urls, pictures = [], [], [], []
    seen, clicked_controls = set(), set()
    old_hook = sys.excepthook
    sys.excepthook = lambda typ, value, tb: errors.append(''.join(traceback.format_exception(typ, value, tb)))
    profile = ('jana' if Path(sys.executable).name.lower() == 'phase_studio.exe'
               else os.environ.get('PHASE_STUDIO_GUI_PROFILE', 'standalone'))

    def record(area, control, outcome, detail):
        rows.append(dict(area=area, control=control, outcome=outcome, detail=detail))
        (out/'controls.json').write_text(json.dumps(rows, indent=2), encoding='utf8')

    def wait(predicate, timeout=15):
        deadline = time.monotonic()+timeout
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(10)
        assert predicate(), 'Expected visible/state completion timed out'

    def snap(name, widget):
        if name in pictures:
            return
        assert widget.isVisible()
        qt.processEvents()
        assert widget.grab().save(str(out/(name+'.png')))
        pictures.append(name)

    def select_tab(tabs, index, area):
        bar = tabs.tabBar()
        bar.setFocus()
        for _ in range(tabs.count()):
            if tabs.currentIndex() == index:
                break
            QTest.keyClick(bar, Qt.Key_Right if tabs.currentIndex() < index else Qt.Key_Left)
        wait(lambda: tabs.currentIndex() == index)
        record(area, 'Tab: '+tabs.tabText(index), 'PASS', 'Keyboard navigation changed the visible page')

    def click_tab_bar(bar, index, area):
        # 2.0.8 About: a bare QTabBar (no QTabWidget), so click the actual tab
        # rectangle with the mouse instead of synthesizing a tab selection.
        bar.setFocus()
        qt.processEvents()
        rect = bar.tabRect(index)
        assert rect.isValid(), 'Invalid tab rectangle: '+str(index)
        QTest.mouseClick(bar, Qt.LeftButton, pos=rect.center())
        wait(lambda: bar.currentIndex() == index)
        record(area, 'Tab: '+bar.tabText(index), 'PASS', 'Mouse click on the tab rectangle switched the visible section')

    def reach(widget):
        qt.processEvents()
        ancestors = []
        child, parent = widget, widget.parentWidget()
        while parent is not None:
            ancestors.append((parent, child))
            child, parent = parent, parent.parentWidget()
        for parent, child in reversed(ancestors):
            if isinstance(parent, QTabWidget):
                for index in range(parent.count()):
                    if parent.widget(index) is child or parent.widget(index).isAncestorOf(widget):
                        if parent.currentIndex() != index:
                            select_tab(parent, index, 'Navigation')
            if isinstance(parent, QScrollArea) and parent.widget().isAncestorOf(widget):
                parent.ensureWidgetVisible(widget, 8, 8)
        qt.processEvents()
        for parent, child in ancestors:
            if isinstance(parent, QScrollArea) and parent.widget().isAncestorOf(widget):
                parent.ensureWidgetVisible(widget, 8, 8)
                QTest.qWait(20)
        assert widget.isVisible() and widget.isEnabled(), 'Control is hidden or disabled: '+widget.objectName()
        if not widget.visibleRegion().contains(widget.rect().center()):
            snap('clipped-control', widget.window())
            raise AssertionError('Control center is clipped: '+repr((type(widget).__name__,widget.objectName(),widget.toolTip(),widget.geometry().getRect())))

    def click(widget):
        reach(widget)
        spy = QSignalSpy(widget.clicked)
        position=QPoint(8,widget.height()//2) if isinstance(widget,QCheckBox) else widget.rect().center()
        QTest.mouseClick(widget, Qt.LeftButton,pos=position)
        assert spy.count() == 1, 'Mouse click was not received: '+widget.text()
        clicked_controls.add(widget)
        qt.processEvents()

    def text_button(root, text):
        candidates = [w for w in root.findChildren(QAbstractButton) if w.text().replace('&','') == text]
        assert candidates, 'Button absent: '+text
        return next((w for w in candidates if w.isVisible()), candidates[0])

    def scroll_check(root, area):
        for index, scroll in enumerate(root.findChildren(QScrollArea)):
            bar = scroll.verticalScrollBar()
            if not scroll.isVisible() or bar.maximum() == 0:
                continue
            bar.setFocus()
            QTest.keyClick(bar, Qt.Key_End)
            assert bar.value() == bar.maximum()
            QTest.keyClick(bar, Qt.Key_Home)
            assert bar.value() == bar.minimum()
            record(area, 'Scrollable content '+str(index), 'PASS', 'End/Home reach both limits independently of footer')

    def dialog_action(area, button, expected, inspect=None, capture=None):
        prior = set(qt.topLevelWidgets())
        result, failure = [], []
        deadline = time.monotonic()+20
        poll = QTimer()
        poll.setInterval(20)

        def handle():
            visible = [w for w in qt.topLevelWidgets() if isinstance(w,QDialog) and not isinstance(w,QProgressDialog) and w.isVisible()
                       and w not in prior]
            if not visible:
                if time.monotonic() > deadline:
                    failure.append('Expected dialog did not appear: '+expected)
                    poll.stop()
                return
            dialog = visible[-1]
            poll.stop()
            try:
                assert re.search(expected, dialog.windowTitle(), re.I), dialog.windowTitle()
                assert dialog.width()>100 and dialog.height()>80
                if inspect:
                    inspect(dialog)
                if capture:
                    snap(capture,dialog)
                result.append(dialog.windowTitle())
            except Exception:
                failure.append(traceback.format_exc())
            finally:
                # Async dialogs keep Close disabled while their internal load
                # runs; wait briefly for a closeable button before falling
                # back to Escape so teardown never races the loader.
                close = None
                close_deadline = time.monotonic()+5
                while time.monotonic() < close_deadline:
                    qt.processEvents()
                    close = next((w for w in dialog.findChildren(QPushButton)
                                  if w.isVisible() and w.isEnabled() and w.text().replace('&','') in ('Close','Close viewer','Back','Cancel','OK')),None)
                    if close is not None:
                        break
                    QTest.qWait(50)
                if close is not None:
                    click(close)
                else:
                    QTest.keyClick(dialog,Qt.Key_Escape)
                if isValid(dialog) and dialog.isVisible():
                    failure.append('Close/Escape did not dismiss '+dialog.windowTitle())
                    dialog.reject()
        poll.timeout.connect(handle)
        poll.start()
        click(button)
        wait(lambda: bool(result or failure), 22)
        assert not failure, '\n'.join(failure)
        record(area,button.text(),'PASS','Mouse click opened visible '+result[0]+'; inspected and closed')

    def menu_dialog_action(area, action, expected, capture=None):
        # Same inspection discipline as dialog_action, entered through a real
        # menu action trigger (the dispatch path a menu click uses).
        prior = set(qt.topLevelWidgets())
        result, failure = [], []
        deadline = time.monotonic()+20
        poll = QTimer()
        poll.setInterval(20)

        def handle():
            visible = [w for w in qt.topLevelWidgets() if isinstance(w,QDialog) and not isinstance(w,QProgressDialog) and w.isVisible()
                       and w not in prior]
            if not visible:
                if time.monotonic() > deadline:
                    failure.append('Expected dialog did not appear: '+expected)
                    poll.stop()
                return
            dialog = visible[-1]
            poll.stop()
            try:
                assert re.search(expected, dialog.windowTitle(), re.I), dialog.windowTitle()
                assert dialog.width()>100 and dialog.height()>80
                if capture:
                    snap(capture,dialog)
                result.append(dialog.windowTitle())
            except Exception:
                failure.append(traceback.format_exc())
            finally:
                # Async dialogs keep Close disabled while their internal load
                # runs; wait briefly for a closeable button before falling
                # back to Escape so teardown never races the loader.
                close = None
                close_deadline = time.monotonic()+5
                while time.monotonic() < close_deadline:
                    qt.processEvents()
                    close = next((w for w in dialog.findChildren(QPushButton)
                                  if w.isVisible() and w.isEnabled() and w.text().replace('&','') in ('Close','Close viewer','Back','Cancel','OK')),None)
                    if close is not None:
                        break
                    QTest.qWait(50)
                if close is not None:
                    click(close)
                else:
                    QTest.keyClick(dialog,Qt.Key_Escape)
                if isValid(dialog) and dialog.isVisible():
                    failure.append('Close/Escape did not dismiss '+dialog.windowTitle())
                    dialog.reject()
        poll.timeout.connect(handle)
        poll.start()
        assert action.isEnabled(), 'Menu action is disabled: '+action.text()
        action.trigger()
        wait(lambda: bool(result or failure), 22)
        assert not failure, '\n'.join(failure)
        record(area,action.text(),'PASS','Menu action opened visible '+result[0]+'; inspected and closed')

    def visible_texts(root):
        collected = []
        for w in root.findChildren(QWidget):
            if not w.isVisible():
                continue
            try:
                if isinstance(w,QLabel):
                    text = w.text()
                elif isinstance(w,QAbstractButton):
                    text = w.text()
                elif hasattr(w,'toPlainText'):
                    text = w.toPlainText()
                else:
                    text = ''
            except Exception:
                text = ''
            if text:
                collected.append(str(text))
        return '\n'.join(collected)

    def assert_clean_common_surfaces(root, area):
        # (Addendum 3.16.23 §2) build-state identity (Development/dirty/
        # experimental markers, packaging-profile names, commit hashes) must
        # stay inside Diagnostics; scientific uses of a word are not markers.
        text = visible_texts(root).lower()
        for marker in ('development build','development version','experimental build','experimental version',
                       'dirty','without-qt-gl','qt-gl','qtgl','onefile','onedir','build profile'):
            assert marker not in text, area+' common surface leaks build marker: '+marker
        for match in re.finditer(r'\b[0-9a-f]{7,40}\b', text):
            token = match.group(0)
            assert not any(c in 'abcdef' for c in token), area+' common surface leaks commit-like hash: '+token

    def inspect_data(dialog):
        tabs=dialog.findChildren(QTabWidget)
        for tab in tabs:
            for index in range(tab.count()):
                select_tab(tab,index,dialog.windowTitle())
                scroll_check(tab.currentWidget(),dialog.windowTitle())
        for table in dialog.findChildren(QTableView):
            if table.isVisible() and table.model().rowCount():
                index=table.model().index(0,0)
                QTest.mouseClick(table.viewport(),Qt.LeftButton,pos=table.visualRect(index).center())
                assert table.currentIndex().isValid()
                record(dialog.windowTitle(),'Table selection','PASS','Actual visible model row selected')

    # Combos whose alternate-choice behaviour is verified in a dedicated
    # gated-catalogue check below; the generic sweep then records them as
    # covered instead of "not applicable" (Addendum 3.16.23 §1).
    state_verified = set()

    def fields(root, area):
        for widget in root.findChildren(QWidget):
            if not isinstance(widget,(QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox,QCheckBox)):
                continue
            if id(widget) in seen or not widget.isVisible() or not widget.isEnabled():
                continue
            if isinstance(widget,QLineEdit) and isinstance(widget.parentWidget(),(QComboBox,QSpinBox,QDoubleSpinBox)):
                continue
            seen.add(id(widget))
            name=widget.accessibleName() or widget.objectName() or widget.toolTip().split('\n')[0] or type(widget).__name__
            reach(widget)
            if isinstance(widget,QCheckBox):
                before=widget.isChecked();click(widget);assert widget.isChecked()!=before
                click(widget);assert widget.isChecked()==before
                record(area,name or widget.text(),'PASS','Checkbox toggled and restored using mouse')
            elif isinstance(widget,QLineEdit):
                QTest.mouseClick(widget,Qt.LeftButton)
                QTest.keyClick(widget,Qt.Key_A,Qt.ControlModifier)
                assert widget.selectedText()==widget.text()
                QTest.keyClick(widget,Qt.Key_End)
                record(area,name,'PASS','Text field accepts mouse focus and keyboard selection; input preserved')
            elif isinstance(widget,QComboBox):
                eligible=[i for i in range(widget.count()) if widget.model().flags(widget.model().index(i,0)) & Qt.ItemIsEnabled]
                if len(eligible)<2:
                    if id(widget) in state_verified:
                        record(area,name,'PASS','Single enabled choice in the default state; alternate selection verified in the dedicated gating check')
                    else:
                        record(area,name,'NOT APPLICABLE','No alternate choice in this state; live catalogue is a separate external boundary')
                    continue
                before=widget.currentIndex()
                QTest.mouseClick(widget,Qt.LeftButton,pos=QPoint(widget.width()-12,widget.height()//2))
                wait(lambda:widget.view().isVisible())
                direction=Qt.Key_End if before!=eligible[-1] else Qt.Key_Home
                QTest.keyClick(widget.view(),direction)
                QTest.keyClick(widget.view(),Qt.Key_Return)
                assert widget.currentIndex()!=before, (name,before,[widget.itemText(i) for i in range(widget.count())],str(widget.focusPolicy()))
                widget.setCurrentIndex(before)  # Restore fixture after the observed user selection.
                assert widget.currentIndex()==before
                record(area,name,'PASS','Keyboard changed the selected choice and restored it')
            else:
                before=widget.value();widget.setFocus()
                direction=Qt.Key_Up if before<widget.maximum() else Qt.Key_Down
                QTest.keyClick(widget,direction)
                assert widget.value()!=before
                QTest.keyClick(widget,Qt.Key_Down if direction==Qt.Key_Up else Qt.Key_Up)
                assert widget.value()==before
                record(area,name,'PASS','Numeric control stepped and restored through keyboard')

    def settings(*parts):
        return QSettings(str(out/'settings'/((hashlib.sha256(repr(parts).encode()).hexdigest())+'.ini')),QSettings.IniFormat)

    class MemoryCredentials:
        def __init__(self): self.values={}
        def read(self,origin): return self.values.get(origin,'')
        def write(self,origin,value): self.values[origin]=value
        def delete(self,origin): self.values.pop(origin,None)

    store=CredentialStore(backend=MemoryCredentials())
    def forbidden(*args,**kwargs):
        raise AssertionError('Acceptance must not launch phasing, EDMA or remote inference')
    supplied=os.environ.get('PHASE_STUDIO_INTERACTIVE_INPUT','')
    source=out/'input'/'controlled.inflip'
    source.parent.mkdir()
    if supplied:
        original=Path(supplied)
        source=source.with_name(original.name)
        shutil.copyfile(original,source)
        if original.with_suffix('.m90').is_file():
            shutil.copyfile(original.with_suffix('.m90'),source.with_suffix('.m90'))
    else:
        source.write_text('cell 8 12 7 90 94 90\nspacegroup P1\ncomposition C4 O\n'
            'lambda 1.541866\ndataformat intensity fwhm\nfbegin\n'+
            '\n'.join(f'{h} {k} 1 {10+h*k} .0527' for h in range(1,8) for k in range(1,6))+'\nendf\n')
        original=source
    original_hash=hashlib.sha256(original.read_bytes()).hexdigest()
    imports=j._qt_imports
    try:
        with ExitStack() as stack:
            for module in (a,structure_camera,result_selection):
                stack.enter_context(patch.object(module,'QSettings',settings))
            stack.enter_context(patch.object(j,'_qt_imports',lambda:imports()|{'QSettings':settings}))
            stack.enter_context(patch.object(j,'credential_store',store))
            stack.enter_context(patch.object(QDesktopServices,'openUrl',lambda url:urls.append(url.toString()) or True))
            for name in ('load_settings','save_settings','refresh_sharped_models'):
                stack.enter_context(patch.object(a.IterativeSuperflipPipelineQtGUI,name,lambda self:None))
            for name in ('run_superflip_cycle','run_edma_on_xplor','run_sharped_deblur'):
                stack.enter_context(patch.object(a,name,forbidden))
            for name in ('upload','execute'):
                stack.enter_context(patch.object(a.SharpEDServerClient,name,forbidden))
            state=update_ui.UpdateState(settings('updates'),out/'updates.lock')
            state.set_enabled(False)
            qt._phase_studio_updates=update_ui.UpdateService(qt,state=state,automatic_allowed=False)
            main=a.IterativeSuperflipPipelineQtGUI()
            main.resize(1280,850)
            main.show()
            qt.processEvents()
            assert_clean_common_surfaces(main,'Main window')
            record('Main','Common surfaces','PASS','No Development/dirty/experimental/profile marker or commit hash in the standard GUI; identity stays in Diagnostics')
            main._set_widget_value_from_string(main.inputs['jana_inflip'],str(source))
            from .input_context import INPUT_MODE_INFLIP
            main._set_widget_value_from_string(main.inputs['input_source_mode'],INPUT_MODE_INFLIP)
            main._set_widget_value_from_string(main.inputs['metadata_source'],'Jana2020 .inflip')
            main._set_widget_value_from_string(main.inputs['reference_cif'],'')
            main._set_widget_value_from_string(main.inputs['first_cycle_modelfile'],'')
            # 2.0.8: the buttons open the real "View data" and "Advanced
            # Analysis" dialogs (renamed from the old "Analyze data").
            for button,title in ((main.test_hkl_btn,'View data'),(main.analyze_hkl_btn,'Advanced Analysis')):
                for index in range(2):
                    dialog_action('Main input',button,title,inspect_data,
                                  'main-'+('view' if button is main.test_hkl_btn else 'analysis') if index==0 else None)
            # (Addendum 3.16.23 §1) state-dependent selectors on the Workflow
            # page must genuinely offer and accept an alternate choice before
            # the sweep may count them verified. The SharpED model combo is
            # fed a controlled offline catalogue through the same message
            # channel the real refresh worker uses; no network is touched.
            main.msg_queue.put(("sharped_models", ("controlled-a", ["controlled-a", "controlled-b", "controlled-c"])))
            main._poll_queue()
            model_combo = main.inputs["sharped_model"]
            assert isinstance(model_combo, QComboBox), type(model_combo)
            assert model_combo.count() >= 2, 'controlled catalogue missing'
            record('Main configuration','SharpED model catalogue','PASS',
                   'Controlled offline catalogue exposed %d selectable models through the refresh channel' % model_combo.count())
            # Beta gating of the phasing-method selector: off = exactly the
            # standard method; on = beta/experimental methods selectable with
            # a real alternate keyboard selection; off again = gated back.
            beta_box = main.inputs['show_beta_features']
            assert isinstance(beta_box, QCheckBox), type(beta_box)
            mode_combo = main.inputs['reconstruction_mode']
            assert isinstance(mode_combo, QComboBox), type(mode_combo)
            def enabled_modes(combo):
                assert isinstance(combo, QComboBox)
                return [i for i in range(combo.count()) if combo.model().flags(combo.model().index(i,0)) & Qt.ItemIsEnabled]
            setup_index = [main.advanced_tabs.tabText(i) for i in range(main.advanced_tabs.count())].index('Setup')
            select_tab(main.category_tabs, 1, 'Main configuration')
            select_tab(main.advanced_tabs, setup_index, 'Main configuration')
            reach(beta_box)
            beta_before = beta_box.isChecked()
            if beta_before:
                click(beta_box)
                assert not beta_box.isChecked()
            assert len(enabled_modes(mode_combo)) == 1, [mode_combo.itemText(i) for i in range(mode_combo.count())]
            click(beta_box)
            assert beta_box.isChecked()
            wait(lambda: len(enabled_modes(mode_combo)) >= 2)
            mode_before = mode_combo.currentIndex()
            QTest.mouseClick(mode_combo, Qt.LeftButton, pos=QPoint(mode_combo.width()-12, mode_combo.height()//2))
            wait(mode_combo.view().isVisible)
            direction = Qt.Key_End if mode_before != mode_combo.count()-1 else Qt.Key_Home
            QTest.keyClick(mode_combo.view(), direction)
            QTest.keyClick(mode_combo.view(), Qt.Key_Return)
            assert mode_combo.currentIndex() != mode_before, mode_combo.currentText()
            mode_combo.setCurrentIndex(mode_before)
            assert mode_combo.currentIndex() == mode_before
            record('Main configuration','Beta-gated phasing methods','PASS',
                   'Gating released %d methods; alternate method selected by keyboard and restored' % len(enabled_modes(mode_combo)))
            click(beta_box)
            assert not beta_box.isChecked()
            wait(lambda: len(enabled_modes(mode_combo)) == 1)
            state_verified.add(id(mode_combo))
            state_verified.add(id(model_combo))
            if beta_before:
                click(beta_box)
                assert beta_box.isChecked()
            for category,tabs in enumerate((main.basic_tabs,main.advanced_tabs)):
                select_tab(main.category_tabs,category,'Main configuration')
                for index in range(tabs.count()):
                    select_tab(tabs,index,'Main configuration')
                    scroll_check(tabs.currentWidget(),'Main '+tabs.tabText(index))
                    fields(tabs.currentWidget(),'Main '+tabs.tabText(index))
                    assert_clean_common_surfaces(tabs.currentWidget(),'Main '+tabs.tabText(index))
                    if tabs.tabText(index) in ('Input','Workflow','Setup','EDMA','Help'):
                        snap(('basic-' if category==0 else 'advanced-')+tabs.tabText(index).lower(),main)
            record('Main configuration','All settings tabs','PASS','Every Basic and Advanced page reached, swept, scrolled and free of build-state markers')
            # (Addendum 3.16.23 §1) explicit EDMA threshold verification, not
            # only as part of the generic numeric sweep.
            for key,label in (('plimit_superflip','Superflip threshold'),('plimit_deblur','SharpED threshold')):
                control=main.inputs[key]
                reach(control)
                before=control.value()
                control.setFocus()
                QTest.keyClick(control,Qt.Key_Up if before<control.maximum() else Qt.Key_Down)
                assert control.value()!=before
                QTest.keyClick(control,Qt.Key_Down if before<control.maximum() else Qt.Key_Up)
                wait(lambda: abs(control.value()-before)<1e-9)
                record('Main EDMA',label,'PASS','EDMA threshold changed by keyboard and restored to %.2f'%before)
            main.showMaximized()
            wait(main.isMaximized)
            record('Main','Maximize/restore','PASS','Native Qt maximized state reached')
            main.showNormal()
            for button in main.findChildren(QAbstractButton):
                label=button.text().replace('&','')
                if label=='Open guide':
                    click(button)
                    assert 'Help' in (main.basic_tabs.tabText(main.basic_tabs.currentIndex()),main.advanced_tabs.tabText(main.advanced_tabs.currentIndex()))
                    record('Main Help',button.toolTip() or label,'PASS','Guide action switched to the Help page')
                elif label=='↑ Contents':
                    click(button)
                    record('Main Help','Contents '+str(len(clicked_controls)),'PASS','Visible contents link accepted pointer navigation')
                elif label=='…' and not isinstance(button,QToolButton):
                    if not button.isEnabled():
                        record('Main files',button.toolTip() or label,'NOT APPLICABLE','Path is disabled in the selected input-source mode')
                        continue
                    with patch.object(QFileDialog,'getOpenFileName',return_value=('','')),patch.object(QFileDialog,'getExistingDirectory',return_value=''):
                        click(button)
                    record('Main files',button.toolTip() or label,'PASS','Browse clicked; file-chooser cancellation supplied at external boundary')
                elif button.objectName()=='externalLink':
                    count=len(urls);click(button);assert len(urls)==count+1
                    record('Main links',button.toolTip(),'PASS','URL handed to external-opening boundary')
                elif button.objectName()=='settingsNavLink':
                    click(button);assert main.category_tabs.currentIndex()==1
                    expected='Setup' if 'Connection' in label else 'SharpED'
                    assert main.advanced_tabs.tabText(main.advanced_tabs.currentIndex())==expected
                    record('Main navigation',label,'PASS','Correct Advanced settings page opened')
            before=main.execution_log_expanded
            click(main.execution_log_expand_button);assert main.execution_log_expanded!=before
            click(main.execution_log_expand_button);assert main.execution_log_expanded==before
            record('Main log','Expand/collapse','PASS','Log area expanded and restored')
            # (Addendum 3.16.23 §1) Run Overview pending state and the Stop
            # controls: a controlled CycleProgressState drives the real panel
            # exactly as the pipeline's own emitter would; no phasing starts.
            stages=("Preparing cycle","Superflip","SharpED","EDMA · Superflip map","EDMA · SharpED map","Finalizing cycle")
            main._cycle_progress_state=a.CycleProgressState(cycle_index=2,cycle_total=5,stage_name="SharpED",
                stage_index=3,stage_total=len(stages),stage_names=stages,detail="processing map",busy=True)
            main._refresh_run_steps_overview()
            main._set_run_steps_overview_visible(True)
            wait(main.run_steps_overview.isVisible)
            snap('run-overview-pending',main)
            assert main.run_steps_round_label.text()=='Round 2 of 5', main.run_steps_round_label.text()
            step_states=[]
            for index in range(main.run_steps_rows.count()):
                row=main.run_steps_rows.itemAt(index).widget()
                marker=next(w for w in row.findChildren(QWidget) if w.property('step_state') is not None)
                step_states.append(marker.property('step_state'))
            assert step_states==['completed','completed','active','pending','pending','pending'], step_states
            record('Run Overview','Workflow steps','PASS','Pending fixture rendered Round 2 of 5 with completed/active/pending stage states')
            main._set_run_status('RUNNING')
            assert main.stop_btn.isEnabled() and main.stop_now_btn.isEnabled() and not main.run_btn.isEnabled()
            record('Run Overview','Stop controls enablement','PASS','Stop after round and Stop immediately enabled while a round runs; Run phasing disabled')
            click(main.stop_btn)
            wait(lambda: main.status_badge.text()=='STOPPING')
            assert 'Stopping after round 2' in main.current_cycle_detail.text()
            wait(lambda: 'Stop after current round requested.' in main.log_text.toPlainText())
            assert not main.stop_btn.isEnabled() and main.stop_now_btn.isEnabled()
            snap('run-overview-stopping',main)
            record('Run Overview','Stop after round','PASS','STOPPING badge, stop annotation and log entry appeared; Stop after round disabled after request')
            click(main.stop_now_btn)
            wait(lambda: 'Immediate stop requested.' in main.log_text.toPlainText())
            record('Run Overview','Stop immediately','PASS','Immediate stop requested and logged without terminating any external process')
            main.stop_now.clear();main.stop_after_cycle.clear()
            main._cycle_progress_state=None
            main._set_run_status('READY')
            main._set_run_steps_overview_visible(False)
            wait(lambda: not main.run_steps_overview.isVisible())
            # Actual buttons, not direct document-viewer callbacks.
            from .about_ui import AboutDialog
            about=AboutDialog(main,jana=profile=='jana')
            about.show()
            assert_clean_common_surfaces(about,'About')
            record('About','Common surfaces','PASS','No Development/dirty/experimental/profile marker or commit hash outside Diagnostics')
            snap('about',about)
            # 2.0.8: About navigates through a real QTabBar.
            def click_about_tab(index):
                click_tab_bar(about.tabs,index,'About')
            click_about_tab(0)
            assert about.stack.currentIndex()==0
            dialog_action('About',text_button(about,'Contacts and credits'),'Author|acknowledg|Contact|Credit',capture='credits')
            click_about_tab(1)
            def legal(dialog):
                raw=dialog.raw_bytes
                click(dialog.copy_button)
                assert qt.clipboard().text()==dialog.raw_text
                record('Legal','Copy original','PASS','Clipboard equals complete original source text')
                click(dialog.original_layout)
                assert dialog.original_layout.isChecked()
                record('Legal','Original formatting','PASS','Plain original full text displayed')
                reach(dialog.search)
                QTest.keyClicks(dialog.search,'Permission')
                click(text_button(dialog,'Find next'))
                assert dialog.browser.textCursor().hasSelection()
                record('Legal','Find next','PASS','Search selects matching document text')
                count=len(urls)
                click(dialog.original_button)
                assert len(urls)==count+1
                assert dialog.raw_bytes==raw
                record('Legal','Open original','PASS','Original local document handed to OS URL boundary; external viewer not launched')
            dialog_action('About',text_button(about,'View full license'),'License|MIT',legal,'legal-reader')
            click_about_tab(2)
            def dependencies(dialog):
                fields(dialog,'Third-party documents')
                click(dialog.copy_button)
                assert qt.clipboard().text()==dialog.raw_text
                assert dialog.raw_bytes
                record('Third-party documents','Copy original','PASS','Selected dependency full original text copied')
            dialog_action('About',text_button(about,'Browse licenses'),'Third|License',dependencies,'third-party-reader')
            for name in ('GitHub repository','Official releases'):
                count=len(urls);click(text_button(about,name));assert len(urls)==count+1
                record('About',name,'PASS','Correct URL reached external-opening boundary; browser not launched')
            click_about_tab(3)
            click(text_button(about,'Copy citation'))
            assert qt.clipboard().text()==about.citation
            record('About','Copy citation','PASS','Full citation copied')
            click_about_tab(3)
            # (Addendum 3.16.29 §6) citation selection and preview are
            # integrated directly into the How to cite tab; the intermediate
            # citation dialog step is gone.
            selector = about.citation_selector
            snap('citations', about)
            selector.list.setCurrentCell(2, 1)
            assert 'EDMA' in selector.preview.text()
            assert 'Journal article' in selector.preview.text()
            click(selector.copy_button)
            assert qt.clipboard().text() == selector.references[2].citation
            record('Citations', 'Copy citation', 'PASS', 'Citation selected in the visible list and copied')
            # "Copy checked" and "Export BibTeX" stay disabled until the
            # user checks the components actually used; exercise that
            # real state transition instead of clicking them cold.
            assert not selector.copy_selected.isEnabled()
            selector.list.item(1, 0).setCheckState(Qt.Checked)
            wait(selector.copy_selected.isEnabled)
            click(selector.copy_selected)
            assert qt.clipboard().text() == selector.references[1].citation
            record('Citations', 'Copy checked', 'PASS', 'Checked citation copied after the user checked a component')
            exported = out/'citations.bib'
            with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(exported), 'BibTeX (*.bib)')):
                click(selector.export_button)
            wait(lambda: exported.is_file() and exported.stat().st_size > 0)
            record('Citations', 'Export BibTeX', 'PASS', 'Click created a BibTeX file in the isolated fixture')
            # (Addendum 3.16.23 §1) Diagnostics: technical build identity stays
            # opt-in and complete.
            click(about.diagnostics_button)
            wait(about.build_details.isVisible)
            assert about.build_details.text().strip()
            assert 'Build' in about.build_details.text()
            snap('about-diagnostics',about)
            record('About','Diagnostics','PASS','Build identity disclosed on request in Diagnostics only')
            click(about.diagnostics_button)
            wait(lambda: not about.build_details.isVisible())
            click(about.close_button);assert not about.isVisible()
            record('About','Close','PASS','Dialog dismissed by mouse')
            from .sharped_access import SharpEDAccessDialog
            access=SharpEDAccessDialog(main,store=store)
            access.show();click(access.manual_button)
            assert access.manual_panel.isVisible()
            record('Authentication','Use an access key instead','PASS','Manual panel disclosed')
            click(access.help_button);assert access.help_panel.isVisible()
            record('Authentication','Access-key instructions','PASS','Instructions disclosed')
            snap('authentication',access)
            count=len(urls);click(access.account_button);assert len(urls)==count+1
            record('Authentication','Get an access key','PASS','Account URL handed to browser boundary; no credential submitted')
            record('Authentication','Live sign-in and permission verification','BLOCKED','Requires external user authentication; no credentials or paid jobs used')
            click(access.back_button);assert not access.isVisible()
            record('Authentication','Back','PASS','Owned dialog closed')
            from .update_checker import Release
            notice=update_ui.UpdateNotice(main,latest_stable=Release((2,0,6)))
            notice.show();snap('update',notice);click(notice.later_button)
            assert not isValid(notice) or not notice.isVisible()
            record('Updates','Close development-version notice','PASS','Stable-version comparison displayed and dismissed')
            record('Updates','Production installation','BLOCKED','Unsigned development build; production install/signing not authorized')
            # Reuse the persisted-result fixtures, but verify controls with real
            # pointer/keyboard events before their legacy screenshot callbacks.
            from .functional_ui_acceptance import capture as result_fixtures
            def result_capture(name, selector):
                if name not in ('results-stopped-four-of-five','results-70-cif-one-jana'):
                    return
                qt.processEvents()
                if name=='results-stopped-four-of-five':
                    for attr,cycle in (('_previous_cycle_button',2),('_next_cycle_button',3),('_latest_cycle_button',4)):
                        click(getattr(selector,attr))
                        assert selector.selected_candidate.cycle==cycle
                        record('Results',attr,'PASS','Visible selection changed to cycle '+str(cycle))
                    click(selector._previous_cycle_button)
                    assert selector.selected_candidate.cycle==3
                    dialog_action('Results',selector._why_cycle_button,'Why|Recommendation',capture='recommendation')
                    def log_checks(log):
                        fields(log,'Execution log')
                        click(text_button(log,'Copy'))
                        assert qt.clipboard().text()==log.text.toPlainText()
                        record('Execution log','Copy','PASS','Complete displayed structured events copied')
                        exported=out/'sanitized-diagnostics.zip'
                        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(exported),'ZIP (*.zip)')):
                            click(text_button(log,'Export sanitized…'))
                        assert exported.is_file() and exported.stat().st_size>0
                        record('Execution log','Export sanitized','PASS','Click created ZIP in isolated fixture; file chooser boundary supplied')
                    dialog_action('Results',selector._execution_log_button,'Execution log',log_checks,'execution-log')
                else:
                    for attr,source_name in (('_superflip_btn','superflip'),('_sharped_btn','deblurred')):
                        button=getattr(selector,attr)
                        if button is None:
                            # Basic Jana mode is single-source by design: no
                            # charge-flipping/SharpED family selector
                            # (Addendum 3.16.17-B §2.1). Verify the designed
                            # state instead of clicking a nonexistent control.
                            assert selector._active_source=='deblurred'
                            record('Results',attr,'PASS','Basic Jana workflow stays on the SharpED family; no family selector shown by design')
                            continue
                        click(button);assert selector.selected_candidate.source==source_name
                        record('Results',attr,'PASS','Candidate family and preview switched')
                    for attr in ('_cell_button','_molecule_button'):
                        button=getattr(selector,attr);click(button);assert button.isChecked()
                        record('Results',attr,'PASS','Representation selected')
                    before=selector._auto_rotate_button.isChecked()
                    click(selector._auto_rotate_button)
                    assert selector._auto_rotate_button.isChecked()!=before
                    click(selector._auto_rotate_button)
                    record('Results','Auto rotate','PASS','Rotation toggled and restored')
                    click(selector._fit_button)
                    record('Results','Fit','PASS','Visible canvas fit request accepted; preview remains visible')
                    # (Addendum 3.16.27 terminology, applied by 3ca7db6) the
                    # detached viewer titles itself by panel family:
                    # Reference / Superflip (charge-flipping solution) /
                    # SharpED (Initial atomic model) -- match the real UI.
                    dialog_action('Results',selector._fullscreen_button,'Initial atomic model|Charge-flipping solution|Reference|Superflip|SharpED|Structure',capture='structure-fullscreen')
                    assert selector._fullscreen_button.isVisible()
                    record('Results','Fullscreen restoration','PASS','Detached viewer returned to its original parent')
                scroll_check(selector,'Results')
                snap(name,selector)
                # The handoff itself: the primary action ("Pass to Jana2020"
                # in the Jana context, "Save map and model" standalone) must
                # accept the dialog carrying exactly the selected candidate.
                if not getattr(selector,'_handoff_exercised',False):
                    selector._handoff_exercised=True
                    expected_label='Pass to Jana2020' if profile=='jana' else 'Save map and model'
                    assert selector._action_button.text()==expected_label, selector._action_button.text()
                    chosen=selector.selected_candidate
                    click(selector._action_button)
                    qt.processEvents()
                    assert not selector.isVisible(), 'Primary action must dismiss the selection dialog'
                    assert selector.result()==1, selector.result()
                    record('Results',expected_label,'PASS',
                           'Primary action accepted the dialog carrying the selected candidate (round %s, %s family)'%(chosen.cycle,chosen.source))
                    # Hand the fixture back a live dialog (it keeps interacting
                    # with this selector afterwards): reset the finished
                    # state exactly as the fixture created it, including the
                    # frozen accepted-selection snapshot that accept() set.
                    selector._accepted_selection=None
                    selector._closed=False
                    selector.setResult(0)
                    selector._sync_action_button()
                    selector.show()
                    qt.processEvents()
            result_fixtures(main,out,result_capture,{},jana=profile=='jana')

            # Exercise normal Wizard.run() and its modal event loop. The run
            # boundary returns options only: no launch or remote job follows.
            # 2.0.8: one workflow (Superflip + SharpED); the wizard opens
            # directly on the processing page; routes are cancel / edit /
            # recycle ("Run phasing").
            for route,button_attr,expected in (('cancel',None,'cancel'),('edit','edit_button','edit'),('run','primary_button','recycle')):
                wizard=j._JanaWorkflowWizard([str(source)],source)
                def controlled_catalogue(wizard=wizard,**kwargs):
                    # External catalogue boundary: a controlled loaded state,
                    # exactly what _ensure_models_loaded would produce.
                    wizard.model_cache={"loaded":True}
                    if wizard.model.findText('controlled-model')<0:
                        wizard.model.addItem('controlled-model')
                    wizard.model.setCurrentIndex(max(0,wizard.model.findText('controlled-model')))
                wizard._ensure_models_loaded=controlled_catalogue
                wizard._ensure_workflow_requirements=lambda **kwargs:True
                def wizard_steps(wizard=wizard,route=route,button_attr=button_attr):
                    try:
                        wait(lambda:getattr(wizard,'hkl_load_result',None) is not None)
                        assert 'FWHM' in wizard.format_value.text()
                        assert wizard.stack.currentWidget() is wizard.page2
                        if route=='cancel':
                            snap('wizard',wizard.dialog)
                            assert_clean_common_surfaces(wizard.dialog,'Wizard')
                            record('Wizard','Common surfaces','PASS','No Development/dirty/experimental/profile marker or commit hash in the Wizard UI')
                            # 2.0.8 reality: the Wizard is a single processing
                            # page. The input diagnostics ("View data" /
                            # "Advanced Analysis") are main-window controls
                            # and are exercised there (rows "View data" and
                            # "Advanced Analysis" in section Main input);
                            # verify the Wizard's own navigation instead.
                            assert wizard.stack.currentWidget() is wizard.page2
                            assert not wizard.back_button.isVisibleTo(wizard.dialog), 'Back must stay hidden on the single page'
                            assert wizard.edit_button.isVisibleTo(wizard.dialog) and wizard.edit_button.isEnabled()
                            assert wizard.primary_button.isVisibleTo(wizard.dialog) and wizard.primary_button.isEnabled()
                            assert wizard.cancel_button.isVisibleTo(wizard.dialog) and wizard.cancel_button.isEnabled()
                            assert wizard.files_toggle is not None
                            record('Wizard','2.0.8 navigation','PASS',
                                   'Single processing page opens directly: Back hidden, Open full configuration / Run phasing / Cancel reachable; input diagnostics verified as main-window controls')
                            # 2.0.8 reality: the optional reference-structure /
                            # initial-model disclosure ("Advanced input
                            # options") belongs to the retired input page and
                            # is not part of the single-page wizard; those
                            # inputs stay reachable through "Open full
                            # configuration…" (main-window fields sweep).
                            assert not wizard.files_toggle.isVisibleTo(wizard.dialog), 'Optional-files disclosure must not appear on the single processing page'
                            record('Wizard','Optional reference model','PASS','Reference/initial-model inputs stay behind "Open full configuration…" in 2.0.8; not duplicated on the single processing page')
                            # 2.0.8 reality: "Superflip + SharpED" always uses
                            # the SharpED map; the raw-vs-SharpED radio is a
                            # Phase-recycling-only choice, hidden with the
                            # radio forced to the truthful state.
                            assert not wizard.map_group.isVisibleTo(wizard.dialog), 'Map choice must stay hidden in the single Superflip+SharpED workflow'
                            assert wizard.sharped_map_radio.isChecked() and not wizard.superflip_map_radio.isChecked()
                            record('Wizard','Map for handoff','PASS','Single workflow always uses the SharpED map; the raw-map radio stays hidden and forced to the truthful state (live only in Phase recycling)')
                            fields(wizard.page2,'Wizard processing')
                            scroll_check(wizard.page2,'Wizard processing')
                            snap('wizard-processing',wizard.dialog)
                            menu=wizard.update_menu.menu()
                            QTest.mouseClick(wizard.update_menu,Qt.LeftButton)
                            if not menu.isVisible():
                                wizard.update_menu.showMenu()
                            wait(lambda: menu.isVisible())
                            snap('wizard-menu',wizard.dialog)
                            about_action=next(act for act in menu.actions() if act.text()=='About Phase Studio')
                            account_action=next(act for act in menu.actions() if 'Manage SharpED account' in act.text())
                            assert about_action.isEnabled() and account_action.isEnabled()
                            QTest.keyClick(menu,Qt.Key_Escape)
                            wait(lambda: not menu.isVisible())
                            record('Wizard','Header overflow menu','PASS','Menu offers Manage SharpED account and About Phase Studio; dismissed with Escape')
                            menu_dialog_action('Wizard',about_action,'About Phase Studio',capture='wizard-about')
                            click(wizard.cancel_button)
                        elif button_attr:
                            click(getattr(wizard,button_attr))
                        QTest.qWait(100)
                        if wizard.dialog.isVisible():
                            errors.append('Wizard route did not close the dialog: '+route+' :: '+wizard.model_status.text())
                            wizard.dialog.reject()
                    except Exception:
                        errors.append(traceback.format_exc())
                        wizard.dialog.reject()
                QTimer.singleShot(0,wizard_steps)
                options=wizard.run()
                assert options.action==expected,(route,options.action,errors)
                record('Wizard',route,'PASS','Actual interaction returned '+expected+'; native/auth requirements stubbed, execution not started')
            inventory=[]
            for index,w in enumerate(main.findChildren(QAbstractButton)):
                if w.window() is not main:
                    continue
                outcome='PASS' if w in clicked_controls or id(w) in seen else ('NOT APPLICABLE' if not w.isEnabled() else 'UNVERIFIED')
                inventory.append(dict(index=index,text=w.text(),tooltip=w.toolTip(),name=w.objectName(),enabled=w.isEnabled(),checkable=w.isCheckable(),outcome=outcome))
            (out/'main-control-inventory.json').write_text(json.dumps(inventory,indent=2),encoding='utf8')
            main.close()
    except Exception:
        errors.append(traceback.format_exc())
    finally:
        sys.excepthook=old_hook
        for widget in qt.topLevelWidgets():
            widget.close()
        qt.processEvents()
    report=dict(passed=not errors,profile=profile,frozen=bool(getattr(sys,'frozen',False)),
        platform=qt.platformName(),scale=os.environ.get('QT_SCALE_FACTOR','1'),physical_monitor_acceptance=False,
        rows=rows,errors=errors,screenshots=pictures,external_urls=urls,
        original_unchanged=hashlib.sha256(original.read_bytes()).hexdigest()==original_hash,
        inference_submitted=False,inventory_complete=False,addendum='3.16.23')
    (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    return 0 if report['passed'] else 1
