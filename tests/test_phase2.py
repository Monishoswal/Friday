"""
Phase 2 Tests: File Transfer (/get, incoming file receiver, /delete with send2trash, /inbox).
100% offline, zero network dependencies.
"""
import os
import sys
import time
import json
import tempfile
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from file_transfer import (
    sanitize_filename, get_unique_filepath, compute_sha256,
    search_allowed_dirs, FileTransferManager
)
from security import PinSecurity, TIER_1, TIER_2
from approvals import approval_manager


class FakeTelegram:
    def __init__(self):
        self.sent_messages = []
        self.sent_documents = []
        self.sent_photos = []

    def send_message(self, chat_id, text, reply_markup=None, parse_mode="HTML"):
        self.sent_messages.append({"chat_id": chat_id, "text": text, "reply_markup": reply_markup})
        return True

    def send_document(self, chat_id, doc_path, caption="", parse_mode="HTML"):
        self.sent_documents.append({"chat_id": chat_id, "path": doc_path, "caption": caption})
        return True

    def send_photo(self, chat_id, photo_path, caption="", parse_mode="HTML"):
        self.sent_photos.append({"chat_id": chat_id, "path": photo_path, "caption": caption})
        return True


# ==========================================
# 1. Filename Sanitization & Uniqueness Tests
# ==========================================
def test_sanitize_filename_traversal():
    assert sanitize_filename("../../../secret.txt") == "secret.txt"
    assert sanitize_filename("..\\..\\passwords.csv") == "passwords.csv"


def test_sanitize_filename_reserved_chars():
    clean = sanitize_filename('test:file*with?invalid"chars<and>pipe|.txt')
    for ch in ':*?"<>|':
        assert ch not in clean
    assert clean.endswith(".txt")


def test_sanitize_filename_reserved_device_names():
    assert sanitize_filename("con.txt") == "safe_con.txt"
    assert sanitize_filename("NUL.png") == "safe_NUL.png"
    assert sanitize_filename("COM1.log") == "safe_COM1.log"


def test_get_unique_filepath():
    with tempfile.TemporaryDirectory() as tmp_dir:
        f1 = os.path.join(tmp_dir, "report.pdf")
        with open(f1, "w") as f:
            f.write("test")

        u1 = get_unique_filepath(tmp_dir, "report.pdf")
        assert os.path.basename(u1) == "report (1).pdf"

        with open(u1, "w") as f:
            f.write("test 1")

        u2 = get_unique_filepath(tmp_dir, "report.pdf")
        assert os.path.basename(u2) == "report (2).pdf"


# ==========================================
# 2. Recursive Search in Allowed Dirs
# ==========================================
def test_search_allowed_dirs():
    with tempfile.TemporaryDirectory() as tmp_dir:
        sub = os.path.join(tmp_dir, "nested", "level2")
        os.makedirs(sub, exist_ok=True)
        target = os.path.join(sub, "project_spec.docx")
        with open(target, "w") as f:
            f.write("spec")

        matches = search_allowed_dirs("project_spec", allowed_dirs=[tmp_dir], max_depth=3)
        assert len(matches) == 1
        assert os.path.normcase(matches[0]) == os.path.normcase(target)


# ==========================================
# 3. /get File Retrieval Tests
# ==========================================
def test_get_file_blocked_when_locked(monkeypatch):
    approval_manager.cancel_all()
    fake = FakeTelegram()
    mgr = FileTransferManager(bot_bridge=fake)

    with tempfile.TemporaryDirectory() as tmp_dir:
        test_file = os.path.join(tmp_dir, "test.txt")
        with open(test_file, "w") as f:
            f.write("content")

        from security import pin_security
        monkeypatch.setattr(pin_security, "is_unlocked", lambda: False)

        replies = []
        ok, app = mgr.request_get_file("123", "123", test_file, on_reply=lambda t: replies.append(t), allowed_dirs=[tmp_dir])
        assert ok is False
        assert app is None
        assert len(replies) == 1
        assert "PIN" in replies[0]
        assert len(fake.sent_documents) == 0


def test_get_file_success_when_unlocked(monkeypatch):
    approval_manager.cancel_all()
    fake = FakeTelegram()
    mgr = FileTransferManager(bot_bridge=fake)

    with tempfile.TemporaryDirectory() as tmp_dir:
        test_file = os.path.join(tmp_dir, "document.pdf")
        with open(test_file, "w") as f:
            f.write("PDF content here")

        from security import pin_security

        monkeypatch.setattr(pin_security, "is_unlocked", lambda: True)

        replies = []
        ok, app = mgr.request_get_file("123", "123", test_file, on_reply=lambda t: replies.append(t), allowed_dirs=[tmp_dir])
        assert ok is True
        assert app is not None
        assert app.status == "pending"

        # Handle approval
        c_ok, _ = approval_manager.handle_callback(f"ap:{app.token_id}:y", "123", allowed_user_id="123")
        assert c_ok is True
        for _ in range(20):
            if len(fake.sent_documents) == 1:
                break
            time.sleep(0.05)
        assert len(fake.sent_documents) == 1
        assert os.path.normcase(fake.sent_documents[0]["path"]) == os.path.normcase(os.path.realpath(test_file))
        time.sleep(0.1)


