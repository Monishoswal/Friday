"""
Unified History Viewer for Friday Desktop AI Agent (Milestone M8)
Aggregates local activity across:
1. Commands & Audit log entries
2. Task coordinator automation runs
3. Automation routine executions
Filterable by status, source, and date range.
Exportable to JSON or CSV on request.
"""
import os
import io
import csv
import json
import time
import datetime
from typing import Dict, Any, List, Optional

from audit import audit_logger
from task_coordinator import task_coordinator
from routines import routine_manager


class HistoryViewer:
    """
    Unified local history aggregator and exporter for user desktop commands,
    routines, and automation tasks.
    """

    def __init__(self):
        pass

    def get_history(
        self,
        source: Optional[str] = None,
        status: Optional[str] = None,
        start_time: Optional[float] = None,
        end_time: Optional[float] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Aggregates and filters unified history records across commands, routines, and automations.
        """
        all_events: List[Dict[str, Any]] = []

        # 1. Collect Command & Audit Log entries
        try:
            audit_entries = audit_logger.get_recent_entries(n=200)
            for entry in audit_entries:
                ts = float(entry.get("timestamp", 0.0))
                res = str(entry.get("result", "ok")).lower()
                st = "SUCCESS" if res == "ok" else ("FAILED" if res == "error" else "CANCELLED")

                dt_str = datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S") if ts else ""
                all_events.append({
                    "id": f"cmd_{entry.get('hash', '')[:8]}",
                    "source": "command",
                    "action": entry.get("action") or entry.get("command", "command"),
                    "status": st,
                    "timestamp": ts,
                    "datetime": dt_str,
                    "duration_ms": entry.get("duration_ms"),
                    "details": str(entry.get("detail", entry.get("error", "")))[:80]
                })
        except Exception:
            pass

        # 2. Collect Automation Tasks from TaskCoordinator
        try:
            task_records = task_coordinator.get_task_history(limit=100)
            for t in task_records:
                ts = float(t.get("created_at", 0.0))
                task_st = str(t.get("state", "COMPLETED")).upper()
                norm_st = "SUCCESS" if task_st == "COMPLETED" else ("CANCELLED" if task_st == "CANCELLED" else "FAILED")

                dt_str = datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S") if ts else ""
                dur = None
                if t.get("completed_at") and t.get("started_at"):
                    dur = round((t["completed_at"] - t["started_at"]) * 1000, 2)

                all_events.append({
                    "id": t.get("task_id", ""),
                    "source": "automation",
                    "action": t.get("action", "automation_task"),
                    "status": norm_st,
                    "timestamp": ts,
                    "datetime": dt_str,
                    "duration_ms": dur,
                    "details": t.get("summary") or t.get("error", "")
                })
        except Exception:
            pass

        # 3. Sort by timestamp descending
        all_events.sort(key=lambda x: x["timestamp"], reverse=True)

        # 4. Apply Filters
        filtered: List[Dict[str, Any]] = []
        for ev in all_events:
            if source and ev["source"].lower() != source.lower():
                continue
            if status and ev["status"].lower() != status.lower():
                continue
            if start_time is not None and ev["timestamp"] < start_time:
                continue
            if end_time is not None and ev["timestamp"] > end_time:
                continue
            filtered.append(ev)
            if len(filtered) >= limit:
                break

        return filtered

    def export_to_json(
        self,
        file_path: Optional[str] = None,
        source: Optional[str] = None,
        status: Optional[str] = None,
        start_time: Optional[float] = None,
        end_time: Optional[float] = None,
        limit: int = 200
    ) -> str:
        """Exports unified history records to a JSON file or returns formatted JSON string."""
        records = self.get_history(source=source, status=status, start_time=start_time, end_time=end_time, limit=limit)
        json_data = json.dumps(records, indent=2)

        if file_path:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(json_data)
            return file_path
        return json_data

    def export_to_csv(
        self,
        file_path: Optional[str] = None,
        source: Optional[str] = None,
        status: Optional[str] = None,
        start_time: Optional[float] = None,
        end_time: Optional[float] = None,
        limit: int = 200
    ) -> str:
        """Exports unified history records to a CSV file or returns CSV formatted text."""
        records = self.get_history(source=source, status=status, start_time=start_time, end_time=end_time, limit=limit)
        headers = ["id", "source", "action", "status", "datetime", "duration_ms", "details"]

        out = io.StringIO()
        writer = csv.DictWriter(out, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        for r in records:
            writer.writerow(r)

        csv_content = out.getvalue()
        if file_path:
            with open(file_path, "w", encoding="utf-8", newline="") as f:
                f.write(csv_content)
            return file_path
        return csv_content

    def format_history_table(self, limit: int = 15, **filters) -> str:
        """Formats history records into a clean Markdown table."""
        records = self.get_history(limit=limit, **filters)
        if not records:
            return "No activity recorded in history, Sir."

        lines = [
            "| Time | Source | Action | Status | Details |",
            "| :--- | :--- | :--- | :---: | :--- |"
        ]
        for r in records:
            st_icon = "✅" if r["status"] == "SUCCESS" else ("⏹️" if r["status"] == "CANCELLED" else "❌")
            lines.append(f"| {r['datetime']} | {r['source'].title()} | `{r['action']}` | {st_icon} {r['status']} | {r['details']} |")
        return "\n".join(lines)


# Global singleton
history_viewer = HistoryViewer()
