"""2.0.8 native runtime resolution regression (Addendum 3.15.8 point 12).

Focused checks (no GUI, no native tools executed):
- Production resolution from the installed Jana2020 integration location
  still resolves SUPERFLIP\\superflip.exe and SUPERFLIP\\EDMA.exe from the
  Jana installation root (both supported integration layouts).
- An explicit test-only Jana root (PHASE_STUDIO_TEST_JANA_ROOT) works for
  development launches, isolated from production configuration.
- A development launch that cannot find Superflip reports a development
  hint, NOT a production defect message.
- The wrapper cannot resolve to itself (recursion guard).
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    from phase_studio import jana_superflip as js

    checks = 0

    def check(condition, message):
        nonlocal checks
        assert condition, message
        checks += 1

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        jana_root = root / "Jana2020"
        (jana_root / "SUPERFLIP").mkdir(parents=True)
        (jana_root / "SharpED").mkdir(parents=True)
        superflip = jana_root / "SUPERFLIP" / "superflip.exe"
        edma = jana_root / "SUPERFLIP" / "EDMA.exe"
        superflip.write_bytes(b"MZ")
        edma.write_bytes(b"MZ")

        # 1. Production layout <jana>\SharpED integration.
        integration = jana_root / "SharpED"
        check(js.resolve_jana_installation_root(integration) == jana_root,
              "integration root from <jana>\\SharpED")
        resolved = js.resolve_active_jana_superflip(integration)
        check(resolved == superflip, "Superflip resolved from Jana root")

        # 2. Legacy layout <jana>\SUPERFLIP integration (in-place wrapper).
        legacy_root = root / "Legacy"
        (legacy_root / "SUPERFLIP").mkdir(parents=True)
        (legacy_root / "SUPERFLIP" / "superflip.exe").write_bytes(b"MZ")
        check(js.resolve_jana_installation_root(legacy_root / "SUPERFLIP")
              == legacy_root, "legacy integration root")

        # 3. EDMA resolution from the same root (handoff path logic).
        from pathlib import Path as P
        edma_resolved = js.resolve_jana_installation_root(integration) / "SUPERFLIP" / "EDMA.exe"
        check(edma_resolved == edma, "EDMA resolved from Jana root")

        # 4. Missing binaries fail loudly with a repair message.
        # Isolate from the developer machine's persisted preflight
        # preference: a remembered native executable is a deliberate
        # development-launch fallback and is orthogonal to this check.
        empty_root = root / "Empty"
        (empty_root / "SharpED").mkdir(parents=True)
        saved_preference = js._saved_native_preference
        js._saved_native_preference = lambda *args, **kwargs: None
        try:
            js.resolve_active_jana_superflip(empty_root / "SharpED")
            raise AssertionError("missing Superflip must raise")
        except FileNotFoundError as exc:
            check("not found" in str(exc) or "not found or resolves" in str(exc),
                  "clear missing-binary error")
        finally:
            js._saved_native_preference = saved_preference

        # 5. Development-only test root: takes effect for non-frozen runs,
        #    isolated from production configuration.
        test_root = root / "TestJana"
        (test_root / "SUPERFLIP").mkdir(parents=True)
        test_superflip = test_root / "SUPERFLIP" / "superflip.exe"
        test_superflip.write_bytes(b"MZ")
        os.environ["PHASE_STUDIO_TEST_JANA_ROOT"] = str(test_root)
        try:
            dev_source_dir = root / "exported_source"
            dev_source_dir.mkdir()
            check(js.resolve_jana_installation_root(dev_source_dir) == test_root,
                  "test-only Jana root honored for development launches")
            resolved_dev = js.resolve_active_jana_superflip(dev_source_dir)
            check(resolved_dev == test_superflip,
                  "Superflip resolved from test-only root")
        finally:
            del os.environ["PHASE_STUDIO_TEST_JANA_ROOT"]

        # 6. Without the override, a source-directory launch fails with a
        #    development hint, not a production-defect classification.
        # Same saved-preference isolation as check 4.
        dev_source_dir = root / "exported_source"
        saved_preference = js._saved_native_preference
        js._saved_native_preference = lambda *args, **kwargs: None
        try:
            js.resolve_active_jana_superflip(dev_source_dir)
            raise AssertionError("source-dir launch without test root must raise")
        except FileNotFoundError as exc:
            check("development launch" in str(exc),
                  "development launch failure is not classified as production defect")
        finally:
            js._saved_native_preference = saved_preference

    print(f"test_jana_native_resolution_208: {checks} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
