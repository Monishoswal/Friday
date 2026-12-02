"""
Command Palette Overlay for Friday Dynamic Island (Milestone M5)
1. Small overlay in the existing Island aesthetic (dark glass, #0D0E15, #1E202E).
2. Opened via global hotkey (Ctrl+Shift+P) or prompt command.
3. Deterministic filtering without AI using RapidFuzz & exact matching.
4. Arrow keys (Up/Down) navigate, Enter selects & executes, Escape dismisses.
5. Confirmation gate for destructive actions (shutdown, restart, process termination).
6. Dispatches all commands strictly through the existing dispatcher & router.
"""
import tkinter as tk
from tkinter import font
import os
import time
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass

try:
    from app_launcher import app_launcher
except ImportError:
    app_launcher = None

try:
    from file_finder import file_finder
except ImportError:
    file_finder = None

try:
    from rapidfuzz import process, fuzz
    HAS_RAPIDFUZZ = True
except ImportError:
    HAS_RAPIDFUZZ = False


@dataclass
class PaletteCommand:
    cmd_id: str
    title: str
    category: str
    description: str
    command_str: str
    is_destructive: bool = False


# Core deterministic command registry
STATIC_COMMANDS = [
    # System Controls
    PaletteCommand("sys_lock", "Lock Workstation", "System", "Immediately locks Windows workstation", "lock pc", False),
    PaletteCommand("sys_sleep", "Sleep Computer", "System", "Puts PC into low-power sleep mode", "sleep pc", False),
    PaletteCommand("sys_shutdown", "Shutdown PC", "System", "Saves state and powers down computer", "shutdown pc", True),
    PaletteCommand("sys_restart", "Restart PC", "System", "Reboots the computer cleanly", "restart pc", True),
    PaletteCommand("friday_sleep", "Friday Standby (Sleep)", "Assistant", "Puts Friday into sleep mode until woken", "sleep friday", False),
    PaletteCommand("friday_wake", "Friday Wake Up", "Assistant", "Brings Friday online from standby", "wake up friday", False),
    PaletteCommand("friday_hell", "Friday Full Shutdown", "Assistant", "Completely shuts down Friday", "go to hell friday", True),

    # Media & Audio
    PaletteCommand("spot_play", "Play Music on Spotify", "Media", "Resumes or plays music on Spotify", "play music on spotify", False),
    PaletteCommand("spot_pause", "Pause Music", "Media", "Pauses currently playing media", "pause music", False),
    PaletteCommand("spot_next", "Next Track", "Media", "Skips to the next music track", "next track", False),
    PaletteCommand("spot_prev", "Previous Track", "Media", "Returns to the previous track", "previous track", False),

    # Timer & Focus
    PaletteCommand("timer_pomodoro", "Focus Timer: 25 Minutes", "Timer", "Starts a 25-minute Pomodoro focus timer", "set timer 25 minutes", False),
    PaletteCommand("timer_short", "Short Break: 5 Minutes", "Timer", "Starts a 5-minute break timer", "set timer 5 minutes", False),
    PaletteCommand("timer_stop", "Cancel Focus Timer", "Timer", "Stops any active countdown timer", "cancel timer", False),

    # Window Management
    PaletteCommand("win_coding", "Arrange Coding Layout", "Layout", "Arranges VS Code and Chrome side-by-side (55/45)", "arrange coding layout", False),
    PaletteCommand("win_split", "Tile Windows 50/50", "Layout", "Tiles active windows into equal 50/50 split", "tile split 50 50", False),
    PaletteCommand("win_focus", "Focus Active Window", "Layout", "Centers and focuses currently active application", "focus active window", False),

    # Clipboard, Files & Diagnostics
    PaletteCommand("file_find", "Search Documents / Files", "Files", "Searches local indexed documents and PDFs", "find files", False),
    PaletteCommand("clip_format", "Format JSON in Clipboard", "Clipboard", "Beautifies JSON content in system clipboard", "format json", False),
    PaletteCommand("clip_clear", "Clear Clipboard", "Clipboard", "Clears current text on system clipboard", "clear clipboard", False),
    # Diagnostics, Security & History (Milestone M8)
    PaletteCommand("diag_report", "System Diagnostics", "Diagnostics", "Displays local diagnostics, versions, and security", "/diagnostics", False),
    PaletteCommand("perm_matrix", "Permissions Matrix", "Security", "Displays user-visible permissions and risk tiers", "/permissions", False),
    PaletteCommand("hist_view", "Activity History", "History", "Shows unified history of commands and automations", "/history", False),
    PaletteCommand("mem_list", "Show Memories", "Memory", "Lists all remembered facts and preferences", "show memories", False),
    PaletteCommand("audit_verify", "Verify Audit Log Chain", "Security", "Cryptographically verifies audit log blockchain", "/auditverify", False),
    PaletteCommand("general_stop", "Stop / Cancel All", "Action", "Halts speech, routines, and approvals immediately", "stop", False),
]


