"""Prints the newest finished Firefox version, or checks the one given."""
import re
import subprocess
import sys

REPOSITORY = "https://github.com/mozilla-firefox/firefox"


def main():
    wanted = sys.argv[1].strip() if len(sys.argv) > 1 else ""
    if wanted and not re.fullmatch(r"\d+\.\d+(\.\d+)?", wanted):
        sys.exit("version: write it like 162.0 or 162.0.2")
    lines = subprocess.run(["git", "ls-remote", "--tags", "--refs", REPOSITORY, "FIREFOX_*_RELEASE"],
                           check=True, capture_output=True, text=True).stdout.splitlines()
    versions = {}
    for line in lines:
        # Test versions (b3) and long-support versions (esr) don't match.
        match = re.search(r"refs/tags/(FIREFOX_(\d+(?:_\d+){1,2})_RELEASE)$", line)
        if match:
            versions[tuple(int(n) for n in match[2].split("_"))] = match[1]
    pick = tuple(int(n) for n in wanted.split(".")) if wanted else max(versions)
    if pick not in versions:
        sys.exit(f"Mozilla has no finished version {wanted}")
    print("version=" + ".".join(map(str, pick)))
    print("tag=" + versions[pick])


if __name__ == "__main__":
    main()
