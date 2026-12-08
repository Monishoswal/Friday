"""
Custom Voice Commands & Shortcuts Manager for Friday AI (App/custom_shortcuts.py)
Lets users bind custom spoken/typed phrases (e.g., "Friday, start my stream")
to any app, script, or URL in App/custom_shortcuts.json without editing code.
"""
from __future__ import annotations

import json
import os
import subprocess
import threading
import webbrowser
from typing import Any, Dict, List, Optional, Tuple

APP_DIR = os.path.dirname(os.path.abspath(__file__))
SHORTCUTS_PATH = os.path.join(APP_DIR, "custom_shortcuts.json")


class CustomShortcutsManager:
    def __init__(self, store_path: str = SHORTCUTS_PATH):
        self.store_path = store_path
        self._lock = threading.Lock()

    def _load(self) -> List[Dict[str, str]]:
        if not os.path.exists(self.store_path):
            return []
        try:
            with open(self.store_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []

    def _save(self, items: List[Dict[str, str]]) -> None:
        with open(self.store_path, "w", encoding="utf-8") as f:
            json.dump(items, f, indent=2)

    def list_shortcuts(self) -> List[Dict[str, str]]:
        with self._lock:
            return list(self._load())

    def add_shortcut(self, phrase: str, target: str, kind: str = "auto") -> Tuple[bool, str]:
        p = (phrase or "").strip().lower()
        t = (target or "").strip()
        if not p or not t:
            return False, "Both phrase and action/target are required."
        if kind == "auto":
            if t.startswith(("http://", "https://")):
                kind = "url"
            elif t.lower().endswith((".bat", ".ps1", ".cmd", ".py", ".exe")) or os.path.sep in t:
                kind = "script"
            else:
                kind = "app"
        with self._lock:
            items = [x for x in self._load() if x.get("phrase", "").lower() != p]
            items.append({"phrase": p, "target": t, "kind": kind})
            self._save(items)
        return True, f"Bound '{p}' -> {t} ({kind})."

    def remove_shortcut(self, phrase: str) -> bool:
        p = (phrase or "").strip().lower()
        with self._lock:
            items = self._load()
            new_items = [x for x in items if x.get("phrase", "").lower() != p]
            if len(new_items) == len(items):
                return False
            self._save(new_items)
            return True

    def match(self, text: str) -> Optional[Dict[str, str]]:
        clean = (text or "").strip().lower()
        for prefix in ("hey friday ", "friday ", "ok friday "):
            if clean.startswith(prefix):
                clean = clean[len(prefix):].strip()
        for item in self.list_shortcuts():
            if item.get("phrase", "").lower() == clean:
                return item
        return None

    def execute(self, item: Dict[str, str]) -> Tuple[bool, str]:
        target = item.get("target", "").strip()
        kind = item.get("kind", "app")
        try:
            if kind == "url" or target.startswith(("http://", "https://")):
                webbrowser.open(target)
                return True, f"Opened {target}, Sir."
            if kind == "script":
                subprocess.Popen([target], shell=False)
                return True, f"Launched {os.path.basename(target)}, Sir."
            from app_launcher import app_launcher
            ok, name, msg = app_launcher.launch(target)
            return ok, f"Launched {name}, Sir." if ok else msg
        except Exception as e:
            return False, f"Custom shortcut failed: {e}"


custom_shortcuts_manager = CustomShortcutsManager()


def open_shortcuts_manager(parent=None):
    """Opens a compact Tkinter dialog to view, add, and remove custom voice commands."""
    import tkinter as tk
    from tkinter import messagebox

    win = tk.Toplevel(parent) if parent is not None else tk.Tk()
    win.title("Custom Voice Commands & Shortcuts")
    win.geometry("520x380")
    win.configure(bg="#0E121B")

    tk.Label(win, text="Custom Voice Commands", font=("Segoe UI Semibold", 13), bg="#0E121B", fg="#F8FAFC").pack(anchor="w", padx=16, pady=(12, 4))
    lb = tk.Listbox(win, bg="#151A28", fg="#E2E8F0", font=("Consolas", 10), selectbackground="#2563EB", relief="flat", bd=6)
    lb.pack(fill="both", expand=True, padx=16, pady=6)

    def _refresh():
        lb.delete(0, tk.END)
        for item in custom_shortcuts_manager.list_shortcuts():
            lb.insert(tk.END, f"{item['phrase']}  -->  {item['target']} [{item['kind']}]")

    frm = tk.Frame(win, bg="#0E121B")
    frm.pack(fill="x", padx=16, pady=(4, 12))
    v_phrase = tk.StringVar()
    v_target = tk.StringVar()
    tk.Entry(frm, textvariable=v_phrase, width=22, bg="#151A28", fg="#F8FAFC", insertbackground="#64D2FF", relief="flat", bd=5).pack(side="left", padx=(0, 6))
    tk.Entry(frm, textvariable=v_target, width=24, bg="#151A28", fg="#F8FAFC", insertbackground="#64D2FF", relief="flat", bd=5).pack(side="left", padx=(0, 6))

    def _add():
        ok, msg = custom_shortcuts_manager.add_shortcut(v_phrase.get(), v_target.get())
        if not ok:
            messagebox.showwarning("Shortcut", msg, parent=win)
        else:
            v_phrase.set("")
            v_target.set("")
            _refresh()

    def _del():
        sel = lb.curselection()
        if sel:
            phrase = lb.get(sel[0]).split("  -->  ", 1)[0].strip()
            custom_shortcuts_manager.remove_shortcut(phrase)
            _refresh()

    tk.Button(frm, text="Add", command=_add, bg="#64D2FF", fg="#0B0D14", relief="flat", padx=10, pady=4).pack(side="left", padx=(0, 4))
    tk.Button(frm, text="Remove", command=_del, bg="#334155", fg="#F8FAFC", relief="flat", padx=8, pady=4).pack(side="left")
    _refresh()
    return win
