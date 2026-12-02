"""
Centralized Cache & Ephemeral Storage Architecture for Friday AI.
Manages all disposable, transient, and cache data in a unified directory structure:
  Cache/
    ├── screenshots/       (transient screen captures & vision snips)
    ├── audio_tts/         (Kokoro neural voice synthesis .wav files)
    ├── logs/              (execution and audit logs)
    ├── history/           (conversation memory, multi-turn history, clipboard history)
    ├── context/           (active desktop context, queued offline prompts, approvals)
    └── indexes/           (application registry index, file search index databases)

Allows 1-click or voice/Telegram clearing of all unnecessary data without affecting
Friday's core operations, credentials, or voice profiles.
"""
import os
import shutil
import glob
import json
import time
import tempfile
import threading
from typing import Dict, Any, List, Optional, Tuple


class CacheManager:
    """Central controller for Friday's transient and cache storage."""

    def __init__(self, root_dir: Optional[str] = None):
        self._lock = threading.RLock()
        if root_dir:
            self.root_dir = os.path.abspath(root_dir)
        else:
            app_dir = os.path.dirname(os.path.abspath(__file__))
            self.root_dir = os.path.abspath(os.path.join(app_dir, ".."))

        self.cache_dir = os.path.join(self.root_dir, "Cache")
        self.screenshots_dir = os.path.join(self.cache_dir, "screenshots")
        self.audio_dir = os.path.join(self.cache_dir, "audio_tts")
        self.logs_dir = os.path.join(self.cache_dir, "logs")
        self.history_dir = os.path.join(self.cache_dir, "history")
        self.context_dir = os.path.join(self.cache_dir, "context")
        self.indexes_dir = os.path.join(self.cache_dir, "indexes")

        self._init_dirs()
        self._auto_migrate_legacy()

    def _init_dirs(self):
        """Ensures all cache directories exist."""
        for d in [
            self.cache_dir,
            self.screenshots_dir,
            self.audio_dir,
            self.logs_dir,
            self.history_dir,
            self.context_dir,
            self.indexes_dir,
        ]:
            try:
                os.makedirs(d, exist_ok=True)
            except Exception:
                pass

    def _auto_migrate_legacy(self):
        """Safely moves legacy cache files into their proper Cache/ subfolders."""
        app_dir = os.path.join(self.root_dir, "App")
        legacy_moves = [
            (os.path.join(app_dir, "conversation_memory.json"), os.path.join(self.history_dir, "conversation_memory.json")),
            (os.path.join(app_dir, "clipboard_history.db"), os.path.join(self.history_dir, "clipboard_history.db")),
            (os.path.join(app_dir, "desktop_context.json"), os.path.join(self.context_dir, "desktop_context.json")),
            (os.path.join(app_dir, "pending_prompts.jsonl"), os.path.join(self.context_dir, "pending_prompts.jsonl")),
            (os.path.join(app_dir, "approvals.jsonl"), os.path.join(self.context_dir, "approvals.jsonl")),
            (os.path.join(app_dir, "app_index.json"), os.path.join(self.indexes_dir, "app_index.json")),
            (os.path.join(app_dir, "file_index.db"), os.path.join(self.indexes_dir, "file_index.db")),
            (os.path.join(app_dir, "file_index.db-shm"), os.path.join(self.indexes_dir, "file_index.db-shm")),
            (os.path.join(app_dir, "file_index.db-wal"), os.path.join(self.indexes_dir, "file_index.db-wal")),
        ]

        for src, dst in legacy_moves:
            if os.path.exists(src) and not os.path.exists(dst):
                try:
                    shutil.copy2(src, dst)
                except Exception:
                    pass

        # Migrate audio cache files from models/kokoro/audio_cache if present
        legacy_audio_dir = os.path.join(self.root_dir, "models", "kokoro", "audio_cache")
        if os.path.exists(legacy_audio_dir) and os.path.isdir(legacy_audio_dir):
            try:
                for wav in glob.glob(os.path.join(legacy_audio_dir, "*.wav")):
                    dst_wav = os.path.join(self.audio_dir, os.path.basename(wav))
                    if not os.path.exists(dst_wav):
                        try:
                            shutil.move(wav, dst_wav)
                        except Exception:
                            pass
            except Exception:
                pass

    # ---------------- Category & Path Accessors ----------------

    def get_cache_dir(self) -> str:
        return self.cache_dir

    def get_screenshots_dir(self) -> str:
        os.makedirs(self.screenshots_dir, exist_ok=True)
        return self.screenshots_dir

    def get_audio_cache_dir(self) -> str:
        os.makedirs(self.audio_dir, exist_ok=True)
        return self.audio_dir

    def get_logs_dir(self) -> str:
        os.makedirs(self.logs_dir, exist_ok=True)
        return self.logs_dir

    def get_history_dir(self) -> str:
        os.makedirs(self.history_dir, exist_ok=True)
        return self.history_dir

    def get_context_dir(self) -> str:
        os.makedirs(self.context_dir, exist_ok=True)
        return self.context_dir

    def get_indexes_dir(self) -> str:
        os.makedirs(self.indexes_dir, exist_ok=True)
        return self.indexes_dir

    def get_history_file(self, filename: str = "conversation_memory.json") -> str:
        os.makedirs(self.history_dir, exist_ok=True)
        return os.path.join(self.history_dir, filename)

    def get_context_file(self, filename: str = "desktop_context.json") -> str:
        os.makedirs(self.context_dir, exist_ok=True)
        return os.path.join(self.context_dir, filename)

    def get_indexes_file(self, filename: str = "app_index.json") -> str:
        os.makedirs(self.indexes_dir, exist_ok=True)
        return os.path.join(self.indexes_dir, filename)

    def get_logs_file(self, filename: str = "friday.log") -> str:
        os.makedirs(self.logs_dir, exist_ok=True)
        return os.path.join(self.logs_dir, filename)

    # ---------------- Telemetry & Stats ----------------

    def get_cache_stats(self) -> Dict[str, Any]:
        """Calculates storage footprint and file counts across all cache categories."""
        categories = {
            "screenshots": {"dir": self.screenshots_dir, "count": 0, "bytes": 0},
            "audio_tts": {"dir": self.audio_dir, "count": 0, "bytes": 0},
            "logs": {"dir": self.logs_dir, "count": 0, "bytes": 0},
            "history": {"dir": self.history_dir, "count": 0, "bytes": 0},
            "context": {"dir": self.context_dir, "count": 0, "bytes": 0},
            "indexes": {"dir": self.indexes_dir, "count": 0, "bytes": 0},
        }

        # 1. Scan Cache/ subdirectories
        for cat_name, info in categories.items():
            t_dir = info["dir"]
            if os.path.exists(t_dir):
                for root, _, files in os.walk(t_dir):
                    for f in files:
                        fp = os.path.join(root, f)
                        try:
                            info["count"] += 1
                            info["bytes"] += os.path.getsize(fp)
                        except Exception:
                            pass

        # 2. Check transient temp screenshots in OS temp dir
        temp_dir = tempfile.gettempdir()
        temp_screenshots = glob.glob(os.path.join(temp_dir, "friday_screen_*.*")) + glob.glob(os.path.join(temp_dir, "friday_snip_*.*"))
        for s in temp_screenshots:
            try:
                categories["screenshots"]["count"] += 1
                categories["screenshots"]["bytes"] += os.path.getsize(s)
            except Exception:
                pass

        # 3. Check legacy audio dir if any remained
        legacy_audio_dir = os.path.join(self.root_dir, "models", "kokoro", "audio_cache")
        if os.path.exists(legacy_audio_dir):
            for s in glob.glob(os.path.join(legacy_audio_dir, "*.wav")):
                try:
                    categories["audio_tts"]["count"] += 1
                    categories["audio_tts"]["bytes"] += os.path.getsize(s)
                except Exception:
                    pass

        # Compute formatted summary
        total_bytes = sum(c["bytes"] for c in categories.values())
        total_files = sum(c["count"] for c in categories.values())
        total_mb = round(total_bytes / (1024 * 1024), 2)

        formatted_categories = {}
        for k, v in categories.items():
            formatted_categories[k] = {
                "count": v["count"],
                "bytes": v["bytes"],
                "mb": round(v["bytes"] / (1024 * 1024), 2)
            }

        # Stored conversation turns count
        turns_count = 0
        turns_file = self.get_history_file("conversation_memory.json")
        if os.path.exists(turns_file):
            try:
                with open(turns_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        turns_count = len(data)
            except Exception:
                pass

        return {
            "total_bytes": total_bytes,
            "total_mb": total_mb,
            "total_files": total_files,
            "conversation_turns_stored": turns_count,
            "categories": formatted_categories,
        }

    # ---------------- Cache Purging & Reset ----------------

    def _is_safe_to_delete(self, file_path: str) -> bool:
        """Strict safety validator: ensures path is inside Cache/ or is an OS temp Friday file."""
        norm = os.path.normpath(os.path.abspath(file_path))
        norm_cache = os.path.normpath(self.cache_dir)
        temp_dir = os.path.normpath(tempfile.gettempdir())
        legacy_audio_dir = os.path.normpath(os.path.join(self.root_dir, "models", "kokoro", "audio_cache"))

        # Protected core files - NEVER DELETE
        protected_basenames = {
            "config.json",
            "hearme.wav",
            "user_memories.json",
            "routines.json",
            "kokoro-v1.0.onnx",
            "kokoro-v1.0.int8.onnx",
            "voices-v1.0.bin",
            "hearme_voice.npy",
            "hearme_profile.json",
        }
        if os.path.basename(norm).lower() in protected_basenames:
            return False

        # Is within Cache directory
        if norm.startswith(norm_cache) and len(norm) > len(norm_cache):
            return True

        # Is a recognized Friday temp screenshot in OS temp
        if norm.startswith(temp_dir):
            base = os.path.basename(norm).lower()
            if base.startswith("friday_screen_") or base.startswith("friday_snip_"):
                return True

        # Is within legacy audio cache dir
        if norm.startswith(legacy_audio_dir):
            return True

        return False

    def clear_cache(self, categories: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Safely clears selected or all transient cache files, screenshots, voice clips,
        logs, and past conversation orders.
        """
        all_categories = ["screenshots", "audio_tts", "history", "context", "logs", "indexes"]
        target_cats = set(categories) if categories else set(all_categories)

        total_bytes_freed = 0
        total_files_deleted = 0
        deleted_details = {}

        with self._lock:
            # 1. Clear Screenshots
            if "screenshots" in target_cats:
                cnt, freed = 0, 0
                # From Cache/screenshots
                for fpath in glob.glob(os.path.join(self.screenshots_dir, "*.*")):
                    if self._is_safe_to_delete(fpath):
                        try:
                            sz = os.path.getsize(fpath)
                            os.remove(fpath)
                            freed += sz
                            cnt += 1
                        except Exception:
                            pass
                # From OS Temp
                temp_dir = tempfile.gettempdir()
                for fpath in glob.glob(os.path.join(temp_dir, "friday_screen_*.*")) + glob.glob(os.path.join(temp_dir, "friday_snip_*.*")):
                    if self._is_safe_to_delete(fpath):
                        try:
                            sz = os.path.getsize(fpath)
                            os.remove(fpath)
                            freed += sz
                            cnt += 1
                        except Exception:
                            pass
                deleted_details["screenshots"] = {"files": cnt, "bytes": freed}
                total_files_deleted += cnt
                total_bytes_freed += freed

            # 2. Clear TTS Audio Cache
            if "audio_tts" in target_cats:
                cnt, freed = 0, 0
                for fpath in glob.glob(os.path.join(self.audio_dir, "*.wav")):
                    if self._is_safe_to_delete(fpath):
                        try:
                            sz = os.path.getsize(fpath)
                            os.remove(fpath)
                            freed += sz
                            cnt += 1
                        except Exception:
                            pass
                legacy_audio_dir = os.path.join(self.root_dir, "models", "kokoro", "audio_cache")
                if os.path.exists(legacy_audio_dir):
                    for fpath in glob.glob(os.path.join(legacy_audio_dir, "*.wav")):
                        if self._is_safe_to_delete(fpath):
                            try:
                                sz = os.path.getsize(fpath)
                                os.remove(fpath)
                                freed += sz
                                cnt += 1
                            except Exception:
                                pass
                deleted_details["audio_tts"] = {"files": cnt, "bytes": freed}
                total_files_deleted += cnt
                total_bytes_freed += freed

            # 3. Clear History (Conversation turns & previous orders)
            if "history" in target_cats:
                cnt, freed = 0, 0
                turns_file = self.get_history_file("conversation_memory.json")
                if os.path.exists(turns_file) and self._is_safe_to_delete(turns_file):
                    try:
                        sz = os.path.getsize(turns_file)
                        with open(turns_file, "w", encoding="utf-8") as f:
                            json.dump([], f, indent=2)
                        freed += sz
                        cnt += 1
                    except Exception:
                        pass

                # Reset in-memory conversation memory if active
                try:
                    import sys
                    if "conversation_memory" in sys.modules:
                        mod = sys.modules["conversation_memory"]
                        cm = getattr(mod, "conversation_memory", None)
                        if cm and hasattr(cm, "clear_turns"):
                            cm.clear_turns()
                except Exception:
                    pass

                # Clear clipboard db
                clip_db = self.get_history_file("clipboard_history.db")
                if os.path.exists(clip_db) and self._is_safe_to_delete(clip_db):
                    try:
                        sz = os.path.getsize(clip_db)
                        os.remove(clip_db)
                        freed += sz
                        cnt += 1
                    except Exception:
                        pass

                deleted_details["history"] = {"files": cnt, "bytes": freed}
                total_files_deleted += cnt
                total_bytes_freed += freed

            # 4. Clear Session Context & Queued Prompts
            if "context" in target_cats:
                cnt, freed = 0, 0
                ctx_file = self.get_context_file("desktop_context.json")
                if os.path.exists(ctx_file) and self._is_safe_to_delete(ctx_file):
                    try:
                        sz = os.path.getsize(ctx_file)
                        with open(ctx_file, "w", encoding="utf-8") as f:
                            json.dump({"last_app": None, "recent_actions": [], "updated_at": time.time()}, f, indent=2)
                        freed += sz
                        cnt += 1
                    except Exception:
                        pass

                # Reset in-memory context_tracker if active
                try:
                    import sys
                    if "context_tracker" in sys.modules:
                        mod = sys.modules["context_tracker"]
                        ct = getattr(mod, "context_tracker", None)
                        if ct and hasattr(ct, "clear"):
                            ct.clear()
                except Exception:
                    pass

                # Clear pending prompts
                prompts_file = self.get_context_file("pending_prompts.jsonl")
                if os.path.exists(prompts_file) and self._is_safe_to_delete(prompts_file):
                    try:
                        sz = os.path.getsize(prompts_file)
                        with open(prompts_file, "w", encoding="utf-8") as f:
                            f.write("")
                        freed += sz
                        cnt += 1
                    except Exception:
                        pass

                deleted_details["context"] = {"files": cnt, "bytes": freed}
                total_files_deleted += cnt
                total_bytes_freed += freed

            # 5. Clear Logs
            if "logs" in target_cats:
                cnt, freed = 0, 0
                for log_file in [self.get_logs_file("friday.log"), self.get_logs_file("audit.log")]:
                    if os.path.exists(log_file) and self._is_safe_to_delete(log_file):
                        try:
                            sz = os.path.getsize(log_file)
                            with open(log_file, "w", encoding="utf-8") as f:
                                f.write("")
                            freed += sz
                            cnt += 1
                        except Exception:
                            pass
                # Also delete rotated audit logs (audit.log.1, audit.log.2, etc.)
                for rot_file in glob.glob(os.path.join(self.logs_dir, "audit.log.*")):
                    if self._is_safe_to_delete(rot_file):
                        try:
                            sz = os.path.getsize(rot_file)
                            os.remove(rot_file)
                            freed += sz
                            cnt += 1
                        except Exception:
                            pass

                deleted_details["logs"] = {"files": cnt, "bytes": freed}
                total_files_deleted += cnt
                total_bytes_freed += freed

            # 6. Clear Indexes
            if "indexes" in target_cats:
                cnt, freed = 0, 0
                for fpath in glob.glob(os.path.join(self.indexes_dir, "*.*")):
                    if self._is_safe_to_delete(fpath):
                        try:
                            sz = os.path.getsize(fpath)
                            os.remove(fpath)
                            freed += sz
                            cnt += 1
                        except Exception:
                            pass
                deleted_details["indexes"] = {"files": cnt, "bytes": freed}
                total_files_deleted += cnt
                total_bytes_freed += freed

        mb_freed = round(total_bytes_freed / (1024 * 1024), 2)
        return {
            "success": True,
            "files_deleted": total_files_deleted,
            "bytes_freed": total_bytes_freed,
            "mb_freed": mb_freed,
            "categories_cleared": list(target_cats),
            "details": deleted_details,
            "message": f"Cleared {mb_freed} MB across {total_files_deleted} files, Sir."
        }


# Global singleton instance
cache_manager = CacheManager()
