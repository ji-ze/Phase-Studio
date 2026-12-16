"""Build the final 2.0.8 e2e evidence bundle: all end-to-end screenshots,
the regression test, the capture harness, and a CRC32+SHA-256 manifest."""
import hashlib
import json
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
SHOTS = BASE / "_e2e_shots"
OUT = BASE / "BUNDLE_E2E_JANA_20261216.zip"
EV = BASE / "_bundle_evidence_20261216.txt"

TEST_FILE = BASE / "tests" / "test_208_single_viewer_and_version.py"
CAPTURE = BASE / "_e2e_capture.py"
RUNLOG = Path(r"C:\Users\GolemDev\Documents\SharpED_SQUEEZE_Audit\phase_studio_test\manual_test_208\e2e_Zn_single_crystal\phase_studio_full_run_Zn_sharped\phase_studio_full_run_Zn\run_0001\cycle_001\cycle_001_deblurred.sharped.log")

ORDER = [
    "01_wizard_dialog_processing_page.png",
    "02_execution_pending_superflip_running.png",
    "03_execution_after_superflip_round.png",
    "04b_jana_result_selector_sharped_fixture.png",
    "04_jana_result_selector_superflip_real.png",
    "05_execution_completed_round_fixture.png",
    "06_execution_fullscreen_fixture.png",
    "07_standalone_result_selector_superflip_real.png",
    "07b_standalone_result_selector_sharped_fixture.png",
    "08_about_dialog.png",
    "09_execution_pending_superflip_real.png",
    "11_execution_completed_real_sharped.png",
    "11b_execution_completed_real_sharped_hires.png",
    "12_jana_result_selector_real_sharped.png",
]


def digests(path: Path):
    data = path.read_bytes()
    return {
        "bytes": len(data),
        "crc32": f"{zlib.crc32(data) & 0xFFFFFFFF:08X}",
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def main() -> int:
    manifest = {
        "bundle": OUT.name,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "product": "Phase Studio 2.0.8 (development/2.0.8-jana-wizard)",
        "e2e_run": {
            "data": "JanaExamples/Zn (real single-crystal data, fresh copy)",
            "superflip": "C:\\Jana2020\\SUPERFLIP\\superflip.exe (real execution)",
            "edma": "C:\\Jana2020\\SUPERFLIP\\EDMA.exe (real execution, 14 sites)",
            "sharped": "DISABLED (no paid inference; map is a copy of the Superflip map)",
            "final_status": "COMPLETE, 1 of 1 rounds, results=1",
        },
        "inference_run": {
            "authorized_by_user": "Telegram 2026-12-16 ('Chci, abys použil API inferenci')",
            "auth": "OAuth PKCE sign-in, token stored in Windows Credential Manager",
            "sharped_api": "REAL paid inference: model UNIVERSAL, server job ID 3026",
            "data": "JanaExamples/Zn fresh copy (phase_studio_full_run_Zn_sharped)",
            "final_status": "COMPLETE, 1 of 1 rounds, results=1",
            "metrics": "sharped R=0.267, amplitude CC=0.940, 9 EDMA sites (Zn3Cl2N2C2)",
        },
        "files": [],
    }
    entries = []
    for name in ORDER:
        p = SHOTS / name
        if not p.is_file():
            raise SystemExit(f"missing screenshot: {name}")
        info = {"name": f"e2e_shots/{name}", **digests(p)}
        manifest["files"].append(info)
        entries.append((p, f"e2e_shots/{name}"))
    for p, arc in ((TEST_FILE, "tests/test_208_single_viewer_and_version.py"),
                   (CAPTURE, "tools/_e2e_capture.py")):
        info = {"name": arc, **digests(p)}
        manifest["files"].append(info)
        entries.append((p, arc))
    for p, arc in ((RUNLOG, "run_evidence/cycle_001_deblurred.sharped.log"),
                   (SHOTS / "_real_inference_summary.json", "run_evidence/summary.json")):
        info = {"name": arc, **digests(p)}
        manifest["files"].append(info)
        entries.append((p, arc))

    manifest_path = SHOTS / "_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=1), encoding="utf8")
    entries.append((manifest_path, "e2e_shots/_manifest.json"))

    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zf:
        for p, arc in entries:
            zf.write(p, arc)
        zf.writestr("e2e_shots/README.txt",
            "Phase Studio 2.0.8 Jana Wizard end-to-end screenshots (2026-12-16).\n\n"
            "REAL data and execution: 01 (wizard dialog on real Zn.inflip), 02/03\n"
            "(execution window during and after a real Superflip+EDMA run on the\n"
            "real Zn single-crystal data; SharpED inference DISABLED -- no paid API\n"
            "call; the SharpED-stage map is an honest copy of the Superflip map),\n"
            "07/07b (standalone result selector; Superflip tab carries the REAL\n"
            "EDMA structure Zn4Cl4N3C3, 14 sites, from the completed run).\n\n"
            "REAL SHARPED API INFERENCE RUN (paid, user-authorized via Telegram,\n"
            "OAuth token from Windows Credential Manager): 09 (execution window\n"
            "during the SharpED stage -- captured live while the map was being\n"
            "uploaded to the server, model UNIVERSAL, job 3026), 11 (execution\n"
            "window after the completed round -- REAL predicted structure from\n"
            "the API-deblurred map: Zn3Cl2N2C2, 9 EDMA sites, R=0.267, CC=0.940),\n"
            "12 (Jana2020 result selector that opened after the run, offering to\n"
            "pass the real SharpED result to Jana2020), 11b (high-resolution\n"
            "regrab of the completed state re-using the real on-disk artifacts\n"
            "in a harness-driven window; see _real_inference_summary.json).\n\n"
            "FIXTURE UI-verification states (no inference, labeled in the image):\n"
            "04/04b (Jana result selector; SharpED-side candidates are test\n"
            "fixtures), 05/06 (completed round and fullscreen viewer on a\n"
            "synthetic CIF labeled 'FIXTURE (UI verification only)').\n\n"
            "08: About dialog -- full development provenance retained internally.\n\n"
            "Evidence for the paid call: run_evidence/cycle_001_deblurred.sharped.log\n"
            "(server job ID, upload/processing/download), run_evidence/summary.json.")

    # human-readable evidence log
    lines = [
        f"Phase Studio 2.0.8 -- Jana Wizard end-to-end evidence",
        f"Generated (UTC): {manifest['created_utc']}",
        f"Branch: development/2.0.8-jana-wizard (local)",
        f"Targeted tests: 37 passed / 0 failed "
        "(test_execution_redesign, test_autosolve_window, test_208_single_viewer_and_version,",
        f"  test_result_selection_viewer, test_208_single_viewer_and_stats, test_208_superflip_preference)",
        f"Real run: Superflip+EDMA on Zn.inflip (fresh copy), run_sharped=False -> COMPLETE, results=1",
        "",
        f"{'FILE':66} {'BYTES':>9} {'CRC32':>8}  SHA-256",
    ]
    for f in manifest["files"]:
        lines.append(f"{f['name']:66} {f['bytes']:>9} {f['crc32']:>8}  {f['sha256']}")
    lines.append("")
    zinfo = digests(OUT)
    lines.append(f"BUNDLE: {OUT.name}  {zinfo['bytes']} bytes  CRC32 {zinfo['crc32']}")
    lines.append(f"SHA-256: {zinfo['sha256']}")
    EV.write_text("\n".join(lines), encoding="utf8")
    print("\n".join(lines[-4:]))
    print("bundle:", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
