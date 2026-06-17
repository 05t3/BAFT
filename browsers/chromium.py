"""
BAFT - Chromium Artifact Parser
Supports: Google Chrome, Brave Browser, Chromium
Parses: History, Cookies, Login Data, Web Data, Bookmarks, Preferences, Extensions
"""

import sqlite3
import json
from pathlib import Path
from datetime import datetime


# Chromium timestamps: microseconds since 1601-01-01 00:00:00 UTC
CHROME_EPOCH_DELTA = 11644473600 * 1_000_000


def chrome_ts(microseconds):
    """Convert Chromium timestamp to ISO string."""
    try:
        if microseconds and microseconds > 0:
            unix_us = microseconds - CHROME_EPOCH_DELTA
            if unix_us > 0:
                return datetime.utcfromtimestamp(unix_us / 1_000_000).isoformat()
    except Exception:
        pass
    return None


def unix_ts(seconds):
    """Convert Unix timestamp to ISO string."""
    try:
        if seconds and seconds > 0:
            return datetime.utcfromtimestamp(seconds).isoformat()
    except Exception:
        pass
    return None


class ChromiumParser:
    def __init__(self, verbose: bool = False):
        self.verbose = verbose

    def parse(self, artifact_paths: dict) -> dict:
        results = {}

        if "History" in artifact_paths:
            results["history"]   = self._parse_history(artifact_paths["History"])
            results["downloads"] = self._parse_downloads(artifact_paths["History"])
            results["searches"]  = self._parse_keyword_searches(artifact_paths["History"])

        if "Cookies" in artifact_paths:
            results["cookies"] = self._parse_cookies(artifact_paths["Cookies"])

        if "Login Data" in artifact_paths:
            results["credentials"] = self._parse_logins(artifact_paths["Login Data"])

        if "Web Data" in artifact_paths:
            results["form_history"] = self._parse_autofill(artifact_paths["Web Data"])
            results["credit_cards"] = self._parse_credit_cards(artifact_paths["Web Data"])

        if "Bookmarks" in artifact_paths:
            results["bookmarks"] = self._parse_bookmarks(artifact_paths["Bookmarks"])

        if "Preferences" in artifact_paths:
            results["preferences"] = self._parse_preferences(artifact_paths["Preferences"])

        if "Top Sites" in artifact_paths:
            results["top_sites"] = self._parse_top_sites(artifact_paths["Top Sites"])

        if "Shortcuts" in artifact_paths:
            results["shortcuts"] = self._parse_shortcuts(artifact_paths["Shortcuts"])

        results["extensions"] = self._find_extensions(artifact_paths)

        return results

    # ── Browsing History ───────────────────────────────────────────────────────
    def _parse_history(self, db_path: str) -> list:
        records = []
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("""
                SELECT u.url, u.title, u.visit_count, u.last_visit_time,
                       u.typed_count, u.hidden,
                       v.visit_time, v.transition
                FROM urls u
                LEFT JOIN visits v ON u.id = v.url
                ORDER BY v.visit_time DESC
                LIMIT 10000
            """)
            for row in cur.fetchall():
                records.append({
                    "url":             row["url"],
                    "title":           row["title"] or "",
                    "visit_count":     row["visit_count"],
                    "last_visit_time": chrome_ts(row["last_visit_time"]),
                    "visit_time":      chrome_ts(row["visit_time"]),
                    "typed_count":     row["typed_count"],
                    "hidden":          bool(row["hidden"]),
                    "transition":      self._transition_type(row["transition"]),
                    "source":          "chromium/History",
                })
            conn.close()
        except Exception as e:
            if self.verbose:
                print(f"      [!] Chromium history parse error: {e}")
        return records

    def _transition_type(self, transition):
        if transition is None:
            return "UNKNOWN"
        core = transition & 0xFF
        types = {
            0: "LINK", 1: "TYPED", 2: "AUTO_BOOKMARK", 3: "AUTO_SUBFRAME",
            4: "MANUAL_SUBFRAME", 5: "GENERATED", 6: "AUTO_TOPLEVEL",
            7: "FORM_SUBMIT", 8: "RELOAD", 9: "KEYWORD", 10: "KEYWORD_GENERATED"
        }
        return types.get(core, f"UNKNOWN({core})")

    # ── Downloads ──────────────────────────────────────────────────────────────
    def _parse_downloads(self, db_path: str) -> list:
        records = []
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("""
                SELECT target_path, referrer, site_url, tab_url,
                       start_time, end_time, received_bytes, total_bytes,
                       state, danger_type, interrupt_reason, mime_type
                FROM downloads
                ORDER BY start_time DESC
            """)
            for row in cur.fetchall():
                records.append({
                    "target_path":     row["target_path"],
                    "url":             row["tab_url"] or row["site_url"] or "",
                    "referrer":        row["referrer"] or "",
                    "start_time":      chrome_ts(row["start_time"]),
                    "end_time":        chrome_ts(row["end_time"]),
                    "received_bytes":  row["received_bytes"],
                    "total_bytes":     row["total_bytes"],
                    "state":           self._dl_state(row["state"]),
                    "danger_type":     self._danger_type(row["danger_type"]),
                    "interrupt_reason":row["interrupt_reason"],
                    "mime_type":       row["mime_type"],
                    "source":          "chromium/History (downloads)",
                })
            conn.close()
        except Exception as e:
            if self.verbose:
                print(f"      [!] Chromium downloads parse error: {e}")
        return records

    def _dl_state(self, state):
        return {0: "IN_PROGRESS", 1: "COMPLETE", 2: "CANCELLED", 3: "INTERRUPTED", 4: "ASYNC_PENDING"}.get(state, str(state))

    def _danger_type(self, dtype):
        return {
            0: "NOT_DANGEROUS", 1: "DANGEROUS_FILE", 2: "DANGEROUS_URL",
            3: "DANGEROUS_CONTENT", 4: "MAYBE_DANGEROUS", 5: "UNCOMMON_CONTENT",
            6: "USER_VALIDATED", 7: "DANGEROUS_HOST", 8: "POTENTIALLY_UNWANTED",
        }.get(dtype, str(dtype))

    # ── Keyword searches ───────────────────────────────────────────────────────
    def _parse_keyword_searches(self, db_path: str) -> list:
        records = []
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            # keyword_search_terms links queries to URL entries
            cur.execute("""
                SELECT u.url, ks.term, u.last_visit_time
                FROM keyword_search_terms ks
                JOIN urls u ON ks.url_id = u.id
                ORDER BY u.last_visit_time DESC
            """)
            for row in cur.fetchall():
                records.append({
                    "search_term":  row["term"],
                    "url":          row["url"],
                    "last_visited": chrome_ts(row["last_visit_time"]),
                    "source":       "chromium/History (search_terms)",
                })
            conn.close()
        except Exception as e:
            if self.verbose:
                print(f"      [!] Chromium search terms parse error: {e}")
        return records

    # ── Cookies ────────────────────────────────────────────────────────────────
    def _parse_cookies(self, db_path: str) -> list:
        records = []
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            # Column names differ across Chrome versions; try both
            try:
                cur.execute("""
                    SELECT host_key, name, encrypted_value, path,
                           expires_utc, last_access_utc, creation_utc,
                           is_secure, is_httponly, samesite, source_scheme
                    FROM cookies
                    ORDER BY last_access_utc DESC
                """)
            except sqlite3.OperationalError:
                cur.execute("""
                    SELECT host_key, name, value, path,
                           expires_utc, last_access_utc, creation_utc,
                           secure AS is_secure, httponly AS is_httponly,
                           samesite, NULL AS source_scheme
                    FROM cookies
                    ORDER BY last_access_utc DESC
                """)

            for row in cur.fetchall():
                enc_val = row["encrypted_value"] if "encrypted_value" in row.keys() else b""
                records.append({
                    "host_key":       row["host_key"],
                    "name":           row["name"],
                    "value":          "** ENCRYPTED (DPAPI/Keychain) **" if enc_val else row.get("value", ""),
                    "encrypted":      bool(enc_val),
                    "encrypted_len":  len(enc_val) if enc_val else 0,
                    "path":           row["path"],
                    "expires_utc":    chrome_ts(row["expires_utc"]),
                    "last_access_utc":chrome_ts(row["last_access_utc"]),
                    "creation_utc":   chrome_ts(row["creation_utc"]),
                    "is_secure":      bool(row["is_secure"]),
                    "is_httponly":    bool(row["is_httponly"]),
                    "samesite":       self._samesite(row["samesite"]),
                    "source":         "chromium/Cookies",
                })
            conn.close()
        except Exception as e:
            if self.verbose:
                print(f"      [!] Chromium cookies parse error: {e}")
        return records

    def _samesite(self, val):
        return {-1: "UNSPECIFIED", 0: "None", 1: "Lax", 2: "Strict"}.get(val, str(val))

    # ── Login Data (Saved Passwords) ───────────────────────────────────────────
    def _parse_logins(self, db_path: str) -> list:
        records = []
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("""
                SELECT origin_url, action_url, username_element, password_element,
                       username_value, password_value,
                       date_created, date_last_used, date_password_modified,
                       times_used, blacklisted_by_user
                FROM logins
                ORDER BY date_last_used DESC
            """)
            for row in cur.fetchall():
                records.append({
                    "origin_url":         row["origin_url"],
                    "action_url":         row["action_url"],
                    "username_element":   row["username_element"],
                    "password_element":   row["password_element"],
                    "username_value":     row["username_value"] or "** ENCRYPTED **",
                    "password_value":     "** ENCRYPTED (AES-256-GCM / DPAPI) **",
                    "encrypted_blob_len": len(row["password_value"]) if row["password_value"] else 0,
                    "date_created":       unix_ts(row["date_created"]),
                    "date_last_used":     unix_ts(row["date_last_used"]),
                    "date_password_modified": unix_ts(row["date_password_modified"]),
                    "times_used":         row["times_used"],
                    "blacklisted":        bool(row["blacklisted_by_user"]),
                    "note": "Passwords encrypted with AES-256-GCM. Key stored in 'Local State' protected by OS keychain (DPAPI/Keychain/SecretService).",
                    "source": "chromium/Login Data",
                })
            conn.close()
        except Exception as e:
            if self.verbose:
                print(f"      [!] Chromium login data parse error: {e}")
        return records

    # ── Autofill (Web Data) ────────────────────────────────────────────────────
    def _parse_autofill(self, db_path: str) -> list:
        records = []
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("""
                SELECT name, value, count, date_created, date_last_used
                FROM autofill
                ORDER BY date_last_used DESC
            """)
            for row in cur.fetchall():
                records.append({
                    "field_name":    row["name"],
                    "value":         row["value"],
                    "times_used":    row["count"],
                    "date_created":  unix_ts(row["date_created"]),
                    "date_last_used":unix_ts(row["date_last_used"]),
                    "source":        "chromium/Web Data (autofill)",
                })
            conn.close()
        except Exception as e:
            if self.verbose:
                print(f"      [!] Chromium autofill parse error: {e}")
        return records

    # ── Credit Cards ───────────────────────────────────────────────────────────
    def _parse_credit_cards(self, db_path: str) -> list:
        records = []
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("""
                SELECT name_on_card, expiration_month, expiration_year,
                       card_number_encrypted, date_modified, use_count, use_date
                FROM credit_cards
            """)
            for row in cur.fetchall():
                records.append({
                    "name_on_card":       row["name_on_card"],
                    "expiration_month":   row["expiration_month"],
                    "expiration_year":    row["expiration_year"],
                    "card_number":        "** ENCRYPTED BLOB **",
                    "encrypted_blob_len": len(row["card_number_encrypted"]) if row["card_number_encrypted"] else 0,
                    "date_modified":      unix_ts(row["date_modified"]),
                    "use_count":          row["use_count"],
                    "use_date":           unix_ts(row["use_date"]),
                    "note":               "Card number encrypted with AES-256-GCM via OS keychain.",
                    "source":             "chromium/Web Data (credit_cards)",
                })
            conn.close()
        except Exception as e:
            if self.verbose:
                print(f"      [!] Chromium credit cards parse error: {e}")
        return records

    # ── Bookmarks ──────────────────────────────────────────────────────────────
    def _parse_bookmarks(self, bm_path: str) -> list:
        records = []
        try:
            with open(bm_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            def traverse(node, folder=""):
                if node.get("type") == "url":
                    records.append({
                        "name":       node.get("name", ""),
                        "url":        node.get("url", ""),
                        "date_added": chrome_ts(int(node.get("date_added", 0))),
                        "folder":     folder,
                        "source":     "chromium/Bookmarks",
                    })
                elif node.get("type") == "folder" or "children" in node:
                    fname = node.get("name", folder)
                    for child in node.get("children", []):
                        traverse(child, folder=fname)

            roots = data.get("roots", {})
            for root_name, root_node in roots.items():
                if isinstance(root_node, dict):
                    traverse(root_node, folder=root_name)

        except Exception as e:
            if self.verbose:
                print(f"      [!] Chromium bookmarks parse error: {e}")
        return records

    # ── Preferences ────────────────────────────────────────────────────────────
    def _parse_preferences(self, pref_path: str) -> list:
        records = []
        INTERESTING_KEYS = [
            ("homepage", "browser.homepage"),
            ("homepage_is_newtabpage", "browser.homepage_is_newtabpage"),
            ("session.restore_on_startup", "session.restore_on_startup"),
            ("profile.password_manager_enabled", "profile.password_manager_enabled"),
            ("profile.default_content_setting_values.geolocation", "geolocation"),
            ("net.network_prediction_options", "net.network_prediction_options"),
            ("profile.managed_default_content_settings", "managed_content_settings"),
            ("extensions.known_disabled", "extensions.known_disabled"),
            ("profile.last_engaged_time", "profile.last_engaged_time"),
        ]
        try:
            with open(pref_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            def get_nested(d, path):
                keys = path.split(".")
                for k in keys:
                    if isinstance(d, dict) and k in d:
                        d = d[k]
                    else:
                        return None
                return d

            for json_path, label in INTERESTING_KEYS:
                val = get_nested(data, json_path)
                if val is not None:
                    records.append({
                        "key":    label,
                        "value":  str(val),
                        "source": "chromium/Preferences",
                        "forensic_flag": True,
                    })
        except Exception as e:
            if self.verbose:
                print(f"      [!] Chromium preferences parse error: {e}")
        return records

    # ── Top Sites ──────────────────────────────────────────────────────────────
    def _parse_top_sites(self, db_path: str) -> list:
        records = []
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("SELECT url, url_rank, title FROM top_sites ORDER BY url_rank")
            for row in cur.fetchall():
                records.append({
                    "url":    row["url"],
                    "title":  row["title"],
                    "rank":   row["url_rank"],
                    "source": "chromium/Top Sites",
                })
            conn.close()
        except Exception as e:
            if self.verbose:
                print(f"      [!] Chromium top sites parse error: {e}")
        return records

    # ── Shortcuts ──────────────────────────────────────────────────────────────
    def _parse_shortcuts(self, db_path: str) -> list:
        records = []
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("""
                SELECT text, fill_into_edit, url, contents, description,
                       number_of_hits, last_access_time
                FROM omni_box_shortcuts
                ORDER BY last_access_time DESC
                LIMIT 500
            """)
            for row in cur.fetchall():
                records.append({
                    "typed_text":      row["text"],
                    "completed_to":    row["fill_into_edit"],
                    "url":             row["url"],
                    "description":     row["description"],
                    "hit_count":       row["number_of_hits"],
                    "last_access":     chrome_ts(row["last_access_time"]),
                    "source":          "chromium/Shortcuts",
                })
            conn.close()
        except Exception as e:
            if self.verbose:
                print(f"      [!] Chromium shortcuts parse error: {e}")
        return records

    # ── Extensions ────────────────────────────────────────────────────────────
    def _find_extensions(self, artifact_paths: dict) -> list:
        records = []
        ext_state_path = artifact_paths.get("Extension State")
        ext_dir = artifact_paths.get("Extensions")

        if ext_dir and Path(ext_dir).is_dir():
            for ext_path in Path(ext_dir).iterdir():
                if not ext_path.is_dir():
                    continue
                ext_id = ext_path.name
                # Look for manifest.json in any version subdirectory
                for version_dir in ext_path.iterdir():
                    manifest = version_dir / "manifest.json"
                    if manifest.exists():
                        try:
                            with open(manifest, "r", encoding="utf-8") as f:
                                m = json.load(f)

                            raw_name = m.get("name", ext_id)
                            raw_desc = m.get("description", "")
                            default_locale = m.get("default_locale")

                            resolved_name = self._resolve_i18n(raw_name, version_dir, default_locale)
                            resolved_desc = self._resolve_i18n(raw_desc, version_dir, default_locale)

                            records.append({
                                "id":              ext_id,
                                "name":            resolved_name,
                                "raw_name_key":    raw_name if raw_name != resolved_name else None,
                                "version":         m.get("version", version_dir.name),
                                "description":     resolved_desc,
                                "permissions":      m.get("permissions", []),
                                "host_permissions": m.get("host_permissions", []),
                                "manifest_version": m.get("manifest_version"),
                                "source":           f"chromium/Extensions/{ext_id}",
                            })
                        except Exception:
                            pass
                        break

        return records

    def _resolve_i18n(self, value: str, version_dir: Path, default_locale: str | None) -> str:
        """
        Resolve Chrome's __MSG_<key>__ i18n placeholders.
        Looks up _locales/<default_locale>/messages.json, falling back to 'en'.
        Spec: https://developer.chrome.com/docs/extensions/reference/api/i18n
        """
        if not value or not (value.startswith("__MSG_") and value.endswith("__")):
            return value

        msg_key = value[6:-2]  # strip "__MSG_" prefix and "__" suffix

        locales_dir = version_dir / "_locales"
        if not locales_dir.is_dir():
            return value  # can't resolve, return placeholder as-is

        # Try default_locale first, then common fallbacks
        candidates = []
        if default_locale:
            candidates.append(default_locale)
        candidates += ["en", "en_US", "en_GB"]

        # Also just try whatever locale folders exist, in case none of the above match
        try:
            existing = [d.name for d in locales_dir.iterdir() if d.is_dir()]
        except Exception:
            existing = []
        for loc in existing:
            if loc not in candidates:
                candidates.append(loc)

        for loc in candidates:
            messages_path = locales_dir / loc / "messages.json"
            if messages_path.exists():
                try:
                    with open(messages_path, "r", encoding="utf-8") as f:
                        messages = json.load(f)
                    # Keys in messages.json are case-insensitive per spec; check both
                    entry = messages.get(msg_key) or messages.get(msg_key.lower())
                    if entry and "message" in entry:
                        return entry["message"]
                except Exception:
                    continue

        return value  # unresolved - return original placeholder
