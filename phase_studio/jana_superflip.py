#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Jana2020-compatible Superflip launcher.

This module is intended to be frozen as the Superflip-for-Jana launcher.  The
scientific executable is resolved from the active Jana installation as
``SUPERFLIP\\superflip.exe``.  ``superflip_original.exe`` is retained only for
the verified legacy layout that replaced that file with a wrapper.
"""

from __future__ import annotations

import os
import hashlib
import json
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from datetime import datetime
from dataclasses import dataclass, field
from phase_studio.credentials import credential_store
from pathlib import Path
from typing import Callable, List, Optional, Sequence, Tuple
from phase_studio.jana_density import origin_preserving_conversion_lines

try:
    from phase_studio.edma_defaults import NORMAL_EDMA_THRESHOLD_SIGMA
except Exception:
    from edma_defaults import NORMAL_EDMA_THRESHOLD_SIGMA

try:
    from phase_studio.version import VERSION as __version__
    from phase_studio.version import display_version
except Exception:
    from version import VERSION as __version__

try:
    from phase_studio.error_reporting import build_error_report, sanitize_error_details, show_phase_studio_error
except Exception:
    from error_reporting import build_error_report, sanitize_error_details, show_phase_studio_error

try:
    from phase_studio.sharped_server_client import SharpEDServerClient, DEFAULT_SERVER_URL, reconcile_model_selection
except Exception:
    from sharped_server_client import SharpEDServerClient, DEFAULT_SERVER_URL, reconcile_model_selection

try:
    from phase_studio.sharped_tiling import decide_sharped_submission, run_tiled_sharped_inference
except Exception:
    from sharped_tiling import decide_sharped_submission, run_tiled_sharped_inference  # type: ignore[no-redef]

# This lightweight wrapper has no user-facing "max upload size" setting
# (unlike the full GUI's sharped_max_upload_mb); 100 MB matches that
# setting's own default and the current public SharpED server's known
# limit, so an oversized map is still tiled rather than failing outright.
DEFAULT_SHARPED_MAX_UPLOAD_MB = 100.0
SHARPED_ONE_CYCLE_MODEL = "PEAK A (model prediction)"
SHARPED_ITERATIVE_MODEL = "SEED (cyclic CF)"


def cycle_count_text(count: int) -> str:
    """One round = one outer Superflip → SharpED sequence (with its applicable EDMA steps)."""
    return f"{count} {'round' if count == 1 else 'rounds'}"


def sharped_model_for_cycles(cycles: int) -> str:
    """Return Phase Studio's exact, server-independent workflow policy."""
    return SHARPED_ONE_CYCLE_MODEL if int(cycles) == 1 else SHARPED_ITERATIVE_MODEL

try:
    from phase_studio.ui_style import apply_phase_studio_style
except Exception:
    from ui_style import apply_phase_studio_style

try:
    from phase_studio.process_utils import (
        NATIVE_TOOL_TIMEOUT_SECONDS,
        allow_external_process_foreground,
        ensure_visible_console,
        no_console_popen_kwargs,
        sanitized_native_env,
        text_encoding,
    )
except Exception:
    from process_utils import (
        NATIVE_TOOL_TIMEOUT_SECONDS,
        allow_external_process_foreground,
        ensure_visible_console,
        no_console_popen_kwargs,
        sanitized_native_env,
        text_encoding,
    )

try:
    from phase_studio.inflip_io import (
        COMMENT_MARKERS,
        add_modelseed_modelfile,
        apply_reference_override,
        define_m80_inflip,
        ensure_xplor_output,
        first_token,
        inflip_header_for_m80,
        split_inflip_line,
    )
except Exception:
    from inflip_io import (  # type: ignore[no-redef]
        COMMENT_MARKERS,
        add_modelseed_modelfile,
        apply_reference_override,
        define_m80_inflip,
        ensure_xplor_output,
        first_token,
        inflip_header_for_m80,
        split_inflip_line,
    )

INFLIP_SUFFIXES = {".inflip", ".inp"}
DEFAULT_JANA_SUPERFLIP = Path(r"C:\Jana2020\SUPERFLIP\superflip.exe")
DEFAULT_JANA_EDMA = Path(r"C:\Jana2020\SUPERFLIP\EDMA.exe")

INPUT_MODE_INFLIP = "Jana2020 .inflip"
INPUT_MODE_INFLIP_OVERRIDES = "Jana2020 .inflip with external HKL/CIF overrides"
INPUT_MODE_EXTERNAL = "External HKL + reference CIF"
INPUT_MODE_LABELS = [
    INPUT_MODE_INFLIP,
    INPUT_MODE_INFLIP_OVERRIDES,
    INPUT_MODE_EXTERNAL,
]


def normalize_dialog_input_mode(value: str) -> str:
    text = str(value or "").strip().lower()
    if "override" in text or "nahra" in text or "replace" in text:
        return INPUT_MODE_INFLIP_OVERRIDES
    if "external" in text and "hkl" in text and "cif" in text:
        return INPUT_MODE_EXTERNAL
    return INPUT_MODE_INFLIP


@dataclass
class JanaRunOptions:
    action: str
    cycles: int = 1
    use_deblurred_map: bool = True
    next_cycle_modelfile: str = "deblurred_xplor"
    api_token: str = field(default="", repr=False)
    server_url: str = DEFAULT_SERVER_URL
    model: str = "default"
    elements: str = "C N O"
    outres: float = 0.2
    input_mode: str = INPUT_MODE_INFLIP
    hkl_override: str = ""
    reference_override: str = ""
    superflip_referencefile: str = ""
    first_cycle_modelfile: str = ""
    # Phase-recycling-only cross-validation controls (Wizard section "Cross-
    # validation"); both default off and are never shown/settable for either
    # single-pass workflow. Map 1:1 onto the existing full-pipeline
    # compute_omit_maps / compute_omit_rfree settings -- no new calculation.
    compute_omit_maps: bool = False
    compute_omit_rfree: bool = False
    # Phase-recycling-only Map feedback page (Wizard PAGE 3); never shown or
    # settable for either single-pass workflow, so these all stay at their
    # off/default values for those. Map 1:1 onto the existing full-pipeline
    # map_feedback_missing_*/map_feedback_intensity_*/redistribute_overlaps
    # (powder_*) RunConfig fields -- no new map-feedback calculation, just
    # another way to populate the same existing settings.
    enable_missing_completion: bool = False
    missing_start_cycle: int = 1
    missing_max_added_percent: float = 0.0
    enable_intensity_correction: bool = False
    intensity_start_cycle: int = 1
    intensity_damping: float = 0.0
    intensity_sigma_threshold: float = 0.0
    enable_powder_repartition: bool = False
    powder_start_cycle: int = 1
    powder_wavelength: float = 0.0
    powder_separation_factor: float = 0.2
    powder_map_ratio_mix: float = 1.0
    # 2.0.0 Autosolve: "A" (solve the phase problem) or "B" (predict the
    # structure model); empty for every other action.
    autosolve_option: str = ""
    # Explicit Wizard choice, shown in the incoming-data summary. None retains
    # the configured application filter for callers that do not make a choice.
    observed_filter_threshold: Optional[float] = None


@dataclass
class JanaHandoffImport:
    values: dict[str, str]
    inflip_keys: list[str]
    handoff_keys: list[str]
    limitations: list[str]
    input_mode: str
    reflection_source: str
    reference_source: str


def _resolved_handoff_path(value: str, base_dir: Path) -> str:
    text = str(value or "").strip().strip('"')
    if not text:
        return ""
    path = Path(text).expanduser()
    return str((path if path.is_absolute() else base_dir / path).resolve())


def jana_work_directory(inflip_path: Path) -> Path:
    source = Path(inflip_path).expanduser().resolve()
    stem = source.stem
    if len(stem) > 64:
        import hashlib
        stem = stem[:40] + '_' + hashlib.sha256(source.name.encode('utf8')).hexdigest()[:12]
    return source.parent / f'phase_studio_full_run_{stem}'


def build_jana_handoff_import(
    inflip_path: Path,
    options: JanaRunOptions,
    parsed_settings: dict[str, str],
) -> JanaHandoffImport:
    """Compose one-shot GUI values with explicit hand-off precedence.

    Values explicitly returned by the Jana launcher override mapped .inflip
    keywords. Saved Phase Studio values already exist in the constructed window
    and therefore remain the fallback for keys absent from both sources.
    """
    inflip_path = Path(inflip_path).expanduser().resolve()
    base_dir = inflip_path.parent
    path_keys = {"reference_cif", "superflip_referencefile", "first_cycle_modelfile"}
    inflip_values: dict[str, str] = {}
    for key, value in parsed_settings.items():
        mapped_value = _resolved_handoff_path(value, base_dir) if key in path_keys else str(value)
        inflip_values[key] = mapped_value

    input_mode = normalize_dialog_input_mode(options.input_mode)
    # These values are applied onto the main window's own "input_source_mode"
    # combo by display text (see _set_widget_value_from_string), so they must
    # stay identical to app.py's INPUT_MODE_LABELS -- not a second, independently
    # worded copy of the same three labels.
    app_input_label = {
        INPUT_MODE_INFLIP: "Jana2020 .inflip",
        INPUT_MODE_INFLIP_OVERRIDES: "Jana2020 .inflip with external HKL/reference overrides",
        INPUT_MODE_EXTERNAL: "External HKL + CIF reference",
    }[input_mode]
    allow_external_sources = input_mode in {INPUT_MODE_INFLIP_OVERRIDES, INPUT_MODE_EXTERNAL}
    explicit_hkl = _resolved_handoff_path(options.hkl_override, base_dir) if allow_external_sources else ""
    explicit_reference = _resolved_handoff_path(options.reference_override, base_dir) if allow_external_sources else ""
    explicit_superflip_reference = _resolved_handoff_path(options.superflip_referencefile, base_dir)
    explicit_first_model = _resolved_handoff_path(options.first_cycle_modelfile, base_dir)

    # The Wizard's Phase-recycling "map used for Jana2020 hand-off" radio
    # (superflip_xplor / deblurred_xplor) only ever decides which map the
    # user is offered to review/select at the end -- see wizard_map_source
    # in launch_phase_studio_from_jana(), which reads options.next_cycle_modelfile
    # directly and is unaffected by this. It must never silently stop
    # SharpED from running each cycle: only "none" (the "Superflip only"
    # single-pass workflow) is genuinely SharpED-free. Both map preferences
    # keep SharpED running every cycle and keep feeding its deblurred map
    # forward, exactly like the "SharpED map" preference already did.
    handoff_run_sharped = options.next_cycle_modelfile != "none"
    handoff_modelfile_source = "none" if options.next_cycle_modelfile == "none" else "deblurred_xplor"

    integration_dir = application_dir()
    integration_superflip = resolve_active_jana_superflip(integration_dir)
    jana_root = resolve_jana_installation_root(integration_dir)
    integration_edma = resolve_jana_edma(jana_root)
    handoff_values = {
        "input_source_mode": app_input_label,
        "jana_inflip": str(inflip_path),
        "work_dir": str(jana_work_directory(inflip_path)),
        "superflip_exe": str(integration_superflip.resolve()),
        "edma_exe": str(integration_edma.resolve()),
        # Normal Jana workflows start from Phase Studio's own structure-
        # extraction policy. Incoming .inflip plimit and persisted GUI values
        # must not resurrect the former 0.30/0.50 defaults. Users can still
        # edit either control after the handoff is loaded.
        "plimit_superflip": str(NORMAL_EDMA_THRESHOLD_SIGMA),
        "plimit_deblur": str(NORMAL_EDMA_THRESHOLD_SIGMA),
        "cycles": str(options.cycles),
        "run_sharped": "true" if handoff_run_sharped else "false",
        "sharped_base_url": options.server_url,
        "sharped_api_token": options.api_token,
        "sharped_model": options.model,
        "sharped_elements": options.elements,
        "sharped_outres": str(options.outres),
        "modelfile_source": handoff_modelfile_source,
        # Must match one of the "Map format" combo items in app.py exactly (XPLOR is
        # always produced regardless; "jana" additionally saves Jana m80/m81 for hand-off).
        "map_export_format": "jana",
        "hkl": explicit_hkl,
        "compute_omit_maps": "true" if options.compute_omit_maps else "false",
        "compute_omit_rfree": "true" if (options.compute_omit_maps and options.compute_omit_rfree) else "false",
        # Wizard PAGE 3 (Map feedback, Phase-recycling only) -- these map 1:1
        # onto the existing Basic -> Map feedback RunConfig fields; see
        # JanaRunOptions for why they stay at their off/default values for
        # either single-pass workflow.
        "map_feedback_missing_enabled": "true" if options.enable_missing_completion else "false",
        "map_feedback_missing_from_cycle": str(options.missing_start_cycle),
        "map_feedback_missing_percent_limit": str(options.missing_max_added_percent),
        "map_feedback_intensity_enabled": "true" if options.enable_intensity_correction else "false",
        "map_feedback_intensity_from_cycle": str(options.intensity_start_cycle),
        "map_feedback_intensity_damping": str(options.intensity_damping),
        "map_feedback_intensity_max_i_over_sigma": str(options.intensity_sigma_threshold),
        "redistribute_overlaps": "true" if options.enable_powder_repartition else "false",
        "powder_redistribution_from_cycle": str(options.powder_start_cycle),
        "powder_wavelength": str(options.powder_wavelength),
        "powder_separation_factor": str(options.powder_separation_factor),
        "powder_redistribution_mix": str(options.powder_map_ratio_mix),
    }
    if explicit_first_model:
        handoff_values["first_cycle_modelfile"] = explicit_first_model

    limitations: list[str] = []
    if options.observed_filter_threshold is not None:
        handoff_values['i_over_sigma_min']=str(options.observed_filter_threshold)
        limitations.append('Simple Jana workflow: observed significance threshold 0 (no filtering).'
            if options.observed_filter_threshold == 0 else
            'Explicit advanced observed significance threshold '+str(options.observed_filter_threshold)+'. FWHM is not a measurement uncertainty.')
    if explicit_reference:
        handoff_values["reference_cif"] = explicit_reference
        handoff_values["referencefile_mode"] = "reference_density" if Path(explicit_reference).suffix.lower() in {".xplor", ".ccp4", ".map", ".m80", ".m81", ".jana"} else "reference_cif"
        reference_source = explicit_reference
        if explicit_superflip_reference and Path(explicit_superflip_reference) != Path(explicit_reference):
            limitations.append(
                "A separate Superflip referencefile was also supplied; the GUI has one External reference field, so the explicit crystallographic reference override is shown there."
            )
    elif explicit_superflip_reference:
        handoff_values["reference_cif"] = explicit_superflip_reference
        handoff_values["referencefile_mode"] = "reference_density" if Path(explicit_superflip_reference).suffix.lower() in {".xplor", ".ccp4", ".map", ".m80", ".m81", ".jana"} else "reference_cif"
        reference_source = explicit_superflip_reference
    elif inflip_values.get("reference_cif"):
        reference_source = inflip_values["reference_cif"]
    else:
        handoff_values["reference_cif"] = ""
        reference_source = "cell, space group and composition embedded in the .inflip"

    values = dict(inflip_values)
    values.update(handoff_values)
    # superflip_referencefile is an internal compatibility key, not a visible
    # main-window control. The visible reference_cif field above carries only a
    # verified semantically compatible source.
    values.pop("superflip_referencefile", None)
    reflection_source = explicit_hkl or "embedded fbegin/endf block from the .inflip"
    return JanaHandoffImport(
        values=values,
        inflip_keys=sorted(key for key in inflip_values if key not in {"superflip_referencefile"}),
        handoff_keys=sorted(handoff_values),
        limitations=limitations,
        input_mode=app_input_label,
        reflection_source=reflection_source,
        reference_source=reference_source,
    )


def jana_handoff_log_lines(handoff: JanaHandoffImport, inflip_path: Path, applied_keys: Sequence[str]) -> list[str]:
    """Return concise provenance only; sensitive hand-off values are excluded."""
    from phase_studio.app import format_reflection_data_mode

    applied = set(applied_keys)
    imported_inflip_keys = [key for key in handoff.inflip_keys if key in applied]
    lines = [
        "[Jana2020] Job received",
        f"  Input: {Path(inflip_path).name}",
        f"  Working directory: {handoff.values.get('work_dir', '')}",
        f"  Mode: {handoff.input_mode}",
        f"  Reflections: {handoff.reflection_source}",
        f"  Reference: {handoff.reference_source}",
        f"[Input] {len(imported_inflip_keys)} compatible .inflip settings imported",
    ]
    if "reflection_data_mode" in imported_inflip_keys:
        lines.append(f"  Format: {format_reflection_data_mode(handoff.values['reflection_data_mode'])}")
    lines.extend(f"  Note: {limitation}" for limitation in handoff.limitations)
    return lines


class JanaLogger:
    """Append-only, timestamped log anchored to one resolved project path."""

    def __init__(self, log_path: Path) -> None:
        self.log_path = Path(log_path).expanduser().resolve()
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = self.log_path.open("a", encoding="utf-8", errors="replace")
        self._lock = threading.Lock()
        started = datetime.now().astimezone()
        self._fh.write("\n" + "=" * 60 + "\n")
        self._fh.write(f"Phase Studio {__version__} session\n")
        self._fh.write(f"Started: {started.isoformat(timespec='seconds')}\n")
        self._fh.write("=" * 60 + "\n")
        self._fh.flush()

    def close(self) -> None:
        try:
            self._fh.close()
        except Exception:
            pass

    def __call__(self, message: str) -> None:
        text = sanitize_error_details(message)
        # The Jana project log is the authoritative, always-available copy of
        # this message; the console mirror is a bonus for a development
        # console window, not something later code depends on. This wrapper
        # builds windowed (console=False, see superflip.spec) precisely so no
        # black console window appears behind the Jana2020 Wizard -- stdout
        # may therefore be absent entirely, which must never take down logging.
        try:
            print(text, flush=True)
        except Exception:
            pass
        timestamp = datetime.now().astimezone().strftime("%H:%M:%S.%f")[:-3]
        with self._lock:
            self._fh.write(f"{timestamp} {text}\n")
            self._fh.flush()


def application_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def safe_wrapper_log_dir() -> Path:
    """Writable fallback that is never derived from the wrapper executable."""
    return (Path(tempfile.gettempdir()) / "PhaseStudio").resolve()


def jana_project_log_path(
    project_dir: Optional[Path] = None, *, inflip_path: Optional[Path] = None,
) -> Path:
    """Return a path fixed from the incoming Jana project, or safe temp.

    CWD and the executable directory are deliberately not fallback authorities:
    Jana commonly launches the wrapper with its installation directory as CWD.
    """
    if inflip_path is not None:
        root = Path(inflip_path).expanduser().resolve().parent
    elif project_dir is not None:
        root = Path(project_dir).expanduser().resolve()
    else:
        root = safe_wrapper_log_dir()
    return root / "log.txt"


def create_jana_logger(inflip_path: Optional[Path]) -> JanaLogger:
    """Open the authoritative project log, with a safe early-failure fallback."""
    preferred = jana_project_log_path(inflip_path=inflip_path)
    try:
        return JanaLogger(preferred)
    except OSError:
        fallback = safe_wrapper_log_dir() / "log.txt"
        logger = JanaLogger(fallback)
        logger(
            f"WARNING: project log {preferred} could not be opened; "
            f"using writable fallback {fallback}."
        )
        return logger


