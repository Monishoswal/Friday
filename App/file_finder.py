"""
Smart File Finder for Friday Desktop AI Agent (Milestone M6)
1. Index ONLY user-selected folders (file_index_dirs, default empty [], feature OFF until enabled).
2. Never indexes whole drive or root paths. Skips system folders, caches, hidden files, executables, and files > file_index_max_file_mb.
3. Filename, extension, and modification date search without AI.
4. Full-text search in TXT, MD, PDF with SQLite FTS5. Incremental indexing by size + modified time.
5. Uses pypdf (BSD) for PDF text extraction with page numbers.
6. All search results strictly pass security.validate_path. Opens results with default system app.
7. Generates small, safe excerpts on explicit request only.
8. Optional Everything CLI (es.exe) accelerator for fast filename lookup when available.
9. Zero external search engines (no Pocketsearch).
"""
import os
import re
import sys
import time
import shutil
import sqlite3
import threading
import subprocess
from typing import List, Dict, Any, Optional, Tuple

import pypdf

from config import load_config, get_config_val
from security import validate_path, is_executable_file

# System directories that must NEVER be indexed
DISALLOWED_DIR_NAMES = {
    "windows", "winnt", "program files", "program files (x86)",
    "appdata", "system volume information", "$recycle.bin",
    "recovery", "boot", "perflogs", "msocache",
    "node_modules", "__pycache__", ".git", ".svn", ".cache",
    ".idea", ".vscode", "temp", "tmp"
}

# Supported file extensions for full-text indexing
FTS_TEXT_EXTENSIONS = {".txt", ".md", ".markdown"}
FTS_PDF_EXTENSIONS = {".pdf"}
FTS_ALL_SUPPORTED = FTS_TEXT_EXTENSIONS | FTS_PDF_EXTENSIONS


def is_root_or_drive_path(path: str) -> bool:
    """Checks if a given path is a root drive (e.g. C:\\ or /)."""
    norm = os.path.normpath(path).strip()
    drive, tail = os.path.splitdrive(norm)
    if drive and tail in ("\\", "/", ""):
        return True
    if norm in ("\\", "/"):
        return True
    return False


def is_system_or_hidden_folder(dir_name: str) -> bool:
    """Checks if a folder name matches system or hidden directory conventions."""
    base = os.path.basename(dir_name).strip().lower()
    if not base:
        return False
    if base.startswith(".") or base in DISALLOWED_DIR_NAMES:
        return True
    return False


def is_hidden_file(filepath: str) -> bool:
    """Checks if a file is hidden (leading dot or Windows hidden file attribute)."""
    base = os.path.basename(filepath)
    if base.startswith("."):
        return True
    if sys.platform == "win32":
        try:
            import win32file
            attrs = win32file.GetFileAttributesW(filepath)
            if attrs != -1 and (attrs & 2):  # 2 is FILE_ATTRIBUTE_HIDDEN
                return True
        except Exception:
            pass
    return False


