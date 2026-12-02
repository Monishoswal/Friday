"""
Unit tests for Milestone M6: Smart File Finder
1. Default configuration & disabled status
2. Exclusions: root paths, system directories, hidden files, executables, oversized files
3. FTS5 full-text indexing & search on TXT, MD, and multi-page PDF (page numbers)
4. Incremental indexing (skips unchanged files, prunes deleted files)
5. Worker thread control (pause, resume, stop)
6. Security enforcement (validate_path on all results and open_file)
7. Safe excerpt generation
8. Command palette & assistant router integration
9. Telegram Bridge zero-diff regression check
"""
import os
import sys
import time
import tempfile
import subprocess
import pytest
import pypdf

from file_finder import (
    FileFinder, is_root_or_drive_path, is_system_or_hidden_folder, is_hidden_file
)
from config import load_config
from assistant_router import assistant_router
from permissions import classify_action, ActionCategory
from palette import CommandPalette


@pytest.fixture
def temp_finder(tmp_path):
    """Creates a temporary FileFinder instance with an isolated database."""
    db_file = str(tmp_path / "test_file_index.db")
    finder = FileFinder(db_path=db_file)
    yield finder
    finder.stop_worker()


def test_default_config_disabled(monkeypatch, temp_finder):
    """File finder must default to disabled with empty dirs and 25MB limit."""
    cfg = load_config()
    assert cfg.get("file_index_enabled") is False
    assert cfg.get("file_index_dirs") == []
    assert cfg.get("file_index_max_file_mb") == 25

    # When disabled, scan_once does nothing
    res = temp_finder.scan_once()
    assert res["indexed"] == 0
    assert res["scanned"] == 0


def test_root_and_system_folder_rejection(temp_finder, monkeypatch):
    """Drive roots and system folders must be strictly rejected."""
    assert is_root_or_drive_path("C:\\") is True
    assert is_root_or_drive_path("C:/") is True
    assert is_root_or_drive_path("/") is True
    assert is_root_or_drive_path("D:\\") is True
    assert is_root_or_drive_path("C:\\Users\\Monish\\Documents") is False

    assert is_system_or_hidden_folder("Windows") is True
    assert is_system_or_hidden_folder("Program Files") is True
    assert is_system_or_hidden_folder("AppData") is True
    assert is_system_or_hidden_folder(".git") is True
    assert is_system_or_hidden_folder("node_modules") is True
    assert is_system_or_hidden_folder("my_notes") is False

    # Config with C:\ drive should be filtered out from index dirs
    monkeypatch.setattr("file_finder.load_config", lambda: {
        "file_index_enabled": True,
        "file_index_dirs": ["C:\\", "/"]
    })
    dirs = temp_finder.get_index_dirs()
    assert len(dirs) == 0


def test_skipping_executables_and_oversized_files(temp_finder, tmp_path, monkeypatch):
    """Executables, hidden files, and oversized files must be skipped."""
    work_dir = tmp_path / "work_docs"
    work_dir.mkdir()

    # Create safe text file
    safe_txt = work_dir / "safe.txt"
    safe_txt.write_text("Hello world", encoding="utf-8")

    # Create executable file
    bad_exe = work_dir / "script.bat"
    bad_exe.write_text("echo virus", encoding="utf-8")

    # Create hidden file
    dot_file = work_dir / ".hidden_notes.txt"
    dot_file.write_text("Secret notes", encoding="utf-8")

    # Create oversized file (> 1 MB when max set to 1)
    big_file = work_dir / "oversized.txt"
    big_file.write_text("A" * (1024 * 1024 + 100), encoding="utf-8")

    monkeypatch.setattr("file_finder.load_config", lambda: {
        "file_index_enabled": True,
        "file_index_dirs": [str(work_dir)],
        "file_index_max_file_mb": 1,
        "allowed_dirs": [str(work_dir)]
    })

    res = temp_finder.scan_once()
    assert res["indexed"] == 1  # Only safe.txt indexed

    hits = temp_finder.search_files("safe")
    assert len(hits) == 1
    assert hits[0]["filename"] == "safe.txt"

    # Ensure bad files are not in results
    assert len(temp_finder.search_files("script")) == 0
    assert len(temp_finder.search_files("hidden")) == 0
    assert len(temp_finder.search_files("oversized")) == 0


