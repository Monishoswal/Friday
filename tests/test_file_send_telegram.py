"""
Unit and Integration Tests for Friday Remote File & Document Transmission via Telegram.
Verifies:
1. Natural language intent parsing and routing for file send requests
2. Directory resolution (prioritizing hinted folders like downloads/desktop/documents)
3. Matching engine (exact, stem/extension-less, prefix, substring, newest mtime)
4. Multi-format support (.pdf, .docx, .pptx, .xlsx, .txt, .zip, .png, etc.)
5. Smart format emoji assignment and metadata captioning
6. 50 MB Telegram file size cap enforcement
7. Security Tier 0 classification for instantaneous authenticated phone delivery
8. Telegram bridge integration
"""
import os
import sys
import tempfile
import time
import pytest
from unittest.mock import MagicMock

from assistant_router import assistant_router
from file_transfer import FileTransferManager, file_transfer, DEFAULT_MAX_SEND_MB
from security import get_action_tier, TIER_0
from dispatcher import CommandDispatcher


class DummyBridge:
    def __init__(self):
        self.sent_documents = []
        self.sent_messages = []
        self.chat_actions = []

    def send_document(self, chat_id, doc_path, caption="", parse_mode="HTML"):
        self.sent_documents.append({
            "chat_id": chat_id,
            "doc_path": doc_path,
            "caption": caption,
            "parse_mode": parse_mode
        })
        return True

    def send_message(self, chat_id, text, reply_markup=None, parse_mode="HTML"):
        self.sent_messages.append({
            "chat_id": chat_id,
            "text": text,
            "reply_markup": reply_markup,
            "parse_mode": parse_mode
        })
        return {"message_id": 999}

    def send_chat_action(self, chat_id, action="upload_document"):
        self.chat_actions.append({"chat_id": chat_id, "action": action})
        return True


def test_parse_file_send_intent_variations():
    """Verifies that all phrasing variations of file send requests are parsed correctly."""
    # 1. Exact user prompt from requirements
    res = assistant_router._parse_file_send_intent(
        "Friday send me the CodeX.pdf from my downloads folder",
        "send me the codex.pdf from my downloads folder"
    )
    assert res is not None
    fname, folder = res
    assert fname.lower() == "codex.pdf"
    assert folder.lower() == "downloads"

    # 2. Short conversational
    res = assistant_router._parse_file_send_intent(
        "send me CodeX.pdf from downloads",
        "send me codex.pdf from downloads"
    )
    assert res == ("CodeX.pdf", "downloads")

    # 3. Inverted 'from downloads send...'
    res = assistant_router._parse_file_send_intent(
        "from downloads send me CodeX.pdf",
        "from downloads send me codex.pdf"
    )
    assert res == ("CodeX.pdf", "downloads")

    # 4. Desktop folder
    res = assistant_router._parse_file_send_intent(
        "send me the file report.docx from desktop",
        "send me the file report.docx from desktop"
    )
    assert res == ("report.docx", "desktop")

    # 5. Without folder hint (has extension)
    res = assistant_router._parse_file_send_intent(
        "send me CodeX.pdf",
        "send me codex.pdf"
    )
    assert res == ("CodeX.pdf", None)

    # 6. With explicit 'to my phone'
    res = assistant_router._parse_file_send_intent(
        "Friday send presentation.pptx from downloads to my phone",
        "send presentation.pptx from downloads to my phone"
    )
    assert res == ("presentation.pptx", "downloads")

    # 7. Slash command
    res = assistant_router._parse_file_send_intent("/send CodeX.pdf", "send codex.pdf")
    assert res == ("CodeX.pdf", None)

    res = assistant_router._parse_file_send_intent("/send CodeX.pdf from downloads", "send codex.pdf from downloads")
    assert res == ("CodeX.pdf", "downloads")


def test_classify_and_route_file_send():
    """Verifies that assistant_router routes file send requests to FILE_SEND intent."""
    plan = assistant_router.classify_and_route("Friday send me the CodeX.pdf from my downloads folder")
    assert plan["type"] == "FILE_SEND"
    assert plan["filename"] == "CodeX.pdf"
    assert plan["folder"] == "downloads"
    assert "CodeX.pdf" in plan["title"]
    assert "downloads" in plan["reply"]

    # Short label check
    lbl = assistant_router.get_short_label(plan)
    assert "Send" in lbl


def test_resolve_search_directories(tmp_path):
    """Verifies folder resolution prioritizing hinted folder."""
    ft = FileTransferManager()

    # Hint: downloads
    dirs_dl = ft.resolve_search_directories("downloads")
    assert len(dirs_dl) > 0
    assert "downloads" in dirs_dl[0].lower()

    # Hint: desktop
    dirs_desk = ft.resolve_search_directories("desktop")
    assert "desktop" in dirs_desk[0].lower()

    # Hint: custom directory path
    custom_dir = str(tmp_path / "my_custom_folder")
    os.makedirs(custom_dir, exist_ok=True)
    dirs_custom = ft.resolve_search_directories(custom_dir)
    assert dirs_custom[0].lower() == os.path.abspath(custom_dir).lower()

    # Hint: None -> includes downloads and desktop
    dirs_none = ft.resolve_search_directories(None)
    lower_all = [d.lower() for d in dirs_none]
    assert any("downloads" in d for d in lower_all)
    assert any("desktop" in d for d in lower_all)


