"""Explicit, reproducible packaging experiments; no application runtime policy."""
import os
from pathlib import Path

VARIANTS={
    'baseline':frozenset(),
    'without-qtvscodestyle':frozenset({'style'}),
    'without-qt-translations':frozenset({'translations'}),
    'without-mpl-sample-data':frozenset({'samples'}),
    'combined-safe':frozenset({'style','translations','samples'}),
    'without-qt-quick-experimental':frozenset({'style','translations','samples','quick'}),
    'without-qt-gl-experimental':frozenset({'style','translations','samples','quick','qtgl'}),
}


def options():
    name=os.environ.get('PHASE_STUDIO_PACKAGING_VARIANT','combined-safe')
    if name not in VARIANTS:raise ValueError('Unknown packaging variant: '+name)
    return VARIANTS[name]


# Addendum 3.16.11 safe size minimization: the Qt Quick/Qml stack and the
# software-OpenGL fallback are dead weight for this QWidgets + matplotlib
# application. No phase_studio module references QtQuick/QtQml/QQuick/
# QOpenGL/OpenGL (grep 2026-12-18); the structure viewer paints through Qt
# Widgets/matplotlib raster, never a GL context. Trimmed ONLY in variants
# carrying the 'qtgl' token; every trim must pass the full offline packaging
# acceptance (wizard navigation, viewer axes, controlled stop) before it may
# be considered for promotion to the default variant.
QT_GL_TRIM_BINARY_NAMES=frozenset({
    'opengl32sw.dll',        # Mesa software OpenGL fallback
    'Qt6Quick.dll',
    'Qt6Qml.dll',
    'Qt6QmlModels.dll',
    'Qt6QmlMeta.dll',
    'Qt6QmlWorkerScript.dll',
    'Qt6OpenGL.dll',
})


def exclude_unused_qt_shared_libraries(binaries):
    """Drop the Qt Quick/Qml + software-OpenGL DLLs in the qtgl variant."""
    if 'qtgl' not in options():return binaries
    return [(dest,source,kind) for dest,source,kind in binaries
        if Path(str(dest)).name.lower() not in QT_GL_TRIM_BINARY_NAMES]


def configure_qt():
    """Trim collection before Analysis/bindepend, never delete deployed DLLs.

    PyInstaller 6.20's Qt helper exposes module translation lists and plugin
    collection. Fail on a changed helper contract rather than silently ignoring
    these requested exclusions. Existing post-analysis safety filters remain.
    """
    selected=options()
    if not selected.intersection({'translations','quick'}):return
    from PyInstaller.utils.hooks.qt import pyside6_library_info as info
    if 'translations' in selected:
        for entry in [*info.python_modules.values(),*info.shared_libraries.values()]:entry.translations=[]
    if 'quick' in selected:
        original=info.collect_plugins
        def collect(plugin_type):
            # This already-excluded plugin is the root of the unused QML graph.
            return [(source,dest) for source,dest in original(plugin_type)
                if Path(source).name.lower()!='qtvirtualkeyboardplugin.dll']
        info.collect_plugins=collect


def custom_hooks(directory):
    return [str(Path(directory)/'hooks')] if 'samples' in options() else []