class CommandPalette:
    def __init__(self, master=None, on_dispatch: Optional[Callable[[str], None]] = None):
        self.master = master
        self.on_dispatch = on_dispatch
        self.window: Optional[tk.Toplevel] = None
        self.entry: Optional[tk.Entry] = None
        self.listbox: Optional[tk.Listbox] = None
        self.items: List[PaletteCommand] = []
        self.filtered_items: List[PaletteCommand] = []
        self._confirming_cmd: Optional[PaletteCommand] = None

    def get_all_commands(self) -> List[PaletteCommand]:
        cmds = list(STATIC_COMMANDS)
        if app_launcher and hasattr(app_launcher, "_app_paths"):
            for app_name in sorted(app_launcher._app_paths.keys()):
                if len(app_name) >= 3 and not app_name.startswith("http"):
                    cmds.append(PaletteCommand(
                        cmd_id=f"app_{app_name}",
                        title=f"Open {app_name.title()}",
                        category="Application",
                        description=f"Launches {app_name.title()}",
                        command_str=f"open {app_name}",
                        is_destructive=False
                    ))
        return cmds

    def filter_commands(self, query: str) -> List[PaletteCommand]:
        all_cmds = self.get_all_commands()
        q = query.strip().lower()
        if not q:
            return all_cmds[:25]

        # 1. RapidFuzz match if available
        if HAS_RAPIDFUZZ:
            choices = {c.title: c for c in all_cmds}
            fuzzy_matches = process.extract(q, choices.keys(), scorer=fuzz.WRatio, limit=20, score_cutoff=60)
            results_list = [choices[m[0]] for m in fuzzy_matches]
        else:
            # 2. Substring fallback match
            matches = []
            for c in all_cmds:
                if q in c.title.lower() or q in c.category.lower() or q in c.description.lower():
                    matches.append(c)
            results_list = matches[:25]

        # 3. Dynamic file results if file finder enabled or explicit file/find query
        if file_finder and file_finder.is_enabled():
            clean_file_q = q
            if q.startswith(("file:", "find:", "doc:")):
                clean_file_q = q.split(":", 1)[1].strip()
            if clean_file_q:
                try:
                    file_hits = file_finder.search_files(clean_file_q, limit=5)
                    for fh in file_hits:
                        p = fh["path"]
                        fn = fh["filename"]
                        snip = fh.get("snippet") or p
                        pg_suffix = f" (p. {fh['page_num']})" if fh.get("page_num") else ""
                        file_cmd = PaletteCommand(
                            cmd_id=f"file_{p}",
                            title=f"Open {fn}{pg_suffix}",
                            category="File",
                            description=f"{snip} - {p}",
                            command_str=f"open file {p}",
                            is_destructive=False
                        )
                        results_list.insert(0, file_cmd)
                except Exception:
                    pass

        return results_list[:25]

    def show(self):
        if self.window and self.window.winfo_exists():
            self.window.lift()
            self.entry.focus_set()
            return

        self.window = tk.Toplevel(self.master)
        self.window.title("Friday Command Palette")
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        self.window.configure(bg="#0B0C10")

        # Position at top center below island
        w, h = 540, 360
        sw = self.window.winfo_screenwidth()
        x = (sw - w) // 2
        y = 50
        self.window.geometry(f"{w}x{h}+{x}+{y}")

        # Search Bar
        header_frame = tk.Frame(self.window, bg="#13151F", padx=12, pady=10)
        header_frame.pack(fill=tk.X)

        lbl = tk.Label(header_frame, text="⚡", font=("Segoe UI Emoji", 14), bg="#13151F", fg="#64FFDA")
        lbl.pack(side=tk.LEFT, padx=(0, 8))

        self.entry_var = tk.StringVar()
        self.entry = tk.Entry(
            header_frame, textvariable=self.entry_var, font=("Segoe UI", 12),
            bg="#1E202E", fg="#FFFFFF", insertbackground="#64FFDA", relief=tk.FLAT, bd=6
        )
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.entry.focus_set()

        # Command listbox
        list_frame = tk.Frame(self.window, bg="#0B0C10", padx=8, pady=8)
        list_frame.pack(fill=tk.BOTH, expand=True)

        self.listbox = tk.Listbox(
            list_frame, font=("Segoe UI", 10), bg="#0F111A", fg="#E2E8F0",
            selectbackground="#2E344A", selectforeground="#64FFDA",
            relief=tk.FLAT, bd=0, highlightthickness=0, activestyle="none"
        )
        self.listbox.pack(fill=tk.BOTH, expand=True)

        # Footer
        footer = tk.Label(
            self.window, text="↑↓ Navigate   •   Enter Execute   •   Esc Dismiss",
            font=("Segoe UI", 8), bg="#0B0C10", fg="#64748B", pady=4
        )
        footer.pack(fill=tk.X)

        # Bindings
        self.entry_var.trace_add("write", lambda *args: self._on_search_change())
        self.entry.bind("<Down>", self._on_down_key)
        self.entry.bind("<Up>", self._on_up_key)
        self.entry.bind("<Return>", self._on_enter_key)
        self.entry.bind("<Escape>", lambda e: self.hide())
        self.window.bind("<Escape>", lambda e: self.hide())
        self.listbox.bind("<Double-Button-1>", lambda e: self._on_enter_key(None))

        self._refresh_list("")

    def _on_search_change(self):
        q = self.entry_var.get()
        self._confirming_cmd = None
        self._refresh_list(q)

    def _refresh_list(self, query: str):
        self.filtered_items = self.filter_commands(query)
        self.listbox.delete(0, tk.END)
        for c in self.filtered_items:
            prefix = "⚠️ " if c.is_destructive else ""
            self.listbox.insert(tk.END, f"  {prefix}{c.title}  [{c.category}] — {c.description}")
        if self.filtered_items:
            self.listbox.select_set(0)

    def _on_down_key(self, event):
        cur = self.listbox.curselection()
        if cur and cur[0] < self.listbox.size() - 1:
            self.listbox.selection_clear(cur[0])
            self.listbox.select_set(cur[0] + 1)
            self.listbox.see(cur[0] + 1)
        return "break"

    def _on_up_key(self, event):
        cur = self.listbox.curselection()
        if cur and cur[0] > 0:
            self.listbox.selection_clear(cur[0])
            self.listbox.select_set(cur[0] - 1)
            self.listbox.see(cur[0] - 1)
        return "break"

    def _on_enter_key(self, event):
        cur = self.listbox.curselection()
        if not cur or cur[0] >= len(self.filtered_items):
            return

        selected_cmd = self.filtered_items[cur[0]]

        # Gate destructive actions with confirmation
        if selected_cmd.is_destructive and self._confirming_cmd != selected_cmd:
            self._confirming_cmd = selected_cmd
            self.listbox.delete(cur[0])
            self.listbox.insert(cur[0], f"  ⚠️ Press Enter AGAIN to CONFIRM {selected_cmd.title.upper()}!")
            self.listbox.select_set(cur[0])
            return

        self.hide()
        if self.on_dispatch:
            self.on_dispatch(selected_cmd.command_str)

    def hide(self):
        if self.window and self.window.winfo_exists():
            self.window.destroy()
            self.window = None
