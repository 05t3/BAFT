# BAFT

A browser artifact ingestion and analysis tool for Firefox, Chrome, Brave, and Microsoft Edge. It collects browsing history, cookies, bookmarks, downloads, form autofill data, installed extensions, and session data from a browser profile, correlates everything into a single chronological timeline, and produces a styled HTML report plus machine-readable JSON/CSV exports.

Built for forensic analysis, incident response, and CTF/red-team writeups where you need to reconstruct what happened in a browser profile without manually poking through a dozen SQLite databases.

---

## What it does

BAFT runs in three phases:

1. **Ingest** - safely copies the relevant artifact files out of a browser profile directory (read-only, never touches the original profile) into a timestamped output folder.
2. **Parse** - reads each artifact type with the correct format for that browser (SQLite for history/cookies, JSON for bookmarks/manifests, the LZ4-compressed format for Firefox sessions) and normalizes everything into plain Python data structures.
3. **Report** - merges every artifact type from every browser into one timeline sorted by timestamp, then renders an HTML report and a JSON/CSV export.

## What it does **not** do

BAFT does not decrypt saved passwords, cookies, or any other encrypted credential material. Chrome, Brave, Edge, and Firefox all encrypt saved logins using OS-level protections (Windows DPAPI, macOS Keychain, Linux Secret Service / GNOME Keyring, or Firefox's NSS key store). BAFT deliberately stops at identifying that a credential exists and reporting its metadata - host, username field name, encrypted blob length, times used, creation/modification timestamps - without ever attempting to recover the plaintext. This is intentional: a tool that can also decrypt other people's saved passwords is functionally indistinguishable from credential-stealing malware, regardless of the framing it ships under. If you need to inspect your own saved passwords on your own machine, your browser's own settings page (`chrome://settings/passwords`, `about:logins`, etc.) is the right tool for that, since it runs under your own unlocked session.

---

## Supported browsers and artifacts

| Browser | History | Cookies | Bookmarks | Downloads | Form/Autofill | Extensions | Sessions | Browser-specific |
|---|---|---|---|---|---|---|---|---|
| Firefox | ✅ `places.sqlite` | ✅ `cookies.sqlite` | ✅ `places.sqlite` | ✅ `places.sqlite` annotations | ✅ `formhistory.sqlite` | ✅ `extensions.json` | ✅ `sessionstore.jsonlz4` | Typed URLs, saved-login metadata (`logins.json`), preference flags (`prefs.js`) |
| Chrome | ✅ `History` | ✅ `Cookies` | ✅ `Bookmarks` | ✅ `History` (downloads table) | ✅ `Web Data` | ✅ `Extensions/` manifests | - | Keyword/omnibox searches, top sites, credit card metadata |
| Brave | Same as Chrome (Chromium-based) | | | | | | | |
| Edge | Same as Chromium base, plus: | | | | | | | Collections (Edge's pinned-page feature), Edge-specific preference flags, built-in extension identification |

---

## Installation

```bash
git clone https://github.com/05t3/BAFT.git
cd BAFT
pip install lz4 --break-system-packages   # required for Firefox session parsing
```

No other third-party dependencies are required - everything else uses Python's standard library (`sqlite3`, `json`, `argparse`).

**Python version:** 3.10+ (uses modern type hints in a few places; tested on 3.12/3.13).

---

## Usage

### Help

![image](https://gist.github.com/user-attachments/assets/06ad8054-f5d8-44ce-a06f-2bea22a12a2d)

### Auto-detect installed browsers

```bash
python3 main.py --auto
```

This scans the standard profile locations for Firefox, Chrome, Brave, and Edge on the current OS (Linux, macOS, or Windows) and analyzes whatever it finds.

![image](https://gist.github.com/user-attachments/assets/5eab4605-e8a8-4f49-aa73-bb4a140406e0)

### Target a specific profile

```bash
python3 main.py --firefox ~/.mozilla/firefox/abc123.default-release
python3 main.py --chrome  ~/.config/google-chrome/Default
python3 main.py --brave   ~/.config/BraveSoftware/Brave-Browser/Default
python3 main.py --edge    ~/.config/microsoft-edge/Default
```

![image](https://gist.github.com/user-attachments/assets/af7bb9b0-262a-4ebc-927e-2aa9979d0b73)

These flags can be combined in a single run to analyze multiple browsers/profiles at once.

![image](https://gist.github.com/user-attachments/assets/2dfdc663-ee34-454f-af74-2d155ad99d96)

### Analyze a forensic image or evidence copy

If you've already extracted a profile directory from an evidence image, point BAFT at it directly - it doesn't care whether the directory belongs to the current user's live profile or a copied directory from somewhere else:

```bash
python3 main.py --firefox /mnt/evidence/firefox_profile --chrome /mnt/evidence/chrome_profile
```

### Output options

```bash
python3 main.py --auto --output /tmp/case_001       # custom output directory (default: ./output)
python3 main.py --auto --format html                # HTML report only
python3 main.py --auto --format json                # JSON + CSV only
python3 main.py --auto --format both                # both (default)
python3 main.py --auto --verbose                     # show per-file ingestion detail
python3 main.py --auto --no-color                     # disable ANSI colour in terminal output
```

Every run creates a new timestamped subdirectory under the output path:

```
output/
└── baft_20260617_103000/
    ├── artifacts/                     # raw copied artifact files, per browser
    │   ├── firefox/
    │   ├── chrome/
    │   └── edge/
    ├── baft_report.html       # main report
    ├── baft_report.json       # full structured export
    └── timeline.csv                   # flattened timeline for spreadsheet review
```

---

## How browser detection works

`main.py` checks the standard profile paths for each OS:

**Linux**
- Firefox: `~/.mozilla/firefox/<profile>` (also checks Snap install paths)
- Chrome: `~/.config/google-chrome/Default` (and beta/unstable channel variants)
- Brave: `~/.config/BraveSoftware/Brave-Browser/Default`
- Edge: `~/.config/microsoft-edge/Default`

**macOS**
- Firefox: `~/Library/Application Support/Firefox/Profiles/<profile>`
- Chrome: `~/Library/Application Support/Google/Chrome/Default`
- Brave: `~/Library/Application Support/BraveSoftware/Brave-Browser/Default`
- Edge: `~/Library/Application Support/Microsoft Edge/Default`

**Windows**
- Firefox: `%APPDATA%\Mozilla\Firefox\Profiles\<profile>`
- Chrome: `%LOCALAPPDATA%\Google\Chrome\User Data\Default`
- Brave: `%LOCALAPPDATA%\BraveSoftware\Brave-Browser\User Data\Default`
- Edge: `%LOCALAPPDATA%\Microsoft\Edge\User Data\Default`

For Firefox, BrowserForge collects **every** profile whose folder name contains `.default` (covers `default`, `default-release`, `default-esr`, and any other Mozilla-generated suffix) rather than picking just one. The first match is added under the key `firefox`; additional profiles get suffixed keys such as `firefox-esr` or `firefox-default` so none are silently dropped or overwritten, and each one is fully ingested, parsed, and reported as its own entry. If no `.default`-named folder is found, it falls back to taking any profile-like directory it can find (excluding known non-profile folders like `Crash Reports`, `Pending Pings`, and `Profile Groups`).

---

## Report contents

### HTML report

A dark-themed, single-file HTML report with two tabs:

#### **Artifacts tab**

One collapsible panel per browser, each containing:

- Browsing history (URL, title, visit count, timestamp, visit type, whether it was typed)
- Downloads (target path, source URL, size, completion state, danger classification)
- Search terms (Chromium only - extracted from the omnibox keyword search table)
- Typed URLs (Firefox only)
- Cookies (host, name, last accessed, secure/httpOnly/SameSite flags - values are not decrypted or displayed)
- Saved credential **metadata only** (host, username field, encrypted blob length, timestamps - see "What it does not do" above)
- Form history / autofill values
- Bookmarks (name, URL, folder, date added)
- Edge Collections, where present
- Installed extensions - grouped per extension as:
  ```
  Extension Name                                    vX.Y.Z
  Extension ID        abcdefghijklmnopqrstuvwxyz123456
  Permissions          storage, alarms, tabs, ...
  Host permissions      https://example.com/*, ...  (or "None")
  ```
  Permissions considered high-risk (`<all_urls>`, `tabs`, `webRequest`, `nativeMessaging`, `cookies`, `debugger`, etc.) are highlighted in red.
- Session/tab data (Firefox)
- Forensically interesting preference flags (proxy settings, password-manager state, private-browsing autostart, etc.)

![image](https://gist.github.com/user-attachments/assets/37b09ae2-488e-4731-85c7-c5d70f1b17a1)

#### **Timeline tab** 

Every event from every browser merged into one chronological table, with live filtering by text, severity, event type, and browser.

![image](https://gist.github.com/user-attachments/assets/cbdc2839-a479-4e1e-bd4d-13a756bff6d2)

### JSON export

`baft_report.json` contains the full structured data: metadata about the run, a summary count of every artifact type per browser, the complete parsed artifact set, and the full timeline. Useful for feeding into other tooling or writing custom queries.

### CSV export

`timeline.csv` is a flattened version of the timeline for quick review in a spreadsheet.

---

## Extension name resolution

Some Chromium extensions are localized and don't store a literal name in `manifest.json` - instead they reference a placeholder like `__MSG_extName__`, with the actual string defined in `_locales/<locale>/messages.json`. BAFT resolves this automatically: it reads the manifest's `default_locale`, looks up the corresponding `messages.json`, and substitutes the real name and description. If no matching locale file is found, it falls back to showing the raw placeholder rather than guessing.

---

## Project structure

```
browser-forensics/
├── main.py                    # CLI entry point, browser auto-detection, orchestration
├── core/
│   ├── ingester.py            # Copies artifact files from a profile into the output dir
│   ├── parser.py              # Dispatches parsing to the correct browser-specific module
│   └── timeline.py            # Merges all parsed artifacts into one sorted timeline
├── browsers/
│   ├── firefox.py             # Firefox-specific parsing (places.sqlite, logins.json, etc.)
│   ├── chromium.py            # Shared Chrome/Brave parsing logic
│   └── edge.py                # Extends chromium.py with Edge-specific artifacts
└── reports/
    ├── html_report.py         # Renders the dark-themed HTML report
    └── json_export.py         # Renders JSON + CSV exports
```

`edge.py` subclasses `ChromiumParser` rather than duplicating logic, since Edge is Chromium-based and shares almost the entire artifact schema with Chrome and Brave - it only adds parsing for Collections and Edge-specific preference keys.

---

## Timestamp handling

Different browsers store timestamps in different epochs, and `core/timeline.py` normalizes all of them to UTC `datetime` objects before sorting:

- **Firefox**: microseconds since the Unix epoch (1970-01-01)
- **Chromium (Chrome/Brave/Edge)**: microseconds since the Windows epoch (1601-01-01) - converted by subtracting the fixed delta between 1601 and 1970
- **Unix timestamps** (used in a few Chromium tables like `downloads`): seconds since 1970-01-01

If a timestamp can't be parsed, that record is simply excluded from the timeline (it still appears in the per-artifact tables).

---

## Limitations and honest caveats

- **Live profiles**: if a browser is open while you run BAFT against its profile, SQLite databases may be locked or contain write-ahead-log (WAL) data that hasn't been checkpointed yet. For a clean capture, close the browser first, or work from a profile copy/forensic image.
- **No password decryption**: by design - see above.
- **Firefox session parsing requires `lz4`**: if the `lz4` Python package isn't installed, session data parsing is skipped with a note in the output rather than failing the whole run.
- **Large history tables are capped for display**: the HTML report shows up to 500 history records, 2000 timeline events, etc., per section to keep the report file size and browser rendering reasonable. The full data is always present in the JSON export regardless of display caps.
- **Extension permission risk flags are heuristic**, not a guarantee of malicious behavior. A broad permission like `<all_urls>` is worth investigating, not automatically damning - plenty of legitimate extensions (ad blockers, password managers, translators) need it.

---

## Roadmap

### Browser support
- [ ] Safari support
- [ ] Opera support
- [ ] Vivaldi / Arc / other Chromium forks

### Web UI
- [ ] Local web interface (live progress, browsable results)
- [ ] API-backed parsing instead of one-shot CLI
- [ ] Multi-case / multi-report comparison

### Other ideas
- [ ] Deleted/recovered record carving (SQLite free-page/WAL)
- [ ] Extension permission risk scoring (weighted, not just flagged)
- [ ] Diff mode between two ingests of the same profile
- [ ] YARA/IOC matching against history and downloads
- [ ] PDF report export
- [ ] Encrypted-blob scheme fingerprinting (no decryption)


### Contributing

Contributions are welcome, particularly around the items on the roadmap - Safari/Opera support, the web UI, and deleted-record carving are all good entry points since they're self-contained rather than touching the core pipeline.

**Before opening a PR:**

- New browser support should follow the existing pattern: subclass `ChromiumParser` if the browser is Chromium-based (see `browsers/edge.py` for reference), or write a standalone parser module if it isn't (Safari will need this, since its history/cookie formats are entirely different from both Chromium and Firefox).
- Run the file through `python3 -c "import ast; ast.parse(open('file.py').read())"` before submitting - a couple of past bugs in this project were f-string brace-escaping mistakes in `html_report.py` that a quick parse check would have caught.
- Test against a synthetic profile rather than your own real browser data when possible, so PRs don't accidentally include personal browsing history in a diff or screenshot.

**What won't be merged:** any code that decrypts saved credentials, cookies, or other OS-protected secrets, regardless of the justification. See "What it does not do" above - this is a firm boundary for the project, not a missing feature. Encrypted-blob _metadata_ (host, field name, blob length, timestamps, which encryption scheme protects it) is welcome; plaintext recovery is not.

**Reporting bugs:** include the browser, OS, and ideally a minimal synthetic reproduction (a fake profile directory with the same folder/file structure that triggers the issue) rather than your actual profile data.

---

### License

This project is licensed under the **MIT License** - see `LICENSE` for the full text.


## Disclaimer

This tool is intended for analysis of browser profiles you are authorized to examine - your own systems, systems you have explicit permission to investigate, or lawfully obtained forensic evidence in the course of incident response or authorized penetration testing. Running it against a profile you don't have authorization to access may violate computer misuse laws in your jurisdiction.