class FileFinder:
    """
    Local, secure, incremental file indexer and search engine backed by SQLite FTS5.
    """

    def __init__(self, db_path: Optional[str] = None):
        if db_path:
            self.db_path = db_path
        else:
            base_dir = os.path.dirname(os.path.abspath(__file__))
            self.db_path = os.path.join(base_dir, "file_index.db")

        self._lock = threading.RLock()
        self._local = threading.local()

        self._worker_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()  # Not paused by default

        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """Returns a thread-local SQLite connection."""
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            # Enable WAL mode for concurrent read/write efficiency
            try:
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute("PRAGMA synchronous=NORMAL;")
            except Exception:
                pass
            self._local.conn = conn
        return conn

    def _init_db(self):
        """Initializes database schema and FTS5 tables."""
        with self._lock:
            conn = self._get_connection()
            with conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS indexed_files (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        path TEXT UNIQUE NOT NULL,
                        filename TEXT NOT NULL,
                        extension TEXT NOT NULL,
                        size_bytes INTEGER NOT NULL,
                        mtime REAL NOT NULL,
                        indexed_at REAL NOT NULL,
                        is_pdf INTEGER NOT NULL DEFAULT 0,
                        total_pages INTEGER NOT NULL DEFAULT 0
                    );
                """)
                conn.execute("CREATE INDEX IF NOT EXISTS idx_files_path ON indexed_files(path);")
                conn.execute("CREATE INDEX IF NOT EXISTS idx_files_name ON indexed_files(filename);")
                conn.execute("CREATE INDEX IF NOT EXISTS idx_files_ext ON indexed_files(extension);")
                conn.execute("CREATE INDEX IF NOT EXISTS idx_files_mtime ON indexed_files(mtime);")

                conn.execute("""
                    CREATE VIRTUAL TABLE IF NOT EXISTS file_content_fts USING fts5(
                        path UNINDEXED,
                        page_num UNINDEXED,
                        content,
                        tokenize = 'unicode61'
                    );
                """)

    def is_enabled(self) -> bool:
        """Checks if file indexing is enabled in configuration."""
        cfg = load_config()
        return bool(cfg.get("file_index_enabled", False))

    def get_index_dirs(self) -> List[str]:
        """Returns normalized, canonicalized allowed index directories."""
        cfg = load_config()
        raw_dirs = cfg.get("file_index_dirs", [])
        if not isinstance(raw_dirs, list):
            return []

        valid_dirs = []
        for d in raw_dirs:
            if not d or not isinstance(d, str):
                continue
            norm = os.path.realpath(os.path.expanduser(d.strip()))
            if is_root_or_drive_path(norm):
                continue  # Never index whole drives
            if os.path.isdir(norm):
                valid_dirs.append(norm)
        return valid_dirs

    def get_allowed_search_dirs(self) -> List[str]:
        """Returns the union of allowed_dirs and configured file_index_dirs."""
        cfg = load_config()
        configured = cfg.get("allowed_dirs") or []
        index_dirs = self.get_index_dirs()
        valid_custom = []
        for d in configured:
            if d and isinstance(d, str):
                p = os.path.realpath(d)
                if os.path.exists(p):
                    valid_custom.append(p)
        return list(set(valid_custom + index_dirs))

    def get_max_file_size_bytes(self) -> int:
        """Returns the maximum file size for indexing in bytes (default 25 MB)."""
        cfg = load_config()
        max_mb = cfg.get("file_index_max_file_mb", 25)
        try:
            return int(max_mb) * 1024 * 1024
        except Exception:
            return 25 * 1024 * 1024

    def clear_index(self, folder: Optional[str] = None):
        """Clears index entries completely or for a specific folder."""
        with self._lock:
            conn = self._get_connection()
            with conn:
                if folder:
                    norm_folder = os.path.realpath(folder)
                    # Find matching paths
                    rows = conn.execute("SELECT path FROM indexed_files").fetchall()
                    paths_to_del = [r["path"] for r in rows if r["path"].startswith(norm_folder)]
                    for p in paths_to_del:
                        conn.execute("DELETE FROM file_content_fts WHERE path = ?", (p,))
                        conn.execute("DELETE FROM indexed_files WHERE path = ?", (p,))
                else:
                    conn.execute("DELETE FROM file_content_fts;")
                    conn.execute("DELETE FROM indexed_files;")

    def _extract_text_file(self, file_path: str, max_bytes: int) -> str:
        """Extracts text content safely from plain text or markdown file."""
        try:
            with open(file_path, "rb") as f:
                raw_bytes = f.read(max_bytes)
            try:
                return raw_bytes.decode("utf-8")
            except UnicodeDecodeError:
                return raw_bytes.decode("latin-1", errors="replace")
        except Exception:
            return ""

    def _extract_pdf_pages(self, file_path: str) -> List[Tuple[int, str]]:
        """
        Extracts text page-by-page from a PDF using pypdf.
        Returns list of (page_num, page_text) tuples where page_num is 1-indexed.
        """
        results = []
        try:
            reader = pypdf.PdfReader(file_path)
            for idx, page in enumerate(reader.pages):
                try:
                    txt = page.extract_text() or ""
                    clean_txt = txt.strip()
                    if clean_txt:
                        results.append((idx + 1, clean_txt))
                except Exception:
                    continue
        except Exception:
            pass
        return results

    def index_single_file(self, file_path: str) -> bool:
        """
        Indexes or updates a single file into SQLite FTS5 incrementally.
        Returns True if indexed/updated, False if skipped or unchanged.
        """
        real_path = os.path.realpath(file_path)
        if not os.path.isfile(real_path):
            return False

        filename = os.path.basename(real_path)
        _, ext = os.path.splitext(filename.lower())

        # Exclusions: executables, hidden files
        if is_executable_file(real_path) or is_hidden_file(real_path):
            return False

        try:
            st = os.stat(real_path)
        except Exception:
            return False

        size_bytes = st.st_size
        mtime = st.st_mtime
        max_bytes = self.get_max_file_size_bytes()

        if size_bytes > max_bytes:
            return False

        conn = self._get_connection()
        with self._lock:
            # Check existing record for incremental indexing
            existing = conn.execute(
                "SELECT size_bytes, mtime FROM indexed_files WHERE path = ?",
                (real_path,)
            ).fetchone()

            if existing is not None:
                if existing["size_bytes"] == size_bytes and abs(existing["mtime"] - mtime) < 0.01:
                    return False  # Unchanged, skip re-indexing

            # Clean previous FTS content if updating
            with conn:
                conn.execute("DELETE FROM file_content_fts WHERE path = ?", (real_path,))

                is_pdf = 1 if ext in FTS_PDF_EXTENSIONS else 0
                total_pages = 0

                # Extract and index text content if supported
                if ext in FTS_TEXT_EXTENSIONS:
                    content = self._extract_text_file(real_path, max_bytes)
                    if content.strip():
                        conn.execute(
                            "INSERT INTO file_content_fts (path, page_num, content) VALUES (?, ?, ?)",
                            (real_path, 1, content)
                        )
                    total_pages = 1
                elif ext in FTS_PDF_EXTENSIONS:
                    pdf_pages = self._extract_pdf_pages(real_path)
                    total_pages = len(pdf_pages)
                    for page_num, page_content in pdf_pages:
                        conn.execute(
                            "INSERT INTO file_content_fts (path, page_num, content) VALUES (?, ?, ?)",
                            (real_path, page_num, page_content)
                        )

                # Upsert file metadata
                conn.execute("""
                    INSERT INTO indexed_files (path, filename, extension, size_bytes, mtime, indexed_at, is_pdf, total_pages)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(path) DO UPDATE SET
                        filename=excluded.filename,
                        extension=excluded.extension,
                        size_bytes=excluded.size_bytes,
                        mtime=excluded.mtime,
                        indexed_at=excluded.indexed_at,
                        is_pdf=excluded.is_pdf,
                        total_pages=excluded.total_pages;
                """, (real_path, filename, ext, size_bytes, mtime, time.time(), is_pdf, total_pages))

        return True

    def scan_once(self) -> Dict[str, int]:
        """
        Executes a single scan pass over all configured folders.
        Prunes removed files and folders, indexes modified/new files.
        """
        if not self.is_enabled():
            return {"indexed": 0, "pruned": 0, "scanned": 0}

        index_dirs = self.get_index_dirs()
        if not index_dirs:
            return {"indexed": 0, "pruned": 0, "scanned": 0}

        conn = self._get_connection()
        indexed_count = 0
        scanned_count = 0
        pruned_count = 0

        # 1. Prune files no longer on disk or in removed folders
        with self._lock:
            existing_rows = conn.execute("SELECT path FROM indexed_files").fetchall()
            for r in existing_rows:
                p = r["path"]
                # If path is not within any allowed index_dir or file deleted, remove
                in_dir = any(os.path.commonpath([p, d]) == d for d in index_dirs if os.path.exists(d))
                if not in_dir or not os.path.exists(p):
                    with conn:
                        conn.execute("DELETE FROM file_content_fts WHERE path = ?", (p,))
                        conn.execute("DELETE FROM indexed_files WHERE path = ?", (p,))
                    pruned_count += 1

        # 2. Walk configured folders
        for folder in index_dirs:
            if self._stop_event.is_set():
                break

            for root, dirs, files in os.walk(folder):
                if self._stop_event.is_set():
                    break

                self._pause_event.wait()  # Block while paused

                # Filter out system and hidden subdirectories
                dirs[:] = [
                    d for d in dirs
                    if not is_system_or_hidden_folder(d)
                ]

                for f in files:
                    if self._stop_event.is_set():
                        break

                    self._pause_event.wait()

                    full_path = os.path.join(root, f)
                    scanned_count += 1
                    try:
                        did_index = self.index_single_file(full_path)
                        if did_index:
                            indexed_count += 1
                    except Exception:
                        pass

                    # Low priority yield
                    time.sleep(0.005)

        return {"indexed": indexed_count, "pruned": pruned_count, "scanned": scanned_count}

    def start_worker(self, interval_seconds: float = 60.0):
        """Starts background worker thread for periodic indexing."""
        if self._worker_thread and self._worker_thread.is_alive():
            return

        self._stop_event.clear()
        self._pause_event.set()

        def _worker_loop():
            while not self._stop_event.is_set():
                try:
                    self.scan_once()
                except Exception:
                    pass

                # Sleep in short slices to respond quickly to stop/pause
                wait_slices = int(interval_seconds * 10)
                for _ in range(wait_slices):
                    if self._stop_event.is_set():
                        break
                    time.sleep(0.1)

        self._worker_thread = threading.Thread(target=_worker_loop, daemon=True, name="FileFinderWorker")
        self._worker_thread.start()

    def stop_worker(self):
        """Stops background worker thread."""
        self._stop_event.set()
        self._pause_event.set()
        if self._worker_thread and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=2.0)
            self._worker_thread = None

    def pause(self):
        """Pauses the indexing worker."""
        self._pause_event.clear()

    def resume(self):
        """Resumes the indexing worker."""
        self._pause_event.set()

    def is_paused(self) -> bool:
        """Returns True if the indexing worker is paused."""
        return not self._pause_event.is_set()

    def _find_es_exe(self) -> Optional[str]:
        """Locates the Everything command-line executable if installed."""
        which_path = shutil.which("es.exe") or shutil.which("es")
        if which_path and os.path.isfile(which_path):
            return which_path

        common_locations = [
            r"C:\Program Files\Everything\es.exe",
            r"C:\Program Files (x86)\Everything\es.exe",
        ]
        for p in common_locations:
            if os.path.isfile(p):
                return p
        return None

    def _search_es(self, query: str, limit: int = 8) -> List[str]:
        """
        Executes fast filename search via Everything CLI accelerator (es.exe).
        Results are strictly validated: must reside in configured folders,
        cannot be executables, and must pass security.validate_path.
        """
        es_path = self._find_es_exe()
        if not es_path:
            return []

        index_dirs = self.get_index_dirs()
        if not index_dirs:
            return []

        try:
            cmd = [es_path, "-n", str(limit * 2), query]
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=2.0,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            if proc.returncode != 0 or not proc.stdout:
                return []

            results = []
            for line in proc.stdout.splitlines():
                candidate = line.strip()
                if not candidate or not os.path.exists(candidate):
                    continue

                real_candidate = os.path.realpath(candidate)
                # Ensure within configured folders
                in_allowed = any(
                    os.path.commonpath([real_candidate, d]) == d
                    for d in index_dirs if os.path.exists(d)
                )
                if not in_allowed or is_executable_file(real_candidate):
                    continue

                valid, _, _ = validate_path(real_candidate, allowed_dirs=self.get_allowed_search_dirs())
                if valid:
                    results.append(real_candidate)
                    if len(results) >= limit:
                        break

            return results
        except Exception:
            return []

    def _sanitize_fts_query(self, query: str) -> str:
        """Sanitizes search query for SQLite FTS5 prefix and token matching."""
        cleaned = re.sub(r"[^\w\s-]", " ", query).strip()
        tokens = cleaned.split()
        if not tokens:
            return ""
        # Prefix match each word for responsive live typing
        return " ".join(f'"{t}"*' for t in tokens)

    def search_files(
        self,
        query: str,
        mode: str = "all",
        extension: Optional[str] = None,
        modified_after: Optional[float] = None,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Searches files by filename, extension, date, or full-text content.
        Modes: 'filename', 'content', 'all'.
        Enforces security.validate_path on every result.
        Returns exact page numbers for PDF content hits.
        """
        q = query.strip()
        if not q and not extension and modified_after is None:
            return []

        results: List[Dict[str, Any]] = []
        seen_keys = set()
        conn = self._get_connection()

        # 1. Filename / Accelerator search
        if mode in ("filename", "all") and q:
            # 1a. Try Everything accelerator if available
            es_hits = self._search_es(q, limit=min(limit, 8))
            for path in es_hits:
                if path in seen_keys:
                    continue
                try:
                    st = os.stat(path)
                    fn = os.path.basename(path)
                    _, ext = os.path.splitext(fn.lower())
                    if extension and ext != extension.lower():
                        continue
                    if modified_after is not None and st.st_mtime < modified_after:
                        continue

                    valid, _, _ = validate_path(path, allowed_dirs=self.get_allowed_search_dirs())
                    if valid:
                        seen_keys.add(path)
                        results.append({
                            "path": path,
                            "filename": fn,
                            "extension": ext,
                            "size_bytes": st.st_size,
                            "mtime": st.st_mtime,
                            "match_type": "filename",
                            "page_num": None,
                            "snippet": f"Filename match: {fn}"
                        })
                except Exception:
                    continue

            # 1b. Built-in database filename search
            name_pattern = f"%{q}%"
            sql = "SELECT * FROM indexed_files WHERE filename LIKE ?"
            params: List[Any] = [name_pattern]

            if extension:
                sql += " AND extension = ?"
                params.append(extension.lower())
            if modified_after is not None:
                sql += " AND mtime >= ?"
                params.append(modified_after)

            sql += " ORDER BY mtime DESC LIMIT ?"
            params.append(limit)

            rows = conn.execute(sql, params).fetchall()
            for r in rows:
                p = r["path"]
                if p in seen_keys:
                    continue
                valid, _, _ = validate_path(p, allowed_dirs=self.get_allowed_search_dirs())
                if valid:
                    seen_keys.add(p)
                    results.append({
                        "path": p,
                        "filename": r["filename"],
                        "extension": r["extension"],
                        "size_bytes": r["size_bytes"],
                        "mtime": r["mtime"],
                        "match_type": "filename",
                        "page_num": None,
                        "snippet": f"Filename match: {r['filename']}"
                    })

        # 2. Full-text search (SQLite FTS5)
        if mode in ("content", "all") and q and len(results) < limit:
            sanitized = self._sanitize_fts_query(q)
            if sanitized:
                fts_limit = limit - len(results)
                fts_sql = """
                    SELECT f.path, f.page_num, snippet(file_content_fts, 2, '...', '...', '...', 15) as snip,
                           i.filename, i.extension, i.size_bytes, i.mtime, i.is_pdf
                    FROM file_content_fts f
                    JOIN indexed_files i ON f.path = i.path
                    WHERE file_content_fts MATCH ?
                """
                fts_params: List[Any] = [sanitized]

                if extension:
                    fts_sql += " AND i.extension = ?"
                    fts_params.append(extension.lower())
                if modified_after is not None:
                    fts_sql += " AND i.mtime >= ?"
                    fts_params.append(modified_after)

                fts_sql += " ORDER BY rank LIMIT ?"
                fts_params.append(fts_limit)

                try:
                    fts_rows = conn.execute(fts_sql, fts_params).fetchall()
                    for r in fts_rows:
                        p = r["path"]
                        key = (p, r["page_num"])
                        if key in seen_keys:
                            continue

                        valid, _, _ = validate_path(p, allowed_dirs=self.get_allowed_search_dirs())
                        if valid:
                            seen_keys.add(key)
                            page = int(r["page_num"]) if r["is_pdf"] else None
                            snip_text = r["snip"].replace("\n", " ").strip() if r["snip"] else ""
                            results.append({
                                "path": p,
                                "filename": r["filename"],
                                "extension": r["extension"],
                                "size_bytes": r["size_bytes"],
                                "mtime": r["mtime"],
                                "match_type": "content",
                                "page_num": page,
                                "snippet": snip_text
                            })
                except Exception:
                    pass

        return results[:limit]

    def open_file(self, path: str) -> Tuple[bool, str]:
        """
        Safely opens a file with the default system application.
        Rejects executables and unauthorized paths.
        """
        valid, msg, real = validate_path(path, allowed_dirs=self.get_allowed_search_dirs())
        if not valid or not real:
            return False, f"Cannot open file: {msg}"

        if is_executable_file(real):
            return False, "Access denied: Opening executable files is prohibited, Sir."

        if not os.path.exists(real):
            return False, f"File does not exist: {real}"

        try:
            if sys.platform == "win32":
                os.startfile(real)
            else:
                opener = "open" if sys.platform == "darwin" else "xdg-open"
                subprocess.Popen([opener, real])
            return True, f"Opened {os.path.basename(real)}, Sir."
        except Exception as e:
            return False, f"Failed to open file: {str(e)[:50]}"

    def get_excerpt(
        self,
        path: str,
        query: Optional[str] = None,
        page_num: Optional[int] = None,
        max_chars: int = 500
    ) -> Optional[str]:
        """
        Extracts a concise, safe excerpt from a file (or specific PDF page).
        Sent to AI strictly on explicit request.
        """
        valid, _, real = validate_path(path, allowed_dirs=self.get_allowed_search_dirs())
        if not valid or not real or not os.path.isfile(real):
            return None

        _, ext = os.path.splitext(real.lower())

        content = ""
        if ext in FTS_PDF_EXTENSIONS:
            pages = self._extract_pdf_pages(real)
            if page_num and 1 <= page_num <= len(pages):
                for p_num, p_txt in pages:
                    if p_num == page_num:
                        content = p_txt
                        break
            else:
                content = " ".join(p[1] for p in pages[:3])
        elif ext in FTS_TEXT_EXTENSIONS:
            content = self._extract_text_file(real, max_bytes=64 * 1024)

        if not content:
            return None

        content = " ".join(content.split())  # Normalize whitespace

        if query:
            q_clean = query.strip().lower()
            idx = content.lower().find(q_clean)
            if idx != -1:
                start = max(0, idx - 100)
                end = min(len(content), start + max_chars)
                snip = content[start:end]
                prefix = "..." if start > 0 else ""
                suffix = "..." if end < len(content) else ""
                return f"{prefix}{snip}{suffix}"

        return content[:max_chars] + ("..." if len(content) > max_chars else "")


# Global singleton
file_finder = FileFinder()