def read_text_lines(path: Path) -> List[str]:
    data = path.read_bytes()
    for enc in (text_encoding(), "utf-8", "cp1250", "latin-1"):
        try:
            text = data.decode(enc)
            break
        except Exception:
            continue
    else:
        text = data.decode("utf-8", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def write_text_lines(path: Path, lines: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "\r\n".join(lines).rstrip("\r\n") + "\r\n"
    path.write_bytes(text.encode(text_encoding(), errors="replace"))



def stage_external_file_for_superflip(source: Path, target_dir: Path, base_name: str, role: str) -> Path:
    """Copy an external file next to the generated .inflip under a very short safe name.

    Older Jana/Superflip builds are fragile with long/quoted file names in
    referencefile/modelfile keywords.  The full Phase Studio pipeline already
    uses short local file names in the cycle directory; the Jana launcher must
    do the same.  Therefore the staged name deliberately does not include the
    structure/base name.
    """
    src = Path(source).expanduser().resolve()
    if not src.is_file():
        raise FileNotFoundError(f"{role} file not found: {src}")
    suffix = src.suffix.lower() or ".dat"
    role_text = str(role or "file").lower()
    if "reference" in role_text:
        stem = "superflip_referencefile"
    elif "model" in role_text:
        stem = "superflip_modelfile"
    elif "hkl" in role_text or "reflection" in role_text:
        stem = "superflip_reflections"
    else:
        safe_role = re.sub(r"[^A-Za-z0-9_.-]+", "_", role_text).strip("._") or "file"
        stem = f"superflip_{safe_role}"
    dst = target_dir / f"{stem}{suffix}"
    try:
        same = src.resolve() == dst.resolve()
    except Exception:
        same = False
    if not same:
        shutil.copy2(src, dst)
    # Verify immediately; otherwise Superflip later reports only a vague
    # "Error opening cif file" and the real staging problem is hidden.
    if not dst.is_file() or dst.stat().st_size <= 0:
        raise RuntimeError(f"Staged {role} file is missing or empty: {dst}")
    return dst


def inflip_keyword_path(inflip_path: Path, keyword: str) -> Optional[Path]:
    """Resolve a file path declared by a single-value keyword in the incoming Jana .inflip."""
    key = keyword.strip().lower()
    for line in read_text_lines(inflip_path):
        parts = split_inflip_line(line)
        if parts and parts[0].lower() == key and len(parts) > 1:
            candidate = Path(parts[1].strip().strip('"'))
            if not candidate.is_absolute():
                candidate = inflip_path.parent / candidate
            return candidate.resolve()
    return None


def find_inflip_arg(args: Sequence[str], cwd: Path) -> Optional[Tuple[int, Path]]:
    for i, arg in enumerate(args):
        p = Path(str(arg).strip('"'))
        if p.suffix.lower() in INFLIP_SUFFIXES:
            return i, (p if p.is_absolute() else cwd / p)
    return None


def validate_startup_inflip(path: Path) -> None:
    """Reject missing, unreadable and structurally invalid launcher input.

    This is startup routing, not the later scientific validation. A valid cell
    record is the minimum native context shared by Superflip INFLIP and Jana
    handoff inputs; detailed reflection/model checks remain in the workflow.
    """
    import math

    source = Path(path)
    if not source.is_file():
        raise ValueError(f"The Jana2020 INFLIP does not exist or is not a regular file: {source}")
    try:
        text = source.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as exc:
        raise ValueError(f"The Jana2020 INFLIP is not readable: {source}: {exc}") from exc
    if "\x00" in text:
        raise ValueError(f"The Jana2020 INFLIP contains binary NUL data: {source}")
    cell = None
    for line in text.splitlines():
        parts = split_inflip_line(line)
        if parts and parts[0].lower() == "cell":
            cell = parts[1:]
            break
    if cell is None or len(cell) < 6:
        raise ValueError(f"The Jana2020 INFLIP has no valid six-parameter cell record: {source}")
    try:
        values = [float(value) for value in cell[:6]]
    except ValueError as exc:
        raise ValueError(f"The Jana2020 INFLIP cell contains non-numeric values: {source}") from exc
    lengths, angles = values[:3], values[3:]
    if (
        not all(math.isfinite(value) for value in values)
        or any(value <= 0 for value in lengths)
        or any(not 0.0 < value < 180.0 for value in angles)
    ):
        raise ValueError(f"The Jana2020 INFLIP cell is outside finite crystallographic bounds: {source}")


def resolve_original_superflip(exe_dir: Path) -> Path:
    """Compatibility binary for the old in-place wrapper installation only."""
    candidates = [
        exe_dir / "superflip_original.exe",
        exe_dir / "SuperFlip-orig.exe",
        exe_dir / "superflip-original.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    # Never use PATH here: with two Jana2020 installations it can silently
    # select a wrapper/helper belonging to a different integration root.
    return exe_dir / "superflip_original.exe"


def resolve_jana_installation_root(exe_dir: Path) -> Path:
    """Return the Jana root for either supported integration location.

    Current installations launch Phase Studio from ``<jana>\\SharpED`` while
    older in-place wrappers run from ``<jana>\\SUPERFLIP``. In both cases the
    scientific programs belong to the sibling ``SUPERFLIP`` directory.
    """
    integration_dir = Path(exe_dir).expanduser().resolve()
    # 2.0.8: explicit, test-only Jana installation root for DEVELOPMENT
    # launches from exported sources ("python -m phase_studio.jana_superflip").
    # Production is unaffected: frozen (installed) builds ignore the variable
    # entirely, there is no implicit discovery or search, and executable
    # validation is not weakened -- the scientific binaries must still exist
    # under the given root exactly as in production.
    if not getattr(sys, "frozen", False):
        override = os.environ.get("PHASE_STUDIO_TEST_JANA_ROOT", "").strip()
        if override:
            return Path(override).expanduser().resolve()
    if integration_dir.name.casefold() in {"sharped", "superflip"}:
        return integration_dir.parent
    for parent in integration_dir.parents:
        if parent.name.casefold() == "sharped":
            return parent.parent
    return integration_dir


def _saved_native_preference(key: str, expected_names: frozenset) -> Optional[Path]:
    """Location the user already selected and validated in the preflight
    remediation flow (shared PhaseStudio settings store).

    Returns None when unset, stale (file removed), or when the saved value
    names anything other than a native scientific executable -- notably the
    Phase Studio launcher itself, which must never be executed as Superflip.
    The full bounded-launch validation happens in the preflight before the
    value is persisted; here we only re-check the cheap invariants so a
    stale or tampered entry cannot silently substitute an incompatible
    program.
    """
    try:
        qt = _qt_imports()
        QSettings = qt["QSettings"]
        raw = str(QSettings("PhaseStudio", "PhaseStudio").value(key, "") or "").strip().strip('"')
    except Exception:
        return None
    if not raw:
        return None
    try:
        resolved = Path(raw).expanduser().resolve()
    except Exception:
        return None
    if not resolved.is_file() or resolved.name.lower() not in expected_names:
        return None
    try:
        from phase_studio import requirements as reqs
        if reqs.is_phase_studio_wrapper(resolved):
            return None
    except Exception:
        return None
    return resolved


def resolve_active_jana_superflip(exe_dir: Path) -> Path:
    """Resolve the scientific binary from the active Jana launcher root.

    Jana normally launches Phase Studio from its installation root, while the
    authoritative scientific executable remains in ``SUPERFLIP\\superflip.exe``.
    An older Phase Studio integration replaced that exact file with its wrapper;
    only a verified marker permits the narrowly-scoped original-name escape in
    that legacy layout, preventing recursion without making it a default.
    """
    integration_dir = Path(exe_dir).expanduser().resolve()
    jana_root = resolve_jana_installation_root(integration_dir)
    authoritative = jana_root / "SUPERFLIP" / "superflip.exe"
    if authoritative.is_file():
        try:
            from phase_studio.jana_integration import read_marker
            marker, marker_error = read_marker(authoritative.parent)
        except Exception:
            marker, marker_error = None, ""
        running_wrapper = (
            authoritative.parent == integration_dir
            and Path(sys.executable).resolve() == authoritative.resolve()
            if getattr(sys, "frozen", False) else False
        )
        if not running_wrapper:
            return authoritative
        if marker is not None and not marker_error:
            compatibility = resolve_original_superflip(integration_dir)
            if compatibility.is_file():
                return compatibility
    # The Jana launcher root is not inferable from this launch location
    # (typical for development launches from exported sources). Before
    # failing, honour the location the user already selected and the
    # preflight validated and persisted: a valid executable must not be
    # requested again on every launch.
    saved = _saved_native_preference(
        "inputs/superflip_exe", frozenset({"superflip.exe", "superflip_original.exe"}))
    if saved is not None:
        return saved
    dev_hint = (
        " This is a development launch from the exported sources, not a "
        "production defect: production resolution starts from the installed "
        "Jana2020 integration. For development testing, point "
        "PHASE_STUDIO_TEST_JANA_ROOT at a real Jana2020 installation, or "
        "select the native executable once in the wizard preflight so it is "
        "remembered."
        if not getattr(sys, "frozen", False) else
        " Repair the Jana2020 integration."
    )
    raise FileNotFoundError(
        "The active Jana2020 Superflip executable was not found or resolves to "
        f"the Phase Studio launcher itself: {authoritative}.{dev_hint}"
    )


def resolve_jana_edma(jana_root: Path) -> Path:
    """Native EDMA for the same Jana root, with the persisted preference as
    the fallback when the root itself does not carry the program (mirrors
    resolve_active_jana_superflip; the remediation flow persists both)."""
    native = Path(jana_root).expanduser().resolve() / "SUPERFLIP" / "EDMA.exe"
    if native.is_file():
        return native
    saved = _saved_native_preference("inputs/edma_exe", frozenset({"edma.exe"}))
    if saved is not None:
        return saved
    return native


def log_wrapper_runtime_identity(log: Callable[[str], None]) -> None:
    """Record and validate the wrapper actually invoked by Jana2020."""
    exe_dir = application_dir()
    wrapper_path = Path(sys.executable).resolve() if getattr(sys, "frozen", False) else Path(__file__).resolve()
    log(f"Phase Studio version: {__version__}")
    log(f"Jana wrapper path: {wrapper_path}")
    # Startup identity diagnostics (Addendum 3.16.6 §3.2): build hash,
    # packaging mode, PyInstaller extraction root and parent process, so a
    # Jana2020 launch can be told apart from a standalone/development launch
    # from the project log alone. Never logs credentials or tokens.
    try:
        sha = hashlib.sha256(wrapper_path.read_bytes()).hexdigest()
        log(f"Wrapper executable SHA-256: {sha}")
    except Exception as exc:
        log(f"Wrapper executable SHA-256: unavailable ({exc})")
    log(f"sys.frozen: {bool(getattr(sys, 'frozen', False))}")
    meipass = getattr(sys, "_MEIPASS", None)
    log(
        "sys._MEIPASS: "
        + (str(meipass) if meipass else "not set (ONEDIR or source launch)")
    )
    try:
        import psutil  # type: ignore

        parent = psutil.Process(os.getppid())
        log(f"Parent process: PID {parent.pid} ({parent.name()})")
    except Exception as exc:
        log(f"Parent process: PID {os.getppid()} (name unavailable: {exc})")
    jana_root = resolve_jana_installation_root(exe_dir)
    log(f"Jana installation root: {jana_root}")
    log(f"Phase Studio integration root: {exe_dir}")
    try:
        log(f"Superflip executable: {resolve_active_jana_superflip(exe_dir).resolve()}")
    except Exception as exc:
        log(f"Superflip executable: unavailable ({exc})")
    try:
        from phase_studio.jana_integration import read_marker
        marker, marker_error = read_marker(exe_dir)
    except Exception as exc:
        marker, marker_error = None, str(exc)
    if marker_error:
        log(f"Jana integration marker could not be read: {marker_error}")
        return
    if marker is None:
        log("Jana integration marker: not present (development/manual installation)")
        return
    log(f"Jana integration payload version: {marker.version}")
    if marker.version != __version__:
        raise RuntimeError(
            "The installed Phase Studio Jana2020 integration does not match this "
            "Phase Studio version. Repair the Jana2020 integration before continuing."
        )


def run_process(cmd: Sequence[str], cwd: Path, log: Callable[[str], None], timeout: Optional[int] = NATIVE_TOOL_TIMEOUT_SECONDS) -> int:
    """Run one external command for a wrapper-only Jana2020 workflow.

    These workflows (Superflip only, Superflip + SharpED) never open the Phase
    Studio main window, so this console IS the user's live execution feedback.

    Exactly one visible console is involved and it belongs to the wrapper: the
    child is started hidden and its output is teed straight back out to the
    wrapper's console as it arrives, as well as into log.txt through the
    existing logger. Previously the only window on screen was the child's own,
    created by Windows because the windowed wrapper has no console to share --
    and it was empty, because the child's stdout/stderr were redirected into a
    pipe for logging and so never reached it.

    GFORTRAN_UNBUFFERED_ALL is set for the child because Superflip is a
    gfortran program, whose runtime block-buffers stdout when it is a pipe
    rather than a terminal; without it a whole run would appear at once at the
    end. It affects I/O buffering only, never any computed value.
    """
    log("Running: " + " ".join(str(part) for part in cmd))
    ensure_visible_console("Phase Studio - Superflip")
    # Start from the sanitized whitelist, NOT a copy of os.environ: with the
    # full interactive/pytest environment (~9 kB, 160+ vars) this Jana2020
    # superflip build deadlocks at 100% CPU during Fortran RTL startup and
    # never writes another byte (see process_utils.sanitized_native_env).
    child_env = sanitized_native_env()
    child_env.setdefault("GFORTRAN_UNBUFFERED_ALL", "y")
    proc = subprocess.Popen(
        [str(part) for part in cmd],
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        text=True,
        encoding=text_encoding(),
        errors="replace",
        env=child_env,
        **no_console_popen_kwargs(),
    )
    allow_external_process_foreground(proc.pid)
    assert proc.stdout is not None
    # Deadline-bounded reader (independent hang guard, mirrors
    # app.run_command): a daemon thread tees lines into a queue, the main
    # loop polls with a short timeout so the wall-clock deadline and
    # process exit are both observed even if the child never writes again.
    line_queue: "queue.Queue[Optional[str]]" = queue.Queue()

    def _reader() -> None:
        try:
            for line in iter(proc.stdout.readline, ""):
                line_queue.put(line)
        finally:
            line_queue.put(None)

    reader_thread = threading.Thread(target=_reader, daemon=True)
    reader_thread.start()
    deadline = (time.monotonic() + timeout) if timeout else None
    eof = False
    while not eof:
        # PS-BUG-01 fix: check the deadline on EVERY iteration, not only
        # when the queue is empty. A child that produces output continuously
        # otherwise never reaches the queue.Empty branch and the timeout is
        # never enforced (repro: 0.25 s budget, one line per 10 ms, child ran
        # to completion). The timeout is a native-tool execution budget, NOT
        # a scientific convergence criterion; longer legitimate runs simply
        # pass a larger `timeout`.
        if deadline is not None and time.monotonic() > deadline:
            proc.kill()
            proc.wait(timeout=5)
            raise RuntimeError(
                f"Command timed out after {timeout} seconds: "
                + " ".join(str(part) for part in cmd)
            )
        try:
            line = line_queue.get(timeout=0.1)
        except queue.Empty:
            continue
        if line is None:
            eof = True
        else:
            log(line.rstrip('\r\n'))
    if deadline is not None:
        try:
            code = proc.wait(timeout=max(1.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
            raise RuntimeError(
                f"Command did not exit after stdout closed within the {timeout} second budget: "
                + " ".join(str(part) for part in cmd)
            )
    else:
        code = proc.wait()
    log(f"Process finished with code {code}")
    if code != 0:
        raise RuntimeError(f"Command failed with code {code}: {' '.join(str(part) for part in cmd)}")
    return code


def deblur_with_sharped(
    input_map: Path,
    output_map: Path,
    options: JanaRunOptions,
    log: Callable[[str], None],
) -> None:
    token = options.api_token.strip() or os.environ.get("SHARPED_API_TOKEN", "").strip()
    if not token:
        raise RuntimeError("SharpED API token is empty. Fill it in the Jana dialog or set SHARPED_API_TOKEN.")
    server_url = options.server_url.strip() or DEFAULT_SERVER_URL
    model = options.model.strip() or "default"
    client = SharpEDServerClient(base_url=server_url, timeout=600.0)
    selected_model = model
    if model.lower() in {"default", "server default", "sharped default"}:
        models = client.get_models(log=log)
        selected_model = models.default_model or "SharpED latest"
        log(f"SharpED default model: {selected_model}")

    tiled_submission = decide_sharped_submission(input_map, DEFAULT_SHARPED_MAX_UPLOAD_MB) == "tiled"

    def _infer_one(request_map: Path, response_map: Path) -> None:
        def request_log(line: str) -> None:
            if tiled_submission and str(line).strip().casefold() == "[sharped] completed":
                return
            log(line)

        client.execute(
            file_path=request_map,
            bearer_token=token,
            out_path=response_map,
            elements=options.elements.strip() or "C N O",
            model=selected_model,
            outres=float(options.outres),
            poll_seconds=2,
            max_polls=-1,
            log=request_log,
        )

    # 2.0.0: the same shared, size-aware submission boundary the full GUI
    # uses -- an oversized map is tiled instead of failing or being silently
    # sent past the server's real limit.
    if tiled_submission:
        run_tiled_sharped_inference(input_map, output_map, DEFAULT_SHARPED_MAX_UPLOAD_MB, _infer_one, log)
    else:
        _infer_one(input_map, output_map)
    if not output_map.is_file() or output_map.stat().st_size == 0:
        raise RuntimeError(f"SharpED did not create output map: {output_map}")



def run_final_jana_handoff(
    original: Path,
    _exe_dir: Path,
    cwd: Path,
    original_lines: Sequence[str],
    base_name: str,
    selected_map: Path,
    log: Callable[[str], None],
) -> int:
    if not selected_map.is_file() or selected_map.stat().st_size == 0:
        raise RuntimeError(f"Selected handoff map does not exist or is empty: {selected_map}")
    header = inflip_header_for_m80(original_lines)
    # The integration directory is an application/binary location and may be
    # read-only.  Generated protocol input belongs to the active Jana project.
    calc_m80 = cwd / f".phase-studio-{os.getpid()}-calc_m80.inflip"
    conversion_lines = origin_preserving_conversion_lines(
        define_m80_inflip(header, base_name, selected_map.name), selected_map,
    )
    write_text_lines(calc_m80, conversion_lines)
    log(f"Final Jana inflip: {calc_m80}")
    log(f"Final Jana handoff model: {selected_map}")
    try:
        return run_process([str(original), calc_m80.name], cwd=cwd, log=log)
    finally:
        try:
            calc_m80.unlink()
        except FileNotFoundError:
            pass


def run_jana_superflip(args: Sequence[str], options: JanaRunOptions, log: Callable[[str], None]) -> int:
    """Run the "Superflip only" and "Superflip + SharpED" (single-pass) workflows.

    Both workflows call the active Jana scientific Superflip with Jana2020's own .inflip essentially
    unmodified (only reference/model overrides and, for the SharpED workflow, the
    XPLOR output keyword are injected in place, under the exact same file name Jana
    supplied, addressed relative to the existing project CWD when local) so
    Superflip's own output-file naming is never disturbed. Phase
    recycling (multiple cycles) is handled separately by the full Phase Studio
    pipeline; this function always performs exactly one Superflip call.
    """
    cwd = Path.cwd()
    exe_dir = application_dir()
    original = resolve_active_jana_superflip(exe_dir)
    if not original.is_file():
        dev_hint = (
            " This is a development launch from the exported sources, not a "
            "production defect. For development testing, point "
            "PHASE_STUDIO_TEST_JANA_ROOT at a real Jana2020 installation."
            if not getattr(sys, "frozen", False) else
            " Repair the Jana2020 integration."
        )
        raise FileNotFoundError(
            f"Active Jana2020 Superflip was not found: {original}.{dev_hint}"
        )

    inflip_arg = find_inflip_arg(args, cwd)
    if inflip_arg is None:
        log("No .inflip argument detected; forwarding directly to original Superflip.")
        return run_process([str(original), *args], cwd=cwd, log=log)

    _arg_index, inflip_path = inflip_arg
    if not inflip_path.is_file():
        raise FileNotFoundError(f"Jana2020 .inflip file not found: {inflip_path}")
    base_name = inflip_path.stem
    # The legacy Fortran argv decoder can lose Unicode directory characters.
    # Keep the exact original file, addressed relative to its existing CWD.
    args=list(args)
    if inflip_path.parent.resolve()==cwd.resolve():
        args[inflip_arg[0]]=inflip_path.name
    original_lines = read_text_lines(inflip_path)
    original_bytes = inflip_path.read_bytes()

    next_cycle_mode = str(getattr(options, "next_cycle_modelfile", "") or "").strip().lower()
    if next_cycle_mode not in {"superflip_xplor", "deblurred_xplor", "none"}:
        next_cycle_mode = "deblurred_xplor" if options.use_deblurred_map else "none"
    use_sharped = next_cycle_mode == "deblurred_xplor"
    log(
        "Workflow: "
        + ("Superflip only" if next_cycle_mode == "none" else ("Superflip + SharpED" if use_sharped else "Superflip"))
    )

    temp_files: List[Path] = []
    modified_lines = original_lines

    if options.superflip_referencefile.strip():
        referencefile_path = Path(options.superflip_referencefile).expanduser().resolve()
        if not referencefile_path.is_file():
            raise FileNotFoundError(f"Reference file not found: {referencefile_path}")
        if referencefile_path.suffix.lower() not in {".cif", ".xplor"}:
            raise RuntimeError("Reference file must be a CIF structure or an XPLOR density map.")
        staged_referencefile = stage_external_file_for_superflip(referencefile_path, cwd, base_name, "referencefile")
        temp_files.append(staged_referencefile)
        modified_lines = apply_reference_override(modified_lines, staged_referencefile)
        log(f"Reference file: {referencefile_path}")
        log(f"  staged for Superflip as local file: {staged_referencefile.name}")

    if options.first_cycle_modelfile.strip():
        source_model = Path(options.first_cycle_modelfile).expanduser().resolve()
        if not source_model.is_file():
            raise FileNotFoundError(f"Model file not found: {source_model}")
        if source_model.suffix.lower() not in {".xplor", ".ccp4", ".cif"}:
            raise RuntimeError(f"Model file must be an XPLOR map, CCP4 map or CIF structure: {source_model}")
        staged_model = stage_external_file_for_superflip(source_model, cwd, base_name, "modelfile")
        temp_files.append(staged_model)
        modified_lines = add_modelseed_modelfile(modified_lines, staged_model.name, staged_model.suffix)
        log(f"Model file: {source_model}")
        log(f"  staged for Superflip as local file: {staged_model.name}")

    if use_sharped:
        modified_lines = ensure_xplor_output(modified_lines, base_name)
        log("Output format: XPLOR map forced so the result can be submitted to the SharpED server.")

    modified = modified_lines != original_lines
    xplor_map = cwd / f"{base_name}.xplor"
    deblurred_map = cwd / f"{base_name}-deb.xplor"

    try:
        if modified:
            # Write back to the exact same file name Jana2020 supplied so its implicit
            # output-file naming, which some builds derive from the input file
            # name, is not disturbed.
            write_text_lines(inflip_path, modified_lines)
            log("Applied reference/model file overrides to the Jana2020 .inflip before calling Superflip.")
        else:
            log("Using the Jana2020 .inflip unmodified.")

        if next_cycle_mode != "none":
            for stale in (xplor_map, deblurred_map, cwd / f"{base_name}.sflog"):
                try:
                    if stale.is_file():
                        stale.unlink()
                        log(f"Removed stale Superflip output before run: {stale.name}")
                except Exception as exc:
                    log(f"Could not remove stale Superflip output {stale}: {exc}")

        run_started_at = time.time()
        run_process([str(original), *args], cwd=cwd, log=log)

        if next_cycle_mode == "none":
            log("Superflip run complete.")
            return 0

        if not xplor_map.is_file() or xplor_map.stat().st_size == 0:
            # (Addendum 3.16.14) error-dialog contract for missing Superflip
            # XPLOR output: explicitly identify the missing electron-density
            # map, state that SharpED processing could not start because it
            # needs that map as input, and never imply that Superflip
            # completed successfully (native .sflog evidence decides that).
            error = RuntimeError(
                f"Superflip did not produce the expected electron-density map (XPLOR): "
                f"{xplor_map}. SharpED processing could not start because it requires "
                "this map as its input. The native Superflip log shows how far the run got."
            )
            native_sflog = cwd / f"{base_name}.sflog"
            if not native_sflog.is_file():
                candidates = sorted(cwd.glob("*.sflog"), key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True)
                if candidates:
                    native_sflog = candidates[0]
            if native_sflog.is_file():
                # Surfaced by the shared error dialog as "Open native log".
                error.native_log_path = str(native_sflog)
            raise error
        try:
            if xplor_map.stat().st_mtime < run_started_at - 1.0:
                raise RuntimeError(
                    f"Superflip output map is older than the current run and was probably stale: {xplor_map}"
                )
        except RuntimeError:
            raise
        except Exception:
            pass
        log(f"Superflip XPLOR map: {xplor_map}")

        if use_sharped:
            deblur_with_sharped(xplor_map, deblurred_map, options, log=log)
            if not deblurred_map.is_file() or deblurred_map.stat().st_size == 0:
                raise RuntimeError(f"SharpED did not create the expected SharpED map: {deblurred_map}")
            log(f"SharpED map: {deblurred_map}")
            selected_map = deblurred_map
        else:
            selected_map = xplor_map

        code = run_final_jana_handoff(original, exe_dir, cwd, original_lines, base_name, selected_map, log)
        log("Jana2020 handoff completed. The Phase Studio launcher will close automatically.")
        try:
            qt = _qt_imports()
            app = qt["QApplication"].instance()
            if app is not None:
                app.quit()
        except Exception:
            pass
        return code
    finally:
        if modified:
            try:
                inflip_path.write_bytes(original_bytes)
            except Exception as exc:
                log(f"Could not restore the original Jana2020 .inflip content: {exc}")
        for path in temp_files:
            try:
                path.unlink()
            except FileNotFoundError:
                pass
            except Exception as exc:
                log(f"Could not remove temporary file {path}: {exc}")


def _wizard_settings_store():
    """(Addendum 3.16.27 §2 / 3.16.28 §9) QSettings store for wizard-scoped
    persistence (window geometry, workflow state).

    Resolution order:
    1. PHASE_STUDIO_TEST_SETTINGS_DIR (pytest-style harnesses): an ephemeral
       INI file inside that directory, so a test render can neither inherit
       a real user's saved geometry nor pollute it with capture-time sizes.
    2. The QSettings callable injected into the lazy Qt import table by an
       acceptance harness (screenshot captures redirect the store into their
       own temp directory this way).
    3. The production store (organisation "PhaseStudio", application
       "JanaSuperflipWrapper").

    The redirection is inert in production (neither override exists there)."""
    import os
    override = os.environ.get("PHASE_STUDIO_TEST_SETTINGS_DIR")
    if override:
        from PySide6.QtCore import QSettings
        os.makedirs(override, exist_ok=True)
        return QSettings(os.path.join(override, "jana_wizard.ini"), QSettings.IniFormat)
    qt = _qt_imports()
    return qt["QSettings"]("PhaseStudio", "JanaSuperflipWrapper")


def _qt_imports():
    try:
        from PySide6.QtCore import QSettings, QTimer, Qt
        from PySide6.QtWidgets import (
            QApplication,
            QAbstractItemView,
            QButtonGroup,
            QCheckBox,
            QComboBox,
            QDialog,
            QDialogButtonBox,
            QDoubleSpinBox,
            QFileDialog,
            QFormLayout,
            QFrame,
            QGroupBox,
            QHBoxLayout,
            QHeaderView,
            QLabel,
            QLineEdit,
            QMessageBox,
            QPushButton,
            QRadioButton,
            QScrollArea,
            QSlider,
            QSizePolicy,
            QSpinBox,
            QStackedWidget,
            QStyle,
            QTableWidget,
            QToolButton,
            QTableWidgetItem,
            QVBoxLayout,
            QWidget,
        )
    except Exception as exc:
        raise RuntimeError(
            "PySide6 could not be loaded by the Jana Superflip wrapper. "
            f"Original error: {exc}"
        ) from exc

    return {
        "QApplication": QApplication,
        "QAbstractItemView": QAbstractItemView,
        "QButtonGroup": QButtonGroup,
        "QCheckBox": QCheckBox,
        "QComboBox": QComboBox,
        "QDialog": QDialog,
        "QDialogButtonBox": QDialogButtonBox,
        "QDoubleSpinBox": QDoubleSpinBox,
        "QFileDialog": QFileDialog,
        "QFormLayout": QFormLayout,
        "QFrame": QFrame,
        "QGroupBox": QGroupBox,
        "QHBoxLayout": QHBoxLayout,
        "QHeaderView": QHeaderView,
        "QLabel": QLabel,
        "QLineEdit": QLineEdit,
        "QMessageBox": QMessageBox,
        "QPushButton": QPushButton,
        "QRadioButton": QRadioButton,
        "QScrollArea": QScrollArea,
        "QSlider": QSlider,
        "QSettings": QSettings,
        "QSizePolicy": QSizePolicy,
        "QSpinBox": QSpinBox,
        "QStackedWidget": QStackedWidget,
        "QStyle": QStyle,
        "QTableWidget": QTableWidget,
        "QTableWidgetItem": QTableWidgetItem,
        "QToolButton": QToolButton,
        "QTimer": QTimer,
        "Qt": Qt,
        "QVBoxLayout": QVBoxLayout,
        "QWidget": QWidget,
    }


# Legacy Jana Wizard action-tile geometry (2.0.0, tiles removed in 2.0.8).
# exactly these, so paired tiles have identical internal geometry, and page
# elements that must line up with a tile's text column (the Autosolve
# warning) can do so by constant rather than by measured pixels.
TILE_PADDING_H = 16
TILE_PADDING_V = 5
TILE_TEXT_SPACING = 2
TILE_CHEVRON_GAP = 12
TILE_CHEVRON_WIDTH = 24  # minimum; widened to the glyph's real advance
TILE_ICON_SIZE = 24
TILE_ICON_GAP = 14
# QFrame#actionTile's QSS border (1px) + margin (1px), see ui_style.py.
TILE_FRAME_INSET = 2
TILE_TEXT_INSET = TILE_FRAME_INSET + TILE_PADDING_H + TILE_ICON_SIZE + TILE_ICON_GAP
# Gap between a tile and a note that belongs to it (vs 8px between tiles).
TILE_ATTACHED_GAP = 4

WORKFLOW_SUPERFLIP_ONLY = "superflip_only"
WORKFLOW_SUPERFLIP_SHARPED = "superflip_sharped"
WORKFLOW_PHASE_RECYCLING = "phase_recycling"
WORKFLOW_AUTOSOLVE = "autosolve"
WORKFLOW_LABELS = {
    WORKFLOW_SUPERFLIP_ONLY: "Superflip only",
    WORKFLOW_SUPERFLIP_SHARPED: "Superflip + SharpED",
    WORKFLOW_PHASE_RECYCLING: "Phase recycling with Superflip + SharpED",
    WORKFLOW_AUTOSOLVE: "SharpED Autosolve",
}
WORKFLOW_DESCRIPTIONS = {
    WORKFLOW_SUPERFLIP_ONLY: "Conventional charge-flipping structure solution",
    WORKFLOW_SUPERFLIP_SHARPED: (
        "Charge flipping with neural-network map processing"
    ),
    WORKFLOW_PHASE_RECYCLING: (
        "Iterate Superflip and SharpED over multiple cycles while keeping user control over "
        "the initial model, Map Feedback and the map passed to Jana2020."
    ),
    WORKFLOW_AUTOSOLVE: (
        "Automated iterative structure solution assisted by SharpED"
    ),
}


class _JanaWorkflowWizard:
    """Explicit-state controller for the Jana2020 Wizard dialog shown by
    show_jana_dialog() -- extracted from what was a single ~1,300-line free
    function full of nested closures sharing one mutable scope. This first
    pass keeps the exact original body as one method (with every top-level
    local promoted to a self.* attribute so it can be split into per-page
    methods next); no behavior changes.
    """

    def _shared_or_legacy_value(self, shared_key: str, legacy_key: str, fallback: str) -> str:
        if shared_key == "sharped_api_token":
            return credential_store.load_settings(self.shared_settings, self.settings) or fallback
        shared_value = str(self.shared_settings.value(f"inputs/{shared_key}", "") or "").strip()
        if shared_value:
            return shared_value
        legacy_value = str(self.settings.value(legacy_key, "") or "").strip()
        return legacy_value or fallback

    def _ensure_workflow_requirements(self, *, needs_sharped: bool) -> bool:
        """Run the shared preflight before a lightweight Wizard workflow exits."""
        from phase_studio import requirements as reqs
        from phase_studio.requirements_ui import run_remediation_loop

        saved_superflip = str(self.shared_settings.value("inputs/superflip_exe", "") or "").strip()
        try:
            active_superflip = resolve_active_jana_superflip(application_dir())
        except FileNotFoundError:
            active_superflip = Path()
        superflip_path = saved_superflip or (str(active_superflip) if active_superflip.is_file() else "")
        token = self.api_token.text().strip() or os.environ.get("SHARPED_API_TOKEN", "").strip()
        required = reqs.requirements_for_workflow(
            needs_superflip=True, needs_edma=False, needs_sharped=needs_sharped,
        )

        def persist(kind: object, value: str, _detected: bool) -> None:
            nonlocal superflip_path, token
            if kind is reqs.RequirementKind.SUPERFLIP:
                superflip_path = value
                self.shared_settings.setValue("inputs/superflip_exe", value)
            elif kind is reqs.RequirementKind.SHARPED:
                token = value
                self.api_token.setText(value)
                self.shared_settings.remove("inputs/sharped_api_token")
            self.shared_settings.sync()

        def check() -> object:
            return reqs.run_preflight(
                required,
                superflip_path=superflip_path,
                sharped_base_url=DEFAULT_SERVER_URL,
                sharped_token=token,
                jana_dir=getattr(self, "_preflight_jana_dir", resolve_jana_installation_root(application_dir()) / "SUPERFLIP"),
                client_factory=getattr(self, "_preflight_client_factory", None),
                accept_suggestion=lambda _status: True,
            )

        def on_success(result: object) -> None:
            # A wrapper-local original may have entered as the configured
            # value rather than as a suggestion; synchronize it too.
            for checked in result.statuses:
                if (checked.kind is reqs.RequirementKind.SUPERFLIP
                        and checked.ok and checked.path is not None
                        and str(checked.path) != saved_superflip):
                    persist(checked.kind, str(checked.path), True)
                if (
                    checked.kind is reqs.RequirementKind.SHARPED
                    and checked.ok
                    and checked.sharped_default_model
                ):
                    self._preflight_sharped_default_model = checked.sharped_default_model

        return run_remediation_loop(
            self.dialog,
            check,
            lambda kind: superflip_path if kind is reqs.RequirementKind.SUPERFLIP else token,
            persist,
            on_success,
            download_dir=getattr(self, "_preflight_download_dir", None),
            download_opener=getattr(self, "_preflight_download_opener", None),
            sharped_base_url=DEFAULT_SERVER_URL,
            sharped_probe=lambda key: reqs.check_sharped_api(
                DEFAULT_SERVER_URL, key,
                client_factory=getattr(self, "_preflight_client_factory", None),
            ),
        )

    def _manage_sharped_access(self) -> None:
        from phase_studio import requirements as reqs
        from phase_studio.requirements_ui import show_requirement_remediation_dialog
        previous = credential_store.get()
        self.connection_status.setText('Connecting')
        value = show_requirement_remediation_dialog(
            self.dialog, reqs.RequirementStatus(reqs.RequirementKind.SHARPED, reqs.RequirementState.OK),
            self.api_token.text(), sharped_base_url=DEFAULT_SERVER_URL,
            sharped_probe=lambda key: reqs.check_sharped_api(
                DEFAULT_SERVER_URL, key, client_factory=getattr(self, "_preflight_client_factory", None)),
        )
        if value is not None or (previous and not credential_store.get()):
            self.api_token.setText(value or "")
        self._update_account_presentation()

    # --- Wizard window width policy ---------------------------------------
    # The Wizard used to take whatever width self.content.sizeHint() happened
    # to report, which on a normal desktop settled around the 640 px minimum:
    # workflow descriptions, the Scientific-validation text and the
    # cross-validation explanation all wrapped far more than necessary, which
    # in turn made the pages tall enough to scroll while leaving wide empty
    # bands below the content. A deliberate preferred width fixes the cause
    # (too little horizontal space) rather than the symptom (height).
    #
    # Nothing here is a fixed pixel geometry: the preferred width is clamped
    # to the screen that is actually available, so 1366x768 and smaller stay
    # usable.
    WIZARD_MIN_WIDTH = 720
    # (Addendum 3.16.17-B) compact professional configuration dialog, not a
    # wide dashboard: preferred logical width in the 800-950 band (user
    # guidance; readability and no dead space take priority).
    WIZARD_PREFERRED_WIDTH = 880
    WIZARD_MAX_WIDTH = 960
    # (Addendum 3.16.17 §6) monocrystal Wizard target height: the content of
    # the configuration page is ~300 px plus brand/footer chrome, so a compact
    # 540 px window holds it without empty space (user spec: 450-550).
    WIZARD_PREFERRED_HEIGHT = 540
    WIZARD_MAX_SCREEN_FRACTION = 0.92
    # (Addendum 3.16.27 §2, Astra §11) bounded cross-session tolerance for a
    # restored 'user' window height: a saved height may exceed the current
    # content-fit height by at most this many logical pixels and still count
    # as a deliberate user choice; anything taller is treated as stale and
    # re-fitted to the content. Intra-session resizes are never bounded.
    WIZARD_SAVED_HEIGHT_ALLOWANCE_PX = 120
    # (Addendum 3.16.27 §2) content-fit drift tolerance: when the saved
    # content-fit height and the current one differ by more than this many
    # logical pixels, the page content has changed since the geometry was
    # saved, and a restored 'user' height is judged against the bounded
    # allowance instead of being trusted verbatim. 48 px absorbs the
    # measurement noise between sessions (marker written at a different
    # dialog width or mid-transition state, observed ~28 px) while staying
    # far below a real content change (powder section toggle ~200+ px).
    WIZARD_CONTENT_FIT_DRIFT_PX = 48

    def _available_screen_width(self) -> int:
        """Usable width of the screen this dialog is on (taskbar excluded)."""
        try:
            from PySide6.QtGui import QGuiApplication

            screen = self.dialog.screen() or QGuiApplication.primaryScreen()
            if screen is not None:
                return int(screen.availableGeometry().width())
        except Exception:
            pass
        return 0

    def _available_screen_height(self) -> int:
        """Usable height of the screen this dialog is on (taskbar excluded)."""
        try:
            from PySide6.QtGui import QGuiApplication

            screen = self.dialog.screen() or QGuiApplication.primaryScreen()
            if screen is not None:
                return int(screen.availableGeometry().height())
        except Exception:
            pass
        return 0

    def _preferred_dialog_width(self) -> int:
        """Target content width: roomy on a desktop, never wider than the screen."""
        target = self.WIZARD_PREFERRED_WIDTH
        target = min(target, self.WIZARD_MAX_WIDTH)
        target = max(target, self.WIZARD_MIN_WIDTH)
        available = self._available_screen_width()
        if available > 0:
            # A narrow display wins over the preferred width every time; the
            # body scrolls and the fixed footer stays visible (see the footer
            # note in run(): it lives on outer_root, outside the scroll area).
            target = min(target, max(1, int(available * self.WIZARD_MAX_SCREEN_FRACTION)))
        return int(target)

    def _chrome_height_for_width(self, width: int) -> int:
        """(Addendum 3.16.20 §2) vertical chrome at *width*: brand header +
        context banner + fixed footer. The footer now hosts the
        always-visible readiness line and Scientific-validation notice,
        whose word-wrapped labels make sizeHint() overestimate the laid-out
        height by ~50 px; heightForWidth() tracks the real height for the
        widgets that provide it (Qt returns -1 otherwise, e.g. for the
        fixed-height header/banner, which fall back to sizeHint()).
        """
        total = 0
        for widget in (self.brand_header, self.context_banner, self.footer):
            # (Addendum 3.16.20 §2, Astra review 2026-12-20) a freshly set
            # word-wrapped label inside the footer only changes its
            # height-for-width answer once its layout is ACTIVATED: measuring
            # right after the text lands (powder toggle -> validation notice)
            # returned the stale one-line height and the fit then left the
            # dialog ~88 px short, clipping the last content row mid-line.
            layout = widget.layout()
            if layout is not None:
                layout.activate()
            height = widget.heightForWidth(width) if hasattr(widget, 'heightForWidth') else -1
            total += height if height and height > 0 else int(widget.sizeHint().height())
        return int(total)

    def _preferred_dialog_height(self) -> int:
        """Measure the initial page once; later navigation preserves user geometry."""
        from phase_studio.ui_style import PHASE_STUDIO_SPACING as spacing
        target = self.WIZARD_PREFERRED_HEIGHT
        if getattr(self, 'chrome_holder', {}).get('footer') is not None:
            width = self._preferred_dialog_width()
            chrome = self._chrome_height_for_width(width)
            # Leave one normal inline gap for deferred font/metadata layout;
            # otherwise Qt can create a scrollbar for just two padding pixels.
            # (Addendum 3.16.17-B) floor 450: a short monocrystal page must
            # never be padded with a blank band above the footer just to
            # reach the old 520 px minimum (user spec: height 450-550).
            target = min(target, max(450, self._content_height_for_width(width) + chrome + 16))
        available = self._available_screen_height()
        if available > 0:
            target = min(target, max(1, int(available * self.WIZARD_MAX_SCREEN_FRACTION)))
        return int(target)

    def _dialog_height_mode(self) -> str:
        """(Addendum 3.16.20 §2) 'user' once the user resized the window.

        Distinguishes the three geometry cases the spec requires:
        'user'  -- a real window-system resize happened at some point;
        'auto'  -- the height is our computed fit (or a legacy saved
                   height from before this addendum -- stale, re-fit).
        """
        if getattr(self, '_dialog_height_user_chosen', False):
            return 'user'
        try:
            return str(self.settings.value('wizard/heightMode', 'auto') or 'auto')
        except Exception:
            return 'auto'

    def _install_dialog_height_mode_tracking(self) -> None:
        """(Addendum 3.16.20 §2) mark the height as user-chosen on the first
        real (window-system) resize. Programmatic fits are never spontaneous,
        so auto-fitting can never itself lock the height."""
        if getattr(self, '_height_mode_filter_installed', False):
            return
        self._height_mode_filter_installed = True
        from PySide6.QtCore import QEvent, QObject

        wizard = self

        class _UserResizeMarker(QObject):
            def eventFilter(self, watched, event) -> bool:  # noqa: N802
                if event.type() == QEvent.Resize and event.spontaneous():
                    wizard._dialog_height_user_chosen = True
                    try:
                        wizard.settings.setValue('wizard/heightMode', 'user')
                    except Exception:
                        pass
                return False

        self._height_mode_marker = _UserResizeMarker(self.dialog)
        self.dialog.installEventFilter(self._height_mode_marker)

    def _height_fit_signature(self):
        """(Addendum 3.16.20 §2) content-state key for the height fit: the
        visibility of the repartitioning blocks plus the free-text lengths
        that legitimately change the laid-out height (inline warnings /
        readiness line). Model-status and other free text stays OUT: the
        window geometry must be stable while only text changes
        (capture_wizard_geometry_204 'long-model-status')."""
        return (
            bool(self.powder_group.isVisibleTo(self.dialog)) if hasattr(self, "powder_group") else False,
            bool(self.powder_parameters.isVisibleTo(self.dialog)) if hasattr(self, "powder_parameters") else False,
            len(self.powder_wavelength_status.text() or "") if hasattr(self, "powder_wavelength_status") else 0,
            len(self.run_validation_label.text() or "") if hasattr(self, "run_validation_label") else 0,
        )

    def _fit_dialog_height_to_content(self) -> None:
        """(Addendum 3.16.14) adapt the dialog height to the currently visible
        content. Called when whole sections appear or disappear -- powder
        repartitioning expanded/collapsed, the powder section shown/hidden by
        the verified diffraction-data type. The dialog grows for the new
        content and shrinks back when content disappears, bounded by the
        available screen, so the page shows neither unnecessary whitespace
        nor a scrollbar for content that would fit.

        The resize fires only when the relevant visibility actually changes
        (tracked via _last_height_fit_signature); unrelated signals that
        reach this method (e.g. cycles changes re-running the powder
        dependency sync) must NOT move the window -- the user's geometry
        stays stable unless visible content appears or disappears."""
        if not getattr(self, "_geometry_initialized", False):
            return
        signature = self._height_fit_signature()
        previous = getattr(self, "_last_height_fit_signature", None)
        if previous == signature:
            return
        self._last_height_fit_signature = signature
        from phase_studio.ui_style import PHASE_STUDIO_SPACING as spacing
        width = self.dialog.width()
        self._size_stack_to_current_page(width)
        chrome = self._chrome_height_for_width(width)
        # (Addendum 3.16.17-B) floor 450 (user spec: 450-550). +16 px slack:
        # sizeHint underestimates laid-out wrapped labels by ~6 px, so +8
        # clipped the last powder row mid-line (Astra round 2).
        target = max(450, self._content_height_for_width(width) + chrome + 16)
        available = self._available_screen_height()
        if available > 0:
            target = min(target, max(1, int(available * self.WIZARD_MAX_SCREEN_FRACTION)))
        if self.WIZARD_PREFERRED_HEIGHT < target <= self.WIZARD_PREFERRED_HEIGHT + 24:
            # (Addendum 3.16.20 §2) compact-default snap: a raw fit within
            # one text line above the preferred cap still belongs to the
            # compact default -- the +16 sizeHint slack plus wrapped-label
            # variance already cover it (no scrollbar in practice). This
            # keeps each content state's auto height STABLE: the initial
            # preferred fit and later re-fits of the same content agree
            # exactly, so toggling a section off returns to the initial
            # geometry instead of drifting ~20 px taller.
            target = self._preferred_dialog_height()
        # (Addendum 3.16.20 §2) per-state auto height memory: every content
        # state (signature) has ONE computed auto height, remembered after
        # the fit settles. Toggling a section off returns EXACTLY to the
        # height that state had before the growth -- no drift, no leftover
        # dead band (user testing 2026-12-20: several hundred empty pixels
        # with repartitioning disabled). A user-chosen height (mode 'user')
        # is still preserved: fits may grow it, never silently shrink it.
        memory = getattr(self, "_auto_height_memory", None)
        if memory is None:
            memory = {}
            self._auto_height_memory = memory
        remembered = memory.get(signature)
        if remembered is not None:
            target = remembered
        if int(target) < int(self.dialog.height()) and self._dialog_height_mode() == 'user':
            return
        if abs(int(target) - int(self.dialog.height())) >= 4:
            # (Addendum 3.16.25 §2/§6 follow-up) auto re-fits change the
            # height AFTER the initial parent-centred placement -- e.g. the
            # catalogue status row and the signed-out banner hide once a
            # clean live catalogue load lands. Qt keeps the top-left fixed,
            # so a shrink pulls the window in from the bottom and its
            # centre drifts up (measured 10 px on the parent-centred
            # acceptance fixture). Keep the centre where it was: shift by
            # half the signed height delta, then clamp as usual.
            from PySide6.QtCore import QPoint
            centre_before = self.dialog.frameGeometry().center()
            self.dialog.resize(width, int(target))
            shift = centre_before - self.dialog.frameGeometry().center()
            if shift.y() != 0:
                self.dialog.move(self.dialog.pos() + QPoint(0, shift.y()))
        # Record the height this content state actually settled at.
        memory[signature] = int(self.dialog.height())
        # (Addendum 3.16.27 §2) keep the persisted content-fit marker current
        # with the latest settled state, so a 'user' geometry saved after an
        # in-session content change (e.g. powder section toggled) is judged
        # against THAT state on the next open, not against the open-time one.
        try:
            self.settings.setValue("wizard/contentFitHeight", int(target))
        except Exception:
            pass
        # (Addendum 3.16.20 §2, Astra review 2026-12-20) the measurement
        # above can catch the page mid-transition: a row that is about to
        # hide (error text clearing when powder is disabled) is still laid
        # out and counted, so the state records ~20 px more than it really
        # needs and the leftover stays as a dead band at the bottom. One
        # event-loop turn later everything has settled: re-measure the SAME
        # signature and shrink to the true need. Shrink-only: a status line
        # that GREW meanwhile must never be squeezed (and a user-chosen
        # height is never touched), so this cannot fight the fits.
        if not getattr(self, "_height_shrink_verify_pending", False):
            self._height_shrink_verify_pending = True

            def _verify_shrink():
                self._height_shrink_verify_pending = False
                from shiboken6 import isValid
                if not isValid(self.dialog) or not getattr(self, "_geometry_initialized", False):
                    return
                if self._dialog_height_mode() == "user":
                    return
                if self._height_fit_signature() != signature:
                    return  # content state moved on; its own fit will run
                vw = self.dialog.width()
                fresh = max(450, self._content_height_for_width(vw)
                            + self._chrome_height_for_width(vw) + 16)
                available = self._available_screen_height()
                if available > 0:
                    fresh = min(fresh, max(1, int(available * self.WIZARD_MAX_SCREEN_FRACTION)))
                if fresh < int(self.dialog.height()) - 4:
                    # (Addendum 3.16.25 §2/§6 follow-up) same centre
                    # preservation as the main re-fit: a settle-shrink
                    # must not drift the window up off its placement.
                    from PySide6.QtCore import QPoint
                    centre_before = self.dialog.frameGeometry().center()
                    self.dialog.resize(vw, int(fresh))
                    shift = centre_before - self.dialog.frameGeometry().center()
                    if shift.y() != 0:
                        self.dialog.move(self.dialog.pos() + QPoint(0, shift.y()))
                    memory[signature] = int(self.dialog.height())
                    from phase_studio.ui_branding import clamp_window_to_available_screen
                    clamp_window_to_available_screen(self.dialog)

            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, _verify_shrink)
        from phase_studio.ui_branding import clamp_window_to_available_screen
        clamp_window_to_available_screen(self.dialog)

    # Short numeric editors should not span the whole Wizard: at the wider
    # window a spin box holding "1" or "0.000" stretched across ~500 px, which
    # reads as an input error rather than a number. Capped to a comfortable
    # editor width, with the spare width becoming flexible space so the labels
    # stay aligned. Still well within the usable area at 1366x768.
    MAP_FEEDBACK_EDITOR_WIDTH = 180

    def _set_compact_body_margins(self):
        from phase_studio.ui_style import PHASE_STUDIO_SPACING as spacing
        self.content_layout.setContentsMargins(spacing['page_margin'], spacing['heading_gap'], spacing['page_margin'], 0)

    def _constrain_numeric_editors(self, *editors) -> None:
        """Give short numeric editors a sensible preferred width."""
        for editor in editors:
            if editor is None:
                continue
            try:
                editor.setMaximumWidth(self.MAP_FEEDBACK_EDITOR_WIDTH)
                editor.setMinimumWidth(min(140, self.MAP_FEEDBACK_EDITOR_WIDTH))
            except Exception:
                pass

    def _apply_wizard_section_style(self) -> None:
        """Give every Wizard section the same spacing rhythm.

        Tags each QGroupBox so the shared QGroupBox#wizardSection rule applies,
        and normalises the page-level gaps to the shared spacing levels. The
        main Phase Studio GUI is deliberately untouched: it has a scrollable
        settings panel per page, while the Wizard stacks several sections in
        one screen-safe window.
        """
        try:
            from phase_studio.ui_style import PHASE_STUDIO_SPACING as spacing
        except Exception:
            return
        QGroupBox = self.qt["QGroupBox"]
        for group in self.dialog.findChildren(QGroupBox):
            if not group.objectName():
                group.setObjectName("wizardSection")
        for page in (getattr(self, "page1", None), getattr(self, "page2", None),
                     getattr(self, "page3", None), getattr(self, "page_advanced", None)):
            if page is None or page.layout() is None:
                continue
            page.layout().setSpacing(spacing["section_gap"])
        if getattr(self,'page1',None) is not None:
            self.page1.layout().setSpacing(max(0,spacing['section_gap']-4))
        try:
            self.content_layout.setSpacing(max(0,spacing["section_gap"]-2))
            margin = spacing["page_margin"]
            self.content_layout.setContentsMargins(margin, spacing['heading_gap'], margin, 0)
        except Exception:
            pass

    def _fit_model_popup_width(self) -> None:
        """Widen the model drop-down's popup to fit the longest model name.

        Server model identifiers are considerably longer than the closed combo
        box, which elides them into ambiguity ("sharped-2026-03-v2-..."). The
        popup is widened to the real text width, clamped to the usable screen
        so the expanded list can never extend past the display edge. Purely
        presentational: items, ordering and the current selection are
        untouched.
        """
        try:
            view = self.model.view()
            metrics = view.fontMetrics()
            widest = max(
                (metrics.horizontalAdvance(self.model.itemText(i)) for i in range(self.model.count())),
                default=0,
            )
            if widest <= 0:
                return
            # Frame, scrollbar and a little breathing room.
            needed = widest + 48
            available = self._available_screen_width()
            if available > 0:
                needed = min(needed, int(available * self.WIZARD_MAX_SCREEN_FRACTION))
            view.setMinimumWidth(max(self.model.width(), int(needed)))
        except Exception:
            # Never let a cosmetic sizing detail break model refresh.
            pass

    def _content_inner_width(self, width: int) -> int:
        """Width available to the page inside the scrollable content column."""
        margins = self.content_layout.contentsMargins()
        return max(1, int(width) - margins.left() - margins.right())

    def _page_height_for_width(self, page, width: int) -> int:
        """Height the given page needs at *width*."""
        if page is None:
            return 0
        if page.hasHeightForWidth():
            return int(page.heightForWidth(width))
        return int(page.sizeHint().height())

    def _size_stack_to_current_page(self, width: int) -> int:
        """Pin the page stack to exactly the height the CURRENT page needs.

        QStackedLayout reports the tallest page it holds whichever page is
        showing, and the surrounding QVBoxLayout/QWidgetItem cache that answer,
        so neither overriding the stack's size hints nor invalidating the
        layout was enough on its own -- the scrolled widget stayed as tall as
        the Map feedback page and every short page kept a scrollbar it did not
        need. Setting the height explicitly is cache-proof.

        Nothing is clipped: the height IS the current page's own requirement.
        On a display too short for it the viewport shrinks below this and the
        scroll area scrolls normally, which is when a scrollbar is genuinely
        wanted.
        """
        page = self.stack.currentWidget()
        self._watch_page_growth(page)
        # (Addendum 3.16.20 §2, Astra review 2026-12-20) freshly set word-
        # wrapped labels (the powder wavelength / map-contribution warnings)
        # change a nested layout's height-for-width answer only once that
        # layout is ACTIVATED; measuring before activation returns the stale
        # pre-text height and the resulting fit then leaves the last warning
        # clipped mid-line at the viewport bottom. Activating the page layout
        # forces Qt to lay out the new text before it is measured.
        page_layout = page.layout()
        if page_layout is not None:
            page_layout.activate()
        needed = self._page_height_for_width(page, self._content_inner_width(width))
        # Never pin below the page's own minimum: a height-for-width answer
        # computed before late content (e.g. the deferred .inflip input
        # summary) arrived is smaller than what the page now needs, and a
        # fixed height below the minimum forces Qt to squeeze compressible
        # children (the action tiles), cropping their text.
        if page is not None:
            needed = max(needed, int(page.minimumSizeHint().height()))
        if needed > 0:
            self.stack.setFixedHeight(needed)
        return needed

    def _watch_page_growth(self, page) -> None:
        """Re-fit whenever a pinned page's own content grows later.

        The stack is pinned to the current page's height, but pages keep
        changing after they are shown -- the deferred .inflip input summary,
        "From .inflip" notes, validation text, disclosures. Any of those makes
        the page's minimum taller than the pinned height, and Qt then squeezes
        the compressible action tiles and crops their text. Instead of
        patching each source, every page is watched for Qt's own
        LayoutRequest (posted whenever a descendant's size hint changes) and
        the dialog re-fits, debounced to one event-loop turn, as soon as the
        page needs more than it was given."""
        if page is None or page.property("phaseStudioGrowthWatched"):
            return
        from PySide6.QtCore import QEvent, QObject, QTimer

        wizard = self

        class _PageGrowthWatcher(QObject):
            def __init__(self, parent) -> None:
                super().__init__(parent)
                self._pending = False

            def eventFilter(self, watched, event) -> bool:  # noqa: N802 - Qt override
                if event.type() == QEvent.LayoutRequest and watched is wizard.stack.currentWidget():
                    # Synchronously, before anything is painted: settle the
                    # page's own layout and re-pin the stack if the page now
                    # needs more -- so not even one frame shows squeezed
                    # tiles. The full dialog re-fit follows one turn later.
                    layout = watched.layout()
                    if layout is not None:
                        layout.activate()
                    needed = int(watched.minimumSizeHint().height())
                    if needed > wizard.stack.height():
                        wizard.stack.setFixedHeight(needed)
                    if not self._pending:
                        self._pending = True
                        QTimer.singleShot(0, self._refit)
                return False

            def _refit(self) -> None:
                self._pending = False
                from shiboken6 import isValid
                if not isValid(wizard.stack):
                    return
                current = wizard.stack.currentWidget()
                if current is None:
                    return
                # Every page may both grow and shrink (catalogue status,
                # warnings and disclosures). Re-pin only the scroll body at
                # the user's current width, never the top-level window: the
                # dialog's geometry must stay stable while only text changes
                # (capture_wizard_geometry_204 'long-model-status').
                wizard._size_stack_to_current_page(wizard.dialog.width())

        watcher = _PageGrowthWatcher(page)
        page.installEventFilter(watcher)
        page.setProperty("phaseStudioGrowthWatched", True)
        self._page_growth_watchers = getattr(self, "_page_growth_watchers", []) + [watcher]

    def _content_height_for_width(self, width: int) -> int:
        """Height the scrollable content column needs at *width*.

        Summed from the content layout's own items rather than asking the
        widget, whose heightForWidth is cached per width and went stale as soon
        as the visible page changed.
        """
        margins = self.content_layout.contentsMargins()
        inner = self._content_inner_width(width)
        total = margins.top() + margins.bottom()
        visible_items = 0
        for index in range(self.content_layout.count()):
            item = self.content_layout.itemAt(index)
            widget = item.widget()
            if widget is None:
                total += int(item.sizeHint().height())
                visible_items += 1
                continue
            if widget is self.stack:
                total += self._page_height_for_width(self.stack.currentWidget(), inner)
            elif widget.hasHeightForWidth():
                total += int(widget.heightForWidth(inner))
            else:
                total += int(widget.sizeHint().height())
            visible_items += 1
        if visible_items > 1:
            total += self.content_layout.spacing() * (visible_items - 1)
        return max(0, total)

    def _adjust_dialog_size(self) -> None:
        from phase_studio.app import apply_safe_dialog_geometry
        # All later changes reflow only the scroll body. Initial geometry is
        # applied exactly once, after the shared footer exists.
        if not getattr(self,'_geometry_initialized',False) and self.jana_parent_rect is not None:
            from PySide6.QtGui import QGuiApplication
            screen=QGuiApplication.screenAt(self.jana_parent_rect.center())
            if screen is not None:
                self.dialog.winId()
                self.dialog.windowHandle().setScreen(screen)
        target_width = self.dialog.width() if getattr(self, "_geometry_initialized", False) else self._preferred_dialog_width()
        self._size_stack_to_current_page(target_width)
        if not getattr(self,'_geometry_initialized',False) and self.chrome_holder.get("footer") is not None:
            self._geometry_initialized = True
            self._install_dialog_height_mode_tracking()
            # (Addendum 3.16.27 §3) align the label columns of the two
            # configuration panels once, after the forms are populated and
            # polished (deferred one event-loop turn for settled sizeHints).
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, self._align_config_form_columns)
            apply_safe_dialog_geometry(self.dialog, target_width, self._preferred_dialog_height())
            saved = self.settings.value("wizard/windowGeometry")
            restored=bool(saved and self.dialog.restoreGeometry(saved))
            from PySide6.QtCore import QRect
            saved_rect = self.settings.value("wizard/windowRect")
            if isinstance(saved_rect,QRect) and saved_rect.isValid():
                self.dialog.setGeometry(saved_rect);restored=True
            # (Addendum 3.16.20 §2) the three geometry cases are distinct:
            # a saved 'user' height is restored verbatim (fits stay
            # grow-only for this session); a saved 'auto' height -- or a
            # legacy height saved before this addendum -- is stale whenever
            # the current page differs, so it is re-fit to the CURRENT
            # content instead of surviving as dead space. This replaces the
            # legacy 690/760 special case. A first run (no saved geometry
            # at all) keeps the preferred fit from
            # apply_safe_dialog_geometry -- no re-fit needed there.
            # (Addendum 3.16.27 §2 / 3.16.28 §10) root cause of the huge
            # empty band: a cross-session 'user' height survives verbatim
            # even after the page content shrank (measured on a real store:
            # 1036 px restored over a ~480 px page -- 556 px of dead space).
            # Rule: a saved 'user' height is honoured while it still matches
            # the content it was saved against (the persisted content-fit
            # marker); a legacy save without the marker, or a drift since
            # the save, is judged against the CURRENT settled content-fit
            # plus a bounded allowance, and stale heights are demoted back
            # to 'auto' so the re-fit shrinks the window to the content.
            # A deliberate resize made later in THIS session is never
            # touched (only a spontaneous window-system resize marks
            # 'user'), and a maximized window keeps its state untouched.
            # The check runs DEFERRED (two event-loop turns after this
            # restore): the content height measured during construction
            # overstates the laid-out page by up to ~175 px (word-wrapped
            # labels are not polished yet), which would itself flag every
            # honest geometry as stale.
            if restored and self._dialog_height_mode() == 'user' and not self.dialog.isMaximized():
                restored_width = self.dialog.width()
                restored_height = int(self.dialog.height())
                saved_fit = None
                try:
                    raw_fit = self.settings.value("wizard/contentFitHeight")
                    saved_fit = int(raw_fit) if raw_fit not in (None, "") else None
                except (TypeError, ValueError):
                    saved_fit = None
                probe = {'height': restored_height, 'saved_fit': saved_fit}

                def _deferred_staleness_check(payload=probe):
                    from PySide6.QtCore import QTimer
                    QTimer.singleShot(0, lambda: self._run_stale_user_height_check(payload))

                from PySide6.QtCore import QTimer
                QTimer.singleShot(0, _deferred_staleness_check)
            # (Addendum 3.16.27 §2) persist the settled content-fit marker for
            # EVERY open (user or auto mode): the next open's staleness probe
            # compares it against its own settled fit to detect content
            # changes between sessions. Deferred two turns so the measurement
            # matches the probe's (polished layout, not the construction-time
            # overstatement).
            from PySide6.QtCore import QTimer

            def _deferred_marker_write():
                QTimer.singleShot(0, self._persist_settled_content_fit)

            QTimer.singleShot(0, _deferred_marker_write)
            if not restored:
                # (Addendum 3.16.27 §2/§9) first open on a clean store: the
                # construction-time synchronous fits can overshoot the
                # settled page (word-wrapped labels mid-polish), and without
                # a later signature change nothing shrinks the window back
                # -- a bounded dead band stays until the user resizes. One
                # deferred settle pass measures the polished page and shrinks
                # the overshoot away. One-shot, shrink-only, never in user
                # mode, centre-preserving: it cannot oscillate.
                from PySide6.QtCore import QTimer

                def _deferred_first_open_settle():
                    QTimer.singleShot(0, self._settle_first_open_height)

                QTimer.singleShot(0, _deferred_first_open_settle)
            self._restored_height_mode = (
                'user' if restored and self._dialog_height_mode() == 'user'
                else ('auto' if restored else None))
            self.settings.setValue("wizard/contentGeometryV2", True)
            # (Addendum 3.16.17-B) the generic "shrink stale tall heights"
            # rule was removed: it also crushed a deliberate user-enlarged
            # window (capture_wizard_geometry_204 'user-resized' 920x700 was
            # silently failing behind a pipe-masked exit code since 3.16.17
            # §6). The legacy 690/760 defaults are already handled above under
            # the contentGeometryV2 gate; every other persisted height is the
            # user's explicit choice and must be restored verbatim.
            if not restored and self.jana_parent_rect is not None:
                self.dialog.move(self.dialog.pos()+self.jana_parent_rect.center()-self.dialog.frameGeometry().center())
            from phase_studio.ui_branding import clamp_window_to_available_screen
            clamp_window_to_available_screen(self.dialog)
            self._size_stack_to_current_page(self.dialog.width())
            # (Addendum 3.16.20 §2) re-fit a restored auto/stale height to
            # the current page content: a legacy tall height (e.g. saved
            # while the powder section was open) must not survive as dead
            # space when today's page is shorter. User-chosen heights were
            # restored verbatim above and are left untouched; first runs
            # (_restored_height_mode None) keep apply_safe_dialog_geometry's
            # preferred fit.
            if getattr(self, "_restored_height_mode", None) == "auto":
                chrome = self._chrome_height_for_width(self.dialog.width())
                target = max(450, self._content_height_for_width(self.dialog.width()) + chrome + 16)
                available = self._available_screen_height()
                if available > 0:
                    target = min(target, max(1, int(available * self.WIZARD_MAX_SCREEN_FRACTION)))
                if abs(int(target) - int(self.dialog.height())) >= 4:
                    self.dialog.resize(self.dialog.width(), int(target))
            # (Addendum 3.16.20 §2) seed the per-state auto-height memory with
            # the initial state's settled height, so any later re-fit of the
            # same content state returns to exactly this geometry.
            if getattr(self, "_auto_height_memory", None) is None:
                self._auto_height_memory = {}
            self._auto_height_memory.setdefault(
                self._height_fit_signature(), int(self.dialog.height()))
            # (Addendum 3.16.14) seed the height-fit signature so the first
            # routine sync after construction does NOT resize the dialog:
            # the initial geometry (user-saved or parent-centered) must be
            # respected; only a real visibility transition of the powder
            # section/parameters may adapt the height afterwards.
            self._last_height_fit_signature = (
                bool(self.powder_group.isVisibleTo(self.dialog)) if hasattr(self, "powder_group") else False,
                bool(self.powder_parameters.isVisibleTo(self.dialog)) if hasattr(self, "powder_parameters") else False,
                len(self.powder_wavelength_status.text() or "") if hasattr(self, "powder_wavelength_status") else 0,
                len(self.run_validation_label.text() or "") if hasattr(self, "run_validation_label") else 0,
            )
        # Once this geometry is laid out, re-check the current page at the
        # width it really got (a vertical scrollbar on a short screen makes it
        # narrower than measured above); only ever grows.
        from PySide6.QtCore import QTimer

        QTimer.singleShot(0, self.stack._grow_to_current_page)

    def _persist_settled_content_fit(self):
        """(Addendum 3.16.27 §2) persist the settled content-fit height marker.

        Written deferred (layout polished), so it matches the measurement the
        next open's staleness probe makes. Together with the signature-settle
        refresh in _sync_dialog_height_to_content, the marker always holds
        'the settled content-fit height of the most recent content state' --
        a 'user' geometry saved against that marker stays trusted until the
        real content changes."""
        from shiboken6 import isValid
        if not isValid(getattr(self, "dialog", None)):
            return
        try:
            width = int(self.dialog.width())
            current_fit = max(450, self._content_height_for_width(width)
                               + self._chrome_height_for_width(width) + 16)
            available = self._available_screen_height()
            if available > 0:
                current_fit = min(current_fit, max(1, int(available * self.WIZARD_MAX_SCREEN_FRACTION)))
            self.settings.setValue("wizard/contentFitHeight", int(current_fit))
        except Exception:
            pass

    def _align_config_form_columns(self):
        """(Addendum 3.16.27 §3 / 3.16.28 §1) one shared label-column width
        for the two configuration panels.

        Both the processing form and the powder parameter form use the same
        margins, spacing and label alignment (see their construction), so a
        single minimum width for every label aligns the editor columns of
        both panels into one grid. Measured from settled sizeHints after
        construction (deferred one event-loop turn), applied once; static
        English-only UI text keeps the widths stable afterwards."""
        from PySide6.QtWidgets import QFormLayout
        forms = []
        for name in ("processing_form", "powder_parameters_layout"):
            form = getattr(self, name, None)
            if isinstance(form, QFormLayout):
                forms.append(form)
        labels = []
        for form in forms:
            for row in range(form.count()):
                item = form.itemAt(row, QFormLayout.LabelRole)
                if item is not None and item.widget() is not None:
                    labels.append(item.widget())
        if not labels:
            return
        width = max(label.sizeHint().width() for label in labels)
        for label in labels:
            label.setMinimumWidth(width)

    def _settle_first_open_height(self):
        """(Addendum 3.16.27 §2/§9) one-shot settle for the first open on a
        clean store.

        The construction-time fits measure the page before Qt has polished
        the word-wrapped labels, which overstates the need; the signature
        never changes afterwards, so the ordinary shrink verification never
        runs and the overshoot survives as a dead band. This pass runs two
        event-loop turns after the open, measures the settled page and
        shrinks the overshoot (bounded below by the 450 px floor). Shrink
        only, never in user mode, never when maximized, centre-preserving
        -- it cannot oscillate with the grow paths."""
        from shiboken6 import isValid
        if not isValid(getattr(self, "dialog", None)):
            return
        if not getattr(self, "_geometry_initialized", False):
            return
        if self.dialog.isMaximized():
            return
        if self._dialog_height_mode() == "user":
            return
        width = int(self.dialog.width())
        settled = max(450, self._content_height_for_width(width)
                      + self._chrome_height_for_width(width) + 16)
        available = self._available_screen_height()
        if available > 0:
            settled = min(settled, max(1, int(available * self.WIZARD_MAX_SCREEN_FRACTION)))
        # Only a real overshoot (more than one text row) is corrected; small
        # slack is layout variance, not dead space.
        if settled + 24 >= int(self.dialog.height()):
            return
        from PySide6.QtCore import QPoint
        centre_before = self.dialog.frameGeometry().center()
        self.dialog.resize(width, int(settled))
        shift = centre_before - self.dialog.frameGeometry().center()
        if shift.y() != 0:
            self.dialog.move(self.dialog.pos() + QPoint(0, shift.y()))
        if getattr(self, "_auto_height_memory", None) is not None:
            self._auto_height_memory[self._height_fit_signature()] = int(self.dialog.height())
        from phase_studio.ui_branding import clamp_window_to_available_screen
        clamp_window_to_available_screen(self.dialog)

    def _run_stale_user_height_check(self, probe):
        """(Addendum 3.16.27 §2 / 3.16.28 §10) deferred staleness check for a
        restored cross-session 'user' window height.

        Runs two event-loop turns after the geometry restore, so the page is
        laid out and polished: the content height measured during
        construction overstates the real page (word-wrapped labels are not
        polished yet), which would flag every honest geometry as stale.

        A saved 'user' height is the user's deliberate choice for the content
        it was saved against (persisted content-fit marker). It is restored
        verbatim while that content is unchanged. It is stale -- and demoted
        back to 'auto' with a re-fit to the current content -- only when:

        * the marker drifted from the current settled content-fit height by
          more than WIZARD_CONTENT_FIT_DRIFT_PX (the page changed after the
          save), or the marker is missing entirely (a legacy save from
          before this addendum), AND
        * the restored height exceeds the current content-fit height by more
          than WIZARD_SAVED_HEIGHT_ALLOWANCE_PX (no honest extra headroom).

        A maximized window is never touched. A resize made in THIS session
        after the restore is respected (this probe runs once, immediately
        after the open)."""
        from shiboken6 import isValid
        if not isValid(self.dialog):
            return
        if self.dialog.isMaximized():
            return
        if self._dialog_height_mode() != 'user':
            return
        width = int(self.dialog.width())
        current_fit = max(450, self._content_height_for_width(width)
                           + self._chrome_height_for_width(width) + 16)
        available = self._available_screen_height()
        if available > 0:
            current_fit = min(current_fit, max(1, int(available * self.WIZARD_MAX_SCREEN_FRACTION)))
        restored_height = int(probe.get('height') or self.dialog.height())
        saved_fit = probe.get('saved_fit')
        if saved_fit is not None:
            stale = (abs(current_fit - int(saved_fit)) > self.WIZARD_CONTENT_FIT_DRIFT_PX
                     and restored_height > current_fit + self.WIZARD_SAVED_HEIGHT_ALLOWANCE_PX)
        else:
            stale = restored_height > current_fit + self.WIZARD_SAVED_HEIGHT_ALLOWANCE_PX
        if not stale:
            return
        try:
            self.settings.setValue("wizard/heightMode", "auto")
        except Exception:
            pass
        self._dialog_height_user_chosen = False
        # Re-fit to the settled content, keeping the window centre stable like
        # the other height fits (Astra 3.16.27 §11: no placement jumps).
        from PySide6.QtCore import QPoint
        centre_before = self.dialog.frameGeometry().center()
        self.dialog.resize(width, int(current_fit))
        shift = centre_before - self.dialog.frameGeometry().center()
        if shift.y() != 0:
            self.dialog.move(self.dialog.pos() + QPoint(0, shift.y()))
        from phase_studio.ui_branding import clamp_window_to_available_screen
        clamp_window_to_available_screen(self.dialog)
        # Seed the per-state auto-height memory with the re-fitted height so
        # the routine sync does not fight the correction.
        if getattr(self, "_auto_height_memory", None) is not None:
            self._auto_height_memory[self._height_fit_signature()] = int(self.dialog.height())
        self._last_height_fit_signature = (
            bool(self.powder_group.isVisibleTo(self.dialog)) if hasattr(self, "powder_group") else False,
            bool(self.powder_parameters.isVisibleTo(self.dialog)) if hasattr(self, "powder_parameters") else False,
            len(self.powder_wavelength_status.text() or "") if hasattr(self, "powder_wavelength_status") else 0,
            len(self.run_validation_label.text() or "") if hasattr(self, "run_validation_label") else 0,
        )

    def _hkl_diagnostic_request(self):
        """Snapshot the Wizard inputs, independently of cached Advanced widgets."""
        from phase_studio.app import build_hkl_analysis_request_from_inflip
        if self.inflip_path is None:
            raise ValueError("No incoming Jana2020 .inflip was supplied.")
        reference = self.reference_file.text().strip()
        work_dir = jana_work_directory(self.inflip_path)
        request = build_hkl_analysis_request_from_inflip(
            self.inflip_path, Path(reference).expanduser() if reference else None,
            Path(work_dir) if work_dir else None,
        )
        if hasattr(self, "powder_wavelength_spin"):
            request.powder_wavelength = self.powder_wavelength_spin.value()
        return request

    @staticmethod
    def _diagnostic_request_key(request):
        from phase_studio.hkl_diagnostics import source_identity
        sources = tuple(source_identity(Path(value)) if Path(value).is_file() else value
                        for value in (request.hkl_text, request.jana_text, request.ref_text) if value)
        return request.mode, request.configured_mode, request.powder_wavelength, sources

    def _open_input_diagnostic(self, kind):
        from phase_studio.error_reporting import build_error_report, show_phase_studio_error
        from phase_studio.app import build_hkl_load_result
        from phase_studio.hkl_diagnostics import cached_analysis
        from shiboken6 import isValid
        existing = getattr(self, '_diagnostic_dialog', None)
        if existing is not None and isValid(existing) and existing.isVisible():
            existing.raise_(); existing.activateWindow(); return
        try:
            request = self._hkl_diagnostic_request()
            key = self._diagnostic_request_key(request)
            self.validate_hkl_button.setEnabled(False)
            self.analyze_completeness_button.setEnabled(False)
            self.input_readiness_label.setText('Opening ' + ('View data' if kind == 'view' else 'Analyze data') + '…')
            self.diagnostic_loader.start((kind,key),lambda _metadata:
                (kind,key,request,build_hkl_load_result(request) if kind=='view' else cached_analysis(request)))
        except Exception as error:
            self._input_diagnostic_failed(error)

    def _input_diagnostic_failed(self, error):
        import traceback
        from phase_studio.error_reporting import build_error_report, show_phase_studio_error
        self._refresh_input_summary_and_refit()
        show_phase_studio_error(self.dialog, build_error_report(error, subsystem='HKL',
            operation='Wizard input diagnostics', extra_details=''.join(traceback.format_exception(error))))

    def _input_diagnostic_ready(self, payload):
        from PySide6.QtCore import Qt
        from phase_studio.input_analysis_ui import analyze_data_dialog
        from phase_studio.diagnostic_presenter import DiagnosticPresenter
        from shiboken6 import isValid
        if not isValid(self.dialog) or not self.dialog.isVisible():
            return
        try:
            kind,key,request,result = payload
            self.diagnostic_loader.cancel()  # The same source may be opened again.
            self._refresh_input_summary_and_refit()
            if key != self._diagnostic_request_key(self._hkl_diagnostic_request()):
                return
            if not hasattr(self, '_diagnostic_presenter'):
                self._diagnostic_presenter = DiagnosticPresenter(self.dialog)
            host = self._diagnostic_presenter
            dialog = host._build_hkl_validation_dialog(result) if kind=='view' else analyze_data_dialog(host,result)
            dialog.setParent(self.dialog,dialog.windowFlags())
            dialog.setWindowModality(Qt.WindowModal)
            dialog.setAttribute(Qt.WA_DeleteOnClose)
            dialog._phase_studio_hkl_request = request
            self._diagnostic_dialog = dialog
            dialog.finished.connect(lambda _result:setattr(self,'_diagnostic_dialog',None))
            dialog.open()
        except Exception as error:
            self._input_diagnostic_failed(error)

    def _get_backing_window(self):
        win = self.backing_window_holder.get("win")
        if win is not None:
            return win
        from phase_studio.app import IterativeSuperflipPipelineQtGUI, parse_inflip_settings

        win = IterativeSuperflipPipelineQtGUI()
        if self.inflip_path is not None:
            try:
                parsed = parse_inflip_settings(self.inflip_path)
                handoff_import = build_jana_handoff_import(self.inflip_path, JanaRunOptions(action="edit"), parsed)
                for key, value in handoff_import.values.items():
                    widget = win.inputs.get(key)
                    if widget is not None:
                        win._set_widget_value_from_string(widget, value)
                win._input_mode_user_changed()
                win._sync_input_source_mode_widgets()
            except Exception:
                pass
        self.backing_window_holder["win"] = win
        return win

    def _sync_map_choice(self) -> None:
        # (Addendum 3.16.27 §8) the scientific-validation notice no longer
        # lives in the wizard footer (Result Selection owns it), so only the
        # layout re-fit is needed here.
        self._adjust_dialog_size()

    def _detect_reflection_data_mode(self) -> str:
        """Use the completed, verified HKL load shared with Input summary."""
        result = getattr(self, "hkl_load_result", None)
        if result is not None and getattr(result, "format_verified", False):
            return result.data_mode
        mode = getattr(self, "detected_data_mode_holder", {}).get("mode")
        if not mode:
            return ""
        return mode

    def _observed_filter_threshold(self) -> Optional[float]:
        # The simple workflow does not expose or inherit an advanced filter.
        # A positive threshold requires an explicit Full Configuration choice.
        return 0.0

    def _scientific_input_issue(self):
        from phase_studio.validation_issues import ValidationIssue
        if self.inflip_path is None:
            return None
        state = getattr(self, 'input_readiness', 'Loading')
        if state not in ('Validated', 'Warning'):
            return ValidationIssue('Wait for input validation to finish before running.' if state in ('Loading', 'Parsed') else
                'Input validation failed. Review View data and the input metadata before running.', 'input_readiness')
        if self._current_workflow() == WORKFLOW_SUPERFLIP_ONLY:
            return None  # Native original-input launch does not apply the Phase Studio filter.
        result = self.hkl_load_result
        from phase_studio.app import validate_reflection_filter_policy, REFLECTION_DATA_MODE_AMPLITUDE_DUMMY_SIGMA
        from phase_studio.reflection_readiness import genuine_uncertainties, significance_issue
        try:
            validate_reflection_filter_policy(result.data_mode, self._observed_filter_threshold())
        except ValueError as error:
            return ValidationIssue(str(error), 'significance_fwhm', 'i_over_sigma_min', 'Superflip', True)
        return significance_issue(result.data_mode, self._observed_filter_threshold(),
            genuine_uncertainties(result.data_mode, result.reflections, verified=result.format_verified and result.data_mode != REFLECTION_DATA_MODE_AMPLITUDE_DUMMY_SIGMA))

    def _sync_powder_availability(self) -> None:
        """Sync powder-repartitioning availability from the verified HKL load.

        2.0.8: Map Feedback (missing-reflection completion and intensity
        correction) is no longer part of the Jana workflow at all; only the
        powder branch still drives a visible control. The underlying data
        classification is unchanged.
        """
        from phase_studio.app import (
            format_reflection_data_mode,
            reflection_mode_has_fwhm,
            REFLECTION_DATA_MODE_AMPLITUDE_DUMMY_SIGMA,
        )
        mode = self._detect_reflection_data_mode()
        verified = bool(mode)
        is_powder = verified and reflection_mode_has_fwhm(mode)
        self.feedback_is_powder = is_powder
        self.reflection_type_value.setText("Powder / polycrystalline" if is_powder else "Single crystal" if verified else "Not verified")
        self.reflection_format_value.setText(format_reflection_data_mode(mode) if verified else "Not yet determined")
        from phase_studio.reflection_readiness import genuine_uncertainties
        self.feedback_has_uncertainty = genuine_uncertainties(mode, getattr(self, 'input_reflections', ()), verified=verified and mode != REFLECTION_DATA_MODE_AMPLITUDE_DUMMY_SIGMA)
        # The section is shown only for verified powder input; ambiguous or
        # unverified data never gets a guessed powder path.
        if hasattr(self, "powder_group"):
            self.powder_group.setVisible(is_powder)
            if is_powder:
                # (Addendum 3.16.17 §8) field-level warnings refresh here;
                # there is no separate group-bottom note anymore.
                self._refresh_powder_field_warnings()
        self._adjust_dialog_size()
        # (Addendum 3.16.14) the whole powder section appearing/disappearing
        # with the verified data type re-fits the dialog height, so the
        # single-crystal layout carries no whitespace for hidden powder
        # controls and the powder layout scrolls for nothing.
        self._fit_dialog_height_to_content()

    def _map_feedback_wavelength(self) -> tuple[float, str]:
        from phase_studio.app import resolve_powder_wavelength, resolve_jana_m90_path
        reference = self.reference_file.text().strip()
        return resolve_powder_wavelength(
            self.powder_wavelength_spin.value(), self.inflip_path,
            Path(reference).expanduser() if reference else None,
            jana_m90_path=resolve_jana_m90_path(self.inflip_path),
        )

    def _refresh_powder_field_warnings(self) -> None:
        """(Addendum 3.16.17 §8) ONE inline warning per powder field.

        Consolidates the former triple wavelength messaging (grey helper
        under the field, group-bottom availability note, run-validation
        banner) into a single message at the Wavelength field. Map
        contribution 0 % (scientific no-op) and round applicability each get
        their own single inline warning at the relevant control. Run gating
        is unchanged: _check_run_validity still enforces all three through
        _powder_field_issue.
        """
        if not hasattr(self, "powder_wavelength_spin"):
            return
        active = (self.powder_enabled_checkbox.isChecked()
                  and self.powder_enabled_checkbox.isEnabled())
        # --- Wavelength: shown only when the user must act (3.16.25 §5) ---
        # The auto-resolved value and its source are NOT displayed in the
        # regular UI anymore; they stay available for diagnostics via
        # self._auto_wavelength_diagnostic. Only a genuinely missing
        # wavelength (a run blocker) is surfaced at the field.
        self._auto_wavelength_diagnostic = None
        if not active:
            self.powder_wavelength_status.setVisible(False)
        elif self.powder_wavelength_spin.value() == 0:
            wavelength, source = self._map_feedback_wavelength()
            if wavelength > 0:
                # Resolved automatically: keep the value and source for
                # diagnostics only; the row (and its reserved space) stays
                # hidden.
                self._auto_wavelength_diagnostic = (wavelength, source)
                self.powder_wavelength_status.setVisible(False)
            else:
                self.powder_wavelength_status.setText(
                    "No wavelength found in the project (.m90 / .inflip / reference) \u2014 "
                    "repartitioning cannot run. Add the wavelength to the project "
                    "file or disable repartitioning.")
                self.powder_wavelength_status.setStyleSheet("color:#9c5d10;")
                self.powder_wavelength_status.setToolTip("No wavelength source verified")
                self.powder_wavelength_status.setVisible(True)
        else:
            self.powder_wavelength_status.setVisible(False)
        # --- Map contribution 0 %: no-op, stated at the field ---
        if active and self.powder_mix_spin.value() <= 0.0:
            # (Addendum 3.16.25 §4, Astra consultation) the approved short
            # form; the actionable guidance stays with the run-validation
            # banner which owns the decision context.
            self.powder_mix_status.setText(
                "0 % keeps the input intensity ratios \u2014 no redistribution "
                "is applied.")
            self.powder_mix_status.setVisible(True)
        else:
            self.powder_mix_status.setVisible(False)
        # --- Round applicability: at the Start-after-round field ---
        reason = self._powder_unavailable_reason()
        if reason and reason.startswith("Disabled: no wavelength"):
            reason = ""  # already shown at the Wavelength field
        self.powder_availability_note.setText(reason or "")
        self.powder_availability_note.setVisible(bool(reason))
        # (3.16.17-B) warnings can land after the visibility-driven height
        # fit; re-fit now that their text is final. The signature includes
        # the warning lengths, so this is a no-op when nothing changed and
        # the window geometry stays stable for pure text changes elsewhere.
        self._fit_dialog_height_to_content()

    def _powder_unavailable_reason(self) -> Optional[str]:
        """Why powder repartitioning cannot currently run, for verified powder input.

        Empty string means it is available. Explanations are specific, never
        a silent disable.
        """
        if not getattr(self, "feedback_is_powder", False):
            return ("Not available: repartitioning applies to verified powder "
                    "diffraction input only.")
        if max(1, self.cycles.value()) <= 1:
            # (Addendum 3.16.25 §3) one short sentence, high contrast; the
            # mechanism explanation lives in the section tooltip.
            return "Requires at least two rounds."
        if self.powder_enabled_checkbox.isChecked():
            import math
            wavelength, _source = self._map_feedback_wavelength()
            if wavelength <= 0 or not math.isfinite(wavelength):
                return ("Disabled: no wavelength was detected from the project's .m90/.inflip/reference. "
                        "Enter a positive measured wavelength (Å).")
        return ""

    def _check_run_validity(self) -> Optional[str]:
        issue = self._scientific_input_issue()
        if issue:
            return str(issue)
        if getattr(self, "model_policy_error", ""):
            return str(self.model_policy_error)
        if not getattr(self, "model_cache", {}).get("loaded", False):
            # (Addendum 3.16.14) "live" removed: the offline/controlled
            # catalogue also satisfies this wait, and the message must not
            # assert a transport the loader has not verified.
            return "Wait for the SharpED model catalogue, or use Refresh models to retry."
        if not self.model.currentText().strip():
            return "Select an available SharpED model before running."
        if (
            getattr(self, "feedback_is_powder", False)
            and self.powder_group.isVisibleTo(self.powder_group.window())
            and self.powder_enabled_checkbox.isChecked()
            and (getattr(self, "hkl_load_result", None) is None
                 or not getattr(self.hkl_load_result, "format_verified", False))
        ):
            return "Powder repartitioning is unavailable until the incoming HKL column format has been verified."
        # (Addendum 3.16.17 §8) powder field issues (round applicability,
        # wavelength, map-contribution no-op) live in _powder_field_issue so
        # the field warnings and the run gate share ONE authoritative source
        # of truth; the run-validation banner suppresses them because the
        # relevant field already shows the message inline.
        issue = self._powder_field_issue()
        if issue:
            return issue
        return None

    def _powder_field_issue(self) -> Optional[str]:
        """The powder configuration issue currently shown inline at its field.

        Empty means powder configuration is runnable. Returned by
        _check_run_validity for run gating; _refresh_run_validation_message
        suppresses the banner for these because the field already shows
        them (Addendum 3.16.17 §8)."""
        if not (
            getattr(self, "feedback_is_powder", False)
            and self.powder_group.isVisibleTo(self.powder_group.window())
            and self.powder_enabled_checkbox.isChecked()
        ):
            return None
        total_cycles = max(1, self.cycles.value())
        if total_cycles <= 1:
            return None  # the Enabled toggle is force-disabled at one round
        if self.powder_start_cycle_spin.value() >= total_cycles:
            return "A subsequent round is required for powder repartitioning."
        wavelength, _source = self._map_feedback_wavelength()
        import math
        if wavelength <= 0 or not math.isfinite(wavelength):
            # (User directive 2026-12-21) the wavelength input is hidden from
            # the wizard; when nothing can be resolved the fix lives in the
            # project files, not in this dialog.
            return ("No wavelength found in the project (.m90 / .inflip / reference) for "
                    "powder repartitioning. Add the wavelength to the project file or "
                    "disable repartitioning.")
        # 2.0.8 (Addendum 3.15.12 P0.3): zero map-ratio mixing means measured
        # intensities only -- repartitioning would be a scientific no-op and
        # must never run (nor be reported) as applied repartitioning. Block
        # with an actionable message; the user can raise the mixing ratio or
        # explicitly disable the mechanism.
        if self.powder_mix_spin.value() <= 0.0:
            return ("Map contribution is 0 % (input intensity ratios only): powder "
                    "intensity repartitioning would be a no-op. Enter a positive map "
                    "contribution (0 % < contribution ≤ 100 %), or explicitly disable "
                    "powder intensity repartitioning.")
        return None

    def _set_model_status(self, text: str, tooltip: str | None = None) -> None:
        """(Addendum 3.16.25 §2) the single writer for the catalogue line.

        A clean live catalogue is not decision-relevant, so after a
        successful load the permanent 'N models · Live server catalogue'
        line is hidden together with its reserved row. Loading, refresh and
        error states stay visible, and every message routed through here
        re-shows the line.
        """
        model_status = getattr(self, "model_status", None)
        refresh_row = getattr(self, "refresh_row", None)
        if model_status is None or refresh_row is None:
            return
        model_status.setText(text)
        if tooltip is not None:
            model_status.setToolTip(tooltip)
        elif not text:
            model_status.setToolTip('')
        model_status.setVisible(bool(text))
        refresh_row.setVisible(bool(text))

    def _refresh_input_metadata_line(self) -> None:
        """(Addendum 3.16.25 §2) ONE compact input line: file + verified format.

        The project filename and its verified diffraction format share the
        single inflip_info line ("Zn.inflip · Powder diffraction · h k l ·
        I · FWHM"); the separate metadata row is gone. The format is stated
        only when verified -- an unverified format is never presented as
        verified. The full path and the full metadata stay in the tooltip.
        """
        if not hasattr(self, "inflip_info"):
            return
        from PySide6.QtCore import Qt
        inflip = getattr(self, "inflip_path", None)
        file_name = inflip.name if isinstance(inflip, Path) else ""
        result = getattr(self, "hkl_load_result", None)
        if result is not None and getattr(result, "format_verified", False):
            try:
                from phase_studio.app import format_reflection_data_mode
                data_type = format_reflection_data_mode(getattr(result, "data_mode", "") or "")
            except Exception:
                data_type = "verified diffraction data"
            # (Addendum 3.16.25 §2) the honest data-family qualifier; the
            # column layout alone does not say whether the job is a powder
            # or a single-crystal measurement.
            family = ("Powder diffraction" if getattr(self, "feedback_is_powder", False)
                      else "Single crystal")
            parts = [file_name, family, data_type or "verified diffraction data"]
        elif result is not None:
            parts = [file_name, "Input format not verified"]
        elif file_name:
            parts = [file_name, "Verifying diffraction data…"]
        else:
            parts = ["No .inflip argument was detected."]
        text = " · ".join(part for part in parts if part)
        self.inflip_info.full_text = text
        self.inflip_info.setText(self.inflip_info.fontMetrics().elidedText(
            text, Qt.ElideMiddle, max(self.inflip_info.width(), 1)))
        self.inflip_info.setAccessibleName(text)
        self.inflip_info.setToolTip((str(inflip) + "\n\n" if inflip else "") + text)

    def _run_readiness(self):
        """(Addendum 3.16.20 §4) THE single authoritative readiness state.

        One source for the readiness banner, the Run phasing button state and
        the click-time gate (attempt_run keeps using _check_run_validity,
        which walks the same conditions in the same order and returns the
        specific message). This maps those conditions to the five
        user-facing states; an invalid configuration can NEVER show a green
        Ready banner -- the 3.16.17 §8 field-message suppression did
        exactly that while the button stayed disabled.

        Returns (state, message, run_enabled) with state in
        {'ready', 'checking', 'signin', 'incomplete', 'invalid'}.
        """
        issue = self._scientific_input_issue()
        if issue:
            state = getattr(issue, 'state', None)
            if state in ('Loading', 'Parsed'):
                return ('incomplete', 'Configuration incomplete — waiting for input verification.', False)
            return ('incomplete', 'Configuration incomplete — review the input metadata before running.', False)
        if getattr(self, 'model_policy_error', ''):
            return ('incomplete', 'Configuration incomplete — resolve the SharpED model selection.', False)
        if not getattr(self, 'model_cache', {}).get('loaded', False):
            return ('checking', 'Checking model availability…', False)
        if not self.model.currentText().strip():
            return ('incomplete', 'Configuration incomplete — select a SharpED model.', False)
        if (
            getattr(self, 'feedback_is_powder', False)
            and self.powder_group.isVisibleTo(self.powder_group.window())
            and self.powder_enabled_checkbox.isChecked()
            and (getattr(self, 'hkl_load_result', None) is None
                 or not getattr(self.hkl_load_result, 'format_verified', False))
        ):
            return ('incomplete', 'Configuration incomplete — waiting for reflection column verification.', False)
        field_issue = self._powder_field_issue()
        if field_issue:
            # The powder field shows the specific message inline; the banner
            # states the state, never a green Ready (P0, user testing
            # 2026-12-20: Map contribution 0.0 % + warning + green Ready).
            return ('invalid', 'Invalid repartitioning parameters — see the highlighted powder field.', False)
        if self._current_workflow() != WORKFLOW_SUPERFLIP_ONLY and not (
            self.api_token.text().strip() or os.environ.get('SHARPED_API_TOKEN', '').strip()
        ):
            # Sign-in stays actionable: Run remains enabled and opens the
            # preflight remediation (sign-in dialog) on click.
            # (Addendum 3.16.25 §6) the key/server detail is gone from the
            # banner; the primary button names the action.
            return ('signin', 'Sign in to continue.', True)
        return ('ready', 'Ready for phasing.', True)

    def _refresh_run_validation_message(self) -> None:
        # (Addendum 3.16.20 §4) one authoritative state machine drives the
        # banner AND the primary button; the click-time gate
        # (_check_run_validity in attempt_run) walks the same conditions.
        state, message, run_enabled = self._run_readiness()
        primary = getattr(self, 'primary_button', None)
        # (Addendum 3.16.25 §6) the signed-out state needs no banner text:
        # the account row already states it ("Not signed in") and the
        # primary button names the action ("Sign in to run…"). Errors,
        # checks and the ready confirmation keep the banner slot.
        if state == 'signin':
            self.run_validation_label.setText('')
            self.run_validation_label.setVisible(False)
        else:
            self.run_validation_label.setText(message)
            self.run_validation_label.setVisible(True)
        if state == 'ready':
            self.run_validation_label.setStyleSheet('color:#2e7d32;')
        elif state == 'checking':
            self.run_validation_label.setStyleSheet('color:#5c6f8f;')
        else:
            self.run_validation_label.setStyleSheet('color:#9c5d10;')
        if primary is not None:
            primary.setEnabled(run_enabled)
            if state == 'signin':
                # (Addendum 3.16.23 §2, Astra batch 1) the primary action must
                # name the same next step as the blocking state. Remember the
                # workflow-appropriate label (page-2 construction text, e.g.
                # "Run phasing") and restore it once the blocker clears; do
                # NOT re-run _sync_primary_button_for_page1 here -- that
                # method is only valid on the retired input page.
                if getattr(self, '_pre_signin_primary_label', None) is None:
                    self._pre_signin_primary_label = primary.text()
                primary.setText('Sign in to run…')
                primary.setToolTip('Opens the SharpED sign-in.')
            else:
                prior = getattr(self, '_pre_signin_primary_label', None)
                if prior is not None:
                    primary.setText(prior)
                    self._pre_signin_primary_label = None
                primary.setToolTip('' if run_enabled else message)

    def _current_workflow(self) -> str:
        return self.workflow_state["key"]

    def _apply_workflow_cycle_default(self, key: str) -> None:
        # The recommended workflow is the established ordinary multi-cycle
        # Superflip -> EDMA -> SharpED -> EDMA loop. Five cycles are the
        # recommended balance between solution quality and calculation time.
        configurable = key in (WORKFLOW_SUPERFLIP_SHARPED, WORKFLOW_PHASE_RECYCLING)
        self.cycles.setEnabled(configurable)
        recompute_default = not (self.cycles_user_edited["value"] and configurable)
        self.cycles.blockSignals(True)
        try:
            # A single cycle never feeds a map back into a next cycle, so it
            # isn't actually "recycling" -- the spinbox's own minimum (not
            # just its default value) is raised to 2 for this workflow so the
            # control itself can't be turned down to a non-recycling value.
            self.cycles.setMinimum(1)
            if recompute_default:
                if configurable:
                    self.cycles.setValue(max(int(self.settings.value("cycles", 5)) or 5, 1))
                else:
                    self.cycles.setValue(1)
        finally:
            self.cycles.blockSignals(False)

    def _sync_primary_button_for_page1(self) -> None:
        # Selecting a workflow card never runs or navigates by itself; the
        # bottom-right button is the one clear place that either advances to the
        # workflow's extra settings or, for Superflip only, runs it directly.
        if self._current_workflow() == WORKFLOW_SUPERFLIP_ONLY:
            self.primary_button.setText("Run phasing")
            self.primary_button.setToolTip(
                "Execute the Jana2020 Superflip job through the Phase Studio cycle wrapper."
            )
        elif self._current_workflow() == WORKFLOW_AUTOSOLVE:
            self.primary_button.setText("Start Autosolve")
            self.primary_button.setToolTip("Start the guided SharpED Autosolve workflow.")
        else:
            self.primary_button.setText("Next ›")
            self.primary_button.setToolTip("Continue to the SharpED and cycle settings.")

    def _workflow_changed(self) -> None:
        key = self._current_workflow()
        # (Addendum 3.16.17 §6) the workflow breadcrumb was removed; nothing
        # workflow-dependent remains visible on this page beyond the panel.
        cycles_visible = key in (WORKFLOW_SUPERFLIP_SHARPED, WORKFLOW_PHASE_RECYCLING)
        self.cycles.setVisible(cycles_visible)
        if self.cycles_label is not None:
            self.cycles_label.setVisible(cycles_visible)
        # Autosolve and Superflip only do not visit the configurable ordinary
        # workflow pages.
        if key in (WORKFLOW_SUPERFLIP_SHARPED, WORKFLOW_PHASE_RECYCLING):
            self._apply_workflow_cycle_default(key)
            self.map_group.setTitle(
                "Map used for phase recycling and Jana2020 handoff"
                if key == WORKFLOW_PHASE_RECYCLING
                else "Map used for Jana2020 handoff"
            )
            # The raw-vs-SharpED map choice is only meaningful for Phase
            # recycling; "Superflip + SharpED" always uses the SharpED map
            # (see effective_next_cycle_mode()), so offering it as a live
            # choice there would be misleading. Force the radio to match
            # before hiding it, so it reflects the truth if ever shown again.
            self.map_group.setVisible(False)
            if key == WORKFLOW_SUPERFLIP_SHARPED:
                self.sharped_map_radio.setChecked(True)
                self._sync_map_choice()
            self._adjust_dialog_size()
        self.cross_validation_group.setVisible(key == WORKFLOW_PHASE_RECYCLING)
        if self.stack.currentWidget() is self.page1:
            self._sync_primary_button_for_page1()

    def __init__(self, args: Sequence[str], inflip_path: Optional[Path]) -> None:
        self.inflip_path = inflip_path
        qt = _qt_imports()
        self.qt = qt
        QApplication = qt["QApplication"]
        QButtonGroup = qt["QButtonGroup"]
        QComboBox = qt["QComboBox"]
        QDialog = qt["QDialog"]
        QDoubleSpinBox = qt["QDoubleSpinBox"]
        QFileDialog = qt["QFileDialog"]
        QFormLayout = qt["QFormLayout"]
        QFrame = qt["QFrame"]
        QGroupBox = qt["QGroupBox"]
        QHBoxLayout = qt["QHBoxLayout"]
        QLabel = qt["QLabel"]
        QLineEdit = qt["QLineEdit"]
        QPushButton = qt["QPushButton"]
        QCheckBox = qt["QCheckBox"]
        QRadioButton = qt["QRadioButton"]
        QScrollArea = qt["QScrollArea"]
        QSettings = qt["QSettings"]
        QSizePolicy = qt["QSizePolicy"]
        QSpinBox = qt["QSpinBox"]
        QStackedWidget = qt["QStackedWidget"]
        QStyle = qt["QStyle"]
        QTimer = qt["QTimer"]
        QToolButton = qt["QToolButton"]
        Qt = qt["Qt"]
        QVBoxLayout = qt["QVBoxLayout"]
        QWidget = qt["QWidget"]

        app = QApplication.instance() or QApplication([sys.argv[0], *args])
        # Same application icon as the main window, via the same helper: the
        # Wizard is Phase Studio, not a separate tool, and without this its
        # title bar, taskbar entry and Alt+Tab card all show the generic Qt
        # icon. Set on the application, so every Wizard page and dialog
        # inherits it.
        try:
            from phase_studio.app import apply_phase_studio_app_icon

            apply_phase_studio_app_icon(app)
        except Exception:
            pass
        apply_phase_studio_style(app)
        # Load after PySide6/style setup, same ordering as the other phase_studio.app
        # imports in this module: shares the exact header/banner widgets the main
        # window uses, so the Wizard reads as the same application, not a generic
        # Qt dialog.
        from phase_studio.app import (
            apply_safe_dialog_geometry,
            create_phase_studio_brand_header,
            create_phase_studio_context_banner,
            format_reflection_data_mode,
            reflection_mode_has_fwhm,
            resolve_powder_wavelength,
        )

        self.settings = _wizard_settings_store()
        # SharpED connection credentials (server URL, API token) are shared with the
        # full Phase Studio application's own QSettings store, not kept as a second,
        # independent copy here -- otherwise whichever one launched last silently
        # overwrites the other's token the next time either app saves its settings.
        self.shared_settings = QSettings("PhaseStudio", "PhaseStudio")


        # 2.0.8: the Jana Wizard runs exactly one workflow -- Superflip +
        # SharpED. The saved workflow key is deliberately NOT restored: a
        # stale key from an earlier version must not re-introduce entry
        # points that the simplified Wizard no longer offers.
        self.workflow_state = {"key": WORKFLOW_SUPERFLIP_SHARPED}

        from phase_studio.ui_branding import jana_launch_parent_rect
        self.jana_parent_rect=jana_launch_parent_rect()
        self.dialog = QDialog()
        self.dialog.setWindowTitle(f"Phase Studio {display_version()} for Jana2020")
        self.dialog.setMinimumWidth(min(640, max(1, int(self._available_screen_width() * self.WIZARD_MAX_SCREEN_FRACTION))))

        # footer is only constructed later (after page1/page2), but
        # adjust_dialog_size() is also invoked by callbacks wired up during page2
        # construction, before it exists -- this mutable holder (same pattern as
        # backing_window_holder below) lets adjust_dialog_size() reference
        # whatever footer currently exists (or none yet) without a NameError; the
        # final go_to_page1() call after construction recomputes the size once
        # footer is available, so an early, footer-less estimate here is harmless.
        self.chrome_holder: dict = {"footer": None}


        self.outer_root = QVBoxLayout(self.dialog)
        self.outer_root.setContentsMargins(0, 0, 0, 0)
        self.outer_root.setSpacing(0)

        self.brand_header = create_phase_studio_brand_header()
        self.brand_header.layout().setContentsMargins(12, 5, 12, 5)
        for label in self.brand_header.findChildren(QLabel):
            if label.objectName() == "versionBadge":
                label.setStyleSheet("color: #7183a6; background: transparent; font-size: 8pt; padding: 2px 4px;")
        self.outer_root.addWidget(self.brand_header)

        self.context_banner = create_phase_studio_context_banner(
            "JANA2020 WORKFLOW", "Review the incoming crystallographic data and choose a workflow"
        )
        self.context_title_label = self.context_banner.findChild(QLabel, "dashboardTitle")
        self.context_subtitle_label = self.context_banner.findChild(QLabel, "dashboardSubtitle")
        self.outer_root.addWidget(self.context_banner)

        # Only this central area scrolls (spec: "WIZARD WINDOW SIZING" section 5) --
        # the branded header/banner above and the action footer added at the very
        # end of this function (via outer_root, not `root`) always stay fixed and
        # visible, however tall an expanded page's content gets.
        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("wizardScrollArea")
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.content = QWidget()
        self.content_layout = QVBoxLayout(self.content)
        self._set_compact_body_margins()
        self.content_layout.setSpacing(10)
        self.scroll_area.setWidget(self.content)
        self.outer_root.addWidget(self.scroll_area, 1)
        self.root = self.content_layout

        class _InputIdentification(QLabel):
            def __init__(self, text: str) -> None:
                super().__init__(text)
                self.full_text = text
                self.setAccessibleName(text)
                self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

            def minimumSizeHint(self):  # noqa: N802 - Qt override
                # The input filename is one unbreakable token; without this
                # it pins the wizard's minimum width (Addendum 3.16.15 §4A).
                from PySide6.QtCore import QSize
                return QSize(0, 0)

            def resizeEvent(self, event) -> None:
                self.setText(self.fontMetrics().elidedText(self.full_text, Qt.ElideMiddle, self.width()))
                super().resizeEvent(event)

        # (Addendum 3.16.25 §2) ONE compact input line: the file name alone;
        # _refresh_input_metadata_line appends the verified format parts
        # ("Zn.inflip · Powder diffraction · h k l · I · FWHM").
        self.inflip_info = _InputIdentification(
            inflip_path.name if inflip_path else "No .inflip argument was detected."
        )
        self.inflip_info.setToolTip(str(inflip_path) if inflip_path else "")
        self.root.addWidget(self.inflip_info)

        # QStackedLayout reports the tallest page it holds for BOTH sizeHint()
        # and heightForWidth(), whichever page is showing. Inside a
        # widgetResizable QScrollArea that made the scrolled widget permanently
        # as tall as the Map feedback page, so every page -- including the short
        # workflow page -- displayed a vertical scrollbar it did not need, and
        # short pages sat in a tall window with a large blank band.
        #
        # Reporting the CURRENT page's requirement instead is what actually
        # makes the content fit: nothing is clipped and nothing is hidden, the
        # scroll area simply stops being told the page overflows. Scrolling
        # still engages normally when a page genuinely is taller than the
        # viewport (the policy stays ScrollBarAsNeeded).
        class _CurrentPageStack(QStackedWidget):
            def sizeHint(self):  # noqa: N802 - Qt override
                page = self.currentWidget()
                return page.sizeHint() if page is not None else super().sizeHint()

            def minimumSizeHint(self):  # noqa: N802 - Qt override
                page = self.currentWidget()
                return page.minimumSizeHint() if page is not None else super().minimumSizeHint()

            def hasHeightForWidth(self):  # noqa: N802 - Qt override
                page = self.currentWidget()
                return page.hasHeightForWidth() if page is not None else super().hasHeightForWidth()

            def heightForWidth(self, width):  # noqa: N802 - Qt override
                page = self.currentWidget()
                if page is not None and page.hasHeightForWidth():
                    return page.heightForWidth(width)
                return super().heightForWidth(width)

            def resizeEvent(self, event):  # noqa: N802 - Qt override
                super().resizeEvent(event)
                # The pinned height is measured at the dialog's content width.
                # When the window is capped to a short screen, the body
                # scrolls and the vertical scrollbar narrows this stack, so
                # word-wrapped text (e.g. the Autosolve warning at 150%) needs
                # another line. Re-check at the real width; only ever grow.
                if event.size().width() != event.oldSize().width():
                    QTimer.singleShot(0, self._grow_to_current_page)

            def _grow_to_current_page(self):
                try:
                    page = self.currentWidget()
                except RuntimeError:
                    return  # the Wizard closed before this deferred check ran
                if page is None or not page.hasHeightForWidth() or self.width() <= 1:
                    return
                needed = int(page.heightForWidth(self.width()))
                if needed > self.height():
                    self.setFixedHeight(needed)

        self.stack = _CurrentPageStack()
        # Re-ask the layout for a size whenever the visible page changes.
        self.stack.currentChanged.connect(lambda _index=0: self.stack.updateGeometry())
        self.root.addWidget(self.stack, 1)
        # The pinned stack cannot absorb surplus height. Keep the incoming
        # filename and scientific forms at their natural height, with unused
        # window space below the content instead of between these blocks.
        self.root.addStretch(1)

        # 2.0.8: the former first Wizard page (Input summary / Reference and
        # initial model / workflow tiles) is gone from the flow. Its
        # scientific machinery -- HKL validation worker, input readiness,
        # .inflip keyword import for the reference/model file paths -- is
        # preserved here on a never-shown container, so the Wizard can
        # validate input and auto-import parameters without asking the user
        # to confirm them first.
        self.detected_data_mode_holder: dict = {"mode": None}
        self.hkl_load_result = None
        self._build_input_context()
        self._build_page2()

    # ----- Hidden input context (2.0.8): scientific input validation and
    # .inflip model/reference handling, formerly page 1. Widgets live on an
    # unshown parent; the HKL load starts automatically (deferred), exactly
    # as it did when this was a visible page. -----
    def _build_input_context(self) -> None:
        # One authoritative source for every model/reference file filter, shared
        # with the main window (see phase_studio.app) so no selector carries its
        # own extension list.
        from phase_studio.app import (
            supported_model_filters,
            supported_wrapper_reference_filters,
        )
        # Icons come ONLY from Phase Studio's established icon inventory
        # (ui_branding.ESTABLISHED_ICON_INVENTORY); actions with no
        # established icon stay text-only rather than adding a new family.
        from phase_studio.ui_branding import apply_established_icon

        qt = self.qt
        QFileDialog = qt["QFileDialog"]
        QFormLayout = qt["QFormLayout"]
        QFrame = qt["QFrame"]
        QGroupBox = qt["QGroupBox"]
        QHBoxLayout = qt["QHBoxLayout"]
        QLabel = qt["QLabel"]
        QLineEdit = qt["QLineEdit"]
        QPushButton = qt["QPushButton"]
        Qt = qt["Qt"]
        QTimer = qt["QTimer"]
        QVBoxLayout = qt["QVBoxLayout"]
        QWidget = qt["QWidget"]
        from phase_studio.app import format_reflection_data_mode

        self.page1 = QWidget()
        self.page1_layout = QVBoxLayout(self.page1)
        self.page1_layout.setContentsMargins(0, 0, 0, 0)
        self.page1_layout.setSpacing(4)

        # A hidden, never-shown full Phase Studio window used purely as a dialog
        # factory: it reuses the exact same HKL parsing/validation/completeness
        # implementation (and diagnostic dialog styling) as the main application,
        # seeded from THIS incoming .inflip via the same hand-off mechanism used
        # for "Open full Phase Studio" / "Phase recycling" -- not from whatever a
        # previous, unrelated Phase Studio session had saved. Built lazily so the
        # wizard's first page still appears immediately.
        self.backing_window_holder: dict = {"win": None}


        def build_page1_section(title: str, helper_text: str = "") -> tuple:
            # A plain QGroupBox's title/border/padding chrome (shared app-wide via
            # ui_style.py, so not something this single-page pass may change)
            # costs roughly 35-40px of pure vertical overhead per section on top
            # of its actual content -- with three stacked sections on this page,
            # that alone can be the difference between fitting on screen at
            # 150% Windows scaling and needing a scrollbar. Using the same
            # lightweight sectionLabel-plus-rule heading for all three of this
            # page's sections (Input summary / Reference and initial model /
            # Workflow) instead keeps them visually distinct and on-brand while
            # recovering that space; this only affects page1 of the Wizard, not
            # QGroupBox elsewhere in the app.
            section = QWidget()
            section_layout = QVBoxLayout(section)
            section_layout.setContentsMargins(0, 0, 0, 0)
            section_layout.setSpacing(2)
            heading_row = QHBoxLayout()
            heading_row.setSpacing(8)
            heading_label = QLabel(title.upper())
            heading_label.setObjectName("sectionLabel")
            heading_row.addWidget(heading_label)
            heading_row.addStretch(1)
            if helper_text:
                helper_label = QLabel(helper_text)
                helper_label.setStyleSheet("color: #7183a6; font-style: italic;")
                heading_row.addWidget(helper_label)
            section_layout.addLayout(heading_row)
            separator = QFrame()
            separator.setFixedHeight(2)
            separator.setFrameShape(QFrame.NoFrame)
            separator.setStyleSheet("background-color: #2264b8;")
            section_layout.addWidget(separator)
            body = QWidget()
            body_layout = QVBoxLayout(body)
            body_layout.setContentsMargins(0, 2, 0, 0)
            body_layout.setSpacing(3)
            section_layout.addWidget(body)
            return section, body_layout

        # Compact single-row-per-field summary with the diagnostic actions
        # (View data / Analyze data) as a small button column on the
        # right rather than a third row underneath the metadata -- keeps the
        # whole section short enough that it, the Reference/model section and
        # all three Workflow cards fit on the first page without scrolling.
        self.input_summary_section, self.input_summary_body = build_page1_section("Input summary")
        self.input_summary_outer = QHBoxLayout()
        self.input_summary_outer.setSpacing(14)
        self.input_summary_body.addLayout(self.input_summary_outer)

        wizard = self

        class _SummaryFields(QWidget):
            def resizeEvent(self, event):
                super().resizeEvent(event)
                from PySide6.QtGui import QTextDocument
                def form_width(form):
                    width=0
                    for row in range(form.rowCount()):
                        label=form.itemAt(row,QFormLayout.LabelRole).widget()
                        value=form.itemAt(row,QFormLayout.FieldRole).widget()
                        document=QTextDocument()
                        document.setDocumentMargin(0)
                        document.setDefaultFont(value.font())
                        if '</' in value.text():document.setHtml(value.text())
                        else:document.setPlainText(value.text())
                        document.setTextWidth(-1)
                        width=max(width,label.sizeHint().width()+form.horizontalSpacing()+int(document.idealWidth()+1))
                    return width
                fields_width=sum(form_width(form) for form in (wizard.input_summary_layout,wizard.input_summary_right_layout))+wizard.input_summary_columns.spacing()
                required=fields_width
                available=wizard.input_summary_section.contentsRect().width()
                wizard.summary_wide_minimum_width=required
                narrow = event.size().width() < fields_width
                wizard.input_summary_columns.setDirection(
                    QHBoxLayout.TopToBottom if narrow else QHBoxLayout.LeftToRight
                )

        self.input_summary_fields = _SummaryFields()
        self.input_summary_columns = QHBoxLayout(self.input_summary_fields)
        self.input_summary_columns.setContentsMargins(0, 0, 0, 0)
        self.input_summary_columns.setSpacing(12)
        left_summary = QWidget()
        right_summary = QWidget()
        self.input_summary_layout = QFormLayout(left_summary)
        self.input_summary_right_layout = QFormLayout(right_summary)
        for summary_layout in (self.input_summary_layout, self.input_summary_right_layout):
            summary_layout.setContentsMargins(0, 0, 0, 0)
            summary_layout.setVerticalSpacing(2)
            summary_layout.setHorizontalSpacing(10)
            summary_layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            summary_layout.setLabelAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.reflections_value = QLabel("Not available")
        self.format_value = QLabel("Not available")
        self.data_type_value = QLabel("Not available / unverified")
        self.cell_value = QLabel("Not available")
        self.spacegroup_value = QLabel("Not available")
        self.composition_value = QLabel("Not available")
        for summary_label in (self.reflections_value, self.format_value, self.cell_value, self.spacegroup_value, self.composition_value):
            summary_label.setWordWrap(True)
        self.reflections_value.setWordWrap(True)
        self.input_summary_layout.addRow("Reflections", self.reflections_value)
        self.input_summary_layout.addRow("Data type", self.data_type_value)
        self.input_summary_layout.addRow("Format", self.format_value)
        self.input_summary_right_layout.addRow("Cell", self.cell_value)
        self.input_summary_right_layout.addRow("Space group", self.spacegroup_value)
        for title, summary, stretch in (("Reflection data", left_summary, 1), ("Crystal data", right_summary, 1)):
            group = QWidget()
            group_layout = QVBoxLayout(group)
            group_layout.setContentsMargins(0, 0, 0, 0)
            group_layout.setSpacing(3)
            heading = QLabel(title)
            heading.setStyleSheet("color: #33456e; font-weight: 600;")
            group_layout.addWidget(heading)
            group_layout.addWidget(summary)
            group_layout.addStretch(1)
            self.input_summary_columns.addWidget(group, stretch)
        self.input_summary_outer.addWidget(self.input_summary_fields, 1)

        self.hkl_buttons_column = QHBoxLayout()
        self.hkl_buttons_column.setSpacing(8)
        analysis_label = QLabel("Input analysis")
        analysis_label.setStyleSheet("color:#33456e; font-weight:600;")
        self.hkl_buttons_column.addWidget(analysis_label)
        self.validate_hkl_button = QPushButton("View data")
        self.analyze_completeness_button = QPushButton("Analyze data")
        self.hkl_buttons_column.addWidget(self.validate_hkl_button)
        self.hkl_buttons_column.addWidget(self.analyze_completeness_button)
        self.hkl_buttons_column.addStretch(1)
        analysis_button_width = max(self.validate_hkl_button.sizeHint().width(), self.analyze_completeness_button.sizeHint().width()) + 12
        for button in (self.validate_hkl_button, self.analyze_completeness_button):
            button.setFixedWidth(analysis_button_width)
            button.setAccessibleName(button.text())
            button.setMinimumHeight(36)
            button.setStyleSheet(
                "QPushButton { background:#ffffff; color:#001170; border:1px solid #8fa9cc; padding:5px 12px; }"
                "QPushButton:hover { background:#edf3fa; border-color:#527dab; }"
                "QPushButton:focus { background:#f5f9ff; border:2px solid #2264b8; padding:4px 11px; }"
                "QPushButton:pressed { background:#dceaf8; border-color:#2264b8; }"
            )
            button.ensurePolished()
        diagnostic_width = max(button.sizeHint().width() for button in (
            self.validate_hkl_button, self.analyze_completeness_button
        ))
        for button in (self.validate_hkl_button, self.analyze_completeness_button):
            button.setMinimumWidth(diagnostic_width)
        self.input_summary_body.addLayout(self.hkl_buttons_column)
        self.input_summary_right_layout.addRow("Composition", self.composition_value)
        self.page1_layout.addWidget(self.input_summary_section)

        self.input_readiness = 'Unavailable'
        self.input_readiness_label = QLabel('Input readiness: not checked')
        self.input_readiness_label.setWordWrap(True)
        self.input_summary_body.addWidget(self.input_readiness_label)

        def set_readiness(state, detail):
            self.input_readiness = state
            self.input_readiness_label.setText(state + ' · ' + detail)
            self.input_readiness_label.setToolTip('Parsing, metadata verification and workflow readiness are distinct. Scientific settings are checked before Run.')
            enabled = state in ('Validated','Warning')
            self.validate_hkl_button.setEnabled(enabled)
            self.analyze_completeness_button.setEnabled(enabled)

        def apply_crystal_summary(metadata):
            if isinstance(metadata, tuple):
                metadata, defaults = metadata
                for name, value in defaults.items():
                    edit = getattr(self, name)
                    if not edit.isModified() and not edit.text():
                        was_blocked = edit.blockSignals(True)
                        edit.setText(value)
                        edit.blockSignals(was_blocked)
                self._deferred_input_defaults = False
            from phase_studio.scientific_typography import scientific_text, chemical_formula
            from phase_studio.hkl_diagnostics_ui import _spacegroup_display
            rcell = metadata.cell
            self.cell_value.setText('<table cellspacing="0" cellpadding="0"><tr>'+''.join(
                ('</tr><tr>' if index==3 else '')+'<td style="padding-right:10px">'+
                scientific_text(text).replace(' ','&nbsp;')+'</td>' for index,text in enumerate((
                f'a = {rcell.a:.5g} Å', f'b = {rcell.b:.5g} Å', f'c = {rcell.c:.5g} Å',
                f'alpha = {rcell.alpha:.4g}°', f'beta = {rcell.beta:.4g}°', f'gamma = {rcell.gamma:.4g}°')))+ '</tr></table>')
            symbol, setting = _spacegroup_display(metadata.spacegroup.xhm())
            self.spacegroup_value.setText(symbol);self.spacegroup_value.setToolTip(setting)
            self.composition_value.setText(chemical_formula(metadata.composition or '—'))

        from phase_studio.input_readiness import InputReadinessLoader
        self.input_loader = InputReadinessLoader(self.dialog)
        self.dialog.finished.connect(lambda _result:self.input_loader.cancel())
        def input_is_current():
            from phase_studio.hkl_diagnostics import source_identity
            try:
                return self.inflip_path is not None and self.input_loader.key[0] == source_identity(self.inflip_path)
            except (OSError, TypeError):
                return False
        def metadata_ready(metadata):
            if not input_is_current():
                refresh_input_summary_and_refit()
                return
            apply_crystal_summary(metadata)
            set_readiness('Parsed', 'Crystal metadata verified; loading reflection diagnostics…')
        def load_failed(error):
            if self.input_loader.key is not None and not input_is_current():
                return
            from phase_studio.error_reporting import sanitize_error_details
            self._input_validation_error = error
            set_readiness('Invalid', sanitize_error_details(error))
            self.reflections_value.setText('Input validation failed')
            self._refresh_input_metadata_line()
        def load_completed(payload):
            key, request, result = payload
            if not input_is_current():
                refresh_input_summary_and_refit()
                return
            self._hkl_summary_state = dict(key=key, request=request, result=result)
            refresh_input_summary_and_refit()
        self.input_loader.metadata.connect(metadata_ready)
        self.input_loader.completed.connect(load_completed)
        self.input_loader.failed.connect(load_failed)

        def refresh_input_summary() -> None:
            if self.inflip_path is None:
                self.validate_hkl_button.setEnabled(False);self.analyze_completeness_button.setEnabled(False)
                set_readiness('Unavailable', 'No incoming Jana2020 input selected')
                return
            from phase_studio.app import build_hkl_analysis_request_from_inflip, build_hkl_load_result, format_reflection_data_mode, parse_inflip_settings
            from phase_studio.hkl_diagnostics import source_identity
            try:
                ref_text = self.reference_file.text().strip()
                reference_file = Path(ref_text).expanduser() if ref_text else None
                key = (source_identity(self.inflip_path), source_identity(reference_file) if reference_file and reference_file.is_file() else ref_text,
                       self.powder_wavelength_spin.value() if hasattr(self, 'powder_wavelength_spin') else 0)
                state = getattr(self, '_hkl_summary_state', None)
                if state is not None and state['key'] == key:
                    request, result = state['request'], state['result']
                else:
                    self.hkl_load_result = None;self.input_reflections = ()
                    if getattr(self.input_loader, 'key', None) != key:
                        self._input_validation_error = None
                        for label in (self.cell_value,self.spacegroup_value,self.composition_value,self.format_value):label.setText('Not yet verified')
                    def load(metadata):
                        source = Path(key[0][0])
                        defaults = {}
                        if getattr(self, '_deferred_input_defaults', False):
                            for name, keyword in (('reference_file', 'referencefile'), ('model_file', 'modelfile')):
                                found = inflip_keyword_path(source, keyword)
                                defaults[name] = str(found) if found else ''
                        request = build_hkl_analysis_request_from_inflip(source,reference_file=reference_file,work_dir=jana_work_directory(source))
                        request.powder_wavelength = key[2]
                        metadata((request.metadata, defaults))
                        result = build_hkl_load_result(request)
                        if source_identity(Path(key[0][0])) != key[0]:
                            raise ValueError('Input changed during validation. Reload the input before running.')
                        return key, request, result
                    if self.inflip_path.stat().st_size > 1_000_000:
                        if self.input_loader.start(key,load):
                            set_readiness('Loading', 'Reading and validating reflection input…')
                            self.reflections_value.setText('Loading HKL diagnostics…')
                        return
                    key, request, result = load(lambda metadata:apply_crystal_summary(metadata))
                    self._hkl_summary_state = dict(key=key, request=request, result=result)
            except Exception as error:
                load_failed(error)
                return
            errors = any(severity=='ERROR' for severity,_text in result.diagnostics.warnings)
            warnings = any(severity=='WARNING' for severity,_text in result.diagnostics.warnings)
            set_readiness('Invalid' if not result.reflections else 'Warning' if errors or warnings else 'Validated',
                          'Input diagnostics complete; workflow settings checked before Run')
            self.reflections_value.setText(f"{len(result.reflections):,} HKL records · {len(result.unique_reflections):,} unique indices")
            self.reflections_value.setToolTip(
                "Unique indices count distinct literal (h, k, l) tuples, not symmetry-independent orbits. "
                "For powder input, indexed reflections need not be independently measured or resolved."
            )
            self.input_reflections = result.reflections
            self.hkl_load_result = result
            self.detected_data_mode_holder["mode"] = result.data_mode if result.format_verified else None
            self._refresh_input_metadata_line()
            # 2.0.8: page3 and the intensity-group page no longer exist;
            # every verified load refreshes powder availability and the
            # run-validation message on the single processing page.
            self._sync_powder_availability()
            self._refresh_run_validation_message()
            from phase_studio.app import reflection_mode_has_fwhm
            self.format_value.setText(format_reflection_data_mode(result.data_mode)+
                (' · σ unavailable' if reflection_mode_has_fwhm(result.data_mode) else ''))
            # Use the diagnostic authority's verified column semantics, never
            # a filename or AUTO fallback, to classify the measurement input.
            report = result.diagnostics
            verified = report is not None and report.available('column_semantics')
            self.data_type_value.setText(('Powder / polycrystalline' if report.data_type.startswith('Powder') else 'Single crystal') if verified else 'Not available / unverified')
            self.format_value.setToolTip('FWHM is a peak width in degrees 2θ, not a measurement uncertainty.' if verified and report.data_type.startswith('Powder') and report.fwhm_units=='degrees_2theta' else 'Declared reflection-column layout; data type is shown only when verified.')
            apply_crystal_summary(request.metadata)
            self.validate_hkl_button.setEnabled(bool(result.reflections))
            self.analyze_completeness_button.setEnabled(bool(result.reflections))
            # These short hints need no application-wide rich-text wrapping.
            self.validate_hkl_button.setProperty("toolTip",
                "Check reflection data and input format."
            )
            self.analyze_completeness_button.setProperty("toolTip",
                "Show reflection completeness and intensity statistics."
            )

        self.validate_hkl_button.setEnabled(False)
        self.analyze_completeness_button.setEnabled(False)
        self.validate_hkl_button.clicked.connect(lambda:self._open_input_diagnostic('view'))
        self.analyze_completeness_button.clicked.connect(lambda:self._open_input_diagnostic('analyze'))
        self.diagnostic_loader = InputReadinessLoader(self.dialog)
        self.dialog.finished.connect(lambda _result:self.diagnostic_loader.cancel())
        self.diagnostic_loader.completed.connect(self._input_diagnostic_ready)
        self.diagnostic_loader.failed.connect(self._input_diagnostic_failed)
        # Deferred so the wizard's first page paints immediately; the summary
        # (and the one-time backing-window construction it triggers) fills in
        # right after, once the dialog's event loop actually starts.
        summary_labels = (self.reflections_value, self.format_value, self.cell_value, self.spacegroup_value, self.composition_value)

        def pin_wrapped_summary_heights() -> None:
            # QFormLayout mis-distributes height between word-wrapped rows
            # (a two-line Cell value was given one line and cropped, while a
            # one-line row got the spare). Each wrapped value's minimum height
            # is its own heightForWidth at the width it actually has.
            for label in summary_labels:
                width = label.width() if label.width() > 1 else self.input_summary_fields.width()
                if width > 1:
                    label.setMinimumHeight(max(label.fontMetrics().height(), label.heightForWidth(width)))

        from PySide6.QtCore import QEvent as _QEvent, QObject as _QObject

        class _SummaryResizeWatcher(_QObject):
            def eventFilter(self, watched, event) -> bool:  # noqa: N802 - Qt override
                if event.type() == _QEvent.Resize:
                    pin_wrapped_summary_heights()
                return False

        self._summary_resize_watcher = _SummaryResizeWatcher(self.input_summary_fields)
        self.input_summary_fields.installEventFilter(self._summary_resize_watcher)

        def refresh_input_summary_and_refit() -> None:
            from shiboken6 import isValid
            if not isValid(self.stack):
                return
            refresh_input_summary()
            pin_wrapped_summary_heights()
            # Before control returns to the event loop (so before anything is
            # painted): deliver the layout requests the new texts just posted,
            # so page 1's minimum is current, and re-pin the stack to it.
            if self.stack.currentWidget() is self.page1:
                from PySide6.QtCore import QCoreApplication, QEvent

                QCoreApplication.sendPostedEvents(None, QEvent.LayoutRequest)
                self._size_stack_to_current_page(self._preferred_dialog_width())
            # The populated summary is taller than the placeholder page the
            # dialog was first fitted to (two-line cell, reflection counts,
            # composition, "From .inflip" notes) -- re-fit, or the stack
            # stays pinned to the stale, shorter height.
            def refit() -> None:
                from shiboken6 import isValid
                if not isValid(self.stack):
                    return
                if self.stack.currentWidget() is self.page1:
                    self.page1_layout.activate()
                    self._adjust_dialog_size()

            # Next event-loop turn: the new label texts' size hints are only
            # propagated once Qt has processed the posted LayoutRequest.
            QTimer.singleShot(0, refit)

        self._refresh_input_summary_and_refit = refresh_input_summary_and_refit
        QTimer.singleShot(0, refresh_input_summary_and_refit)

        self.files_section, self.files_body = build_page1_section("Reference and initial model")
        self.files_form_widget = QWidget()
        self.files_form = QFormLayout(self.files_form_widget)
        self.files_form.setContentsMargins(0, 0, 0, 0)
        self.files_form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.files_form.setVerticalSpacing(4)
        self.files_body.addWidget(self.files_form_widget)

        def add_file_row(label_text: str, file_filter: str, tooltip: str, placeholder: str, initial: str):
            row_widget = QWidget()
            row_layout = QHBoxLayout(row_widget)
            row_layout.setContentsMargins(0, 0, 0, 0)
            edit = QLineEdit(initial)
            from_inflip = bool(initial)
            edit.setPlaceholderText(placeholder)
            edit.setStyleSheet("QLineEdit { placeholder-text-color:#566b8c; }")
            edit.setToolTip(
                (tooltip + "\n\nCurrently set from the incoming .inflip.") if from_inflip else tooltip
            )
            browse = QPushButton("Browse…")
            browse.setObjectName("optionalFileBrowse")
            browse.setToolTip(f"Select {label_text.lower()}.")

            source_note = QLabel("From .inflip")
            source_note.setStyleSheet("color: #566b8c; font-style: italic;")
            source_note.setVisible(from_inflip)

            def browse_file() -> None:
                selected = QFileDialog.getOpenFileName(self.dialog, f"Select {label_text}", edit.text(), file_filter)[0]
                if selected:
                    edit.setText(selected)
                    # A manual replacement is no longer "from the .inflip".
                    source_note.setVisible(False)

            browse.clicked.connect(browse_file)
            edit.textChanged.connect(lambda value: edit.setToolTip(tooltip + ("\n\n" + value if value else "")))
            if initial:
                edit.setToolTip(tooltip + "\n\n" + initial)
            row_layout.addWidget(edit, 1)
            row_layout.addWidget(source_note)
            row_layout.addWidget(browse)
            self.files_form.addRow(label_text, row_widget)
            return edit

        def _inflip_keyword_default(keyword: str) -> str:
            # Deliberately not persisted across runs: these fields reflect what the
            # incoming Jana2020 .inflip already declares, not a remembered value from
            # an unrelated previous job.
            if self.inflip_path is None:
                return ""
            try:
                if self.inflip_path.stat().st_size > 1_000_000:
                    self._deferred_input_defaults = True
                    return ""
                found = inflip_keyword_path(self.inflip_path, keyword)
            except Exception:
                return ""
            return str(found) if found is not None else ""

        self.reference_file = add_file_row(
            "Reference (optional)",
            # Same authoritative helper the main window uses, so no selector
            # carries its own extension list. Deliberately the narrower wrapper
            # set: the single-pass workflows validate the selection against
            # .cif/.xplor and reject anything else.
            supported_wrapper_reference_filters(),
            "Reference CIF structure or XPLOR density map, used together with the "
            "incoming Jana2020 .inflip without replacing its embedded reflections or metadata. "
            "When supplied, Superflip also reports how well each cycle matches this reference, "
            "which is used to recommend the best map for the Jana2020 handoff. Pre-filled from "
            "the incoming .inflip's own referencefile keyword, if it declares one.",
            "No external reference",
            _inflip_keyword_default("referencefile"),
        )
        self.model_file = add_file_row(
            "Initial model (optional)",
            supported_model_filters(),
            "Model or density map to seed the first Superflip cycle. If supplied, "
            "cycle 1 is model-seeded: repeatmode is forced to 1 and randomseed is omitted. "
            "Pre-filled from the incoming .inflip's own modelfile keyword, if it declares one.",
            "No first-cycle model",
            _inflip_keyword_default("modelfile"),
        )
        self.reference_file.textChanged.connect(lambda _text:refresh_input_summary_and_refit())
        # These overrides are useful but optional for nearly every Jana run.
        # Keep their availability obvious while leaving enough vertical room
        # for all four workflows on the opening page at Full HD / 125%.
        # Expanding changes only the scroll area's contents; the Wizard's
        # stable outer geometry remains fixed.
        QStyle = self.qt["QStyle"]
        self.files_toggle = QPushButton("Advanced input options (optional)")
        self.files_toggle.setObjectName("compactDisclosureButton")
        self.files_toggle.setCheckable(True)
        self.files_toggle.setChecked(False)
        self.files_toggle.setIcon(self.dialog.style().standardIcon(QStyle.SP_ArrowRight))
        self.files_toggle.setCursor(Qt.PointingHandCursor)
        self.files_toggle.setToolTip("Optional reference structure and initial model.")
        self.files_toggle.setStyleSheet(
            "QPushButton#compactDisclosureButton { text-align:left; background:transparent; "
            "border:1px solid transparent; border-radius:4px; padding:3px 7px; color:#29456f; }"
            "QPushButton#compactDisclosureButton:hover { background:#f1f5fb; border-color:#d7e1ef; }"
            "QPushButton#compactDisclosureButton:checked { background:#edf3fb; border-color:#c7d6e9; }"
            "QPushButton#compactDisclosureButton:focus { border-color:#2264b8; }"
        )
        self.files_body.insertWidget(0, self.files_toggle)
        self.files_form_widget.setVisible(False)
        # In collapsed form the disclosure itself is the section heading.
        # Avoid spending another heading line and rule on the same words.
        for label in self.files_section.findChildren(QLabel):
            if label.text() == "REFERENCE AND INITIAL MODEL":
                label.setVisible(False)
        for separator in self.files_section.findChildren(QFrame):
            if separator.parentWidget() is self.files_section:
                separator.setVisible(False)
        files_body_widget = self.files_toggle.parentWidget()
        if files_body_widget is not None and files_body_widget.layout() is not None:
            files_body_widget.layout().setContentsMargins(0, 0, 0, 0)

        def toggle_optional_files(expanded: bool) -> None:
            self.files_form_widget.setVisible(expanded)
            self.files_toggle.setIcon(self.dialog.style().standardIcon(
                QStyle.SP_ArrowDown if expanded else QStyle.SP_ArrowRight
            ))
            self.page1_layout.invalidate()
            self.page1.updateGeometry()
            QTimer.singleShot(0, lambda: self._size_stack_to_current_page(self.dialog.width()))

        self.files_toggle.toggled.connect(toggle_optional_files)
        self.page1_layout.addWidget(self.files_section)

        # 2.0.8: workflow tiles removed with the first Wizard page. The
        # Wizard runs the single Superflip + SharpED workflow; workflow
        # selection (including the former Autosolve and Professional-mode
        # entry points from here) is no longer part of the Jana flow.

        # The container is intentionally NOT added to self.stack: it only
        # parents the hidden scientific widgets above so they survive for
        # the validation machinery that reads them.

    # ----- Page 2: SharpED / phase-recycling settings (workflows 2 and 3 only) -----
    def _build_page2(self) -> None:
        qt = self.qt
        QButtonGroup = qt["QButtonGroup"]
        QComboBox = qt["QComboBox"]
        QFormLayout = qt["QFormLayout"]
        QGroupBox = qt["QGroupBox"]
        QHBoxLayout = qt["QHBoxLayout"]
        QLabel = qt["QLabel"]
        QLineEdit = qt["QLineEdit"]
        QPushButton = qt["QPushButton"]
        QCheckBox = qt["QCheckBox"]
        QRadioButton = qt["QRadioButton"]
        QSettings = qt["QSettings"]
        QSizePolicy = qt["QSizePolicy"]
        QSpinBox = qt["QSpinBox"]
        QStyle = qt["QStyle"]
        QTimer = qt["QTimer"]
        QToolButton = qt["QToolButton"]
        Qt = qt["Qt"]
        QVBoxLayout = qt["QVBoxLayout"]
        QWidget = qt["QWidget"]

        self.page2 = QWidget()
        self.page2_layout = QVBoxLayout(self.page2)
        self.page2_layout.setContentsMargins(0, 0, 0, 0)
        self.page2_layout.setSpacing(5)
        # (Addendum 3.16.13) short input metadata line: project and the
        # verified diffraction-data type, replacing scattered summary rows.
        # (Addendum 3.16.15 §4A) The Jana2020 project stem is one unbreakable
        # token: a word-wrapped QLabel still reports its full width as the
        # minimum and forces a horizontal scrollbar on the wizard page.
        # This label elides middle instead; _refresh_input_metadata_line
        # keeps the full text in the tooltip and accessibleName.
        # (Addendum 3.16.25 §2) the former separate _ElidedMetadataLine row
        # is gone; the single input line (inflip_info) carries the compact
        # "file · data family · verified columns" text with middle eliding.

        # (Addendum 3.16.25 §2) the separate metadata row is gone: the
        # verified format now shares the single input line (see
        # _refresh_input_metadata_line), which also removes its reserved
        # vertical space.
        # 2.0.8 Addendum 3.16.13 visual hierarchy: the processing
        # configuration is the dominant section -- a restrained light-blue
        # panel with a stronger heading, so the number of Superflip + SharpED
        # rounds and the model selection receive the highest visual priority.
        # Secondary panels (Jana2020 handoff map, powder, account status)
        # deliberately stay outside the panel.
        self.processing_panel = qt["QFrame"]()
        self.processing_panel.setObjectName("processingPanel")
        self.processing_panel.setStyleSheet(
            "QFrame#processingPanel { background-color:#eef4fc;"
            " border:1px solid #c9dcf2; border-radius:6px; }"
            # (Addendum 3.16.17 §6) the global sheet paints plain QWidgets
            # white; inside the light-blue panel that showed up as white
            # rectangles behind every form label. Labels and spacer rows in
            # the panel are transparent -- input widgets keep their fields.
            " QFrame#processingPanel QLabel, QFrame#processingPanel .QWidget {"
            " background:transparent; }"
        )
        self.processing_panel_layout = QVBoxLayout(self.processing_panel)
        self.processing_panel_layout.setContentsMargins(12, 8, 12, 10)
        self.processing_panel_layout.setSpacing(6)
        # (Addendum 3.16.17 §6) workflow breadcrumb removed as redundant;
        # the stack of section headings carries the structure on its own.
        # (Addendum 3.16.27 §3) PROCESSING CONFIGURATION renamed: the panel
        # holds exactly the phasing parameters (rounds, SharpED model), so
        # the accurate and shorter heading is RUN SETTINGS.
        self.processing_heading = QLabel('RUN SETTINGS')
        self.processing_heading.setStyleSheet('color:#173c6d; font-weight:700; letter-spacing:0.4px;')
        self.processing_panel_layout.addWidget(self.processing_heading)

        self.map_group = QGroupBox("Map used for Jana2020 handoff")
        self.map_group_layout = QVBoxLayout(self.map_group)
        self.map_buttons = QButtonGroup(self.dialog)
        self.sharped_map_radio = QRadioButton("SharpED map")
        self.superflip_map_radio = QRadioButton("Superflip map")
        self.sharped_map_radio.setToolTip(
            "Open Result Selection on the SharpED results for the Jana2020 handoff. "
            "Each next cycle is initialized from the SharpED map."
        )
        self.superflip_map_radio.setToolTip(
            "Open Result Selection on the Superflip results for the Jana2020 handoff. "
            "Each next cycle is still initialized from the SharpED map."
        )
        self.map_buttons.addButton(self.sharped_map_radio)
        self.map_buttons.addButton(self.superflip_map_radio)
        self.map_group_layout.addWidget(self.sharped_map_radio)
        self.map_group_layout.addWidget(self.superflip_map_radio)
        # (Addendum 3.16.13) the handoff-map choice is secondary: the group is
        # added below the dominant processing panel, not above it.
        saved_next_cycle = str(self.settings.value("next_cycle_modelfile", "deblurred_xplor")).strip().lower()
        if saved_next_cycle == "superflip_xplor":
            self.superflip_map_radio.setChecked(True)
        else:
            self.sharped_map_radio.setChecked(True)

        self.processing_form = QFormLayout()
        self.processing_form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.processing_form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.processing_form.setVerticalSpacing(4)
        # (Addendum 3.16.27 §3) the two configuration panels share one label
        # alignment so their columns can line up; the shared label-column
        # width is applied once after construction in
        # _align_config_form_columns().
        self.processing_form.setLabelAlignment(qt["Qt"].AlignRight | qt["Qt"].AlignVCenter)
        self.processing_form.setFormAlignment(qt["Qt"].AlignTop | qt["Qt"].AlignLeft)

        self.cycles = QSpinBox()
        self.cycles.setRange(1, 999)
        self.cycles.setFixedWidth(110)
        from phase_studio.ui_branding import guard_numeric_wheel
        guard_numeric_wheel(self.cycles)
        self.cycles.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.cycles.setValue(int(self.settings.value("cycles", 5)) or 5)
        self.cycles.setToolTip(
            "Number of processing rounds. One round = one Superflip charge-flipping "
            "run followed by its SharpED map deblurring, each with its applicable "
            "EDMA steps. The internal Superflip iteration parameters (maxcycles, "
            "repeatmode) are configured by Jana2020 and keep their established "
            "meaning and values.")
        self.cycles_row = QWidget()
        cycles_layout = QHBoxLayout(self.cycles_row)
        cycles_layout.setContentsMargins(0, 0, 0, 0)
        cycles_layout.setSpacing(12)
        cycles_layout.addWidget(self.cycles)
        # (Addendum 3.16.25 §2) the inline companion text ("One Superflip →
        # SharpED sequence per round.") is redundant next to the control; its
        # meaning lives in the tooltip above.
        cycles_layout.addStretch(1)
        self.processing_form.addRow("Number of rounds", self.cycles_row)
        self.cycles_label = self.processing_form.labelForField(self.cycles_row)

        self.cycles_user_edited = {"value": False}

        def mark_cycles_user_edited(_value: int = 0) -> None:
            self.cycles_user_edited["value"] = True

        self.cycles.valueChanged.connect(mark_cycles_user_edited)

        self.model = QComboBox()
        self.model.setEditable(False)
        self.model.setMaxVisibleItems(8)
        self.model.setMinimumWidth(340)
        self.model.setMaximumWidth(420)
        self.model.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        saved_model = str(self.settings.value("model", "default")).strip() or "default"
        saved_mode = str(self.settings.value("model_selection_mode", "")).strip().casefold()
        # Restore only an explicitly saved manual preference. The live
        # catalogue below verifies it; legacy model strings are not overrides.
        automatic_initially = saved_mode != "manual" or not saved_model
        initial_model = sharped_model_for_cycles(self.cycles.value()) if automatic_initially else saved_model
        self.model.addItem(initial_model)
        self.model.setMinimumContentsLength(24)
        self.model.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.model.setCurrentText(initial_model)
        self.model.setToolTip(
            "SharpED inference model. Select an exact model returned by the live server catalog. "
            "Automatic selection follows the Phase Studio cycle policy."
        )
        self.model_user_picked = {"value": not automatic_initially}
        self.model_row = QWidget()
        self.model_row_layout = QHBoxLayout(self.model_row)
        self.model_row_layout.setContentsMargins(0, 0, 0, 0)
        self.model_row_layout.setSpacing(8)
        self.model_row_layout.addWidget(self.model)
        # (Addendum 3.16.27 §3) the automatic-selection note moved ONTO the
        # model row: a separate status line under the selector was redundant
        # with the selection itself. The label is compact ("Auto-selected")
        # and the rationale lives in its tooltip.
        self.model_recommendation = QLabel("")
        self.model_recommendation.setObjectName("modelRecommendation")
        self.model_recommendation.setStyleSheet("color: #52658b;")
        self.model_recommendation.setToolTip(
            "Phase Studio selected this SharpED model automatically; you can choose "
            "another model. Automatic selection follows the cycle policy: "
            "PEAK A (model prediction) for one cycle, SEED (cyclic charge "
            "flipping) for two or more cycles."
        )
        self.model_row_layout.addWidget(self.model_recommendation)
        self.processing_form.addRow("SharpED model", self.model_row)
        self.manual_model_row = QWidget()
        manual_model_layout = QHBoxLayout(self.manual_model_row)
        manual_model_layout.setContentsMargins(0, 0, 0, 0)
        self.manual_model_indicator = QLabel("Manually selected")
        self.manual_model_indicator.setObjectName("modelRecommendation")
        self.manual_model_indicator.setStyleSheet("color: #52658b;")
        self.restore_automatic_model_button = QPushButton("Restore automatic")
        self.restore_automatic_model_button.setFlat(True)
        self.restore_automatic_model_button.setObjectName("restoreAutomaticLink")
        self.restore_automatic_model_button.setFocusPolicy(Qt.StrongFocus)
        self.restore_automatic_model_button.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.restore_automatic_model_button.setToolTip(
            "Use PEAK A (model prediction) for one cycle and SEED (cyclic CF) for two or more cycles."
        )
        manual_model_layout.addWidget(self.manual_model_indicator,1)
        manual_model_layout.addWidget(self.restore_automatic_model_button)
        # (Addendum 3.16.27 §3) model_recommendation lives on the model row
        # itself (see above); this row carries the manual-selection controls
        # only, and only while a manual selection is active.
        # (Addendum 3.16.25 §2) the metadata row was merged into the single
        # input line (inflip_info); nothing else is added here.
        self.processing_panel_layout.addLayout(self.processing_form)
        self.page2_layout.addWidget(self.processing_panel)
        # (Addendum 3.16.13) secondary: the Jana2020 handoff-map choice
        # follows the dominant processing panel.
        self.page2_layout.addWidget(self.map_group)

        self.refresh_row = QWidget()
        self.refresh_layout = QHBoxLayout(self.refresh_row)
        self.refresh_layout.setContentsMargins(0, 0, 0, 0)
        self.refresh_layout.setSpacing(3)
        self.refresh_models_button = QPushButton("Refresh")
        self.refresh_models_button.setAccessibleName("Refresh models")
        self.refresh_models_button.setToolTip("Query the SharpED server for its currently available models.")
        self.model_status = QLabel("Loading catalogue…")
        self.model_status.setObjectName("recommendationReason")
        self.model_status.setStyleSheet("color: #52658b;")
        # (Addendum 3.16.20 §3) word wrap stays ON: a pathological long
        # catalogue warning must wrap, never force a horizontal scrollbar
        # (capture_wizard_geometry_204 'long-model-status'). The ragged
        # two-line break of the NORMAL short status is fixed by layout:
        # the status line gets the full field-column width below.
        self.model_status.setWordWrap(True)
        self.model_status.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.model_row_layout.addWidget(self.refresh_models_button)
        self.model_row_layout.addStretch(1)
        self.refresh_layout.addWidget(self.model_status, 1, Qt.AlignVCenter)
        self.model_state_row = QWidget()
        self.model_state_row.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        state_layout = QHBoxLayout(self.model_state_row)
        state_layout.setContentsMargins(0,0,0,0)
        state_layout.setSpacing(8)
        self.manual_model_indicator.setWordWrap(True)
        self.refresh_row.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        # (Addendum 3.16.20 §3) two dedicated compact lines under the model
        # selector, each with the FULL field-column width: line 1 = refresh
        # button + catalogue availability; line 2 = selection mode +
        # automatic-selection rationale. The normal one-line texts no
        # longer wrap raggedly (user testing 2026-12-20: "4 models · Live
        # / server catalogue"), and long warnings still wrap safely.
        state_layout.addWidget(self.refresh_row)
        self.model_info_row = QWidget()
        self.model_info_row.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        info_layout = QHBoxLayout(self.model_info_row)
        info_layout.setContentsMargins(0,0,0,0)
        info_layout.setSpacing(8)
        info_layout.addWidget(self.manual_model_row, 1)
        self.processing_form.addRow("", self.model_state_row)
        self.processing_form.addRow("", self.model_info_row)

        # 2.0.8: powder repartitioning moved from the deleted Map feedback
        # page; directly below the required calculation settings, shown only
        # for verified powder input.
        self._build_powder_section()

        # 2.0.8 (§6): a single compact account entry with a small
        # connection-status indicator; no section heading, no duplicate
        # disclosure.
        self.connection_row = QWidget()
        connection_layout = QHBoxLayout(self.connection_row)
        connection_layout.setContentsMargins(0,0,0,0)
        connection_layout.setSpacing(6)
        connection_layout.addWidget(QLabel("SharpED account"))
        self.connection_status = QLabel('SharpED account access')
        self.connection_status.setWordWrap(True)
        self.connection_status.setStyleSheet('color:#52658b;')
        self.connection_status.setToolTip('Model discovery is public and does not verify account access. Authentication is checked by the existing sign-in and workflow preflight.')
        connection_layout.addWidget(self.connection_status)
        self.page2_layout.addWidget(self.connection_row)

        self.sharped_group = QWidget()
        self.sharped_outer = QVBoxLayout(self.sharped_group)
        self.sharped_outer.setContentsMargins(0, 0, 0, 0)
        self.sharped_outer.setSpacing(4)
        self.sharped_toggle = QToolButton()
        self.sharped_toggle.setObjectName("disclosureToggle")
        self.sharped_toggle.setText("Advanced SharpED settings")
        self.sharped_toggle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.sharped_toggle.setArrowType(Qt.RightArrow)
        self.sharped_toggle.setCheckable(True)
        self.sharped_toggle.setChecked(False)
        self.sharped_toggle.setToolTip("Expand or collapse the SharpED server connection settings.")
        self.sharped_outer.addWidget(self.sharped_toggle)
        self.sharped_body = QWidget()
        self.sharped_form = QFormLayout(self.sharped_body)
        self.sharped_form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.sharped_form.setContentsMargins(18, 4, 0, 0)

        # Normal Wizard workflows use the one authoritative SharpED service.
        # The hidden object preserves compatibility with code that reads the
        # value, without exposing an endpoint editor to normal users.
        self.server_url = QLineEdit(DEFAULT_SERVER_URL)
        self.server_url.setPlaceholderText(DEFAULT_SERVER_URL)
        self.server_url.setReadOnly(True)
        self.server_url.setVisible(False)

        self.api_token = QLineEdit(
            self._shared_or_legacy_value("sharped_api_token", "api_token", os.environ.get("SHARPED_API_TOKEN", ""))
        )
        self.api_token.setEchoMode(QLineEdit.Password)
        credential_store.bind_input(self.api_token)
        self.api_token.setPlaceholderText("Paste your access key here")
        self.api_token.setMaximumWidth(340)
        self.api_token.setToolTip(
            "Private access key for your Jana2020 account. It is masked and shared with "
            "Phase Studio for this session. Remember access saves it in Windows Credential Manager."
        )
        self.sharped_form.addRow("SharpED access key", self.api_token)
        self.sharped_account_button = QPushButton("Fix account…")
        self.sharped_account_button.setAccessibleName("Fix SharpED account access")
        # 2.0.8 (Addendum 3.15.12 P0.4): compact, error-only link. Full
        # account management is in the header overflow menu.
        self.sharped_account_button.setCursor(Qt.PointingHandCursor)
        self.sharped_account_button.setFlat(True)
        self.sharped_account_button.setStyleSheet(
            "QPushButton { color:#0a4da3; border:none; padding:0 4px;"
            " text-decoration:underline; font-weight:600; }"
        )
        self.sharped_account_button.clicked.connect(self._manage_sharped_access)
        self.sharped_account_button.setVisible(False)
        connection_layout.addWidget(self.sharped_account_button)
        # (Astra round 2) the action link must sit right beside the status
        # text, not isolated at the far right edge of a full-width row.
        connection_layout.addStretch(1)
        def update_account_presentation(_text=None):
            # A stored key alone does not establish an authenticated session.
            from phase_studio.sharped_access import account_state
            credentials, connection, status = account_state(
                credential_store, DEFAULT_SERVER_URL, entered_token=self.api_token.text())
            self.account_state = {'credentials': credentials, 'connection': connection}
            # (Addendum 3.16.25 §6) one short status word per state; the
            # mechanism (discovery is public, preflight verifies auth) and
            # the credentials/connection detail live in the tooltip only.
            shown = {
                'Connected': 'Connected',
                'Not connected': 'Not signed in',
                'Credentials available — not yet verified': 'Not verified',
                'Authentication expired': 'Expired — sign in again',
                'Authentication rejected': 'Rejected',
                'Connection unavailable': 'Unavailable',
                'Checking': 'Checking…',
            }.get(status, status)
            self.connection_status.setText(shown)
            self.connection_status.setToolTip(
                'Signing in is optional for model discovery; account access is verified by '
                f'the workflow preflight.\nCredentials: {credentials}\nServer connection: {connection}'
                '\nA live model catalogue does not verify inference authentication.')
            # (Addendum 3.16.25 §6) the inline link is error/attention-only.
            # The plain signed-out state shows no 'Sign in…' link: the primary
            # button already reads 'Sign in to run…' and the header overflow
            # menu keeps full account management. Stored-but-unverified
            # credentials and real failures (expired / rejected /
            # unavailable) still get their inline action.
            if status in ('Connected', 'Checking', 'Not connected'):
                self.sharped_account_button.setVisible(False)
            else:
                if status == 'Credentials available — not yet verified':
                    label = 'Verify account…'
                else:
                    label = 'Fix account…'
                self.sharped_account_button.setText(label)
                self.sharped_account_button.setAccessibleName(
                    label.rstrip('…').strip() + ' — SharpED account')
                self.sharped_account_button.setVisible(True)
        self._update_account_presentation = update_account_presentation
        self.api_token.textChanged.connect(update_account_presentation)
        update_account_presentation()

        # Elements and Output resolution are deliberately not exposed here: they
        # are shared with the full Phase Studio application's own Advanced ->
        # SharpED values (auto-detected from composition there), the same way
        # Server URL / API token are shared above -- see effective_elements()/
        # effective_outres() below.
        self.sharped_outer.addWidget(self.sharped_body)
        self.sharped_body.setVisible(False)

        def sync_sharped_disclosure(opened: bool) -> None:
            self.sharped_body.setVisible(bool(opened))
            self.sharped_toggle.setArrowType(Qt.DownArrow if opened else Qt.RightArrow)
            self._size_stack_to_current_page(self.dialog.width())

        self.sharped_toggle.toggled.connect(sync_sharped_disclosure)
        # (Addendum 3.16.13) the orphaned "ADVANCED SETTINGS AND SCIENTIFIC
        # VALIDATION" heading is removed: its only section ("Advanced SharpED
        # settings") is intentionally not part of the visible page in 2.0.8.
        # 2.0.8: the "Advanced SharpED settings" disclosure is no longer part
        # of the visible page. The hidden sharped_group subtree keeps the
        # bound api_token editor (credential storage / build_options read
        # it); authentication itself is managed through the compact
        # "Manage account..." entry and the pre-run authentication preflight.
        # sharped_group is intentionally NOT added to page2_layout.

        self.refresh_results: "queue.Queue[tuple[str, object]]" = queue.Queue()
        self.refresh_timer = QTimer(self.dialog)
        self.refresh_timer.setInterval(100)
        # One successful list is reused for the Wizard session.
        self.model_cache = {"loaded": False, "inflight": False, "key": None}

        self.model_catalog = {"values": tuple(), "provenance": "pending"}
        self.missing_manual_model = ''
        self.model_policy_error = ""

        def catalogue_status() -> str:
            count = len(self.model_catalog['values'])
            # (Addendum 3.16.13 §3 wording, 3.16.20 layout) single-line
            # honest provenance status: no word-wrap raggedness (fixed by
            # giving the label the full field-column width below), full
            # details in the tooltip. The blocking empty-catalogue state
            # names the recovery action directly in the status line.
            if self.model_catalog['provenance'] == 'unavailable' and not count:
                return "Catalogue unavailable · Use Refresh models"
            if self.model_catalog['provenance'] == 'pending':
                # (Addendum 3.16.23 §2, Astra batch 1) while the catalogue is
                # still loading the count is a provisional zero; pairing "0
                # models" with a concrete selection in the combo reads as a
                # contradiction. Publish the count only once loading finishes.
                return "Loading catalogue… · Current selection retained"
            if self.model_catalog['provenance'] == 'offline':
                # (Addendum 3.16.27 §3) the controlled offline catalogue is a
                # test facility: its origin must stay out of the normal
                # production interface -- visible text and tooltip alike. The
                # count stays honest; the provenance remains identifiable for
                # test evidence via model_catalog['provenance'] and in the
                # diagnostics (never presented as a live online run).
                return f"{count} {'model' if count == 1 else 'models'}"
            origin = {'live': 'Live server catalogue',
                      'cached': 'Cached catalogue · Entries not reverified',
                      'pending': 'Loading catalogue'}[self.model_catalog['provenance']]
            return f"{count} {'model' if count == 1 else 'models'} · {origin}"

        def update_model_recommendation(_value: int = 0) -> None:
            manual = self.model_user_picked["value"]
            self.manual_model_row.setVisible(manual)
            # (Addendum 3.16.27 §3) the info row exists only for the manual
            # controls; hide the whole row otherwise so no empty vertical
            # gap is reserved under the model selector.
            self.model_info_row.setVisible(manual)
            recommended = sharped_model_for_cycles(self.cycles.value())
            self.model_recommendation.setVisible(not manual)
            self.manual_model_indicator.setText(
                "Manually selected · Matches recommended model"
                if manual and self.model.currentText() == recommended else "Manually selected · Different from recommendation"
            )
            self.model_recommendation.setText(
                "Auto-selected"
                if self.model_catalog['provenance'] != 'pending' else
                # (Addendum 3.16.23 §2, Astra batch 1) during a catalogue
                # refresh the displayed model is only retained, not yet
                # confirmed as the automatic recommendation.
                "Selection retained · Refreshing model list…"
            )
            self.model_policy_error = ""
            if manual and self.model.currentIndex()<0 and self.model_cache['loaded']:
                self.model_policy_error = 'The selected model is no longer available. Select another model or Restore automatic.'
                self._set_model_status(self.model_policy_error, self.missing_manual_model)
            if not self.model_user_picked["value"]:
                index = self.model.findText(recommended)
                if index >= 0:
                    self.model.setCurrentIndex(index)
                elif self.model_cache["loaded"]:
                    self.model.setCurrentIndex(-1)
                    self.model_policy_error = f"Required automatic model is unavailable: {recommended}."
                    self._set_model_status(self.model_policy_error)
            if (self.model_cache.get('last_error') or self.model_catalog['provenance'] == 'unavailable') and not self.model_cache.get('loaded'):
                self.model_policy_error = 'The SharpED model catalogue is unavailable. Use Refresh models to retry.'
            elif self.model_cache['loaded'] and not self.model_policy_error:
                # (Addendum 3.16.25 §2) a clean live catalogue is not
                # decision-relevant: hide the line. Degraded states (cached,
                # offline) keep their notice.
                if self.model_catalog['provenance'] == 'live':
                    self._set_model_status('')
                else:
                    self._set_model_status(catalogue_status(),
                                     'Public model catalogue; account authentication is checked separately.')

        def restore_automatic_model() -> None:
            self.model_user_picked["value"] = False
            update_model_recommendation()

        def mark_model_user_picked(_index: int = 0) -> None:
            self.model_user_picked["value"] = True
            update_model_recommendation()

        self.cycles.valueChanged.connect(update_model_recommendation)
        self.model.activated.connect(mark_model_user_picked)
        self.restore_automatic_model_button.clicked.connect(restore_automatic_model)
        update_model_recommendation()

        def model_request_key() -> tuple:
            return (DEFAULT_SERVER_URL, self.api_token.text().strip())

        def refresh_available_models(manual: bool = True) -> None:
            base_url = DEFAULT_SERVER_URL
            if self.model_cache["inflight"]:
                return
            self.model_cache["inflight"] = True
            self.model_cache["key"] = model_request_key()
            self.refresh_models_button.setEnabled(False)
            self._set_model_status("Refreshing models…")

            def worker() -> None:
                try:
                    client = SharpEDServerClient(base_url=base_url, timeout=30.0)
                    models_result = client.get_models()
                    self.refresh_results.put(("ok", models_result))
                except Exception as exc:
                    self.refresh_results.put(("error", str(exc)))

            threading.Thread(target=worker, daemon=True).start()
            if not self.refresh_timer.isActive():
                self.refresh_timer.start()

        def poll_model_refresh() -> None:
            try:
                state, payload = self.refresh_results.get_nowait()
            except queue.Empty:
                return

            self.refresh_timer.stop()
            self.refresh_models_button.setEnabled(True)
            self.model_cache["inflight"] = False
            if state == "error":
                self.model_cache['last_error'] = True
                self.model_catalog['provenance'] = 'cached' if self.model_cache['loaded'] else 'unavailable'
                report = build_error_report(
                    payload, subsystem="SharpED", operation="Load model catalog",
                )
                # (Addendum 3.16.14) a failed live refresh with previously
                # loaded entries is a degraded-but-usable state, not a run
                # blocker: the combo keeps its entries and the run preflight
                # still validates the selected model server-side. Reserving
                # the blocking message for "no models at all" keeps the
                # validation notice from contradicting a populated,
                # honestly-labelled cached catalogue line.
                if not self.model_cache['loaded']:
                    self.model_policy_error = "The SharpED model catalogue is unavailable. Use Refresh models to retry."
                # (Addendum 3.16.13) unified catalogue status: one formatter
                # for every state (count + provenance); the retry hint lives
                # in the tooltip instead of ad-hoc status suffixes.
                self._set_model_status(catalogue_status(),
                    ('Previously loaded entries have not been reverified; the live '
                     'catalogue is unavailable. Use Refresh models to retry.\n\n' if self.model_cache['loaded'] else
                     'The model list is unavailable. Use Refresh models to retry.\n\n') +
                    f"{report.summary}\n\n{report.guidance}\n\n{report.technical_details}"
                )
                # (Addendum 3.16.14) keep the run-validation label in sync with
                # the post-refresh runtime state (see the matching call in the
                # success branch below).
                self._refresh_run_validation_message()
                return

            models_result = payload
            self.model_cache['last_error'] = False
            current = self.model.currentText().strip() or self.missing_manual_model
            default_model = str(getattr(models_result, "default_model", "") or "").strip()
            values = []
            for candidate in list(getattr(models_result, "models", []) or []):
                exact = str(candidate or "").strip()
                if exact and exact not in values:
                    values.append(exact)
            manual_was_removed = self.model_user_picked["value"] and current not in values
            self.missing_manual_model = current if manual_was_removed else ''
            self.model.blockSignals(True)
            self.model.clear()
            self.model.addItems(values)
            if manual_was_removed:
                self.model.setCurrentIndex(-1)
            if current in values and not manual_was_removed:
                self.model.setCurrentText(current)
            self.model.blockSignals(False)
            self.model_catalog["values"] = tuple(values)
            # Actual client responses originate from HTTP; controlled offline
            # providers identify themselves explicitly rather than impersonating it.
            provenance = getattr(models_result, 'provenance', 'live')
            self.model_catalog['provenance'] = provenance if provenance in ('live', 'cached', 'offline') else 'unavailable'
            self._sharped_server_default = default_model
            self.model_cache["loaded"] = True
            update_model_recommendation()
            self._fit_model_popup_width()
            if self.model_policy_error:
                self._set_model_status(self.model_policy_error)
            elif self.model_catalog['provenance'] == 'live':
                # (Addendum 3.16.25 §2) a clean live catalogue line is
                # permanently hidden after a successful load.
                self._set_model_status('')
            else:
                self._set_model_status(catalogue_status(),
                                 'Public model catalogue; account authentication is checked separately.')
            # (Addendum 3.16.14) the run-validation label previously kept the
            # text from the pre-fetch state (e.g. "catalogue is unavailable"
            # set while the first fetch was still pending), so a successful
            # refresh left an "unavailable" warning on screen next to an
            # honest "N models · Live server catalogue" status -- exactly the
            # contradictory pair the addendum asks to eliminate. Re-evaluate
            # the label from the actual post-fetch runtime state on every
            # catalogue poll result, success or failure.
            self._refresh_run_validation_message()

        self.refresh_models_button.clicked.connect(lambda _checked=False: refresh_available_models(manual=True))
        self.refresh_timer.timeout.connect(poll_model_refresh)

        def ensure_models_loaded() -> None:
            """Fetch the SharpED model list once, before the user picks a model.

            Only for workflows that actually run SharpED -- "Superflip only"
            never contacts the server. Asynchronous (the existing worker thread
            and poll timer), so the Wizard never freezes, and cached for the
            session: a repeat call after a successful load, or while a request
            is already in flight, does nothing.
            """
            if self._current_workflow() == WORKFLOW_SUPERFLIP_ONLY:
                return
            if self.model_cache["inflight"]:
                return
            if self.model_cache["loaded"] and self.model_cache["key"] == model_request_key():
                return
            refresh_available_models(manual=False)

        self._ensure_models_loaded = ensure_models_loaded

        # (Addendum 3.16.27 §8) the general scientific-validation notice is
        # REMOVED from the wizard: this workflow always continues through the
        # mandatory Result Selection, which carries the warning at the point
        # of decision (and on every export path that bypasses it). Concrete
        # per-field warnings and run-gating messages are unaffected.

        # Phase recycling only: maps directly onto the existing full-pipeline
        # compute_omit_maps / compute_omit_rfree settings (see build_jana_handoff_import).
        # Not shown for either single-pass workflow, which never reaches that pipeline.
        self.cross_validation_group = QGroupBox("Cross-validation")
        self.cross_validation_layout = QVBoxLayout(self.cross_validation_group)
        self.omit_checkbox = QCheckBox("Compute OMIT validation maps")
        self.omit_checkbox.setToolTip(
            "Freeze a symmetry/Friedel-orbit-safe 5% reflection holdout before the workflow "
            "and exclude it from every work-data and feedback step. Enables cross-validation "
            "metrics and profile-aware result recommendation. Roughly doubles Superflip/SharpED "
            "time per cycle."
        )
        self.rfree_checkbox = QCheckBox("Calculate R_free")
        self.rfree_checkbox.setToolTip(
            "Calculated automatically with the holdout: the crystallographic R-factor between the excluded "
            "reflections' observed |F| and |F| calculated by FFT from the omit map) for each "
            "cycle. The result selector uses the active profile's explicit lexicographic "
            "criteria, without a combined numeric score. Requires "
            "'Compute OMIT validation maps'."
        )
        self.cross_validation_layout.addWidget(self.omit_checkbox)
        self.cross_validation_layout.addWidget(self.rfree_checkbox)
        self.cross_validation_help = QLabel(
            "Optional. Excludes a random 5% of reflections each cycle to compute OMIT / R_free "
            "validation metrics, which help rank the recycling cycles and select the most "
            "suitable map."
        )
        self.cross_validation_help.setWordWrap(True)
        self.cross_validation_help.setStyleSheet("color: #52658b;")
        self.cross_validation_layout.addWidget(self.cross_validation_help)
        self.page2_layout.addWidget(self.cross_validation_group)

        # Deliberately not persisted/restored from QSettings: cross-validation is
        # an expensive, per-job opt-in and must not be silently inherited from an
        # unrelated previous Jana2020 job. Every fresh invocation starts unchecked.

        def sync_rfree_dependency(_checked: bool = False) -> None:
            omit_enabled = self.omit_checkbox.isChecked()
            self.rfree_checkbox.setChecked(omit_enabled)
            self.rfree_checkbox.setEnabled(False)

        self.omit_checkbox.toggled.connect(sync_rfree_dependency)
        sync_rfree_dependency()

        # (Addendum 3.16.13) the standalone workflow-summary label
        # ("N rounds · Superflip + SharpED") is removed as redundant -- the
        # processing panel's rows already carry this information.
        self.page2_layout.addStretch(1)
        self.stack.addWidget(self.page2)


        self.sharped_map_radio.toggled.connect(lambda _checked=False: self._sync_map_choice())
        self._sync_map_choice()

    # ----- Page 3: Map feedback (Phase recycling only) -- exposes and
    # populates the existing Basic -> Map feedback controls/RunConfig
    # fields (see build_jana_handoff_import); no new map-feedback algorithm
    # is implemented here. Not added to Superflip only or Superflip +
    # SharpED, which never reach this page. -----
    def _build_powder_section(self) -> None:
        """Powder overlap repartitioning (2.0.8), moved from the former Map
        feedback page onto the processing page, directly below the required
        calculation settings.

        Shown only for verified powder input. Missing-reflection completion
        and map-supported intensity correction are NOT part of the Jana
        workflow anymore (see build_options: they are hard-disabled there).
        The standalone application retains both mechanisms unchanged.
        """
        qt = self.qt
        QCheckBox = qt["QCheckBox"]
        QDoubleSpinBox = qt["QDoubleSpinBox"]
        QFormLayout = qt["QFormLayout"]
        QGroupBox = qt["QGroupBox"]
        QHBoxLayout = qt["QHBoxLayout"]
        QLabel = qt["QLabel"]
        QSlider = qt["QSlider"]
        QSpinBox = qt["QSpinBox"]
        QVBoxLayout = qt["QVBoxLayout"]
        QWidget = qt["QWidget"]
        QFrame = qt["QFrame"]

        # (Addendum 3.16.17 §8) compact card matching Processing
        # Configuration: QFrame panel, bold heading, the enable toggle inline
        # in the header row. Collapsed (unchecked) state shows ONLY that one
        # header row -- the former always-visible description and the
        # parameter grid are gone; the description lives in the tooltip.
        self.powder_group = QFrame()
        self.powder_group.setObjectName("powderPanel")
        self.powder_group.setStyleSheet(
            "QFrame#powderPanel { background-color:#eef4fc;"
            " border:1px solid #c9dcf2; border-radius:6px; }"
            " QFrame#powderPanel QLabel, QFrame#powderPanel .QWidget {"
            " background:transparent; }"
            # (Addendum 3.16.25 §4) the class selector .QWidget above does
            # NOT match QSlider (a QWidget subclass), so the global sheet's
            # white QWidget background showed as a white rectangle behind
            # the Map contribution slider. Type selectors match subclasses.
            " QFrame#powderPanel QSlider, QFrame#powderPanel QAbstractSlider {"
            " background:transparent; }"
            # (Addendum 3.16.25 §4) a clearly visible track and handle in
            # the panel's visual identity: thin blue-grey groove, navy
            # filled sub-page, crisp white circular handle with a navy
            # border (the native offscreen handle blended into the fill).
            " QFrame#powderPanel QSlider::groove:horizontal {"
            " height:4px; background:#c9dcf2; border-radius:2px; }"
            " QFrame#powderPanel QSlider::sub-page:horizontal {"
            " background:#2264b8; border-radius:2px; }"
            " QFrame#powderPanel QSlider::handle:horizontal {"
            " background:#ffffff; border:2px solid #2264b8;"
            " width:12px; height:12px; margin:-6px 0; border-radius:7px; }"
            " QFrame#powderPanel QSlider::handle:horizontal:hover {"
            " background:#eaf3ff; border-color:#173c6d; }"
            " QFrame#powderPanel QSlider::handle:horizontal:disabled {"
            " background:#f4f7fc; border-color:#b9c4d6; }"
        )
        self.powder_group.setToolTip(
            "Redistributes intensity within overlapping powder reflection groups "
            "between rounds using the Superflip-derived map. Preserves native "
            "overlap-group membership and measured overlap-group intensity sums. "
            "The original experimental input files are never modified."
        )
        self.powder_group.setVisible(False)  # hidden until a verified powder load
        self.powder_body = QVBoxLayout(self.powder_group)
        self.powder_body.setContentsMargins(12, 8, 12, 10)
        self.powder_body.setSpacing(6)
        powder_header = QWidget()
        powder_header_layout = QHBoxLayout(powder_header)
        powder_header_layout.setContentsMargins(0, 0, 0, 0)
        powder_header_layout.setSpacing(8)
        powder_heading = QLabel("POWDER INTENSITY REPARTITIONING")
        powder_heading.setStyleSheet("color:#173c6d; font-weight:700; letter-spacing:0.4px;")
        self.powder_heading = powder_heading
        powder_header_layout.addWidget(powder_heading)
        powder_header_layout.addStretch(1)
        # (Addendum 3.16.25 §3) a guaranteed visible checkmark. The previous
        # widget-QSS styling painted a solid navy square for the checked
        # state with no check glyph (QSS cannot draw one), which read as a
        # plain colored block instead of a checkbox. Painting here controls
        # every state -- checked, unchecked, disabled, hover, focus -- at
        # any DPI; the widget carries NO stylesheet, so QStyleSheetStyle
        # never interferes.
        class _CheckGlyphBox(QCheckBox):
            INDICATOR = 14.0
            BORDER = 1.5
            RADIUS = 3.0
            SPACING = 7.0

            def sizeHint(self):  # noqa: N802 - Qt override
                from PySide6.QtCore import QSize
                text_width = self.fontMetrics().horizontalAdvance(self.text())
                height = max(int(self.INDICATOR + 4), self.fontMetrics().height())
                return QSize(int(self.INDICATOR + self.SPACING + text_width + 4), height)

            def minimumSizeHint(self):  # noqa: N802 - Qt override
                return self.sizeHint()

            def paintEvent(self, _event) -> None:  # noqa: N802 - Qt override
                from PySide6.QtCore import QPointF, QRectF, Qt
                from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
                painter = QPainter(self)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                box_y = (self.height() - self.INDICATOR) / 2.0
                rect = QRectF(0.0, box_y, self.INDICATOR, self.INDICATOR)
                enabled = self.isEnabled()
                checked = self.isChecked()
                hovered = enabled and self.underMouse()
                if not enabled:
                    border, fill = QColor('#b9c4d6'), QColor('#eef1f6')
                elif hovered:
                    border, fill = QColor('#2264b8'), QColor('#f4f7fc')
                else:
                    border, fill = QColor('#5b7fb5'), QColor('#f4f7fc')
                if checked:
                    border = QColor('#8fa6c4') if not enabled else QColor('#005a9e')
                    fill = QColor('#8fa6c4') if not enabled else QColor('#005a9e')
                painter.setPen(QPen(border, self.BORDER))
                painter.setBrush(fill)
                painter.drawRoundedRect(rect, self.RADIUS, self.RADIUS)
                if checked:
                    # The contrasting white check glyph -- the whole point
                    # (3.16.25 §3): visible in the blue square at any DPI.
                    path = QPainterPath()
                    path.moveTo(QPointF(rect.left() + 3.4, rect.center().y() + 0.7))
                    path.lineTo(QPointF(rect.center().x() - 0.7, rect.bottom() - 3.2))
                    path.lineTo(QPointF(rect.right() - 3.0, rect.top() + 3.6))
                    glyph_pen = QPen(
                        QColor('#ffffff'), 2.2,
                        Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap,
                        Qt.PenJoinStyle.RoundJoin,
                    )
                    painter.setPen(glyph_pen)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawPath(path)
                text_rect = QRectF(
                    self.INDICATOR + self.SPACING, 0.0,
                    max(self.width() - self.INDICATOR - self.SPACING - 2.0, 0.0),
                    float(self.height()))
                font = QFont(self.font())
                font.setBold(True)
                painter.setFont(font)
                painter.setPen(QColor('#173c6d') if enabled else QColor('#8a94a8'))
                painter.drawText(text_rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                                 self.text())
                if self.hasFocus():
                    painter.setPen(QPen(QColor('#5b7fb5'), 1, Qt.PenStyle.DotLine))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawRect(text_rect.adjusted(-4.0, -1.0, 1.0, 1.0))

        self.powder_enabled_checkbox = _CheckGlyphBox("Enabled")
        from PySide6.QtGui import QCursor
        from PySide6.QtCore import Qt as _Qt
        self.powder_enabled_checkbox.setCursor(QCursor(_Qt.CursorShape.PointingHandCursor))
        powder_header_layout.addWidget(self.powder_enabled_checkbox)
        self.powder_body.addWidget(powder_header)
        # (Addendum 3.16.17 §8) round-applicability warning lives in the
        # header area (outside the collapsible parameters): it must stay
        # visible when the Enabled toggle itself is disabled at one round.
        # It appears ONLY when there is a reason -- a healthy collapsed
        # section shows just the header row.
        self.powder_availability_note = QLabel("")
        self.powder_availability_note.setWordWrap(True)
        # (Addendum 3.16.25 §3) dark amber on the light panel: the previous
        # pale gold #c9a95c had poor contrast at small sizes.
        self.powder_availability_note.setStyleSheet("color:#9c5d10; font-weight:600;")
        self.powder_availability_note.setVisible(False)
        self.powder_body.addWidget(self.powder_availability_note)
        self.powder_parameters = QWidget()
        self.powder_body.addWidget(self.powder_parameters)
        self.powder_parameters_layout = QFormLayout(self.powder_parameters)
        # (Addendum 3.16.27 §3) the same margins, vertical spacing and label
        # alignment as the processing form: the two configuration panels form
        # one aligned column grid (shared width applied in
        # _align_config_form_columns). The former 18 px hierarchy indent is
        # dropped -- the section header already carries the nesting.
        self.powder_parameters_layout.setContentsMargins(0, 0, 0, 0)
        self.powder_parameters_layout.setLabelAlignment(qt["Qt"].AlignRight | qt["Qt"].AlignVCenter)
        self.powder_parameters_layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.powder_parameters_layout.setFormAlignment(qt["Qt"].AlignTop | qt["Qt"].AlignLeft)
        self.powder_parameters_layout.setVerticalSpacing(4)
        self.powder_body.addWidget(self.powder_parameters)
        # verified-input provenance labels: kept as status surface (tests and
        # _sync_powder_availability update them), but NOT displayed in the
        # panel anymore -- the page-top metadata line already states the
        # verified input type and column format exactly once (3.16.17 §8).
        self.reflection_type_value = QLabel("")
        self.reflection_format_value = QLabel("")
        self.powder_start_cycle_spin = QSpinBox()
        self.powder_start_cycle_spin.setRange(1, 999)
        self.powder_start_cycle_spin.setValue(1)
        self.powder_start_cycle_spin.setToolTip("First round AFTER which repartitioning is applied.")
        # (Addendum 3.16.20 §3) aligned value editors: the powder fields
        # share one consistent editor width so the numbers line up.
        self.powder_start_cycle_spin.setMinimumWidth(110)
        self.powder_parameters_layout.addRow("Start after round", self.powder_start_cycle_spin)
        self.powder_separation_spin = QDoubleSpinBox()
        self.powder_separation_spin.setDecimals(3)
        self.powder_separation_spin.setRange(0.001, 89.999)
        self.powder_separation_spin.setValue(1.0)
        # (Astra consultation 2026-12-21) 0.1 matches common changes around
        # the typical 0.5-3.0 band; typed three-decimal values and expert
        # extremes remain fully available.
        self.powder_separation_spin.setSingleStep(0.1)
        self.powder_separation_spin.setMinimumWidth(110)
        # (Addendum 3.16.27 §4 / Astra review 3.16.27) lead with the
        # plain-language rule and the formula; the previously advertised
        # "typical 0.5–3.0" band is NOT a documented Superflip or Phase
        # Studio value, so it is gone. Both real defaults are stated and
        # distinguished: the wizard's effective start value vs. native
        # Superflip's fwhmseparation default.
        self.powder_separation_spin.setToolTip(
            "Adjacent reflections join an overlap group when "
            "\u0394(2\u03b8) \u2264 factor \u00d7 (FWHM\u2081 + FWHM\u2082) / 2; "
            "connected pairs are grouped transitively. "
            "Higher factors can merge more reflections into overlap groups. "
            "Phase Studio starts at 1.0; Superflip's native fwhmseparation "
            "default is 0.2. Choose the factor for your peak widths and "
            "resolution; FWHM is each reflection's declared full width at "
            "half maximum."
        )
        # (Astra consultation 2026-12-21) visible scale right at the editor:
        # the value is a dimensionless multiplier of the average peak width,
        # so the unit label sits beside the spin instead of a bare number.
        powder_separation_row = QWidget()
        powder_separation_row_layout = QHBoxLayout(powder_separation_row)
        powder_separation_row_layout.setContentsMargins(0, 0, 0, 0)
        powder_separation_row_layout.setSpacing(8)
        powder_separation_row_layout.addWidget(self.powder_separation_spin)
        self.powder_separation_suffix = QLabel("\u00d7 average FWHM")
        self.powder_separation_suffix.setStyleSheet("color:#5c6f8f;")
        powder_separation_row_layout.addWidget(self.powder_separation_suffix)
        powder_separation_row_layout.addStretch(1)
        self.powder_parameters_layout.addRow("Overlap grouping threshold", powder_separation_row)
        # (Addendum 3.16.27 §4 / Astra review 3.16.27) direction and both
        # defaults stay visible in the row itself (the tooltip alone is not
        # enough for the essential interpretation). The unvalidated
        # "typical 0.5-3.0" band is removed: no documented Superflip or
        # Phase Studio source exists for it.
        self.powder_separation_helper = QLabel(
            "Higher values can merge more reflections into overlap groups\n"
            "Phase Studio starts at 1.0 \u00b7 Superflip native default 0.2")
        self.powder_separation_helper.setStyleSheet("color:#5c6f8f;")
        self.powder_separation_helper.setWordWrap(True)
        self.powder_parameters_layout.addRow("", self.powder_separation_helper)
        # (Addendum 3.16.13) map contribution is presented as 0-100% with a
        # slider and an editable numeric value; build_options converts back
        # to the preserved backend range 0-1 (see build_options).
        self.powder_mix_spin = QDoubleSpinBox()
        self.powder_mix_spin.setDecimals(1)
        self.powder_mix_spin.setRange(0.0, 100.0)
        self.powder_mix_spin.setSingleStep(5.0)
        self.powder_mix_spin.setValue(0.0)
        self.powder_mix_spin.setSuffix(" %")
        # (Addendum 3.16.25 §4, Astra consultation) reviewed wording: the
        # linear blend semantics, the split-vs-total distinction, and the
        # no-usable-map fallback are all stated; "input" (not "original
        # measured") because these are the intensities currently supplied to
        # the operation.
        self.powder_mix_spin.setToolTip(
            "Linearly blends input and map-derived intensity ratios within each "
            "overlap group.\n"
            "0 % keeps the input ratios; 100 % uses the map-derived ratios.\n"
            "Only the split changes; the sum of input intensities in each group "
            "is preserved.\n"
            "Map-derived ratios: |F(hkl)|\u00b2 calculated by FFT from this cycle's "
            "processed map, normalized within each group.\n"
            "If the map provides no usable intensity for a group, its input "
            "ratios are retained."
        )
        self.powder_mix_slider = QSlider(qt["Qt"].Horizontal)
        self.powder_mix_slider.setRange(0, 100)
        self.powder_mix_slider.setValue(0)
        self.powder_mix_slider.setToolTip(self.powder_mix_spin.toolTip())
        # (Addendum 3.16.25 §4) the slider fills the field column like the
        # other parameter editors (start at the column's left edge, run to
        # its right edge); the numeric % field sits directly at its end.
        # No fixed maximum: the row uses the available panel width.
        self.powder_mix_slider.setSizePolicy(qt["QSizePolicy"].Expanding, qt["QSizePolicy"].Fixed)
        self.powder_mix_slider.setMinimumWidth(240)
        self.powder_mix_slider.setFocusPolicy(qt["Qt"].StrongFocus)
        powder_mix_row = QWidget()
        powder_mix_row_layout = QHBoxLayout(powder_mix_row)
        powder_mix_row_layout.setContentsMargins(0, 0, 0, 0)
        # (Addendum 3.16.18 §4) the numeric field sits directly beside the
        # slider -- one compact control cluster aligned with the other
        # parameter editors.
        powder_mix_row_layout.setSpacing(8)
        powder_mix_row_layout.addWidget(self.powder_mix_slider)
        powder_mix_row_layout.addWidget(self.powder_mix_spin)
        self.powder_parameters_layout.addRow("Map contribution", powder_mix_row)
        # (Addendum 3.16.27 §4 / Astra review 3.16.27) one helper line at the
        # same level as the Overlap grouping threshold helper. The endpoints
        # are stated explicitly; "input" (not "original") because with
        # intensity correction enabled the supplied intensities are already
        # the corrected ones -- the algorithm conserves the sum of whatever
        # is supplied to it.
        self.powder_mix_helper = QLabel(
            "Weight of map-derived intensity ratios in the redistribution\n"
            "of overlapping reflections: 0 % input ratios \u00b7 100 % map-derived ratios"
        )
        self.powder_mix_helper.setStyleSheet("color:#5c6f8f;")
        self.powder_mix_helper.setWordWrap(True)
        self.powder_parameters_layout.addRow("", self.powder_mix_helper)
        # (Addendum 3.16.17 §8) map-contribution no-op warning directly at
        # the Map contribution field (formerly only the run-validation
        # banner stated it, far away from the control).
        self.powder_mix_status = QLabel("")
        self.powder_mix_status.setWordWrap(True)
        self.powder_mix_status.setStyleSheet("color:#9c5d10;")
        self.powder_mix_status.setVisible(False)
        self.powder_parameters_layout.addRow("", self.powder_mix_status)
        self.powder_wavelength_spin = QDoubleSpinBox()
        self.powder_wavelength_spin.setDecimals(6)
        self.powder_wavelength_spin.setRange(0.0, 20.0)
        self.powder_wavelength_spin.setValue(0.0)
        self.powder_wavelength_spin.setToolTip(
            "Wavelength in \u00c5 for repartitioning. 0 selects automatic detection "
            "from the project (.inflip / .m90 / reference); the source is shown below."
        )
        self.powder_wavelength_spin.setSpecialValueText("Automatic")
        self.powder_wavelength_spin.setMinimumWidth(110)
        self.powder_parameters_layout.addRow("Wavelength, \u03bb (\u00c5)", self.powder_wavelength_spin)
        # (User directive 2026-12-21) the wavelength INPUT is hidden entirely:
        # the automatic project resolution (.m90 / .inflip / reference) is
        # sufficient and the value is not meant to be edited in the wizard.
        # The spin object stays at its 0.0 = Automatic state and remains the
        # single value source for build_options / _map_feedback_wavelength;
        # the provenance line below still shows what was resolved and the
        # run gate still blocks repartitioning when nothing is found.
        _wavelength_input_label = self.powder_parameters_layout.labelForField(self.powder_wavelength_spin)
        if _wavelength_input_label is not None:
            _wavelength_input_label.hide()
        self.powder_wavelength_spin.hide()
        # (Addendum 3.16.17 §8) THE single wavelength message: one inline
        # status line directly under the (now hidden) Wavelength field,
        # reporting the automatically resolved value and its source. The
        # former group-level availability note and the run-validation banner
        # no longer repeat it -- run gating still enforces it (see
        # _powder_field_issue / _refresh_run_validation_message).
        self.powder_wavelength_status = QLabel("")
        self.powder_wavelength_status.setStyleSheet("color:#5c6f8f;")
        self.powder_wavelength_status.setWordWrap(True)
        self.powder_parameters_layout.addRow("", self.powder_wavelength_status)
        # run validation message (moved from the deleted Map feedback page);
        # shows only issues NOT already displayed inline at a powder field.
        self.run_validation_label = QLabel("")
        self.run_validation_label.setWordWrap(True)
        self.run_validation_label.setStyleSheet("color:#9c5d10;")
        self.run_validation_label.setVisible(False)
        # (Addendum 3.16.17 §6) powder repartitioning sits directly below
        # Processing Configuration (not at the page bottom): it is the second
        # most prominent configuration element when a verified powder load
        # shows the section; monocrystal data never shows it.
        self.page2_layout.insertWidget(
            self.page2_layout.indexOf(self.processing_panel) + 1, self.powder_group)
        # (Addendum 3.16.20 §2) run_validation_label also lives in the fixed
        # footer (see validation_group above), not at the page bottom.

        def sync_powder_dependency(_value=None) -> None:
            enabled = self.powder_enabled_checkbox.isChecked()
            # (Addendum 3.16.17 §8) unchecked repartitioning collapses the
            # whole parameter block: only the one header row (heading +
            # Enabled toggle) remains. Hidden controls cannot accidentally
            # activate repartitioning: the checkbox state alone drives
            # build_options.
            self.powder_parameters.setVisible(enabled)
            for control in (self.powder_start_cycle_spin, self.powder_separation_spin,
                            self.powder_mix_spin, self.powder_mix_slider, self.powder_wavelength_spin):
                control.setEnabled(enabled)
            if not enabled:
                # (Addendum 3.16.20 §2) unchecked repartitioning hides the
                # parameter block AND clears its inline status text: the
                # auto-wavelength line describes a disabled feature, and a
                # lingering text kept the height-fit signature from
                # reverting, so the window never shrank back after the
                # toggle-off (several hundred px of dead space, user
                # testing 2026-12-20).
                self.powder_wavelength_status.setText("")
            # merged single-message field warnings: wavelength, map
            # contribution and round applicability each get ONE inline
            # message at their own field (3.16.17 §8).
            self._refresh_powder_field_warnings()
            # (Addendum 3.16.14) expanding/collapsing the repartitioning
            # parameters re-fits the dialog height to the visible content.
            self._fit_dialog_height_to_content()
            # Insufficient rounds: disable repartitioning entirely with the
            # specific reason shown at the field (never silently skipped).
            if getattr(self, "feedback_is_powder", False):
                self.powder_enabled_checkbox.setEnabled(max(1, self.cycles.value()) > 1)
                if self.cycles.value() <= 1 and self.powder_enabled_checkbox.isChecked():
                    self.powder_enabled_checkbox.setChecked(False)

        self.powder_enabled_checkbox.toggled.connect(sync_powder_dependency)
        self.powder_mix_spin.valueChanged.connect(sync_powder_dependency)
        self.powder_wavelength_spin.valueChanged.connect(sync_powder_dependency)
        self.cycles.valueChanged.connect(sync_powder_dependency)
        sync_powder_dependency()

        # (Addendum 3.16.13) the 0-100 % slider and the editable numeric
        # value stay two-way synchronized; each writer suppresses the other's
        # feedback loop while updating.
        def sync_mix_slider(value: float) -> None:
            self.powder_mix_slider.blockSignals(True)
            self.powder_mix_slider.setValue(int(round(value)))
            self.powder_mix_slider.blockSignals(False)

        def sync_mix_spin(value: int) -> None:
            self.powder_mix_spin.blockSignals(True)
            self.powder_mix_spin.setValue(float(value))
            self.powder_mix_spin.blockSignals(False)

        self.powder_mix_spin.valueChanged.connect(sync_mix_slider)
        self.powder_mix_slider.valueChanged.connect(sync_mix_spin)

        # Start-round maximum follows the outer round count; a user's later
        # start is kept intact if rounds are reduced (Run validation explains
        # when it leaves no subsequent round).
        def sync_powder_round_applicability(_value: int = 0) -> None:
            applicable = self.cycles.value() > 1
            self.powder_enabled_checkbox.setEnabled(applicable)
            if applicable:
                maximum = self.cycles.value() - 1
                self.powder_start_cycle_spin.setMaximum(max(maximum, self.powder_start_cycle_spin.value()))
            else:
                self.powder_start_cycle_spin.setMaximum(999)
            sync_powder_dependency()
            self._refresh_run_validation_message()

        self.cycles.valueChanged.connect(sync_powder_round_applicability)
        sync_powder_round_applicability()

        for _spin in (self.powder_start_cycle_spin, self.powder_wavelength_spin):
            _spin.valueChanged.connect(lambda _value=0: self._refresh_run_validation_message())
        self.powder_enabled_checkbox.toggled.connect(lambda _checked=False: self._refresh_run_validation_message())
        # (Addendum 3.16.25 P0, user testing 2026-12-21) Map contribution
        # drives the run gate (0 % is a scientific no-op that blocks it), so
        # every edit must refresh the footer banner and the primary button
        # directly. The slider sync sets the spin with blocked signals, so
        # wiring the spin alone would leave slider drags stale.
        for _mix_control in (self.powder_mix_spin, self.powder_mix_slider):
            _mix_control.valueChanged.connect(
                lambda _value=0: self._refresh_run_validation_message())
        self._constrain_numeric_editors(
            self.powder_start_cycle_spin,
            self.powder_wavelength_spin,
            self.powder_separation_spin,
            self.powder_mix_spin,
        )

    def run(self) -> JanaRunOptions:
        qt = self.qt
        QHBoxLayout = qt["QHBoxLayout"]
        QPushButton = qt["QPushButton"]
        QTimer = qt["QTimer"]
        QVBoxLayout = qt["QVBoxLayout"]
        QWidget = qt["QWidget"]

        # ----- Fixed action footer: added to outer_root (NOT the scrollable
        # `root`/content_layout), so Back/Cancel/Run phasing always stay
        # visible above the taskbar regardless of how tall the scrollable
        # page content above them gets (spec: "WIZARD WINDOW SIZING" sections
        # 5/8). 2.0.0: "Open full configuration" is removed -- it duplicated
        # "Professional mode" on page1, which is now the one authoritative
        # entry to the full Phase Studio GUI. The primary button is hidden
        # entirely on page1 and the Autosolve decision page, since their
        # actions are tile-click-driven (no Next/Run confirmation step);
        # Advanced's own page2/page3 flow keeps it. -----
        self.footer = QWidget()
        self.footer.setObjectName("wizardFooter")
        # (Addendum 3.16.20 §2, 3.16.27 §8) the footer is a vertical column:
        # the readiness line above the button row, so gating messages stay
        # fully visible (never cut by the scroll fold on short screens) while
        # the buttons remain reachable. The general scientific-validation
        # notice was removed (Result Selection owns it now).
        footer_column = QVBoxLayout(self.footer)
        footer_column.setContentsMargins(14, 8, 14, 12)
        footer_column.setSpacing(6)
        footer_column.addWidget(self.run_validation_label)
        self.button_row = QHBoxLayout()
        footer_column.addLayout(self.button_row)
        self.back_button = QPushButton("‹ Back")
        self.back_button.setToolTip("Return to the workflow selection.")
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setToolTip("Close the launcher without starting or modifying the Jana2020 job.")
        self.primary_button = QPushButton("Run phasing")
        self.primary_button.setObjectName("primaryButton")
        self.primary_button.setDefault(True)
        self.button_row.addWidget(self.back_button)
        from phase_studio.update_ui import install_application_header_menu
        from phase_studio.about_ui import show_about_dialog
        self.header_controls = install_application_header_menu(self.brand_header, self.dialog,
            about=lambda: show_about_dialog(self.dialog, jana=True))
        self.update_menu = self.header_controls.menu_button
        # 2.0.8 (Addendum 3.15.12 P0.4): the full SharpED account management
        # entry lives in the header overflow menu next to About (About stays
        # the final action); the connection row keeps only the compact status
        # indicator plus the error-only "Fix account…" link.
        _overflow_menu = self.update_menu.menu()
        _about_action = _overflow_menu.actions()[-1]  # 'About Phase Studio'
        account_action = _overflow_menu.addAction('Manage SharpED account…')
        account_action.triggered.connect(self._manage_sharped_access)
        _overflow_menu.removeAction(account_action)
        _overflow_menu.insertAction(_about_action, account_action)
        self.button_row.addStretch(1)
        # 2.0.8: the former prominent "Professional mode" tile is gone with
        # the workflow selection page; the full Phase Studio configuration
        # entry survives as this compact, low-emphasis footer link so the
        # established Jana2020 integration path is not lost.
        # (Addendum 3.16.25 §2) "Open full configuration…" renamed to the
        # shorter "Advanced settings…" -- same routing (the full Phase
        # Studio window in Professional mode), less technical phrasing.
        self.edit_button = QPushButton("Advanced settings…")
        self.edit_button.setObjectName("secondaryButton")
        self.edit_button.setToolTip(
            "Open the complete Phase Studio application with parameters imported from the "
            "Jana2020 .inflip file. Configure settings and press Run manually.")
        self.edit_button.clicked.connect(lambda: self._attempt_edit())
        self.button_row.addWidget(self.edit_button)
        self.button_row.addWidget(self.cancel_button)
        self.button_row.addWidget(self.primary_button)
        self.outer_root.addWidget(self.footer)
        self.chrome_holder["footer"] = self.footer
        self.brand_header.setFixedHeight(self.brand_header.sizeHint().height())
        self.context_banner.setFixedHeight(self.context_banner.sizeHint().height())
        # (Addendum 3.16.20 §2) the footer's height follows its content
        # (readiness line + validation notice + buttons) instead of a fixed
        # button-only height: the notice is part of the always-visible
        # footer and must never be clipped by a fixed chrome height.
        self.footer.setMinimumHeight(
            max(button.sizeHint().height() for button in
                (self.back_button, self.cancel_button, self.primary_button)) + 20)

        # Qt's default scroll-area focus handling may expose only a child or
        # cursor rectangle. Keep the whole focused control and its focus ring
        # inside the viewport, without moving the fixed footer.
        from PySide6.QtCore import QEvent, QObject, QPoint

        wizard = self

        class _FocusVisibility(QObject):
            def eventFilter(self, watched, event):
                if event.type() == QEvent.FocusIn:
                    QTimer.singleShot(0, lambda: self.reveal(watched))
                return False

            def reveal(self, control):
                from shiboken6 import isValid
                if not isValid(control) or not control.hasFocus() or not control.isVisible():
                    return
                viewport = wizard.scroll_area.viewport()
                rect = control.rect().translated(control.mapTo(viewport, QPoint()))
                margin = 6
                bar = wizard.scroll_area.verticalScrollBar()
                if rect.bottom() + margin >= viewport.height():
                    bar.setValue(bar.value() + rect.bottom() + margin - viewport.height() + 1)
                elif rect.top() < margin:
                    bar.setValue(bar.value() + rect.top() - margin)

        self._focus_visibility = _FocusVisibility(self.dialog)
        # 2.0.8: the tab chain covers the single processing page. The hidden
        # input context is not part of the keyboard flow; hidden widgets are
        # skipped by Qt's focus chain, so nothing stale can receive focus.
        controls = [self.model, self.cycles, self.powder_enabled_checkbox,
                    self.edit_button, self.cancel_button, self.primary_button]
        for before, after in zip(controls, controls[1:]):
            QWidget.setTabOrder(before, after)
        for control in controls[:-1]:
            control.installEventFilter(self._focus_visibility)





        self._workflow_changed()

        self.PAGE2_BANNER_TEXT = {
            # (Addendum 3.16.25 §2) the redundant subtitle is gone: the
            # heading alone carries the section, and the workflow name
            # already says what is being configured.
            WORKFLOW_SUPERFLIP_SHARPED: (
                "SUPERFLIP + SHARPED",
                "",
            ),
            WORKFLOW_PHASE_RECYCLING: ("PHASE RECYCLING", "Configure phase recycling and validation"),
        }

        def scroll_to_page_top() -> None:
            # Each step begins at its own top. Carrying the previous page's
            # offset through Next/Back can hide the heading and look like a
            # geometry jump even though the outer window is stable.
            from PySide6.QtWidgets import QToolTip
            QToolTip.hideText()
            self.scroll_area.verticalScrollBar().setValue(0)

        def sync_processing_navigation(_value=None) -> None:
            self.primary_button.setText('Run phasing')
            self.primary_button.setToolTip(
                'Start the Superflip + SharpED rounds, then review results for the Jana2020 handoff.')

        self.cycles.valueChanged.connect(sync_processing_navigation)

        def go_to_start() -> None:
            # Reuse a completed load when available. If a large HKL parse is
            # still in progress, refresh_input_summary() keeps the unknown
            # state fail-closed until its existing worker completes.
            if getattr(self, "hkl_load_result", None) is None:
                self._refresh_input_summary_and_refit()
            self._set_compact_body_margins()
            self._sync_powder_availability()
            self._refresh_run_validation_message()
            self._refresh_input_metadata_line()
            # 2.0.8: the Wizard opens directly on the processing page.
            self.stack.setCurrentWidget(self.page2)
            self.back_button.setVisible(False)
            self.primary_button.setVisible(True)
            self._ensure_models_loaded()
            sync_processing_navigation()
            banner_title, banner_subtitle = self.PAGE2_BANNER_TEXT.get(
                self._current_workflow(), ("JANA2020 WORKFLOW", "")
            )
            self.context_title_label.setText(banner_title)
            self.context_subtitle_label.setText(banner_subtitle)
            # (Addendum 3.16.25 §2) an empty subtitle must not keep its
            # reserved vertical space.
            self.context_subtitle_label.setVisible(bool(banner_subtitle))
            scroll_to_page_top()
            self._adjust_dialog_size()

        # 2.0.8 restore: the section-style normalisation (one style hook,
        # shared section gap) must run after every page and group exists.
        self._apply_wizard_section_style()
        go_to_start()

        self.result = {"action": "cancel"}

        def effective_next_cycle_mode() -> str:
            if self._current_workflow() == WORKFLOW_SUPERFLIP_ONLY:
                return "none"
            if self._current_workflow() == WORKFLOW_SUPERFLIP_SHARPED:
                # This workflow always runs SharpED and hands its (deblurred)
                # map off to Jana2020 -- the raw-vs-SharpED map choice only has
                # real meaning for Phase recycling, where each cycle genuinely
                # can feed forward either map. Never let a leftover radio
                # selection from an earlier Phase-recycling session silently
                # skip SharpED here even if somehow still checked.
                return "deblurred_xplor"
            return "superflip_xplor" if self.superflip_map_radio.isChecked() else "deblurred_xplor"

        def effective_cycles() -> int:
            return 1 if self._current_workflow() == WORKFLOW_SUPERFLIP_ONLY else self.cycles.value()

        def effective_elements() -> str:
            return self._shared_or_legacy_value("sharped_elements", "elements", "C N O")

        def effective_outres() -> float:
            try:
                return float(self._shared_or_legacy_value("sharped_outres", "outres", "0.2"))
            except ValueError:
                return 0.2

        def effective_compute_omit_maps() -> bool:
            # Cross-validation is Phase-recycling-only; the checkboxes are hidden
            # (never even shown) for either single-pass workflow, and their value
            # must not leak through in that case regardless of prior state.
            return self._current_workflow() == WORKFLOW_PHASE_RECYCLING and self.omit_checkbox.isChecked()

        def effective_compute_omit_rfree() -> bool:
            return effective_compute_omit_maps() and self.rfree_checkbox.isChecked()

        def effective_map_feedback_enabled() -> bool:
            return effective_cycles() > 1 and self._current_workflow() in (WORKFLOW_SUPERFLIP_SHARPED, WORKFLOW_PHASE_RECYCLING)

        def save_values() -> None:
            next_cycle_mode = effective_next_cycle_mode()
            self.settings.setValue("workflow", self._current_workflow())
            self.settings.setValue("cycles", effective_cycles())
            self.settings.setValue("next_cycle_modelfile", next_cycle_mode)
            self.settings.setValue("use_deblurred_map", next_cycle_mode == "deblurred_xplor")
            # The URL is fixed for normal Wizard workflows; the API token is
            # shared with the full application.
            self.shared_settings.setValue("inputs/sharped_base_url", DEFAULT_SERVER_URL)
            try:
                credential_store.save_input(self.api_token.text())
            except (OSError, ValueError):
                # Retain the configured key in memory; never write plaintext
                # when device storage is unavailable.
                pass
            self.shared_settings.sync()
            self.settings.setValue("model", self.model.currentText())
            self.settings.setValue(
                "model_selection_mode", "manual" if self.model_user_picked["value"] else "automatic"
            )
            # Elements and Output resolution have no control of their own here
            # any more -- they come from the shared full-application settings (see
            # effective_elements()/effective_outres()) and are not re-persisted.
            # Reference file / model file are deliberately not persisted: they should
            # reflect the incoming .inflip (or be blank), never a leftover value from
            # an unrelated previous Jana2020 job.
            self.settings.sync()

        def build_options(action: str) -> JanaRunOptions:
            next_cycle_mode = effective_next_cycle_mode()
            run_model = self.model.currentText().strip()
            return JanaRunOptions(
                action=action,
                observed_filter_threshold=None if action == 'edit' else self._observed_filter_threshold(),
                cycles=effective_cycles(),
                # The recommended workflow always retains both completed
                # result families. Its initial Result Selection source is the
                # measured-data Charge-flipping solution result; the SharpED result is
                # available beside it without a hidden pre-run objective.
                use_deblurred_map=(
                    False if self._current_workflow() == WORKFLOW_SUPERFLIP_SHARPED
                    else next_cycle_mode == "deblurred_xplor"
                ),
                next_cycle_modelfile=next_cycle_mode,
                api_token=self.api_token.text().strip(),
                server_url=DEFAULT_SERVER_URL,
                model=run_model,
                elements=effective_elements(),
                outres=effective_outres(),
                input_mode=INPUT_MODE_INFLIP,
                hkl_override="",
                reference_override="",
                superflip_referencefile=self.reference_file.text().strip(),
                first_cycle_modelfile=self.model_file.text().strip(),
                compute_omit_maps=effective_compute_omit_maps(),
                compute_omit_rfree=effective_compute_omit_rfree(),
                # 2.0.8: Map Feedback is no longer part of the Jana workflow.
                # Both mechanisms are hard-disabled here regardless of any
                # stale enabled settings inherited from earlier versions (the
                # controls no longer exist in the Jana Wizard). Powder
                # repartitioning is the one retained inter-round mechanism,
                # gated on multiple rounds and verified powder input. The
                # standalone application keeps both mechanisms unchanged.
                enable_missing_completion=False,
                missing_start_cycle=1,
                missing_max_added_percent=0.0,
                enable_intensity_correction=False,
                intensity_start_cycle=1,
                intensity_damping=0.0,
                intensity_sigma_threshold=0.0,
                enable_powder_repartition=effective_map_feedback_enabled() and getattr(self, "feedback_is_powder", False) and self.powder_enabled_checkbox.isChecked(),
                powder_start_cycle=self.powder_start_cycle_spin.value(),
                powder_wavelength=self._map_feedback_wavelength()[0] if effective_map_feedback_enabled() and self.powder_enabled_checkbox.isChecked() else self.powder_wavelength_spin.value(),
                powder_separation_factor=self.powder_separation_spin.value(),
                powder_map_ratio_mix=self.powder_mix_spin.value() / 100.0,
                # Kept only for the adaptive Autosolve backend's compatibility
                # contract. The ordinary Superflip + SharpED route has no
                # objective state; users choose the exact family/cycle later.
                autosolve_option="A" if action == "autosolve" else "",
            )

        self._build_options = build_options

        def attempt_run() -> None:
            self._preflight_sharped_default_model = ""
            issue = self._scientific_input_issue()
            if issue:
                from phase_studio.error_reporting import build_validation_report, ErrorAction
                def review_reflections():
                    self._open_input_diagnostic('view')
                show_phase_studio_error(self.dialog, build_validation_report([issue]),
                    [ErrorAction('View reflection data', review_reflections, True)])
                return
            validation_message = self._check_run_validity()
            if validation_message:
                self._refresh_run_validation_message()
                self._set_model_status(validation_message)
                return
            if not self._ensure_workflow_requirements(needs_sharped=True):
                return
            save_values()
            # 2.0.8: the single Superflip + SharpED workflow runs through the
            # full Phase Studio pipeline (SharpED results → Jana2020
            # selection) with auto-start; the lightweight console path is not
            # used for multi-round SharpED runs.
            self.result["action"] = "recycle"
            self.dialog.accept()

        def edit_clicked() -> None:
            save_values()
            self.result["action"] = "edit"
            self.dialog.accept()

        # Exposed so page1's own tile-click
        # handlers (built by earlier methods) can trigger exactly the same
        # dispatch a visible "Run phasing"/"Next"/"Start Autosolve" button
        # used to -- not a second, parallel dispatch implementation.
        self._attempt_run = attempt_run
        self._attempt_edit = edit_clicked

        def safe_attempt_run():
            try:
                attempt_run()
            except Exception as error:
                import traceback
                show_phase_studio_error(self.dialog, build_error_report(error,
                    subsystem='Jana2020 Wizard', operation='Wizard navigation',
                    extra_details=traceback.format_exc()))
        self.primary_button.clicked.connect(safe_attempt_run)
        # 2.0.8: the back button stays constructed but hidden -- the
        # simplified Wizard has a single configuration page.
        self.back_button.setVisible(False)
        self.cancel_button.clicked.connect(self.dialog.reject)

        # Word-wrapped labels' heightForWidth() is not fully trustworthy until
        # the widget tree has actually been laid out and polished at least once,
        # so the synchronous adjust_dialog_size() calls made during construction
        # above can overstate the needed height. A second pass once the dialog's
        # event loop has actually started (same deferred-refit pattern used for
        # the HKL Completeness dialog in app.py) settles it accurately.
        QTimer.singleShot(0, self._adjust_dialog_size)

        def remember_window_geometry(_result):
            self.settings.setValue("wizard/windowGeometry", self.dialog.saveGeometry())
            self.settings.setValue("wizard/windowRect", self.dialog.geometry())
            # (Addendum 3.16.20 §2) persist WHICH kind of height this is, so
            # the next open can distinguish a user-chosen geometry from a
            # computed (stale-prone) one.
            self.settings.setValue("wizard/heightMode", self._dialog_height_mode())
            # (Addendum 3.16.27 §2 / 3.16.28 §10) NOTE: the content-fit
            # marker (wizard/contentFitHeight) is intentionally NOT written
            # here. A synchronous measurement at close time sees the page
            # mid-transition (word-wrapped labels unpolished, rows about to
            # hide) and overstates the fit by up to ~175 px, which the next
            # open would misread as content drift. The marker is persisted
            # DEFERRED, once the layout has settled -- see
            # _persist_settled_content_fit -- and refreshed whenever a
            # content state settles at a new height.
        self.dialog.finished.connect(remember_window_geometry)
        accepted = self.dialog.exec()
        self.refresh_timer.stop()
        if not accepted:
            return JanaRunOptions(action="cancel")
        return build_options(self.result["action"])


def show_jana_dialog(args: Sequence[str], inflip_path: Optional[Path]) -> JanaRunOptions:
    return _JanaWorkflowWizard(args, inflip_path).run()


def launch_phase_studio_from_jana(
    inflip_path: Optional[Path], options: JanaRunOptions, auto_start: bool = False,
    diagnostic_log: Optional[Callable[[str], None]] = None,
) -> int:
    # Load PySide6 before importing app.py, which initializes Matplotlib QtAgg.
    qt = _qt_imports()
    QApplication = qt["QApplication"]

    from phase_studio.app import (
        IterativeSuperflipPipelineQtGUI,
        apply_phase_studio_app_icon,
        create_startup_splash,
        initialize_main_window,
        parse_inflip_settings,
    )

    handoff_import: Optional[JanaHandoffImport] = None
    if inflip_path is not None:
        if not inflip_path.is_file():
            raise FileNotFoundError(f"Jana2020 .inflip file not found: {inflip_path}")
        parsed = parse_inflip_settings(inflip_path)
        handoff_import = build_jana_handoff_import(inflip_path, options, parsed)

    app = QApplication.instance() or QApplication(sys.argv)
    apply_phase_studio_style(app)
    apply_phase_studio_app_icon(app)
    splash = create_startup_splash()
    splash.show()
    app.processEvents()

    def build_window() -> IterativeSuperflipPipelineQtGUI:
        win = IterativeSuperflipPipelineQtGUI()
        if auto_start:
            # The backend is an engine for the separate Execution window.
            # Keep it off screen even if a dialog or recovery callback calls show().
            from PySide6.QtCore import Qt
            win.setAttribute(Qt.WA_DontShowOnScreen, True)
        # Both Wizard launches that reach this function ("Open full
        # configuration" and Wizard "Phase recycling") are genuinely
        # Wizard-initiated -- set this before any handed-off settings are
        # applied below and before a run can start, so the main window
        # always knows a future completed run is Jana2020-hand-off-eligible,
        # even for a plain "Open full configuration" session that the user
        # drives and completes manually.
        # (Addendum 3.16.18 §1) The dispatcher's no-arguments launch also
        # reaches this function with inflip_path=None: that is the STANDALONE
        # mode without Jana context, not a Wizard launch -- no Jana wizard
        # context, no single-viewer Jana layout, standalone window title and
        # distribution. Jana context requires an actual .inflip hand-off.
        wizard_launched = inflip_path is not None
        if wizard_launched:
            win.jana_wizard_context.launched_from_jana_wizard = True
        if wizard_launched and auto_start:
            # Phase recycling still runs the ordinary full pipeline (start_run()
            # below); this mode only annotates that run as Wizard-initiated so
            # its completion opens the source-specific result selector instead
            # of the ordinary "Send to Jana2020" dialog. The map source was
            # already chosen on the Wizard's second page (superflip_xplor /
            # deblurred_xplor are the only two values that reach this launch
            # path -- see effective_next_cycle_mode() in show_jana_dialog()).
            win.jana_wizard_context.launch_mode = "phase_recycling"
            win.jana_wizard_context.wizard_map_source = (
                "deblurred" if options.use_deblurred_map else "superflip"
            )
            win.jana_wizard_context.autosolve_option = options.autosolve_option or (
                "B" if options.use_deblurred_map else "A"
            )
            # Fill every EDMA/Superflip setting the dialog and the .inflip don't
            # cover with Phase Studio's own "recommended" preset first, so the
            # values applied below (this Jana2020 run's explicit choices) win.
            win._apply_workflow_preset("recommended")
        elif wizard_launched:
            # "Open full configuration": the user drives the whole workflow
            # manually; no map source is pre-locked and the workflow does not
            # auto-start. Completed runs use the shared result selector.
            win.jana_wizard_context.launch_mode = "full_configuration"
        # The third primary button and window title default to standalone's
        # "Install to Jana2020" / "Phase Studio <version>" at construction;
        # Wizard launch paths above just changed jana_wizard_context, so
        # re-sync both immediately rather than waiting for the next unrelated
        # state change. The no-arguments standalone launch keeps the
        # construction defaults untouched.
        win._sync_jana_action_button()
        win._sync_window_title()
        # 2.0.8 (Addendum 3.15.10 §3): switch the main window to the single
        # SharpED viewer layout now that the Wizard launch context is set.
        if wizard_launched:
            win._apply_jana_comparison_mode()
        if inflip_path is not None and handoff_import is not None:
            splash.set_status("Loading Jana2020 workflow…")
            app.processEvents()
            applied_keys: list[str] = []
            for key, value in handoff_import.values.items():
                widget = win.inputs.get(key)
                if widget is not None:
                    win._set_widget_value_from_string(widget, value)
                    applied_keys.append(key)
            # Programmatic hand-off does not fire the interactive signals that
            # normally keep "Crystal metadata source" synced to input_source_mode
            # (PathRow.set_value / QComboBox.setCurrentIndex don't emit on_change /
            # activated), so re-derive it explicitly here.
            win._input_mode_user_changed()
            win._sync_input_source_mode_widgets()
            win._sync_workflow_widgets()
            if 'i_over_sigma_min' not in handoff_import.values:
                win.significance_preferences.reload()
            for line in jana_handoff_log_lines(handoff_import, inflip_path, applied_keys):
                win._append_execution_log(line, subsystem="Jana2020")
            win._append_execution_log(
                f"[Jana2020] Integration · Phase Studio {__version__} · "
                f"launcher {(Path(sys.executable).resolve() if getattr(sys, 'frozen', False) else Path(__file__).resolve())} · "
                f"Superflip {resolve_active_jana_superflip(application_dir()).resolve()}",
                level="DETAIL",
                subsystem="Jana2020",
            )
            if auto_start:
                win._append_execution_log(
                    "[Jana2020] Phase recycling requested · calculation will start automatically",
                    level="DETAIL",
                    subsystem="Jana2020",
                )
            else:
                win._append_execution_log(
                    "After the full workflow finishes, the result selector opens with the recommended cycle and map source preselected; use 'Pass to Jana2020' to complete the handoff.",
                    level="DETAIL",
                    subsystem="Jana2020",
                )
        if wizard_launched:
            win.setWindowTitle(f"Phase Studio {display_version()} for Jana2020")
            win._phase_studio_distribution = 'jana'
        return win

    if auto_start:
        # The full window supplies the established scientific backend, but a
        # Wizard-selected automatic workflow must never display or activate
        # Professional mode. Construct it directly and show only Execution.
        try:
            splash.set_status("Loading Jana2020 workflow…")
            app.processEvents()
            win = build_window()
            from phase_studio.autosolve_window import AutosolveWindow

            execution = AutosolveWindow(
                win,
                options.autosolve_option or ("B" if options.use_deblurred_map else "A"),
                inflip_path=inflip_path,
                workflow_name="Superflip + SharpED",
            )
            from phase_studio.ui_branding import fit_dialog_to_available_screen
            from PySide6.QtCore import QSize
            fit_dialog_to_available_screen(
                execution, QSize(1420, 860), width_fraction=0.92, height_fraction=0.90,
            )
            from phase_studio.ui_branding import transfer_user_foreground
            transfer_user_foreground(
                splash, execution, windows_foreground=True, diagnostic_log=diagnostic_log,
            )
            win.autosolve_dialog_parent = execution
            splash.set_status("Ready")
            win.start_run()
        except Exception as exc:
            splash.close()
            app.processEvents()
            report = build_error_report(
                exc, subsystem="Startup", operation="Initialize Jana2020 workflow",
                extra_details=traceback.format_exc(),
            )
            show_phase_studio_error(None, report)
            return 1
    else:
        win = initialize_main_window(app, splash, build_window)
        if win is None:
            return 1
        from phase_studio.ui_branding import activate_user_launched_window
        activate_user_launched_window(
            win, windows_foreground=True, diagnostic_log=diagnostic_log,
        )
    return int(app.exec())


def launch_autosolve_from_jana(
    inflip_path: Optional[Path], options: JanaRunOptions,
    diagnostic_log: Optional[Callable[[str], None]] = None,
) -> int:
    """Autosolve entry point (2.0.0). Drives the exact same ordinary-cycle
    mechanism the Wizard's "Phase recycling" card already uses
    (reconstruction_mode stays "superflip", Superflip runs every cycle seeded
    by the previous cycle's SharpED-deblurred map, undamped), but the cycle
    budget, any Map Feedback stage transition, and the final Jana2020 handoff
    are all fully automatic -- see IterativeSuperflipPipelineQtGUI's
    _autosolve_on_run_done()/_autosolve_begin_prediction()/
    _autosolve_handoff() in app.py, hooked into the existing "done" queue
    event alongside the manual Wizard/standalone completion paths.

    The full IterativeSuperflipPipelineQtGUI window is constructed here as
    the scientific *backend* only -- it is never shown. The user-visible
    window is the dedicated, simplified AutosolveWindow (autosolve_window.py),
    which borrows its structure-rendering/camera-sync methods and reparents
    its Calculation log and progress-bar widgets from the backend, exactly the
    way create_result_preview_host() already borrows the same methods for
    the Jana2020 result selector -- not a second implementation, and not the
    full multi-tab configuration GUI."""
    if inflip_path is None:
        raise ValueError("Autosolve requires a Jana2020 .inflip file.")
    qt = _qt_imports()
    QApplication = qt["QApplication"]

    from phase_studio.app import (
        AdaptiveCyclePolicy,
        IterativeSuperflipPipelineQtGUI,
        apply_phase_studio_app_icon,
        create_startup_splash,
        parse_inflip_settings,
    )
    from phase_studio.autosolve_window import AutosolveWindow

    inflip_path = Path(inflip_path)
    if not inflip_path.is_file():
        raise FileNotFoundError(f"Jana2020 .inflip file not found: {inflip_path}")
    parsed = parse_inflip_settings(inflip_path)
    handoff_import = build_jana_handoff_import(inflip_path, options, parsed)

    autosolve_option = options.autosolve_option or "A"
    # Autosolve's configuration is not user-editable, so these override both
    # the .inflip and whatever the Wizard's own leftover settings happen to
    # hold -- see the plan's mechanism section for why each value is exactly
    # this (undamped feed-forward of the latest SharpED map, EDMA every
    # cycle for both sources, an initial five-cycle fixed budget).
    # Both historical goals share one phase search -- Superflip + SharpED
    # UNIVERSAL, feeding the SharpED map's EDMA STRUCTURE forward
    # as the next Superflip model (the existing deblurred_edma_cif mode),
    # EDMA at 1.0 sigma on BOTH sides (Superflip / Charge-flipping solution and the
    # SharpED structure fed forward). See phase_studio/autosolve_review.py.
    from phase_studio.autosolve_review import (
        OBSERVED_THRESHOLD_SIGMA, PHASE_SEARCH_MODEL, PREDICTED_THRESHOLD_SIGMA,
    )

    autosolve_overrides = {
        "cycles": "5",
        "run_sharped": "true",
        "sharped_model": PHASE_SEARCH_MODEL,
        "modelfile_source": "deblurred_edma_cif",
        "damping_factor": "1.0",
        "run_edma_superflip": "true",
        "run_edma_deblurred": "true",
        "plimit_superflip": f"{OBSERVED_THRESHOLD_SIGMA:.2f}",
        "plimit_deblur": f"{PREDICTED_THRESHOLD_SIGMA:.2f}",
        "map_export_format": "jana",
    }
    values = dict(handoff_import.values)
    values.update(autosolve_overrides)

    app = QApplication.instance() or QApplication(sys.argv)
    apply_phase_studio_style(app)
    apply_phase_studio_app_icon(app)
    splash = create_startup_splash()
    splash.show()
    app.processEvents()

    def build_backend() -> IterativeSuperflipPipelineQtGUI:
        # The full GUI class, used purely as the scientific engine (RunConfig/
        # PipelineState/_run_pipeline_cycles/EDMA/SharpED/ranking/handoff) --
        # never shown. Constructing it fully (rather than a stripped-down
        # subset) is what makes reusing its existing widgets/methods for
        # AutosolveWindow safe: nothing in this class assumes it is visible
        # (confirmed: no isVisible()/screen()/showEvent() usage anywhere),
        # and its own internal 50ms QTimer already drives _poll_queue
        # regardless of .show() ever being called -- the same pattern
        # _get_backing_window() already uses for "Advanced" pages.
        win = IterativeSuperflipPipelineQtGUI()
        from PySide6.QtCore import Qt
        win.setAttribute(Qt.WA_DontShowOnScreen, True)
        win.jana_wizard_context.launched_from_jana_wizard = True
        win.jana_wizard_context.launch_mode = "autosolve"
        win.jana_wizard_context.autosolve_option = autosolve_option
        win.jana_wizard_context.wizard_map_source = "superflip" if autosolve_option == "A" else "deblurred"
        # 2.0.8 (Addendum 3.15.10 §3): single SharpED viewer for Wizard
        # launches also on the autosolve backing window.
        win._apply_jana_comparison_mode()
        win._apply_workflow_preset("recommended")
        # 2.0.0: EDMA threshold mode for BOTH sources from one central
        # constant (phase_studio/edma_threshold.py). "manual" uses the
        # plimit_* overrides below; "auto" calibrates per map and uses them
        # only as the fallback. See AUTOSOLVE_EDMA_THRESHOLD_MODE for why
        # 2.0.0 ships manual.
        from phase_studio.edma_threshold import AUTOSOLVE_EDMA_THRESHOLD_MODE, EDMA_THRESHOLD_MODE_AUTO

        win.edma_threshold_mode = AUTOSOLVE_EDMA_THRESHOLD_MODE
        applied_keys: list[str] = []
        for key, value in values.items():
            widget = win.inputs.get(key)
            if widget is not None:
                win._set_widget_value_from_string(widget, value)
                applied_keys.append(key)
        win._input_mode_user_changed()
        win._sync_input_source_mode_widgets()
        win._sync_workflow_widgets()
        for line in jana_handoff_log_lines(handoff_import, inflip_path, applied_keys):
            win._append_execution_log(line, subsystem="Jana2020")
        win._append_execution_log(
            f"[Jana2020] SharpED Autosolve requested -- the shared phase search "
            f"(Superflip + SharpED '{PHASE_SEARCH_MODEL}') starts "
            "automatically. When it converges, an initial atomic model is generated from the best "
            "Charge-flipping solution map and Review opens: tune the EDMA thresholds, recalculate, or pass "
            "the result you choose to Jana2020.",
            level="DETAIL",
            subsystem="Jana2020",
        )
        if win.edma_threshold_mode == EDMA_THRESHOLD_MODE_AUTO:
            threshold_text = (
                "Auto, calibrated per map "
                f"(fallback {float(autosolve_overrides['plimit_superflip']):g} σ after Superflip, "
                f"{float(autosolve_overrides['plimit_deblur']):g} σ after SharpED)"
            )
        else:
            threshold_text = (
                f"{float(autosolve_overrides['plimit_superflip']):g} σ after Superflip, "
                f"{float(autosolve_overrides['plimit_deblur']):g} σ after SharpED"
            )
        win._append_execution_log(
            f"[Autosolve] EDMA threshold: {threshold_text}",
            level="DETAIL",
            subsystem="Autosolve",
        )
        return win

    try:
        splash.set_status("Loading Jana2020 workflow…")
        app.processEvents()
        backend = build_backend()
        splash.close()
        backend._autosolve_stage = "search"
        backend._autosolve_policy = AdaptiveCyclePolicy(
            backend._active_validation_profile(), initial=5, block_size=3,
        )
        backend.start_run()
        if str(getattr(backend, "_run_status", "")).upper() != "RUNNING":
            backend.close()
            return 1
        splash.set_status("Finalizing workspace…")
        app.processEvents()
        autosolve_win = AutosolveWindow(backend, autosolve_option, inflip_path=inflip_path)
        from phase_studio.ui_branding import fit_dialog_to_available_screen
        from PySide6.QtCore import QSize
        fit_dialog_to_available_screen(
            autosolve_win, QSize(1420, 860), width_fraction=0.92, height_fraction=0.90,
        )
        from phase_studio.ui_branding import activate_user_launched_window
        activate_user_launched_window(
            autosolve_win, windows_foreground=True, diagnostic_log=diagnostic_log,
        )
        app.processEvents()
        splash.set_status("Ready")
        splash.finish(autosolve_win)
    except Exception as exc:
        splash.close()
        app.processEvents()
        report = build_error_report(
            exc,
            subsystem="Startup",
            operation="Initialize Autosolve",
            extra_details=traceback.format_exc(),
        )
        show_phase_studio_error(None, report)
        return 1

    return int(app.exec())


def main(argv: Optional[Sequence[str]] = None) -> int:
    # PyInstaller onefile starts a parent bootloader and a child application.
    # A spawned multiprocessing worker must be consumed before any diagnostic
    # or GUI routing; otherwise its private arguments can open another GUI.
    from multiprocessing import freeze_support
    freeze_support()

    diagnostic_args=list(sys.argv if argv is None else argv)
    if '--packaging-acceptance' in diagnostic_args:
        from phase_studio.packaging_acceptance import run
        return run(diagnostic_args[diagnostic_args.index('--packaging-acceptance')+1])
    argv = list(sys.argv if argv is None else argv)
    args = argv[1:]
    if '--update-runtime-check' in args:
        from phase_studio.update_runtime import frozen_check
        return frozen_check(args[args.index('--update-runtime-check')+1])
    if "--release-ui-check" in args:
        index = args.index("--release-ui-check")
        from phase_studio.release_diagnostics import run_release_ui_check
        return run_release_ui_check(args[index + 1])
    if "--credential-self-check" in args:
        index = args.index("--credential-self-check")
        from phase_studio.oauth_diagnostics import run_credential_check
        return run_credential_check(args[index + 1], args[index + 2])
    if "--version" in args:
        from phase_studio.version import VERSION
        # Keep --version EXACTLY the version string: packaging diagnostics
        # and tests assert strict equality. Build identity is exposed via
        # the separate --build-id flag, the About dialog and the run log
        # (Addendum 3.16.15 §3.1).
        print(VERSION)
        return 0
    if "--build-id" in args:
        from phase_studio.build_identity import build_line
        print(build_line())
        return 0
    for flag in ("--oauth-self-check", "--oauth-sign-in-check"):
        if flag in args:
            index = args.index(flag)
            if index + 1 >= len(args):
                raise ValueError(flag + " requires an output JSON path")
            from phase_studio.oauth_diagnostics import run_oauth_check
            return run_oauth_check(args[index + 1], interactive=flag == "--oauth-sign-in-check")
    if "--brand-font-check" in args:
        index = args.index("--brand-font-check")
        if index + 1 >= len(args):
            raise ValueError("--brand-font-check requires an output JSON path")
        from PySide6.QtWidgets import QApplication
        from phase_studio.ui_branding import phase_studio_brand_runtime_report
        app = QApplication.instance() or QApplication([sys.argv[0]])
        apply_phase_studio_style(app)
        output = Path(args[index + 1]).expanduser().resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(phase_studio_brand_runtime_report("jana-wrapper"), indent=2, sort_keys=True),
            encoding="utf-8",
        )
        return 0
    exe_dir = application_dir()
    initial_cwd = Path.cwd().resolve()
    inflip_info = find_inflip_arg(args, initial_cwd)
    inflip_path = inflip_info[1].expanduser().resolve() if inflip_info else None
    logger = create_jana_logger(inflip_path)
    try:
        logger("Phase Studio Jana Superflip wrapper started")
        logger(f"Jana project: {inflip_path.parent if inflip_path is not None else 'unavailable; using safe temporary log'}")
        logger(f"Input: {inflip_path if inflip_path is not None else 'not supplied'}")
        logger(f"Project log: {logger.log_path}")
        log_wrapper_runtime_identity(logger)
        logger(f"Executable dir: {exe_dir}")
        logger(f"Initial working dir (diagnostic only): {initial_cwd}")
        logger(f"Received arguments count: {len(args)}")
        for i, arg in enumerate(args, 1):
            logger(f"arg[{i}] = {arg}")
        if args and inflip_path is None:
            raise ValueError(
                "The Jana2020 launcher arguments do not contain a readable .inflip file. "
                "Phase Studio will not substitute standalone mode for an invalid Jana2020 request."
            )
        if not args:
            logger("No arguments; opening Phase Studio GUI.")
            return launch_phase_studio_from_jana(
                None, JanaRunOptions(action="edit"), diagnostic_log=logger,
            )

        if inflip_path is not None:
            validate_startup_inflip(inflip_path)
        options = show_jana_dialog(args, inflip_path)
        if options.action == "cancel":
            logger("Cancelled by user.")
            return 1
        if options.action == "edit":
            logger("Opening full Phase Studio GUI.")
            return launch_phase_studio_from_jana(
                inflip_path, options, diagnostic_log=logger,
            )
        if options.action == "recycle":
            logger("Phase recycling requested; running it through the full Phase Studio workflow.")
            return launch_phase_studio_from_jana(
                inflip_path, options, auto_start=True, diagnostic_log=logger,
            )
        if options.action == "autosolve":
            logger(f"Autosolve requested (option {options.autosolve_option!r}); starting the adaptive search.")
            # The dedicated Autosolve window presents the shared backend's
            # adaptive cycle budget, Map Feedback transition, and Jana2020
            # handoff without exposing the full configuration window.
            return launch_autosolve_from_jana(
                inflip_path, options, diagnostic_log=logger,
            )
        # Both single-pass workflows ("run": Superflip only and Superflip +
        # SharpED) use the original lightweight console/wrapper path -- no main
        # window. Only Phase recycling (above) opens the full Phase Studio GUI.
        code = run_jana_superflip(args, options, logger)
        logger("Wrapper finished")
        return int(code)
    except Exception as exc:
        report = build_error_report(
            exc,
            subsystem="Jana2020",
            operation="Run Jana2020 calculation",
            extra_details=traceback.format_exc(),
        )
        logger(f"[ERROR][{report.subsystem}] {report.title}.")
        logger(report.diagnostic_block())
        try:
            qt = _qt_imports()
            QApplication = qt["QApplication"]
            app = QApplication.instance() or QApplication([sys.argv[0]])
            apply_phase_studio_style(app)
            if report.category == "sharped_authentication":
                from phase_studio import requirements as reqs
                from phase_studio.requirements_ui import show_requirement_remediation_dialog

                shared = qt["QSettings"]("PhaseStudio", "PhaseStudio")
                current = credential_store.load_settings(shared)
                status = reqs.RequirementStatus(
                    kind=reqs.RequirementKind.SHARPED,
                    state=reqs.RequirementState.TOKEN_REJECTED,
                )
                classified = reqs._classify_sharped_error(RuntimeError(report.technical_details))
                if classified.state in {reqs.RequirementState.TOKEN_REJECTED, reqs.RequirementState.ACCESS_DENIED}:
                    status = classified
                token = show_requirement_remediation_dialog(None, status, current)
                if token is not None:
                    shared.remove("inputs/sharped_api_token")
                    shared.sync()
            else:
                show_phase_studio_error(None, report)
        except Exception:
            pass
        return 1
    finally:
        logger.close()


if __name__ == "__main__":
    raise SystemExit(main())
