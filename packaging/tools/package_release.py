"""Create and verify the public Jana developer ZIP and primary checksums."""
from pathlib import Path
import argparse
import hashlib
import shutil
import tempfile
import zipfile
import runpy

REPO = Path(__file__).resolve().parents[2]
VERSION = runpy.run_path(str(REPO / "phase_studio/version.py"))["VERSION"]


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def package_release(developer: Path, release: Path):
    developer, release = developer.resolve(), release.resolve()
    if developer.name != f"PhaseStudio-Jana2020-{VERSION}":
        raise ValueError("Wrong developer package root")
    if not (developer / "Phase_studio.exe").is_file() or not (developer / "_internal").is_dir():
        raise ValueError("Complete ONEDIR runtime required")
    release.mkdir(parents=True, exist_ok=True)
    archive_path = release / f"PhaseStudio-Jana2020-{VERSION}.zip"
    paths = sorted(path for path in developer.rglob("*") if path.is_file())
    expected = {f"{developer.name}/{p.relative_to(developer).as_posix()}": p for p in paths}
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for relative, path in expected.items():
            archive.write(path, relative)
    with zipfile.ZipFile(archive_path) as archive, tempfile.TemporaryDirectory(dir=release) as temp:
        root = Path(temp).resolve()
        if set(archive.namelist()) != set(expected) or archive.testzip() is not None:
            raise ValueError("ZIP membership or CRC failure")
        for name in archive.namelist():
            if root not in (root / name).resolve().parents:
                raise ValueError("Unsafe archive member")
        archive.extractall(root)
        for relative, path in expected.items():
            if digest(root / relative) != digest(path):
                raise ValueError(f"Extracted runtime differs: {relative}")
    repo = Path(__file__).resolve().parents[2]
    notes = f"RELEASE_NOTES_{VERSION.replace('.', '_')}.md"
    notes_path = repo / notes
    if notes_path.is_file():
        shutil.copyfile(notes_path, release / notes)
    elif str(VERSION).endswith('-development'):
        # Release notes are a release-time artifact; development builds must
        # not carry a fabricated notes file. A missing notes file is therefore
        # expected and acceptable here, while a real release version still
        # fails below.
        pass
    else:
        raise FileNotFoundError(f"Release notes missing for {VERSION}: {notes_path}")
    artifacts = [release / f"PhaseStudio-{VERSION}-x64.exe", archive_path]
    available = [path for path in artifacts if path.is_file()]
    (release / "SHA256SUMS.txt").write_text(
        "".join(f"{digest(path)}  {path.name}\n" for path in available), encoding="ascii",
    )
    print(f"PASS developer ZIP: extracted and verified {len(expected)} files")
    return archive_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--developer", required=True, type=Path)
    parser.add_argument("--release", required=True, type=Path)
    args = parser.parse_args()
    package_release(args.developer, args.release)
