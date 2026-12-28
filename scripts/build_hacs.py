"""Build a release ZIP for extraction directly into the integration directory."""

import argparse
import json
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components/spectrum"


def build(tag: str | None) -> None:
    """Package tracked component files with the manifest at the archive root."""
    config = json.loads((ROOT / "hacs.json").read_text())
    manifest = json.loads((COMPONENT / "manifest.json").read_text())
    if config.get("zip_release") is not True or config.get("filename") != "hacs.zip":
        raise ValueError("Expected hacs.json to select hacs.zip")
    if manifest["domain"] != COMPONENT.name or not manifest["version"]:
        raise ValueError("Invalid component domain or version")
    if tag is not None and tag.removeprefix("v") != manifest["version"]:
        raise ValueError("Release tag does not match manifest version")

    # Local credentials, caches and other untracked files must stay out of releases.
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=COMPONENT)
    files = {name: COMPONENT / name for name in tracked.decode().split("\0") if name}
    files["LICENSE"] = ROOT / "LICENSE"
    if not {"manifest.json", "__init__.py", "translations/en.json"} <= files.keys():
        raise ValueError("Incomplete integration")
    output = ROOT / "dist/hacs.zip"
    output.parent.mkdir(exist_ok=True)
    with ZipFile(output, "w") as archive:
        for name, source in sorted(files.items()):
            if source.is_symlink() or not source.is_file():
                raise ValueError(f"Missing or linked file: {name}")
            entry = ZipInfo(name)
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, source.read_bytes(), compress_type=ZIP_DEFLATED)
    with ZipFile(output) as archive:
        if archive.namelist() != sorted(files) or archive.testzip() is not None:
            raise ValueError("Invalid HACS archive")
    print(f"Verified {output.name} with {len(files)} files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", help="Require this release tag to match the manifest")
    build(parser.parse_args().tag)
