#!/usr/bin/env python3
"""
BAFT - Browser Forensic Artifact Ingestion & Analysis Tool
Supports: Firefox, Chrome, Brave, Microsoft Edge
Author: 05t3
"""

import argparse
import sys
import os
import json
from datetime import datetime
from pathlib import Path

from core.ingester import BrowserIngester
from core.parser import ArtifactParser
from core.timeline import TimelineBuilder
from reports.html_report import HTMLReporter
from reports.json_export import JSONExporter


BANNER = r"""
 /$$$$$$$   /$$$$$$  /$$$$$$$$ /$$$$$$$$
| $$__  $$ /$$__  $$| $$_____/|__  $$__/
| $$  \ $$| $$  \ $$| $$         | $$   
| $$$$$$$ | $$$$$$$$| $$$$$      | $$   
| $$__  $$| $$__  $$| $$__/      | $$   
| $$  \ $$| $$  | $$| $$         | $$   
| $$$$$$$/| $$  | $$| $$         | $$   
|_______/ |__/  |__/|__/         |__/  
    
  Browser Artifact Forensic Toolkit  |  github.com/05t3
  Browsers: Firefox · Chrome · Brave · Microsoft Edge
"""


def parse_args():
    parser = argparse.ArgumentParser(
        description="BAFT - Browser Forensic Artifact Ingestion Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Auto-detect all installed browsers
  python3 main.py --auto

  # Specific profiles
  python3 main.py --firefox ~/.mozilla/firefox/abc123.default
  python3 main.py --chrome ~/.config/google-chrome/Default
  python3 main.py --edge ~/.config/microsoft-edge/Default

  # From forensic image / evidence copy
  python3 main.py --firefox /mnt/evidence/ff_profile --chrome /mnt/evidence/chrome_profile

  # Custom output dir
  python3 main.py --auto --output /tmp/report
        """
    )

    parser.add_argument("--auto",    action="store_true",  help="Auto-detect installed browsers")
    parser.add_argument("--firefox", metavar="PROFILE",    help="Firefox profile directory")
    parser.add_argument("--chrome",  metavar="PROFILE",    help="Chrome profile directory")
    parser.add_argument("--brave",   metavar="PROFILE",    help="Brave profile directory")
    parser.add_argument("--edge",    metavar="PROFILE",    help="Microsoft Edge profile directory")
    parser.add_argument("--output",  metavar="DIR", default="./output", help="Output directory (default: ./output)")
    parser.add_argument("--format",  choices=["html", "json", "both"], default="both")
    parser.add_argument("--no-color",action="store_true",  help="Disable colour output")
    parser.add_argument("--verbose", "-v", action="store_true")

    return parser.parse_args()


# ── Browser profile paths per OS ─────────────────────────────────────────────

def _home():
    return Path.home()

BROWSER_PATHS = {
    "Linux": {
        "firefox": [
            _home() / ".mozilla" / "firefox",
            Path("/snap/firefox/common/.mozilla/firefox"),
        ],
        "chrome": [
            _home() / ".config" / "google-chrome" / "Default",
            _home() / ".config" / "google-chrome-beta" / "Default",
            _home() / ".config" / "google-chrome-unstable" / "Default",
            _home() / "snap" / "chromium" / "current" / ".config" / "chromium" / "Default",
        ],
        "brave": [
            _home() / ".config" / "BraveSoftware" / "Brave-Browser" / "Default",
            _home() / ".config" / "BraveSoftware" / "Brave-Browser-Beta" / "Default",
        ],
        "edge": [
            _home() / ".config" / "microsoft-edge" / "Default",
            _home() / ".config" / "microsoft-edge-beta" / "Default",
            _home() / ".config" / "microsoft-edge-dev" / "Default",
        ],
    },
    "Darwin": {
        "firefox": [
            _home() / "Library" / "Application Support" / "Firefox" / "Profiles",
        ],
        "chrome": [
            _home() / "Library" / "Application Support" / "Google" / "Chrome" / "Default",
            _home() / "Library" / "Application Support" / "Google" / "Chrome Beta" / "Default",
        ],
        "brave": [
            _home() / "Library" / "Application Support" / "BraveSoftware" / "Brave-Browser" / "Default",
        ],
        "edge": [
            _home() / "Library" / "Application Support" / "Microsoft Edge" / "Default",
            _home() / "Library" / "Application Support" / "Microsoft Edge Beta" / "Default",
        ],
    },
    "Windows": {
        "firefox": [
            Path(os.environ.get("APPDATA","")) / "Mozilla" / "Firefox" / "Profiles",
        ],
        "chrome": [
            Path(os.environ.get("LOCALAPPDATA","")) / "Google" / "Chrome" / "User Data" / "Default",
            Path(os.environ.get("LOCALAPPDATA","")) / "Google" / "Chrome SxS" / "User Data" / "Default",
        ],
        "brave": [
            Path(os.environ.get("LOCALAPPDATA","")) / "BraveSoftware" / "Brave-Browser" / "User Data" / "Default",
        ],
        "edge": [
            Path(os.environ.get("LOCALAPPDATA","")) / "Microsoft" / "Edge" / "User Data" / "Default",
            Path(os.environ.get("LOCALAPPDATA","")) / "Microsoft" / "Edge Beta" / "User Data" / "Default",
            Path(os.environ.get("LOCALAPPDATA","")) / "Microsoft" / "Edge Dev" / "User Data" / "Default",
            # Legacy Edge (EdgeHTML/UWP) - pre-Chromium
            Path(os.environ.get("LOCALAPPDATA","")) / "Packages" /
                "Microsoft.MicrosoftEdge_8wekyb3d8bbwe" / "AC",
        ],
    },
}


def detect_browsers() -> dict:
    """Auto-detect installed browser profiles on the current system."""
    import platform
    system = platform.system()
    detected = {}
    paths = BROWSER_PATHS.get(system, BROWSER_PATHS["Linux"])

    for browser, candidates in paths.items():
        for path in candidates:
            if not path.exists():
                continue

            # Firefox profiles directory - collect every profile whose name
            # contains ".default" (covers default, default-release, default-esr,
            # and any other Mozilla-generated suffix), not just one "best" pick.
            if browser == "firefox" and path.is_dir():
                profiles = [p for p in path.iterdir()
                            if p.is_dir()
                            and not p.name.startswith("Crash")
                            and ".default" in p.name]

                if not profiles:
                    # Fallback: no ".default" match found, take any profile-like dir
                    profiles = [p for p in path.iterdir()
                                if p.is_dir() and not p.name.startswith("Crash")
                                and p.name not in ("Pending Pings", "Profile Groups")]

                for p in profiles:
                    # First match becomes "firefox"; additional profiles get
                    # suffixed keys (firefox-esr, firefox-2, ...) so none are
                    # silently dropped or overwritten.
                    suffix = _profile_suffix(p.name)
                    key = "firefox" if "firefox" not in detected else f"firefox-{suffix}"
                    # Avoid key collisions if two profiles produce the same suffix
                    base_key = key
                    n = 2
                    while key in detected:
                        key = f"{base_key}-{n}"
                        n += 1
                    detected[key] = str(p)
                if profiles:
                    break

            elif path.is_dir():
                detected[browser] = str(path)
                break

    return detected


def _profile_suffix(profile_name: str) -> str:
    """
    Derive a short, readable suffix from a Firefox profile folder name for use
    as a dict key, e.g. 'qomedyx8.default-esr' -> 'esr', 'abc123.default' -> 'default'.
    """
    if "." in profile_name:
        tail = profile_name.split(".", 1)[1]
    else:
        tail = profile_name
    # 'default-esr' -> 'esr', 'default-release' -> 'release', 'default' -> 'default'
    if "-" in tail:
        return tail.split("-", 1)[1]
    return tail or "profile"


# ── Colour output ─────────────────────────────────────────────────────────────

class Color:
    RESET  = "\033[0m"
    BOLD   = "\033[1m"
    CYAN   = "\033[96m"
    GREEN  = "\033[92m"
    YELLOW = "\033[93m"
    RED    = "\033[91m"
    PURPLE = "\033[95m"
    DIM    = "\033[2m"

    @classmethod
    def disable(cls):
        for attr in vars(cls):
            if not attr.startswith("_") and isinstance(getattr(cls, attr), str):
                setattr(cls, attr, "")


def log(msg, kind="info"):
    icons  = {"info":"•","ok":"✓","warn":"⚠","err":"✗","section":"▸"}
    colors = {"info":Color.CYAN,"ok":Color.GREEN,"warn":Color.YELLOW,
              "err":Color.RED,"section":Color.PURPLE}
    print(f"  {colors.get(kind,Color.CYAN)}{icons.get(kind,'•')}{Color.RESET} {msg}")


# ─────────────────────────────────────────────────────────────────────────────

def main():
    args = parse_args()
    if args.no_color:
        Color.disable()

    print(Color.PURPLE + BANNER + Color.RESET)

    # ── Resolve targets ──────────────────────────────────────────────────
    targets = {}

    if args.auto:
        log("Auto-detecting browser profiles…", "section")
        targets = detect_browsers()
        if not targets:
            log("No browser profiles found on this system.", "err")
            sys.exit(1)
        for browser, path in targets.items():
            log(f"Found {browser:10s}: {path}", "ok")
    else:
        if args.firefox: targets["firefox"] = args.firefox
        if args.chrome:  targets["chrome"]  = args.chrome
        if args.brave:   targets["brave"]   = args.brave
        if args.edge:    targets["edge"]    = args.edge

    if not targets:
        log("No browser profile specified. Use --auto or --firefox/--chrome/--brave/--edge.", "err")
        sys.exit(1)

    # ── Output directory ─────────────────────────────────────────────────
    output_dir = Path(args.output)
    ts      = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = output_dir / f"baft_{ts}"
    run_dir.mkdir(parents=True, exist_ok=True)
    log(f"Output directory: {run_dir}", "info")

    # ── Ingest ───────────────────────────────────────────────────────────
    print()
    log("INGESTION PHASE", "section")
    ingester = BrowserIngester(str(run_dir), verbose=args.verbose)
    ingested = ingester.ingest(targets)

    # ── Parse ────────────────────────────────────────────────────────────
    print()
    log("PARSING ARTIFACTS", "section")
    parser = ArtifactParser(verbose=args.verbose)
    all_artifacts = {}

    for browser, paths in ingested.items():
        log(f"Parsing {browser} artifacts…", "info")
        artifacts = parser.parse(browser, paths)
        all_artifacts[browser] = artifacts
        for atype, records in artifacts.items():
            count = len(records) if isinstance(records, list) else (1 if records else 0)
            if count:
                log(f"  {atype}: {count} records", "ok")

    # ── Timeline ─────────────────────────────────────────────────────────
    print()
    log("BUILDING TIMELINE", "section")
    timeline = TimelineBuilder()
    merged   = timeline.build(all_artifacts)
    log(f"Timeline events: {len(merged)}", "ok")

    # ── Reports ──────────────────────────────────────────────────────────
    print()
    log("GENERATING REPORTS", "section")

    meta = {
        "tool":         "BAFT",
        "version":      "2.0.0",
        "analyst":      os.environ.get("USER", "analyst"),
        "generated_at": datetime.now().isoformat(),
        "targets":      targets,
    }

    if args.format in ("html", "both"):
        reporter  = HTMLReporter(str(run_dir))
        html_path = reporter.generate(all_artifacts, merged, meta)
        log(f"HTML report : {html_path}", "ok")

    if args.format in ("json", "both"):
        exporter  = JSONExporter(str(run_dir))
        json_path = exporter.export(all_artifacts, merged, meta)
        log(f"JSON export : {json_path}", "ok")

    # ── Summary ──────────────────────────────────────────────────────────
    print()
    log("SUMMARY", "section")
    total = sum(
        len(v) if isinstance(v, list) else (1 if v else 0)
        for bd in all_artifacts.values() for v in bd.values()
    )
    log(f"Browsers analyzed : {', '.join(all_artifacts.keys())}", "info")
    log(f"Total artifacts   : {total:,}", "info")
    log(f"Timeline events   : {len(merged):,}", "info")
    log(f"Reports saved to  : {run_dir}", "info")
    print()
    print(Color.GREEN + "  BAFT complete." + Color.RESET)
    print()


if __name__ == "__main__":
    main()