def test_txt_md_pdf_fulltext_search_fts5(temp_finder, tmp_path, monkeypatch):
    """FTS5 text search on TXT, MD, and PDF returning exact page numbers."""
    docs_dir = tmp_path / "indexed_docs"
    docs_dir.mkdir()

    # 1. TXT file
    (docs_dir / "notes.txt").write_text("Antigravity island architecture and dynamic aura.", encoding="utf-8")

    # 2. Markdown file
    (docs_dir / "readme.md").write_text("# Project Setup\nComprehensive quantum guidelines for deployment.", encoding="utf-8")

    # 3. Multi-page PDF via pypdf
    pdf_path = docs_dir / "report.pdf"
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.add_blank_page(width=100, height=100)
    # Add page text if supported or write standard PDF
    with open(pdf_path, "wb") as f:
        writer.write(f)

    # Mock _extract_pdf_pages for deterministic multi-page content verification
    original_extract_pdf = temp_finder._extract_pdf_pages
    def mock_extract(path):
        if "report.pdf" in path:
            return [
                (1, "Executive summary and mission objective."),
                (2, "Orbital mechanics and deep space telemetry.")
            ]
        return original_extract_pdf(path)
    monkeypatch.setattr(temp_finder, "_extract_pdf_pages", mock_extract)

    monkeypatch.setattr("file_finder.load_config", lambda: {
        "file_index_enabled": True,
        "file_index_dirs": [str(docs_dir)],
        "file_index_max_file_mb": 25,
        "allowed_dirs": [str(docs_dir)]
    })

    scan_res = temp_finder.scan_once()
    assert scan_res["indexed"] == 3

    # Search in TXT
    txt_hits = temp_finder.search_files("architecture", mode="content")
    assert len(txt_hits) >= 1
    assert txt_hits[0]["filename"] == "notes.txt"
    assert txt_hits[0]["match_type"] == "content"

    # Search in Markdown
    md_hits = temp_finder.search_files("quantum", mode="content")
    assert len(md_hits) >= 1
    assert md_hits[0]["filename"] == "readme.md"

    # Search in PDF page 2 (verifies exact page number reporting)
    pdf_hits = temp_finder.search_files("telemetry", mode="content")
    assert len(pdf_hits) >= 1
    assert pdf_hits[0]["filename"] == "report.pdf"
    assert pdf_hits[0]["page_num"] == 2


def test_incremental_indexing(temp_finder, tmp_path, monkeypatch):
    """Incremental indexing skips unmodified files and prunes deleted files."""
    inc_dir = tmp_path / "inc_docs"
    inc_dir.mkdir()

    file_a = inc_dir / "file_a.txt"
    file_a.write_text("Original content of file A", encoding="utf-8")
    file_b = inc_dir / "file_b.txt"
    file_b.write_text("Original content of file B", encoding="utf-8")

    monkeypatch.setattr("file_finder.load_config", lambda: {
        "file_index_enabled": True,
        "file_index_dirs": [str(inc_dir)],
        "file_index_max_file_mb": 25,
        "allowed_dirs": [str(inc_dir)]
    })

    res1 = temp_finder.scan_once()
    assert res1["indexed"] == 2

    # Second pass without modifications should index 0 files
    res2 = temp_finder.scan_once()
    assert res2["indexed"] == 0
    assert res2["pruned"] == 0

    # Modify file_a (update mtime and size)
    time.sleep(0.05)
    file_a.write_text("Updated and modified content of file A with extra text", encoding="utf-8")
    res3 = temp_finder.scan_once()
    assert res3["indexed"] == 1

    # Delete file_b
    file_b.unlink()
    res4 = temp_finder.scan_once()
    assert res4["pruned"] == 1
    assert len(temp_finder.search_files("file_b")) == 0


