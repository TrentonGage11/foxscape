"""Puts your name, icon, look and start page into Firefox's source code.

Usage: python3 customize.py FIREFOX_SOURCE_FOLDER
It stops with an error if Mozilla changed a place that it edits.
"""
import json
import re
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
CUSTOM = HERE / "custom"


def replace(path, old, new, count=1):
    text = path.read_text(encoding="utf-8")
    found = text.count(old)
    if found != count:
        sys.exit(f"{path}: expected {count} of {old!r}, found {found}")
    path.write_text(text.replace(old, new), encoding="utf-8")


def icon(size, file="icon.png"):
    return Image.open(CUSTOM / file).convert("RGBA").resize((size, size), Image.LANCZOS)


def branding(src, name, app_id):
    folder = src / "browser" / "branding" / app_id
    if folder.exists():
        sys.exit(f"{folder} already exists: start from a clean copy of the source")
    shutil.copytree(src / "browser" / "branding" / "unofficial", folder)

    replace(folder / "configure.sh", "MOZ_APP_DISPLAYNAME=Nightly", f'MOZ_APP_DISPLAYNAME="{name}"')
    replace(folder / "branding.nsi", '"Mozilla Developer Preview"', f'"{name}"', 2)
    replace(folder / "branding.nsi", '"mozilla.org"', f'"{name}"')
    ftl = folder / "locales" / "en-US" / "brand.ftl"
    replace(ftl, "= Nightly\n", f"= {name}\n", 4)
    replace(ftl, "-brand-product-name = Firefox", f"-brand-product-name = {name}")
    replace(ftl, 'trademarkInfo = { " " }',
            "trademarkInfo = Based on Mozilla open source technology. Not officially associated with Mozilla or its products.")
    replace(folder / "locales" / "en-US" / "brand.properties", "=Nightly\n", f"={name}\n", 3)

    # Every picture keeps its size and format, with your icon in the middle.
    for path in sorted(folder.rglob("*")):
        private = path.name == "pbmode.ico" or "private" in path.name.lower()
        file = "icon-private.png" if private else "icon.png"
        if path.suffix == ".png":
            with Image.open(path) as old:
                width, height = old.size
            side = min(width, height)
            picture = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            picture.paste(icon(side, file), ((width - side) // 2, (height - side) // 2))
            picture.save(path)
        elif path.name in ("firefox.ico", "firefox64.ico", "pbmode.ico", "newtab.ico", "newwindow.ico"):
            icon(256, file).save(path, sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
        elif path.name in ("document.ico", "document_pdf.ico"):
            page = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
            ImageDraw.Draw(page).rounded_rectangle((36, 8, 220, 248), 14, fill="#f4fffc", outline="#0f6f86", width=6)
            page.alpha_composite(icon(136), (60, 60))
            page.save(path, sizes=[(s, s) for s in (16, 32, 48, 256)])
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 60" width="400" height="60">'
           '<text x="200" y="44" text-anchor="middle" font-family="system-ui, sans-serif" font-size="40" '
           f'fill="context-fill #eef0ff">{name}</text></svg>\n')
    for wordmark in ("about-wordmark.svg", "firefox-wordmark.svg"):
        (folder / "content" / wordmark).write_text(svg, encoding="utf-8")
    import base64
    import io
    png = io.BytesIO()
    icon(192).save(png, "PNG")
    (folder / "content" / "about-logo.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 192 192" width="192" height="192">'
        f'<image width="192" height="192" href="data:image/png;base64,{base64.b64encode(png.getvalue()).decode()}"/></svg>\n',
        encoding="utf-8")


def identity(src, app_id):
    # Keeps the profile and registry entries apart from an installed Firefox.
    replace(src / "browser" / "moz.configure", 'imply_option("MOZ_APP_VENDOR", "Mozilla")\n',
            f'imply_option("MOZ_APP_VENDOR", "{app_id}")\nimply_option("MOZ_APP_PROFILE", "{app_id}")\n'
            # Websites get the same name as from any Firefox: otherwise some send a basic page, and the visitor stands out.
            'imply_option("MOZ_APP_UA_NAME", "Firefox")\n')


def file_details(src, name):
    # What Windows shows as the maker of the program. The copyright line stays.
    path = src / "browser" / "app" / "module.ver"
    text = path.read_bytes()
    for old, new in ((b"WIN32_MODULE_COMPANYNAME=Mozilla Corporation", f"WIN32_MODULE_COMPANYNAME={name}"),
                     (b"WIN32_MODULE_TRADEMARKS=Firefox is a Trademark of The Mozilla Foundation.",
                      "WIN32_MODULE_TRADEMARKS=Not officially associated with Mozilla or its products.")):
        if text.count(old) != 1:
            sys.exit(f"{path}: expected 1 of {old!r}")
        text = text.replace(old, new.encode())
    path.write_bytes(text)


def defaults(src):
    # The browser never adds itself to Windows startup and doesn't offer Mozilla's logos as its icon.
    prefs = src / "browser" / "app" / "profile" / "firefox.js"
    for pref in ("browser.startup.windowsLaunchOnLogin.enabled", "browser.shell.customIcon.enabled"):
        replace(prefs, f'pref("{pref}", true);', f'pref("{pref}", false);')


def updates(src, app_id, releases):
    # The updater only accepts files signed with the key that belongs to this certificate.
    updater = src / "toolkit" / "mozapps" / "update" / "updater"
    for name in ("release_primary.der", "release_secondary.der"):
        if not (updater / name).exists():
            sys.exit(f"{updater / name} is missing: Mozilla changed the updater")
        shutil.copy(CUSTOM / "update-cert.der", updater / name)
    prefs = src / "browser" / "branding" / app_id / "pref" / "firefox-branding.js"
    replace(prefs, "https://nightly.mozilla.org", releases, 2)


def pages(src):
    for name in ("start.html", "start.css", "start.js"):
        target = src / "browser" / "base" / "content" / name
        if target.exists():
            sys.exit(f"{target} already exists in Firefox: pick another file name")
        shutil.copy(CUSTOM / name, target)
    line = "        content/browser/blanktab.html                 (content/blanktab.html)\n"
    new = "".join(f"        content/browser/{n} (content/{n})\n" for n in ("start.html", "start.css", "start.js"))
    replace(src / "browser" / "base" / "jar.mn", line, line + new)


def about_window(src):
    """Says who makes what: Mozilla makes the code, not this browser."""
    ftl = src / "browser" / "locales" / "en-US" / "browser" / "aboutDialog.ftl"
    replace(ftl, "community-2 = { -brand-short-name } is designed by ",
            "community-2 = { -brand-short-name } is a personal browser, not made or supported by Mozilla. "
            "It is built from the open source code of ")
    replace(ftl, "helpus = Want to help? ", "helpus = Want to help Mozilla? ")
    # The rules and the feedback page there are for Firefox itself.
    window = src / "browser" / "base" / "content" / "aboutDialog.xhtml"
    for old in (' data-l10n-id="bottom-links-terms"/>', ' data-l10n-id="bottom-links-privacy"/>',
                ' data-l10n-id="aboutdialog-submit-feedback"/>'):
        replace(window, old, ' hidden="true"' + old)


def file_types(src):
    """Offers the browser for these too in Windows' Default apps."""
    line = '  WriteRegStr ${RegKey} "$0\\Capabilities\\FileAssociations" "%s"   "Firefox%s$2"\n'
    replace(src / "browser" / "installer" / "windows" / "nsis" / "shared.nsh", line % (".pdf", "PDF"),
            line % (".pdf", "PDF") + "".join(line % (t, "HTML") 
                                          for t in (".xml", ".xsl", ".xslt", ".xsd", ".rdf", ".rss", ".atom", ".json")))


def look(src):
    css = src / "browser" / "themes" / "shared" / "browser-shared.css"
    css.write_text(css.read_text(encoding="utf-8") + "\n" + (CUSTOM / "look.css").read_text(encoding="utf-8"),
                   encoding="utf-8")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1]).resolve()
    settings = json.loads((HERE / "browser.json").read_text(encoding="utf-8"))
    name, app_id = settings["name"], settings["id"]
    if not re.fullmatch(r"[A-Za-z0-9 ]{1,40}", name):
        sys.exit("name: use only letters, digits and spaces")
    if not re.fullmatch(r"[a-z][a-z0-9]{1,20}", app_id):
        sys.exit("id: use only lower-case letters and digits, starting with a letter")
    if app_id in ("official", "unofficial", "nightly", "aurora", "docs") or "firefox" in app_id:
        sys.exit("id: this name is taken by Mozilla")
    branding(src, name, app_id)
    identity(src, app_id)
    file_details(src, name)
    defaults(src)
    updates(src, app_id, settings["releases"])
    pages(src)
    about_window(src)
    file_types(src)
    look(src)
    (src / "mozconfig").write_text((HERE / "mozconfig").read_text(encoding="utf-8").replace("@ID@", app_id),
                                   encoding="utf-8")
    print(f"{name}: source is ready in {src}")


if __name__ == "__main__":
    main()
