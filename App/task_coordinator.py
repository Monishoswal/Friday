"""
Task Coordinator Engine for Friday Desktop Automation (Milestone M5)
1. Single-active-task coordinator with bounded queue (task_queue_limit).
2. Strict lifecycle states:
   CREATED -> VALIDATING -> QUEUED -> RUNNING -> WAITING_FOR_APPROVAL -> COMPLETED / FAILED / CANCELLED.
3. Top-priority stop event: instant cancellation of running task, clearing queue, and cancelling pending approvals.
4. Deduplication protection: rejects identical requests within 2.0-second fingerprint window.
5. Crash resilience: unfinished tasks are marked 'INTERRUPTED' upon startup and never auto-replayed.
6. Zero sensitive payload storage.
"""
import os
import time
import json
import uuid
import re
import threading
import queue
from enum import Enum
from typing import Dict, Any, Optional, List, Callable, Tuple
from dataclasses import dataclass, asdict

try:
    from config import load_config
except ImportError:
    def load_config():
        return {}

from approvals import approval_manager
from audit import audit_logger, scrub_sensitive_text


class TaskState(str, Enum):
    CREATED = "CREATED"
    VALIDATING = "VALIDATING"
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    WAITING_FOR_APPROVAL = "WAITING_FOR_APPROVAL"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    INTERRUPTED = "INTERRUPTED"


@dataclass
class TaskRecord:
    task_id: str
    action: str
    category: str
    state: str
    created_at: float
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    error: Optional[str] = None
    summary: str = ""
    fingerprint: str = ""