def test_worker_pause_resume_stop(temp_finder):
    """Worker thread supports pause, resume, and graceful stop."""
    temp_finder.start_worker(interval_seconds=0.2)
    assert temp_finder.is_paused() is False

    temp_finder.pause()
    assert temp_finder.is_paused() is True

    temp_finder.resume()
    assert temp_finder.is_paused() is False

    temp_finder.stop_worker()
    assert temp_finder._worker_thread is None


def test_validate_path_enforcement(temp_finder, tmp_path, monkeypatch):
    """All search results and open_file operations strictly enforce validate_path."""
    allowed_folder = tmp_path / "allowed"
    allowed_folder.mkdir()
    secret_folder = tmp_path / "restricted"
    secret_folder.mkdir()

    (allowed_folder / "pub.txt").write_text("Public document", encoding="utf-8")
    (secret_folder / "secret.txt").write_text("Private document", encoding="utf-8")

    monkeypatch.setattr("file_finder.load_config", lambda: {
        "file_index_enabled": True,
        "file_index_dirs": [str(allowed_folder)],
        "allowed_dirs": [str(allowed_folder)],
        "file_index_max_file_mb": 25
    })

    temp_finder.scan_once()

    # Search results only contain files in allowed_dirs
    hits = temp_finder.search_files("Public")
    assert len(hits) == 1

    # open_file rejects paths outside allowed_dirs
    ok, msg = temp_finder.open_file(str(secret_folder / "secret.txt"))
    assert ok is False
    assert "Access denied" in msg or "outside" in msg

    # open_file rejects executables
    ok2, msg2 = temp_finder.open_file("C:\\Windows\\notepad.exe")
    assert ok2 is False


def test_get_excerpt(temp_finder, tmp_path, monkeypatch):
    """Safe excerpt extraction respects query and character boundaries."""
    doc_dir = tmp_path / "excerpt_docs"
    doc_dir.mkdir()
    txt = doc_dir / "article.txt"
    txt.write_text("Introduction. Antigravity propulsion is designed for silent atmospheric flight. Conclusion.", encoding="utf-8")

    monkeypatch.setattr("file_finder.load_config", lambda: {
        "file_index_enabled": True,
        "file_index_dirs": [str(doc_dir)],
        "allowed_dirs": [str(doc_dir)],
        "file_index_max_file_mb": 25
    })

    excerpt = temp_finder.get_excerpt(str(txt), query="propulsion", max_chars=40)
    assert excerpt is not None
    assert "propulsion" in excerpt
    assert len(excerpt) <= 60  # Account for ellipsis


def test_router_and_permissions_classification():
    """Assistant router routes file intents and permissions classifies them."""
    plan_open = assistant_router.classify_and_route("open file C:\\docs\\test.pdf")
    assert plan_open["type"] == "FILE_OPEN"
    assert "test.pdf" in plan_open["path"]

    cat_open, desc_open = classify_action("FILE_OPEN", {"path": "test.pdf"})
    assert cat_open == ActionCategory.REVERSIBLE_WRITE

    plan_search = assistant_router.classify_and_route("find file budget report")
    assert plan_search["type"] == "FILE_SEARCH"
    assert "budget report" in plan_search["query"]

    cat_search, desc_search = classify_action("FILE_SEARCH", {"query": "budget"})
    assert cat_search == ActionCategory.READ_ONLY


def test_telegram_bridge_untouched():
    """Telegram bridge must have exactly zero git diff across all milestones."""
    res = subprocess.run(
        ["git", "diff", "--exit-code", "telegram_bridge.py"],
        capture_output=True,
        text=True
    )
    assert res.returncode == 0, f"telegram_bridge.py was modified: {res.stdout}"
