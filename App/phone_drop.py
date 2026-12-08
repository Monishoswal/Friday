"""
Quick Photo / File Drop from Phone (App/phone_drop.py)
Auto-saves incoming photos, PDFs, or links from Telegram into ~/Downloads/Friday_Drops,
runs OCR on images, extracts/summarizes PDFs, and saves dropped URLs.
"""
from __future__ import annotations

import os
import shutil
from typing import Any, Dict, Optional, Tuple


def get_drop_dir(custom_dir: Optional[str] = None) -> str:
    base = custom_dir or os.path.join(os.path.expanduser("~"), "Downloads", "Friday_Drops")
    os.makedirs(base, exist_ok=True)
    return base


def handle_phone_drop(
    source_path_or_url: str,
    save_dir: Optional[str] = None,
    run_ocr: bool = True,
) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Processes a dropped photo, PDF, document, or URL from Telegram.
    Returns (ok, summary_reply, metadata_dict).
    """
    src = (source_path_or_url or "").strip()
    if not src:
        return False, "Nothing was provided to drop, Sir.", {}

    drop_dir = get_drop_dir(save_dir)

    # 1. URL Drop
    if src.startswith(("http://", "https://")):
        note_id = ""
        try:
            from voice_notes import voice_notes_manager
            entry = voice_notes_manager.take_note(src, title="Phone Link Drop")
            note_id = entry.get("id", "")
        except Exception:
            pass
        return True, f"Saved link from your phone (note {note_id}): {src}", {"kind": "url", "url": src, "note_id": note_id}

    # 2. Local File Drop (already downloaded by Telegram bridge / dispatcher)
    if not os.path.exists(src):
        return False, f"Dropped file not found: {src}", {}

    fname = os.path.basename(src)
    dest = os.path.join(drop_dir, fname)
    if os.path.abspath(src) != os.path.abspath(dest):
        shutil.copy2(src, dest)

    ext = os.path.splitext(fname)[1].lower()
    meta: Dict[str, Any] = {"kind": "file", "saved_path": dest, "filename": fname}

    # Image -> OCR
    if ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
        meta["kind"] = "photo"
        ocr_text = ""
        if run_ocr:
            try:
                from ocr import extract_text_from_image
                ocr_text = (extract_text_from_image(dest) or "").strip()
            except Exception:
                pass
        meta["ocr_text"] = ocr_text
        if ocr_text:
            return True, f"Saved photo '{fname}' to {drop_dir}.\nOCR text: {ocr_text[:280]}", meta
        return True, f"Saved photo '{fname}' to {drop_dir}, Sir.", meta

    # PDF -> Extract text & summarize
    if ext == ".pdf":
        meta["kind"] = "pdf"
        extracted = ""
        try:
            from pypdf import PdfReader
            reader = PdfReader(dest)
            extracted = "\n".join((p.extract_text() or "") for p in reader.pages[:5]).strip()
        except Exception:
            pass
        meta["extracted_text"] = extracted
        if extracted:
            return True, f"Saved PDF '{fname}' to {drop_dir}.\nPreview: {extracted[:280]}", meta
        return True, f"Saved PDF '{fname}' to {drop_dir}, Sir.", meta

    return True, f"Saved '{fname}' to {drop_dir}, Sir.", meta
