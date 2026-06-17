"""
BAFT - Firefox Artifact Parser
Parses: places.sqlite, cookies.sqlite, formhistory.sqlite,
        logins.json, key4.db, sessionstore.jsonlz4, prefs.js, extensions.json
"""

import sqlite3
import json
import os
import struct
from pathlib import Path
from datetime import datetime


# Firefox timestamps are microseconds since 1970-01-01
def ff_ts_to_iso(microseconds):
    try:
        if microseconds and microseconds > 0:
            return datetime.utcfromtimestamp(microseconds / 1_000_000).isoformat()
    except Exception:
        pass
    return None


class FirefoxParser:
    def __init__(self, verbose: bool = False):
        self.verbose = verbose

    def parse(self, artifact_paths: dict) -> dict:
        results = {}

        if "places.sqlite" in artifact_paths:
            path = artifact_paths["places.sqlite"]
            results["history"]   = self._parse_history(path)
            results["bookmarks"] = self._parse_bookmarks(path)
            results["downloads"] = self._parse_downloads(path)
            results["typed_urls"]= self._parse_typed_urls(path)

        if "cookies.sqlite" in artifact_paths:
            results["cookies"] = self._parse_cookies(artifact_paths["cookies.sqlite"])

        if "formhistory.sqlite" in artifact_paths:
            results["form_history"] = self._parse_formhistory(artifact_paths["formhistory.sqlite"])

        if "logins.json" in artifact_paths:
            results["credentials"] = self._parse_logins(artifact_paths["logins.json"])

        if "key4.db" in artifact_paths:
            results["key_store"] = self._parse_key4(artifact_paths["key4.db"])

        if "sessionstore.jsonlz4" in artifact_paths:
            results["sessions"] = self._parse_session(artifact_paths["sessionstore.jsonlz4"])

        if "prefs.js" in artifact_paths:
            results["preferences"] = self._parse_prefs(artifact_paths["prefs.js"])

        if "extensions.json" in artifact_paths:
            results["extensions"] = self._parse_extensions(artifact_paths["extensions.json"])

        return results

    # ── History ────────────────────────────────────────────────────────────────
    def _parse_history(self, db_path: str) -> list:
        records = []
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("""
                SELECT p.url, p.title, p.visit_count, p.last_visit_date,
                       p.typed, p.hidden, p.frecency,
                       v.visit_date, v.visit_type
                FROM moz_places p
                LEFT JOIN moz_historyvisits v ON p.id = v.place_id
                WHERE p.visit_count > 0
                ORDER BY v.visit_date DESC
                LIMIT 10000
            """)
            for row in cur.fetchall():
                records.append({
                    "url":             row["url"],
                    "title":           row["title"] or "",
                    "visit_count":     row["visit_count"],
                    "last_visit_time": ff_ts_to_iso(row["last_visit_date"]),
                    "visit_time":      ff_ts_to_iso(row["visit_date"]),
                    "visit_type":      self._ff_visit_type(row["visit_type"]),
                    "typed":           bool(row["typed"]),
                    "hidden":          bool(row["hidden"]),
                    "frecency":        row["frecency"],
                    "source":          "firefox/places.sqlite",
                })
            conn.close()
        except Exception as e:
            if self.verbose:
                print(f"      [!] Firefox history parse error: {e}")
        return records

    def _ff_visit_type(self, vtype):
        types = {
            1: "LINK", 2: "TYPED", 3: "BOOKMARK", 4: "EMBED",
            5: "REDIRECT_PERMANENT", 6: "REDIRECT_TEMPORARY",
            7: "DOWNLOAD", 8: "FRAMED_LINK", 9: "RELOAD"
        }
        return types.get(vtype, f"UNKNOWN({vtype})")

    # ── Bookmarks ──────────────────────────────────────────────────────────────
    def _parse_bookmarks(self, db_path: str) -> list:
        records = []
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("""
                SELECT b.title, p.url, b.dateAdded, b.lastModified, b.type
                FROM moz_bookmarks b
                LEFT JOIN moz_places p ON b.fk = p.id
                WHERE b.type = 1
                ORDER BY b.dateAdded DESC
            """)
            for row in cur.fetchall():
                records.append({
                    "title":         row["title"] or "",
                    "url":           row["url"] or "",
                    "date_added":    ff_ts_to_iso(row["dateAdded"]),
                    "last_modified": ff_ts_to_iso(row["lastModified"]),
                    "source":        "firefox/places.sqlite (bookmarks)",
                })
            conn.close()
        except Exception as e:
            if self.verbose:
                print(f"      [!] Firefox bookmarks parse error: {e}")
        return records

    # ── Downloads ──────────────────────────────────────────────────────────────
    def _parse_downloads(self, db_path: str) -> list:
        records = []
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("""
                SELECT p.url, a.content AS annotation,
                       p.last_visit_date AS start_time
                FROM moz_places p
                JOIN moz_annos a ON p.id = a.place_id
                JOIN moz_anno_attributes aa ON a.anno_attribute_id = aa.id
                WHERE aa.name = 'downloads/destinationFileName'
                   OR aa.name = 'downloads/destinationFileURI'
                ORDER BY p.last_visit_date DESC
            """)
            for row in cur.fetchall():
                records.append({
                    "url":        row["url"],
                    "filename":   row["annotation"],
                    "start_time": ff_ts_to_iso(row["start_time"]),
                    "source":     "firefox/places.sqlite (downloads)",
                })
            conn.close()
        except Exception as e:
            if self.verbose:
                print(f"      [!] Firefox downloads parse error: {e}")
        return records

    # ── Typed URLs ─────────────────────────────────────────────────────────────
    def _parse_typed_urls(self, db_path: str) -> list:
        records = []
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("""
                SELECT url, title, visit_count, last_visit_date, typed
                FROM moz_places
                WHERE typed = 1
                ORDER BY last_visit_date DESC
            """)
            for row in cur.fetchall():
                records.append({
                    "url":             row["url"],
                    "title":           row["title"] or "",
                    "visit_count":     row["visit_count"],
                    "last_visit_time": ff_ts_to_iso(row["last_visit_date"]),
                    "typed":           True,
                    "source":          "firefox/places.sqlite (typed_urls)",
                })
            conn.close()
        except Exception as e:
            if self.verbose:
                print(f"      [!] Firefox typed URLs parse error: {e}")
        return records

    # ── Cookies ────────────────────────────────────────────────────────────────
    def _parse_cookies(self, db_path: str) -> list:
        records = []
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("""
                SELECT host, name, value, path, expiry, lastAccessed,
                       creationTime, isSecure, isHttpOnly, sameSite
                FROM moz_cookies
                ORDER BY lastAccessed DESC
            """)
            for row in cur.fetchall():
                records.append({
                    "host":          row["host"],
                    "name":          row["name"],
                    "value":         row["value"],
                    "path":          row["path"],
                    "expiry":        ff_ts_to_iso(row["expiry"] * 1_000_000) if row["expiry"] else None,
                    "last_accessed": ff_ts_to_iso(row["lastAccessed"]),
                    "creation_time": ff_ts_to_iso(row["creationTime"]),
                    "secure":        bool(row["isSecure"]),
                    "httponly":      bool(row["isHttpOnly"]),
                    "samesite":      self._samesite_str(row["sameSite"]),
                    "source":        "firefox/cookies.sqlite",
                })
            conn.close()
        except Exception as e:
            if self.verbose:
                print(f"      [!] Firefox cookies parse error: {e}")
        return records

    def _samesite_str(self, val):
        return {0: "None", 1: "Lax", 2: "Strict"}.get(val, f"Unknown({val})")

    # ── Form History ───────────────────────────────────────────────────────────
    def _parse_formhistory(self, db_path: str) -> list:
        records = []
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("""
                SELECT fieldname, value, timesUsed, firstUsed, lastUsed
                FROM moz_formhistory
                ORDER BY lastUsed DESC
            """)
            for row in cur.fetchall():
                records.append({
                    "field_name":  row["fieldname"],
                    "value":       row["value"],
                    "times_used":  row["timesUsed"],
                    "first_used":  ff_ts_to_iso(row["firstUsed"]),
                    "last_used":   ff_ts_to_iso(row["lastUsed"]),
                    "source":      "firefox/formhistory.sqlite",
                })
            conn.close()
        except Exception as e:
            if self.verbose:
                print(f"      [!] Firefox form history parse error: {e}")
        return records

    # ── Saved Logins (credential blobs) ───────────────────────────────────────
    def _parse_logins(self, json_path: str) -> list:
        records = []
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for login in data.get("logins", []):
                records.append({
                    "hostname":              login.get("hostname"),
                    "http_realm":            login.get("httpRealm"),
                    "form_submit_url":       login.get("formSubmitURL"),
                    "username_field":        login.get("usernameField"),
                    "password_field":        login.get("passwordField"),
                    "encrypted_username":    "** ENCRYPTED BLOB **",
                    "encrypted_password":    "** ENCRYPTED BLOB **",
                    "encrypted_username_len": len(login.get("encryptedUsername", "")),
                    "encrypted_password_len": len(login.get("encryptedPassword", "")),
                    "guid":                  login.get("guid"),
                    "enc_type":              login.get("encType"),
                    "timeCreated":           self._ms_to_iso(login.get("timeCreated")),
                    "timeLastUsed":          self._ms_to_iso(login.get("timeLastUsed")),
                    "timePasswordChanged":   self._ms_to_iso(login.get("timePasswordChanged")),
                    "timesUsed":             login.get("timesUsed"),
                    "note": "Credentials encrypted with NSS/key4.db. Requires NSS library to decrypt.",
                    "source": "firefox/logins.json",
                })
        except Exception as e:
            if self.verbose:
                print(f"      [!] Firefox logins parse error: {e}")
        return records

    def _ms_to_iso(self, ms):
        try:
            if ms:
                return datetime.utcfromtimestamp(ms / 1000).isoformat()
        except Exception:
            pass
        return None

    # ── Key4 DB (credential encryption info) ──────────────────────────────────
    def _parse_key4(self, db_path: str) -> dict:
        info = {
            "note": "key4.db stores NSS key material. Actual decryption requires libnss3.",
            "metadata_tables": [],
            "source": "firefox/key4.db",
        }
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
            info["metadata_tables"] = [row[0] for row in cur.fetchall()]
            conn.close()
        except Exception as e:
            info["error"] = str(e)
        return info

    # ── Session Store ──────────────────────────────────────────────────────────
    def _parse_session(self, session_path: str) -> dict:
        """Parse Firefox's mozlz4-compressed session file."""
        try:
            with open(session_path, "rb") as f:
                magic = f.read(8)
                if magic != b"mozLz40\x00":
                    return {"error": "Invalid mozlz4 magic", "source": session_path}
                compressed = f.read()

            try:
                import lz4.block
                raw = lz4.block.decompress(compressed)
                data = json.loads(raw.decode("utf-8"))
            except ImportError:
                return {
                    "note": "lz4 module not installed. Run: pip install lz4",
                    "source": "firefox/sessionstore.jsonlz4",
                }

            windows = data.get("windows", [])
            session_info = {
                "window_count": len(windows),
                "windows": [],
                "source": "firefox/sessionstore.jsonlz4",
            }

            for win in windows:
                tabs = win.get("tabs", [])
                tab_info = []
                for tab in tabs:
                    entries = tab.get("entries", [])
                    if entries:
                        last = entries[-1]
                        tab_info.append({
                            "url":   last.get("url", ""),
                            "title": last.get("title", ""),
                            "history_depth": len(entries),
                        })
                session_info["windows"].append({
                    "tab_count": len(tabs),
                    "tabs": tab_info,
                })

            return session_info

        except Exception as e:
            if self.verbose:
                print(f"      [!] Session parse error: {e}")
            return {"error": str(e), "source": session_path}

    # ── Preferences ────────────────────────────────────────────────────────────
    def _parse_prefs(self, prefs_path: str) -> list:
        records = []
        INTERESTING = {
            "browser.startup.homepage", "browser.newtab.url",
            "signon.rememberSignons", "network.proxy.type",
            "network.proxy.http", "network.proxy.http_port",
            "network.proxy.socks", "network.proxy.socks_port",
            "security.tls.version.min", "security.tls.version.max",
            "privacy.clearOnShutdown.cookies", "privacy.sanitize.sanitizeOnShutdown",
            "browser.privatebrowsing.autostart",
        }
        try:
            with open(prefs_path, "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    line = line.strip()
                    if not line.startswith("user_pref("):
                        continue
                    try:
                        inner = line[len("user_pref("):-2]
                        comma = inner.index(",")
                        key   = inner[:comma].strip().strip('"')
                        val   = inner[comma+1:].strip().strip('"')
                        forensic_flag = key in INTERESTING
                        records.append({
                            "key":            key,
                            "value":          val,
                            "forensic_flag":  forensic_flag,
                            "source":         "firefox/prefs.js",
                        })
                    except Exception:
                        continue
        except Exception as e:
            if self.verbose:
                print(f"      [!] Firefox prefs parse error: {e}")
        return records

    # ── Extensions ────────────────────────────────────────────────────────────
    def _parse_extensions(self, ext_path: str) -> list:
        records = []
        try:
            with open(ext_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for addon in data.get("addons", []):
                records.append({
                    "id":           addon.get("id"),
                    "name":         addon.get("defaultLocale", {}).get("name", addon.get("id")),
                    "version":      addon.get("version"),
                    "type":         addon.get("type"),
                    "enabled":      addon.get("active", False),
                    "install_date": self._ms_to_iso(addon.get("installDate")),
                    "update_date":  self._ms_to_iso(addon.get("updateDate")),
                    "source_uri":   addon.get("sourceURI", ""),
                    "permissions":  addon.get("userPermissions", {}).get("permissions", []),
                    "source":       "firefox/extensions.json",
                })
        except Exception as e:
            if self.verbose:
                print(f"      [!] Firefox extensions parse error: {e}")
        return records
