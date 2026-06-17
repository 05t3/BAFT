"""
BAFT - Artifact Ingester
Safely copies browser artifacts to a working directory without modifying originals.
"""

import os
import shutil
from pathlib import Path
from datetime import datetime


# Artifacts to collect per browser type
FIREFOX_ARTIFACTS = [
    "places.sqlite",
    "places.sqlite-wal",
    "places.sqlite-shm",
    "cookies.sqlite",
    "cookies.sqlite-wal",
    "formhistory.sqlite",
    "logins.json",
    "key4.db",
    "cert9.db",
    "sessionstore.jsonlz4",
    "sessionstore-backups",
    "favicons.sqlite",
    "prefs.js",
    "extensions.json",
    "addonStartup.json.lz4",
    "storage",
    "thumbnails",
    "crashes",
    "bookmarkbackups",
]

CHROMIUM_ARTIFACTS = [
    "History",
    "History-journal",
    "Cookies",
    "Cookies-journal",
    "Login Data",
    "Login Data-journal",
    "Login Data For Account",
    "Web Data",
    "Web Data-journal",
    "Bookmarks",
    "Bookmarks.bak",
    "Preferences",
    "Secure Preferences",
    "Local State",
    "Sessions",
    "Local Storage",
    "Extension Cookies",
    "Extension State",
    "Extensions",
    "Network Action Predictor",
    "Shortcuts",
    "Top Sites",
    "Visited Links",
    "Last Session",
    "Last Tabs",
    "Current Session",
    "Current Tabs",
    "TransportSecurity",
    "Download Metadata",
    "Favicons",
    "Media History",
]


class BrowserIngester:
    def __init__(self, output_dir: str, verbose: bool = False):
        self.output_dir = Path(output_dir)
        self.verbose = verbose
        self.ingested = {}

    def ingest(self, targets: dict) -> dict:
        """
        targets: {"firefox": "/path/to/profile", "chrome": "/path/to/profile", ...}
        Returns: {"firefox": {"places.sqlite": "/copied/path", ...}, ...}
        """
        result = {}

        for browser, profile_path in targets.items():
            profile_path = Path(profile_path)

            if not profile_path.exists():
                print(f"  [!] Profile path does not exist: {profile_path}")
                continue

            browser_dir = self.output_dir / "artifacts" / browser
            browser_dir.mkdir(parents=True, exist_ok=True)

            if browser.startswith("firefox"):
                collected = self._collect(profile_path, browser_dir, FIREFOX_ARTIFACTS)
            elif browser in ("chrome", "brave", "chromium"):
                collected = self._collect(profile_path, browser_dir, CHROMIUM_ARTIFACTS)
            elif browser == "edge":
                collected = self._collect(profile_path, browser_dir,
                                          CHROMIUM_ARTIFACTS + EDGE_EXTRA_ARTIFACTS)
            else:
                collected = self._collect(profile_path, browser_dir, CHROMIUM_ARTIFACTS)

            result[browser] = collected

            # Write acquisition metadata
            self._write_meta(browser_dir, browser, profile_path, collected)

        return result

    def _collect(self, source_dir: Path, dest_dir: Path, artifact_names: list) -> dict:
        """Copy artifacts from source to dest. Returns {artifact_name: dest_path}."""
        collected = {}

        for artifact in artifact_names:
            src = source_dir / artifact

            if not src.exists():
                if self.verbose:
                    print(f"      [skip] {artifact} - not found")
                continue

            dest = dest_dir / artifact

            try:
                if src.is_dir():
                    if dest.exists():
                        shutil.rmtree(dest)
                    shutil.copytree(src, dest)
                else:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dest)

                collected[artifact] = str(dest)

                if self.verbose:
                    size = self._size_str(dest)
                    print(f"      [+] {artifact} ({size})")

            except PermissionError:
                print(f"      [!] Permission denied: {artifact} - try running as root or copy manually")
            except Exception as e:
                print(f"      [!] Failed to copy {artifact}: {e}")

        return collected

    def _write_meta(self, dest_dir: Path, browser: str, source_path: Path, collected: dict):
        """Write acquisition metadata JSON."""
        meta = {
            "browser": browser,
            "source_profile": str(source_path),
            "acquisition_time": datetime.now().isoformat(),
            "artifacts_collected": list(collected.keys()),
            "artifact_count": len(collected),
        }
        meta_path = dest_dir / "_acquisition_meta.json"
        import json
        with open(meta_path, "w") as f:
            json.dump(meta, f, indent=2)

    def _size_str(self, path: Path) -> str:
        try:
            if path.is_dir():
                size = sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
            else:
                size = path.stat().st_size
            if size < 1024:
                return f"{size}B"
            elif size < 1024**2:
                return f"{size/1024:.1f}KB"
            else:
                return f"{size/1024**2:.1f}MB"
        except Exception:
            return "?"


# Edge-specific artifacts (on top of Chromium base)
EDGE_EXTRA_ARTIFACTS = [
    "Collections",
    "Edge Preferences",
    "collections_leveldb",
    "EdgeCookies",
    "Shopping List",
    "Wallet",
    "Wallet Data",
    "SmartScreen",
    "data_reduction_proxy_leveldb",
    "tabsearch.db",
]
