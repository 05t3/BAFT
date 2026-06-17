"""
BAFT - JSON / CSV Exporter
"""

import json
import csv
import os
from pathlib import Path
from datetime import datetime


class JSONExporter:
    def __init__(self, output_dir: str):
        self.output_dir = Path(output_dir)

    def export(self, all_artifacts: dict, timeline: list, meta: dict) -> str:
        report = {
            "meta": meta,
            "summary": self._build_summary(all_artifacts, timeline),
            "artifacts": all_artifacts,
            "timeline": timeline,
        }

        out_path = self.output_dir / "baft_report.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, default=str)

        # Also export timeline as CSV for easy review
        self._export_timeline_csv(timeline)

        return str(out_path)

    def _export_timeline_csv(self, timeline: list):
        csv_path = self.output_dir / "timeline.csv"
        if not timeline:
            return
        fieldnames = ["timestamp_str", "browser", "event_type", "severity",
                      "source", "title", "url", "detail"]
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(timeline)

    def _build_summary(self, all_artifacts: dict, timeline: list) -> dict:
        summary = {}
        for browser, artifacts in all_artifacts.items():
            summary[browser] = {
                k: len(v) if isinstance(v, list) else (1 if v else 0)
                for k, v in artifacts.items()
            }
        summary["timeline_events"] = len(timeline)
        summary["high_severity"]   = sum(1 for e in timeline if e.get("severity") == "high")
        summary["medium_severity"] = sum(1 for e in timeline if e.get("severity") == "medium")
        return summary