class TaskCoordinator:
    def __init__(self, history_file: Optional[str] = None):
        self.history_file = history_file or os.path.join(os.path.dirname(os.path.abspath(__file__)), "task_history.json")
        self._lock = threading.RLock()
        self._queue: List[Dict[str, Any]] = []
        self._current_task: Optional[TaskRecord] = None
        self._cancel_event = threading.Event()
        self._worker_thread: Optional[threading.Thread] = None
        self._running = False
        self._last_fingerprint = ""
        self._last_fingerprint_time = 0.0

        # Mark any interrupted tasks from previous crashes
        self._recover_from_crash()

    def _load_history(self) -> List[Dict[str, Any]]:
        if not os.path.exists(self.history_file):
            return []
        try:
            with open(self.history_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []

    def _save_history(self, history: List[Dict[str, Any]]):
        cfg = load_config()
        max_records = int(cfg.get("task_history_limit", 200))
        try:
            with open(self.history_file, "w", encoding="utf-8") as f:
                json.dump(history[-max_records:], f, indent=2)
        except Exception:
            pass

    def _recover_from_crash(self):
        with self._lock:
            history = self._load_history()
            modified = False
            for item in history:
                if item.get("state") in (TaskState.RUNNING.value, TaskState.QUEUED.value, TaskState.VALIDATING.value):
                    item["state"] = TaskState.INTERRUPTED.value
                    item["error"] = "Interrupted by system shutdown or crash"
                    item["completed_at"] = time.time()
                    modified = True
            if modified:
                self._save_history(history)

    def get_interrupted_tasks(self) -> List[Dict[str, Any]]:
        with self._lock:
            history = self._load_history()
            return [t for t in history if t.get("state") == TaskState.INTERRUPTED.value]

    def get_task_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            history = self._load_history()
            return list(reversed(history[-limit:]))

    def _record_task(self, record: TaskRecord):
        with self._lock:
            history = self._load_history()
            # Update existing or append new
            updated = False
            for i, h in enumerate(history):
                if h["task_id"] == record.task_id:
                    history[i] = asdict(record)
                    updated = True
                    break
            if not updated:
                history.append(asdict(record))
            self._save_history(history)

    def compute_fingerprint(self, action: str, summary: str) -> str:
        clean = re.sub(r"[\W_]+", "", f"{action}_{summary}".lower())
        return clean

    def submit_task(self, action: str, category: str, execute_fn: Callable[[], Any],
                    summary: str = "", timeout_sec: float = 60.0) -> Tuple[bool, str, Optional[str]]:
        """
        Validates, deduplicates, and enqueues a desktop automation task.
        Returns (success, message, task_id).
        """
        now = time.time()
        fp = self.compute_fingerprint(action, summary)

        # 1. Deduplication Check (2.0s window)
        with self._lock:
            if fp == self._last_fingerprint and (now - self._last_fingerprint_time) < 2.0:
                return False, "Duplicate task rejected (within 2s debounce window).", None
            self._last_fingerprint = fp
            self._last_fingerprint_time = now

        cfg = load_config()
        queue_limit = int(cfg.get("task_queue_limit", 10))

        with self._lock:
            if len(self._queue) >= queue_limit:
                return False, f"Task queue is full (max {queue_limit} items).", None

            task_id = f"task_{uuid.uuid4().hex[:8]}"
            safe_summary = scrub_sensitive_text(summary)[:120] if summary else action

            record = TaskRecord(
                task_id=task_id,
                action=action,
                category=category,
                state=TaskState.QUEUED.value,
                created_at=now,
                summary=safe_summary,
                fingerprint=fp
            )
            self._record_task(record)

            item = {
                "record": record,
                "execute_fn": execute_fn,
                "timeout_sec": timeout_sec
            }
            self._queue.append(item)

            # Ensure background runner is active
            if not self._worker_thread or not self._worker_thread.is_alive():
                self._running = True
                self._cancel_event.clear()
                self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True, name="TaskCoordinatorWorker")
                self._worker_thread.start()

        return True, f"Task {task_id} queued successfully.", task_id

    def cancel_all(self) -> int:
        """Top priority cancel: stops running task, drains queue, and cancels pending approvals."""
        cancelled_count = 0
        with self._lock:
            self._cancel_event.set()

            # Drain queue
            while self._queue:
                item = self._queue.pop(0)
                rec = item["record"]
                rec.state = TaskState.CANCELLED.value
                rec.completed_at = time.time()
                rec.error = "Cancelled before execution"
                self._record_task(rec)
                cancelled_count += 1

            # Mark currently running task
            if self._current_task and self._current_task.state == TaskState.RUNNING.value:
                self._current_task.state = TaskState.CANCELLED.value
                self._current_task.completed_at = time.time()
                self._current_task.error = "Cancelled during execution"
                self._record_task(self._current_task)
                cancelled_count += 1

        # Cancel pending approvals
        approval_manager.cancel_all()
        return cancelled_count

    def get_status_summary(self) -> str:
        with self._lock:
            q_len = len(self._queue)
            curr = self._current_task
            if curr:
                return f"Currently executing task: {curr.summary or curr.action}. {q_len} additional task(s) queued."
            elif q_len > 0:
                return f"{q_len} task(s) queued for execution."
            else:
                return "All background tasks are complete. System is fully idle, Sir."

    def _worker_loop(self):
        while self._running:
            item = None
            with self._lock:
                if self._queue and not self._cancel_event.is_set():
                    item = self._queue.pop(0)
                else:
                    self._current_task = None
                    break

            if not item:
                break

            record = item["record"]
            execute_fn = item["execute_fn"]

            # Update to RUNNING
            record.state = TaskState.RUNNING.value
            record.started_at = time.time()
            self._current_task = record
            self._record_task(record)

            try:
                if self._cancel_event.is_set():
                    record.state = TaskState.CANCELLED.value
                    record.error = "Cancelled prior to step execution"
                else:
                    # Execute
                    execute_fn()
                    if self._cancel_event.is_set():
                        record.state = TaskState.CANCELLED.value
                    else:
                        record.state = TaskState.COMPLETED.value
            except Exception as e:
                record.state = TaskState.FAILED.value
                record.error = str(e)[:120]
            finally:
                record.completed_at = time.time()
                self._record_task(record)

        self._running = False


task_coordinator = TaskCoordinator()