def test_find_matching_file_exact_and_stem(tmp_path):
    """Verifies matching engine for exact filenames and extension-less queries."""
    ft = FileTransferManager()

    # Create dummy files
    pdf_path = tmp_path / "CodeX.pdf"
    pdf_path.write_text("dummy pdf content")
    docx_path = tmp_path / "report.docx"
    docx_path.write_text("dummy docx content")

    search_dirs = [str(tmp_path)]

    # 1. Exact match with extension
    best, all_m = ft.find_matching_file("CodeX.pdf", search_dirs)
    assert best == str(pdf_path)

    # 2. Case-insensitive exact match
    best, all_m = ft.find_matching_file("codex.pdf", search_dirs)
    assert best == str(pdf_path)

    # 3. Stem match without extension
    best, all_m = ft.find_matching_file("CodeX", search_dirs)
    assert best == str(pdf_path)

    # 4. Word stem match
    best, all_m = ft.find_matching_file("report", search_dirs)
    assert best == str(docx_path)

    # 5. Non-existent file
    best, all_m = ft.find_matching_file("non_existent_file.xyz", search_dirs)
    assert best is None
    assert all_m == []


def test_find_matching_file_priority_over_fallback(tmp_path):
    """Verifies that files in the hinted folder (dir 0) take strict priority over fallback dirs."""
    ft = FileTransferManager()

    dir_hinted = tmp_path / "hinted_dir"
    dir_fallback = tmp_path / "fallback_dir"
    dir_hinted.mkdir()
    dir_fallback.mkdir()

    # Older file in hinted dir
    file_hinted = dir_hinted / "notes.txt"
    file_hinted.write_text("hinted notes")

    time.sleep(0.01)

    # Newer file in fallback dir with same stem
    file_fallback = dir_fallback / "notes.txt"
    file_fallback.write_text("fallback notes")

    search_dirs = [str(dir_hinted), str(dir_fallback)]

    # Hinted folder is dir 0 -> must win even if fallback is newer!
    best, all_m = ft.find_matching_file("notes.txt", search_dirs)
    assert best == str(file_hinted)


def test_send_file_to_telegram_multi_format(tmp_path):
    """Verifies file transmission with smart emoji mapping across multiple document formats."""
    bridge = DummyBridge()
    ft = FileTransferManager(bot_bridge=bridge)

    formats = [
        ("document.pdf", "📕"),
        ("document.docx", "📘"),
        ("slides.pptx", "📊"),
        ("data.xlsx", "📈"),
        ("script.py", "📝"),
        ("archive.zip", "📦"),
        ("photo.png", "🖼️"),
    ]

    for fname, expected_emoji in formats:
        fpath = tmp_path / fname
        fpath.write_text(f"dummy content for {fname}")

        replies = []
        ok, msg = ft.send_file_to_telegram(
            user_id="12345",
            chat_id="12345",
            filename_or_path=fname,
            folder_hint=str(tmp_path),
            on_reply=lambda t: replies.append(t)
        )

        assert ok is True
        assert "Dispatched" in msg
        assert expected_emoji in msg

        # Check bridge document call
        last_doc = bridge.sent_documents[-1]
        assert last_doc["chat_id"] == "12345"
        assert last_doc["doc_path"] == str(fpath)
        assert expected_emoji in last_doc["caption"]
        assert fname in last_doc["caption"]


def test_send_file_oversized_rejection(tmp_path, monkeypatch):
    """Verifies that files exceeding 50 MB Telegram limit are rejected with informative error."""
    bridge = DummyBridge()
    ft = FileTransferManager(bot_bridge=bridge)

    big_file = tmp_path / "huge_video.mp4"
    big_file.write_text("placeholder")

    # Mock os.path.getsize to simulate 55 MB file
    monkeypatch.setattr(os.path, "getsize", lambda p: 55 * 1024 * 1024 if str(p) == str(big_file) else 100)

    replies = []
    ok, msg = ft.send_file_to_telegram(
        user_id="12345",
        chat_id="12345",
        filename_or_path="huge_video.mp4",
        folder_hint=str(tmp_path),
        on_reply=lambda t: replies.append(t)
    )

    assert ok is False
    assert "exceeds Telegram's 50 MB document limit" in msg
    assert len(bridge.sent_documents) == 0


def test_send_file_missing_handling(tmp_path):
    """Verifies graceful handling when the requested file cannot be found."""
    bridge = DummyBridge()
    ft = FileTransferManager(bot_bridge=bridge)

    replies = []
    ok, msg = ft.send_file_to_telegram(
        user_id="12345",
        chat_id="12345",
        filename_or_path="GhostFile.pdf",
        folder_hint=str(tmp_path),
        on_reply=lambda t: replies.append(t)
    )

    assert ok is False
    assert "Could not find" in msg
    assert "GhostFile.pdf" in msg
    assert len(bridge.sent_documents) == 0


def test_security_tier_0_file_send():
    """Verifies that file_send and /send actions are classified as Tier 0."""
    assert get_action_tier("file_send") == TIER_0
    assert get_action_tier("/send") == TIER_0
    assert get_action_tier("send") == TIER_0
    assert get_action_tier("/sendfile") == TIER_0
    assert get_action_tier("/senddoc") == TIER_0


def test_dispatcher_action_name_and_command():
    """Verifies that dispatcher maps FILE_SEND to file_send and handles /send command."""
    disp = CommandDispatcher()
    action = disp._resolve_action_name({"type": "FILE_SEND", "filename": "CodeX.pdf"}, "send me CodeX.pdf")
    assert action == "file_send"
