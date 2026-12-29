"""Starts a finished build, checks it, and lets it update itself from this computer.

Usage: python3 try_browser.py BROWSER_ZIP SIGNED_MAR
Needs selenium and geckodriver. The build runs in a temporary folder.
"""
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service

HERE = Path(__file__).resolve().parent.parent
SETTINGS = json.loads((HERE / "browser.json").read_text(encoding="utf-8"))
ADDONS = ("uBlock0@raymondhill.net", "{446900e4-71c2-419f-a6a7-df9c091e268b}")
WINDOWS = os.name == "nt"


def serve(folder):
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args):
            super().__init__(*args, directory=str(folder))

        def log_message(self, form, *args):
            print("  server:", form % args)

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}"


def start(program, profile):
    options = Options()
    options.binary_location = str(program)
    for argument in ("-headless", "-profile", str(profile)):
        options.add_argument(argument)
    # Without these two, a browser under remote control never updates.
    options.set_preference("remote.prefs.recommended", False)
    options.set_preference("app.update.disabledForTesting", False)
    options.set_preference("app.update.log", True)
    driver = shutil.which("geckodriver") or str(Path(os.environ["GECKOWEBDRIVER"], "geckodriver.exe"))
    browser = webdriver.Firefox(options=options, service=Service(driver, service_args=["--allow-system-access"], log_output=str(profile) + ".log"))
    browser.set_script_timeout(300)
    return browser


def inside(browser, script, *args):
    """Runs a script with the rights of the browser itself."""
    with browser.context(browser.CONTEXT_CHROME):
        return browser.execute_async_script(
            "const args = [...arguments]; const done = args.pop();"
            "(async () => {" + script + "})().then(done, e => done('ERROR ' + e + ' ' + (e.stack || '')));", *args)


def wait(what, check, seconds):
    end = time.time() + seconds
    while time.time() < end:
        value = check()
        if value:
            return value
        time.sleep(2)
    sys.exit(f"FAILED: {what} (waited {seconds} seconds)")


def look_around(browser):
    agent = browser.execute_script("return navigator.userAgent")
    print("name for websites:", agent)
    if "Firefox/" not in agent or SETTINGS["id"] in agent.lower():
        sys.exit("FAILED: the browser must call itself Firefox to websites")
    name = inside(browser, "return Services.appinfo.name + ' ' + Services.appinfo.version + ' ' + Services.appinfo.appBuildID;")
    print("program:", name)

    def ready():
        return inside(browser, """
          const { AddonManager } = ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");
          const found = await Promise.all(args[0].map(id => AddonManager.getAddonByID(id)));
          return found.every(a => a && a.isActive) && found.map(a => a.name + " " + a.version).join(", ");
        """, list(ADDONS))
    print("extensions:", wait("uBlock Origin and Bitwarden install themselves", ready, 180))


UPDATE = """
  const updates = Cc["@mozilla.org/updates/update-service;1"].getService(Ci.nsIApplicationUpdateService);
  const checker = Cc["@mozilla.org/updates/update-checker;1"].getService(Ci.nsIUpdateChecker);
  await updates.init();
  const result = await checker.checkForUpdates(checker.FOREGROUND_CHECK).result;
  if (!result.succeeded) return "check failed";
  const update = await updates.selectUpdate(result.updates);
  if (!update) return "no update offered";
  return "download " + (await updates.downloadUpdate(update));
"""
STATE = """
  const manager = Cc["@mozilla.org/updates/update-manager;1"].getService(Ci.nsIUpdateManager);
  const ready = await manager.getReadyUpdate();
  if (ready) return "ready " + ready.state + " " + ready.errorCode;
  const loading = await manager.getDownloadingUpdate();
  if (loading) return "loading " + loading.state;
  const old = await manager.getHistory();
  return old.length ? "history " + old[0].state + " " + old[0].errorCode : "nothing";
"""


def prepare(package, mar, folder, build):
    """Unpacks the browser and points it to an update on this computer."""
    with zipfile.ZipFile(package) as z:
        z.extractall(folder / "app")
        ini = z.read(f"{SETTINGS['id']}/application.ini").decode()
    app = folder / "app" / SETTINGS["id"]
    web = folder / "web"
    web.mkdir()
    shutil.copy(mar, web / "update.mar")
    address = serve(web)
    version = next(l.split("=")[1] for l in ini.splitlines() if l.startswith("Version="))
    (web / "update.xml").write_text(
        f'<?xml version="1.0"?><updates><update type="minor" displayVersion="{version}" appVersion="{version}" '
        f'platformVersion="{version}" buildID="{build}"><patch type="complete" URL="{address}/update.mar" '
        f'size="{Path(mar).stat().st_size}"/></update></updates>', encoding="utf-8")
    policies = app / "distribution" / "policies.json"
    text = json.loads(policies.read_text(encoding="utf-8"))
    text["policies"]["AppUpdateURL"] = address + "/update.xml"
    policies.write_text(json.dumps(text), encoding="utf-8")
    profile = folder / "profile"
    profile.mkdir()
    return app / (SETTINGS["id"] + (".exe" if WINDOWS else "")), policies, profile


def stop_all():
    if WINDOWS:
        subprocess.run(["taskkill", "/F", "/T", "/IM", SETTINGS["id"] + ".exe"], capture_output=True)


def update(package, mar, folder, good):
    program, policies, profile = prepare(package, mar, folder, "20990101000000")
    browser = start(program, profile)
    try:
        if good:
            look_around(browser)
        print("update:", inside(browser, UPDATE))
        seen = ""

        def settled():
            nonlocal seen
            state = inside(browser, STATE)
            if state != seen:
                print("  state:", state)
                seen = state
            return state if state.startswith(("ready pending", "ready applied", "ready failed", "history")) else ""
        state = wait("the update is downloaded", settled, 300)
        # "pending" may still become "applied" while it is unpacked in the background.
        for _ in range(60):
            if not state.startswith("ready pending"):
                break
            time.sleep(2)
            state = settled() or state
    finally:
        browser.quit()
    print("starting the browser again to finish the update")
    again = subprocess.Popen([str(program), "-headless", "-profile", str(profile)])
    changed = lambda: SETTINGS["releases"] in policies.read_text(encoding="utf-8") if policies.exists() else False
    if good:
        wait("the update replaced the browser's files", changed, 180)
        print("the update was installed")
    else:
        if "failed" not in state:
            sys.exit(f"FAILED: expected the update to be refused, but its state is {state!r}")
        time.sleep(45)
        if changed():
            sys.exit("FAILED: the browser installed an update with a wrong signature")
        print("the damaged update was refused")
    again.kill()
    stop_all()


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    package, mar = sys.argv[1:]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        for name, good in (("right", True), ("wrong", False)):
            print(f"== update with a {name} signature")
            place = Path(folder, name)
            place.mkdir()
            file = Path(mar)
            if not good:
                data = bytearray(file.read_bytes())
                data[100] ^= 1  # inside the signature
                file = Path(folder, "wrong.mar")
                file.write_bytes(data)
            update(package, file, place, good)
    print("ALL GOOD")


if __name__ == "__main__":
    main()
