# FoxScape

A personal web browser, built from Mozilla's open source Firefox code, with its own name, look,
start page and privacy settings. uBlock Origin and Bitwarden install themselves on the first start.

FoxScape is not officially associated with Mozilla or its products.

## Change it

| What | Where |
| --- | --- |
| Name | `browser.json` |
| Icon | `custom/icon.png` (1024 x 1024) |
| Icon of private windows | `custom/icon-private.png` (1024 x 1024) |
| Colors of the window | `custom/look.css` |
| Start page | `custom/start.html`, `start.css`, `start.js` |
| Privacy settings and extensions | `custom/policies.json` ([all settings](https://firefox-admin-docs.mozilla.org/reference/policies/)) |
| Build options | `mozconfig` |

## Build it

GitHub builds the Windows version after each change on `main`, or by hand under **Actions > Build >
Run workflow**, and publishes it under **Releases**. Unpack the zip anywhere and start `foxscape.exe`.

The steps are in `.github/workflows/build.yml`: get Mozilla's source, run `customize.py`, compile,
run `finish.py`, sign the update, try both on Windows (`tests/try_browser.py`), publish.

## Good to know

- It updates itself: once a day GitHub looks for a new Firefox version, builds it, tries it on Windows and
  publishes it under **Releases**. The browser looks there once a day too, and only accepts files signed
  with the key that belongs to `custom/update-cert.der`. The key is the repository's secret `UPDATE_KEY`.
- GitHub stops the daily check after 60 days without activity in the repository, and sends an e-mail before.
- The program isn't signed, so Windows warns on the first start.
- Google's list of dangerous sites (Safe Browsing) needs a key from Google, which this build doesn't have.

## License

The files here are under the Mozilla Public License 2.0, see `LICENSE`.