# ==========================================
# 4. Incoming File Processing Tests
# ==========================================
def test_incoming_regular_file(monkeypatch):
    approval_manager.cancel_all()
    fake = FakeTelegram()
    mgr = FileTransferManager(bot_bridge=fake)

    with tempfile.TemporaryDirectory() as tmp_inbox:
        monkeypatch.setattr("file_transfer.get_inbox_directory", lambda: tmp_inbox)

        file_bytes = b"Sample text file content"
        replies = []
        ok, app = mgr.process_incoming_file(
            user_id="123", chat_id="123", raw_filename="notes.txt",
            file_size=len(file_bytes), download_data_fn=lambda: file_bytes,
            on_reply=lambda t: replies.append(t)
        )

        assert ok is True
        assert app is not None
        assert app.tier == TIER_1

        c_ok, _ = approval_manager.handle_callback(f"ap:{app.token_id}:y", "123", allowed_user_id="123")
        assert c_ok is True

        saved_file = os.path.join(tmp_inbox, "notes.txt")
        # Wait up to 1s for background thread
        for _ in range(20):
            if os.path.exists(saved_file):
                break
            time.sleep(0.05)
        assert os.path.exists(saved_file)
        with open(saved_file, "rb") as f:
            assert f.read() == file_bytes

        try:
            os.remove(saved_file)
        except Exception:
            pass


def test_incoming_executable_file_blocked(monkeypatch):
    approval_manager.cancel_all()
    fake = FakeTelegram()
    mgr = FileTransferManager(bot_bridge=fake)

    with tempfile.TemporaryDirectory() as tmp_inbox:
        monkeypatch.setattr("file_transfer.get_inbox_directory", lambda: tmp_inbox)
        from security import pin_security

        # Locked PIN should reject executable save before approval
        monkeypatch.setattr(pin_security, "is_unlocked", lambda: False)

        replies = []
        ok, app = mgr.process_incoming_file(
            user_id="123", chat_id="123", raw_filename="installer.exe",
            file_size=1024, download_data_fn=lambda: b"MZ exe bytes",
            on_reply=lambda t: replies.append(t)
        )
        assert ok is False
        assert app is None
        assert "PIN" in replies[0]
        assert not os.path.exists(os.path.join(tmp_inbox, "installer.exe"))

        # Now unlock PIN -> Creates Tier 2 approval and saves as .blocked
        monkeypatch.setattr(pin_security, "is_unlocked", lambda: True)
        ok2, app2 = mgr.process_incoming_file(
            user_id="123", chat_id="123", raw_filename="installer.exe",
            file_size=1024, download_data_fn=lambda: b"MZ exe bytes",
            on_reply=lambda t: replies.append(t)
        )
        assert ok2 is True
        assert app2 is not None
        assert app2.tier == TIER_2

        c_ok, _ = approval_manager.handle_callback(f"ap:{app2.token_id}:y", "123", allowed_user_id="123")
        assert c_ok is True

        # Must be saved with .blocked extension!
        blocked_file = os.path.join(tmp_inbox, "installer.exe.blocked")
        for _ in range(20):
            if os.path.exists(blocked_file):
                break
            time.sleep(0.05)
        assert os.path.exists(blocked_file)

        # Remove file before tempdir cleanup on Windows
        try:
            os.remove(blocked_file)
        except Exception:
            pass


# ==========================================
# 5. File Deletion Tests (send2trash)
# ==========================================
def test_delete_file_send2trash(monkeypatch):
    approval_manager.cancel_all()
    fake = FakeTelegram()
    mgr = FileTransferManager(bot_bridge=fake)

    with tempfile.TemporaryDirectory() as tmp_dir:
        victim = os.path.join(tmp_dir, "trash_me.txt")
        with open(victim, "w") as f:
            f.write("rubbish")

        from security import pin_security
        monkeypatch.setattr(pin_security, "is_unlocked", lambda: True)

        replies = []
        ok, app = mgr.delete_file("123", "123", victim, on_reply=lambda t: replies.append(t), allowed_dirs=[tmp_dir])
        assert ok is True
        assert app is not None

        c_ok, _ = approval_manager.handle_callback(f"ap:{app.token_id}:y", "123", allowed_user_id="123")
        assert c_ok is True

        # File moved to Recycle Bin so no longer exists at original path
        for _ in range(20):
            if not os.path.exists(victim):
                break
            time.sleep(0.05)
        assert not os.path.exists(victim)
