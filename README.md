# FoxScape

A personal web browser, built from Mozilla's open source Firefox code, with its own name, look,
start page and privacy settings. uBlock Origin and Bitwarden install themselves on the first start.

FoxScape is not officially associated with Mozilla or its products.

## Change it

| What | Where |
| --- | --- |
| Name | `browser.json` |
| Icon | `custom/icon.png` (1024 x 1024) |
| Colors of the window | `custom/look.css` |
| Start page | `custom/start.html`, `start.css`, `start.js` |
| Privacy settings and extensions | `custom/policies.json` ([all settings](https://firefox-admin-docs.mozilla.org/reference/policies/)) |
| Build options | `mozconfig` |

## Build it

GitHub builds the Windows version after each change on `main`, or by hand under **Actions > Build >
Run workflow**. The finished zip is at the bottom of the run's page. Unpack it anywhere and start
`foxscape.exe`.

The steps are in `.github/workflows/build.yml`: get Mozilla's source, run `customize.py`, compile,
run `finish.py`.

## Good to know

- There are no automatic updates yet: security fixes only arrive with a new build.
- The program isn't signed, so Windows warns on the first start.
- Google's list of dangerous sites (Safe Browsing) needs a key from Google, which this build doesn't have.

## License

The files here are under the Mozilla Public License 2.0, see `LICENSE`.
