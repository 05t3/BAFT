"""
BAFT - Timeline Builder
Merges all parsed artifacts into a unified chronological event timeline.
"""

from datetime import datetime
from typing import Optional


class TimelineBuilder:

    def build(self, all_artifacts: dict) -> list:
        """
        all_artifacts: {browser: {artifact_type: [records]}}
        Returns: sorted list of timeline event dicts
        """
        events = []

        for browser, artifacts in all_artifacts.items():
            # History visits
            for record in artifacts.get("history", []):
                ts = self._parse_ts(record.get("last_visit_time") or record.get("visit_time"))
                if ts:
                    events.append({
                        "timestamp": ts,
                        "timestamp_str": ts.isoformat(),
                        "browser": browser,
                        "event_type": "URL_VISIT",
                        "source": "history",
                        "title": record.get("title", ""),
                        "url": record.get("url", ""),
                        "detail": f"Visit count: {record.get('visit_count', 1)}",
                        "severity": "low",
                    })

            # Downloads
            for record in artifacts.get("downloads", []):
                ts = self._parse_ts(record.get("start_time"))
                if ts:
                    events.append({
                        "timestamp": ts,
                        "timestamp_str": ts.isoformat(),
                        "browser": browser,
                        "event_type": "DOWNLOAD",
                        "source": "history",
                        "title": record.get("target_path", record.get("filename", "")),
                        "url": record.get("url", ""),
                        "detail": f"Size: {record.get('received_bytes', '?')} bytes | State: {record.get('state', '?')}",
                        "severity": "medium",
                    })

            # Form history / autofill
            for record in artifacts.get("form_history", []):
                ts = self._parse_ts(record.get("last_used") or record.get("date_last_used"))
                if ts:
                    events.append({
                        "timestamp": ts,
                        "timestamp_str": ts.isoformat(),
                        "browser": browser,
                        "event_type": "FORM_AUTOFILL",
                        "source": "form_history",
                        "title": f"Field: {record.get('field_name', record.get('name', '?'))}",
                        "url": "",
                        "detail": f"Value: {record.get('value', '')} | Used {record.get('times_used', '?')}x",
                        "severity": "medium",
                    })

            # Cookies
            for record in artifacts.get("cookies", []):
                ts = self._parse_ts(record.get("last_access_utc") or record.get("last_accessed"))
                if ts:
                    events.append({
                        "timestamp": ts,
                        "timestamp_str": ts.isoformat(),
                        "browser": browser,
                        "event_type": "COOKIE_ACCESS",
                        "source": "cookies",
                        "title": f"{record.get('host', record.get('host_key', ''))} - {record.get('name', '')}",
                        "url": record.get("host", record.get("host_key", "")),
                        "detail": (
                            f"Secure: {record.get('is_secure', record.get('secure', '?'))} | "
                            f"HttpOnly: {record.get('is_httponly', record.get('httponly', '?'))} | "
                            f"SameSite: {record.get('samesite', '?')}"
                        ),
                        "severity": "low",
                    })

            # Credential blobs
            for record in artifacts.get("credentials", []):
                ts = self._parse_ts(record.get("timePasswordChanged") or record.get("date_password_modified"))
                if ts:
                    events.append({
                        "timestamp": ts,
                        "timestamp_str": ts.isoformat(),
                        "browser": browser,
                        "event_type": "CREDENTIAL_STORED",
                        "source": "credentials",
                        "title": f"Saved login for: {record.get('hostname', record.get('origin_url', ''))}",
                        "url": record.get("hostname", record.get("origin_url", "")),
                        "detail": (
                            f"Username field: {record.get('usernameField', record.get('username_element', ''))} | "
                            f"Encrypted blob: YES | Decryption: requires OS keychain"
                        ),
                        "severity": "high",
                    })

        # Sort by timestamp
        events.sort(key=lambda e: e["timestamp"])

        # Strip datetime object (not JSON serializable), keep ISO string
        for e in events:
            del e["timestamp"]

        return events

    def _parse_ts(self, value) -> Optional[datetime]:
        """Parse various timestamp formats into a datetime."""
        if value is None:
            return None
        try:
            # Unix milliseconds (Firefox uses microseconds since epoch for some)
            if isinstance(value, (int, float)):
                if value > 1e16:
                    # Chrome/Chromium: microseconds since 1601-01-01
                    return self._chrome_ts(value)
                elif value > 1e12:
                    # milliseconds since epoch
                    return datetime.utcfromtimestamp(value / 1000)
                elif value > 1e9:
                    # seconds since epoch
                    return datetime.utcfromtimestamp(value)
            # ISO string
            if isinstance(value, str):
                value = value.rstrip("Z")
                for fmt in ("%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
                    try:
                        return datetime.strptime(value, fmt)
                    except ValueError:
                        continue
        except Exception:
            pass
        return None

    def _chrome_ts(self, microseconds: int) -> datetime:
        """Convert Chrome timestamp (microseconds since 1601-01-01) to datetime."""
        # Offset between 1601-01-01 and 1970-01-01 in microseconds
        EPOCH_DELTA = 11644473600 * 1_000_000
        unix_us = microseconds - EPOCH_DELTA
        if unix_us < 0:
            return None
        return datetime.utcfromtimestamp(unix_us / 1_000_000)
