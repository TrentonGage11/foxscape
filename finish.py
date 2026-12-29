"""Adds your settings to the finished browser and packs it as one zip.

Usage: python3 finish.py ZIP_FROM_MACH_PACKAGE OUTPUT_ZIP
"""
import json
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    settings = json.loads((HERE / "browser.json").read_text(encoding="utf-8"))
    app_id = settings["id"]
    policies = (HERE / "custom" / "policies.json").read_text(encoding="utf-8")
    policies = policies.replace("@RELEASES@", settings["releases"])
    json.loads(policies)
    with zipfile.ZipFile(sys.argv[1]) as old, zipfile.ZipFile(sys.argv[2], "w", zipfile.ZIP_DEFLATED) as new:
        names = old.namelist()
        programs = [n for n in names if n.count("/") == 1 and n.endswith(f"/{app_id}.exe")]
        if len(programs) != 1:
            sys.exit(f"expected one {app_id}.exe in the package, found {programs}")
        folder = programs[0].split("/")[0]
        target = f"{folder}/distribution/policies.json"
        if target in names:
            sys.exit(f"{target} is already in the package")
        for item in old.infolist():
            with old.open(item) as source, new.open(item, "w") as copy:
                while chunk := source.read(1 << 20):
                    copy.write(chunk)
        new.writestr(target, policies)
    print(f"{sys.argv[2]}: {len(names) + 1} files, start {programs[0]}")


if __name__ == "__main__":
    main()
