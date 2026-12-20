"""Preflight of unusable experimental inputs (Addendum 3.16.19 §2).

Observed 2026-12-20 in the native Jana run: the Jana2020 project
jana_test_in exported a single placeholder reflection (0 0 0, F=0,
sigma=0.1). The input policy counted it as 1 valid nonnegative record,
launched Superflip, and Superflip exited with code 3 after 9 seconds.
The failure was then misattributed to SharpED ("SharpED processing
failed / The SharpED server could not complete the submitted job")
although no SharpED job ever ran -- the local Superflip subprocess
crashed first.

This module locks:
- zero-information reflection sets (all-zero amplitudes, incl. the lone
  Jana placeholder) are refused at preflight with the exact cause and
  the source HKL path;
- non-finite / negative / invalid-width records remain excluded from the
  executed set;
- a local Superflip subprocess failure is attributed to Superflip with
  the native log path, never to the SharpED server.
No arbitrary minimum reflection count is imposed: the rule is
information content (>= 1 nonzero finite amplitude), which is the
scientific requirement of any map-based reconstruction.
"""
from pathlib import Path

import pytest

from phase_studio.app import (
    Reflection,
    REFLECTION_DATA_MODE_FOBS_ZERO_PHASE_SIGMA,
    REFLECTION_DATA_MODE_INTENSITY,
    REFLECTION_DATA_MODE_INTENSITY_FWHM,
    ensure_executable_reflections,
    ensure_informative_reflections,
    filtered_reflections,
)
from phase_studio.error_reporting import build_error_report


def _executed(refl, mode, threshold=0.0):
    return filtered_reflections(refl, mode, threshold)


# --- zero-information sets -------------------------------------------------

def test_lone_jana_placeholder_record_is_refused():
    # Exact signature of the 2026-12-20 native run: (0 0 0, F=0, sigma=0.1).
    refl = [Reflection(0, 0, 0, 0.0, 0.1)]
    cur = _executed(refl, REFLECTION_DATA_MODE_FOBS_ZERO_PHASE_SIGMA)
    assert len(cur) == 1  # the placeholder survives the value policy ...
    with pytest.raises(ValueError) as exc:  # ... but not the preflight
        ensure_informative_reflections(refl, cur, REFLECTION_DATA_MODE_FOBS_ZERO_PHASE_SIGMA)
    msg = str(exc.value)
    assert "no structural information" in msg
    assert "placeholder" in msg
    assert "empty reflection database" in msg
    assert "Superflip was not started" in msg


def test_placeholder_message_carries_the_source_hkl_path():
    refl = [Reflection(0, 0, 0, 0.0, 0.1)]
    cur = _executed(refl, REFLECTION_DATA_MODE_FOBS_ZERO_PHASE_SIGMA)
    with pytest.raises(ValueError) as exc:
        ensure_informative_reflections(
            refl, cur, REFLECTION_DATA_MODE_FOBS_ZERO_PHASE_SIGMA,
            hkl_path=Path("C:/Jana2020/jobs/jana_test_in/run.hkl"),
        )
    assert "jana_test_in" in str(exc.value)


def test_all_zero_amplitudes_are_refused_without_placeholder_hint():
    refl = [Reflection(h, 0, 0, 0.0, 1.0) for h in (1, 2, 3)]
    cur = _executed(refl, REFLECTION_DATA_MODE_INTENSITY)
    assert len(cur) == 3
    with pytest.raises(ValueError) as exc:
        ensure_informative_reflections(refl, cur, REFLECTION_DATA_MODE_INTENSITY)
    msg = str(exc.value)
    assert "zero amplitude" in msg
    assert "3 executed of 3" in msg
    assert "placeholder" not in msg


def test_valid_nonzero_amplitude_set_passes():
    refl = [Reflection(h, 0, 0, float(10 * h), 1.0) for h in (1, 2, 3)]
    cur = _executed(refl, REFLECTION_DATA_MODE_INTENSITY)
    ensure_informative_reflections(refl, cur, REFLECTION_DATA_MODE_INTENSITY)  # no raise


def test_empty_executed_set_is_left_to_the_existing_preflight():
    # ensure_informative_reflections must not double-handle the empty case.
    refl = [Reflection(h, 0, 0, -1.0, 1.0) for h in (1, 2, 3)]  # all negative
    cur = _executed(refl, REFLECTION_DATA_MODE_INTENSITY)
    assert cur == []
    with pytest.raises(ValueError) as exc:
        ensure_executable_reflections(refl, cur, REFLECTION_DATA_MODE_INTENSITY)
    assert "no valid reflections remain" in str(exc.value)


# --- non-finite and invalid-width records stay excluded --------------------

def test_nan_and_inf_amplitudes_are_excluded_from_execution():
    import math
    refl = [
        Reflection(1, 0, 0, float("nan"), 1.0),
        Reflection(2, 0, 0, float("inf"), 1.0),
        Reflection(3, 0, 0, 50.0, 1.0),
    ]
    cur = _executed(refl, REFLECTION_DATA_MODE_INTENSITY)
    assert [r.h for r in cur] == [3]
    ensure_informative_reflections(refl, cur, REFLECTION_DATA_MODE_INTENSITY)  # passes


def test_all_nan_amplitutes_are_refused_at_preflight():
    refl = [Reflection(h, 0, 0, float("nan"), 1.0) for h in (1, 2)]
    cur = _executed(refl, REFLECTION_DATA_MODE_INTENSITY)
    assert cur == []
    with pytest.raises(ValueError) as exc:
        ensure_executable_reflections(refl, cur, REFLECTION_DATA_MODE_INTENSITY)
    assert "non-finite" in str(exc.value)


def test_invalid_powder_widths_are_excluded_and_total_exclusion_is_refused():
    refl = [Reflection(h, 0, 0, 100.0, 0.0) for h in range(1, 151)]
    cur = _executed(refl, REFLECTION_DATA_MODE_INTENSITY_FWHM)
    assert cur == []
    with pytest.raises(ValueError) as exc:
        ensure_executable_reflections(refl, cur, REFLECTION_DATA_MODE_INTENSITY_FWHM)
    assert "FWHM" in str(exc.value)


# --- error attribution: local Superflip failure is not a SharpED failure ----

def test_local_superflip_subprocess_failure_is_attributed_to_superflip():
    # Exact shape of the 2026-12-20 native failure text.
    err = RuntimeError(
        "Command failed with code 3: C:\\Jana2020\\SUPERFLIP\\superflip.exe "
        "cycle_001_superflip.inflip\nLog: C:\\run_0001\\cycle_001\\cycle_001_superflip.log"
    )
    report = build_error_report(err, subsystem="SharpED")
    assert report.subsystem == "Superflip"
    assert report.category == "superflip_runtime"
    assert "Superflip" in report.title
    assert "SharpED" not in report.title
    assert "log" in report.guidance.lower()


def test_sharpED_server_failure_still_attributes_to_sharpED():
    err = RuntimeError("SharpED processing failed: job 12345 rejected by server")
    report = build_error_report(err, subsystem="SharpED")
    assert report.subsystem == "SharpED"
    assert report.category != "superflip_runtime"
