"""Writes update.xml, which tells the installed browsers about the newest build.

Usage: python3 make_update.py ZIP MAR ADDRESS_OF_THE_MAR PAGE_ABOUT_IT OUTPUT_XML
"""
import configparser
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import quoteattr


def main():
    if len(sys.argv) != 6:
        sys.exit(__doc__)
    package, mar, address, page, target = sys.argv[1:]
    with zipfile.ZipFile(package) as z:
        names = [n for n in z.namelist() if n.count("/") == 1 and n.endswith("/application.ini")]
        if len(names) != 1:
            sys.exit(f"expected one application.ini in the package, found {names}")
        ini = configparser.ConfigParser(interpolation=None)
        ini.read_string(z.read(names[0]).decode("utf-8"))
    version, build = ini["App"]["Version"], ini["App"]["BuildID"]
    q = quoteattr
    Path(target).write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<updates>\n'
        f'  <update type="minor" displayVersion={q(version)} appVersion={q(version)} platformVersion={q(version)}'
        f' buildID={q(build)} detailsURL={q(page)}>\n'
        f'    <patch type="complete" URL={q(address)} size="{Path(mar).stat().st_size}"/>\n'
        '  </update>\n</updates>\n', encoding="utf-8")
    print(f"{target}: version {version}, build {build}")


if __name__ == "__main__":
    main()
