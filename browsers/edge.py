"""
BAFT - Microsoft Edge Artifact Parser
Edge is Chromium-based, but has unique artifacts:
  - Collections (Edge's bookmark alternative)
  - Edge-specific preferences
  - IE/Edge legacy data migration artifacts
Inherits all standard Chromium parsing and adds Edge-specific extensions.
"""

from browsers.chromium import ChromiumParser
from pathlib import Path
import json, sqlite3


class EdgeParser(ChromiumParser):
    """Edge parser extends ChromiumParser with Edge-specific artifacts."""

    def parse(self, artifact_paths: dict) -> dict:
        # Get all standard chromium artifacts first
        results = super().parse(artifact_paths)

        # Edge-specific additions
        if "Collections" in artifact_paths:
            results["edge_collections"] = self._parse_collections(artifact_paths["Collections"])

        if "Preferences" in artifact_paths:
            results["edge_preferences"] = self._parse_edge_prefs(artifact_paths["Preferences"])

        if "Edge Preferences" in artifact_paths:
            results["edge_preferences"] = self._parse_edge_prefs(artifact_paths["Edge Preferences"])

        # Edge IE/legacy migration data
        if "data_reduction_proxy_leveldb" in artifact_paths:
            results["edge_migration_data"] = {"note": "IE/Edge legacy migration data present", "source": "edge"}

        # Read extensions for Edge-specific ones
        results["edge_extensions"] = self._find_edge_extensions(artifact_paths)

        return results

    def _parse_collections(self, db_path: str) -> list:
        """Parse Edge Collections (pinned pages, organized bookmarks)."""
        records = []
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            # Edge Collections schema
            try:
                cur.execute("""
                    SELECT item_id, collection_id, title, url, notes,
                           creation_time, last_modified_time
                    FROM collection_items
                    ORDER BY creation_time DESC
                """)
                for row in cur.fetchall():
                    from browsers.chromium import chrome_ts
                    records.append({
                        "title":         row["title"],
                        "url":           row["url"],
                        "notes":         row["notes"] or "",
                        "collection_id": row["collection_id"],
                        "creation_time": chrome_ts(row["creation_time"]),
                        "modified_time": chrome_ts(row["last_modified_time"]),
                        "source":        "edge/Collections",
                    })
            except sqlite3.OperationalError:
                # Try alternate schema
                cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
                tables = [r[0] for r in cur.fetchall()]
                records.append({"note": f"Collections tables found: {tables}", "source": "edge/Collections"})
            conn.close()
        except Exception as e:
            if self.verbose:
                print(f"      [!] Edge Collections parse error: {e}")
        return records

    def _parse_edge_prefs(self, pref_path: str) -> list:
        """Parse Edge-specific preference keys."""
        EDGE_KEYS = [
            ("edge.sidebar.enabled", "sidebar_enabled"),
            ("edge.shopping_list_enabled", "shopping_list"),
            ("edge.collections.enabled", "collections"),
            ("browser.msedge.trackingPrevention.level", "tracking_prevention"),
            ("profile.default_content_setting_values.ads", "ads_blocked"),
            ("edge.wallet.enabled", "wallet_enabled"),
            ("payments.can_make_payment_enabled", "payments_enabled"),
            ("edge.read_aloud.enabled", "read_aloud"),
            ("homepage", "homepage"),
            ("session.restore_on_startup", "restore_on_startup"),
        ]
        records = []
        try:
            with open(pref_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            def get_nested(d, path):
                for k in path.split("."):
                    if isinstance(d, dict) and k in d:
                        d = d[k]
                    else:
                        return None
                return d

            for json_path, label in EDGE_KEYS:
                val = get_nested(data, json_path)
                if val is not None:
                    records.append({
                        "key":    label,
                        "value":  str(val),
                        "source": "edge/Preferences",
                        "forensic_flag": True,
                    })
        except Exception as e:
            if self.verbose:
                print(f"      [!] Edge prefs parse error: {e}")
        return records

    def _find_edge_extensions(self, artifact_paths: dict) -> list:
        """Find Edge-specific extensions (overlaps with Chromium but flags Edge built-ins)."""
        EDGE_BUILTIN_IDS = {
            "jmjflgjpcpepeafmmgdpfkogkghcpiha": "Edge Shopping",
            "fcmfnhommbhkfbfmgmckhcebgioifkdf": "Edge Wallet",
            "mfehgcgkamkopkeoialgeffnmpegpoke": "Edge Collections",
            "oemmndcbldboiebfnladdacbdfmadadm": "Edge PDF Reader",
            "pgohnbljhknjdaomfkjldfekoofpjklh": "Edge Page Actions",
            "bkbkkbdelignpnfklgdfaegmjnepocnb": "Edge Feedback",
        }
        records = super()._find_extensions(artifact_paths)
        for r in records:
            if r.get("id") in EDGE_BUILTIN_IDS:
                r["edge_builtin"] = True
                r["edge_name"] = EDGE_BUILTIN_IDS[r["id"]]
        return records
