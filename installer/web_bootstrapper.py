"""
Friday AI — Web Bootstrapper (TLauncher-Style Single-File Installer)
====================================================================
Downloads the clean Friday release archive from your GitHub Release / CDN URL,
extracts it to %LocalAppData%\\Friday, runs FridaySetup.exe so the user enters
and verifies their own Groq API Key + Telegram Bot Token, creates shortcuts,
and launches Friday.
"""

import os
import sys
import zipfile
import tempfile
import threading
import subprocess
import urllib.request
import tkinter as tk
from tkinter import messagebox, ttk

# Replace this URL with your GitHub Release asset URL before sharing Friday-Setup-Web.exe
DEFAULT_RELEASE_ZIP_URL = os.environ.get(
    "FRIDAY_RELEASE_URL",
    "https://github.com/Monishoswal/Friday/releases/download/v2.1.1/Friday-Clean-Bundle.zip"
)
INSTALL_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Friday")


def create_desktop_shortcut(target_exe: str, shortcut_name: str = "Friday AI.lnk") -> None:
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    lnk_path = os.path.join(desktop, shortcut_name)
    ps_cmd = (
        f'$s=(New-Object -COM WScript.Shell).CreateShortcut("{lnk_path}");'
        f'$s.TargetPath="{target_exe}";'
        f'$s.WorkingDirectory="{os.path.dirname(target_exe)}";'
        f'$s.Save()'
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_cmd],
        creationflags=0x08000000 if os.name == "nt" else 0,
        check=False,
    )


class WebBootstrapperApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Friday AI — Web Installer")
        self.root.geometry("500x310")
        self.root.resizable(False, False)
        self.root.configure(bg="#0B0D14")

        self.root.update_idletasks()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.root.geometry(f"500x310+{(sw - 500) // 2}+{(sh - 310) // 2}")

        tk.Label(
            self.root, text="FRIDAY AI INSTALLER", font=("Segoe UI Semibold", 17),
            bg="#0B0D14", fg="#64D2FF"
        ).pack(pady=(20, 4))
        tk.Label(
            self.root, text=f"Install Location: {INSTALL_DIR}",
            font=("Segoe UI", 9), bg="#0B0D14", fg="#A8B2C4"
        ).pack(pady=(0, 12))

        self.v_url = tk.StringVar(value=DEFAULT_RELEASE_ZIP_URL)
        tk.Label(self.root, text="Package URL:", font=("Segoe UI", 9), bg="#0B0D14", fg="#8B95A8", anchor="w").pack(fill="x", padx=28)
        tk.Entry(
            self.root, textvariable=self.v_url, font=("Consolas", 9),
            bg="#161A26", fg="#F8FAFC", insertbackground="#64D2FF", relief="flat", bd=6
        ).pack(fill="x", padx=28, pady=(4, 14))

        self.progress = ttk.Progressbar(self.root, mode="determinate", length=440)
        self.progress.pack(padx=28, pady=(0, 8))

        self.lbl_status = tk.Label(
            self.root, text="Ready to download & configure Friday AI.",
            font=("Segoe UI", 10), bg="#0B0D14", fg="#F8FAFC"
        )
        self.lbl_status.pack(pady=(0, 14))

        self.btn_install = tk.Button(
            self.root, text="Download & Install Friday", command=self.start_install,
            font=("Segoe UI Semibold", 11), bg="#64D2FF", fg="#0B0D14",
            relief="flat", padx=18, pady=8, cursor="hand2"
        )
        self.btn_install.pack(fill="x", padx=28)

    def _set_status(self, text: str, pct: float = None):
        def _upd():
            self.lbl_status.config(text=text)
            if pct is not None:
                self.progress["value"] = max(0, min(100, pct))
        self.root.after(0, _upd)

    def start_install(self):
        url = self.v_url.get().strip()
        if not url.startswith(("http://", "https://")):
            messagebox.showerror("Invalid URL", "Please provide a valid http/https release zip URL.")
            return
        self.btn_install.config(state="disabled")
        threading.Thread(target=self._run_install, args=(url,), daemon=True).start()

    def _run_install(self, url: str):
        tmp_zip = os.path.join(tempfile.gettempdir(), "Friday-Clean-Bundle.zip")
        try:
            self._set_status("Downloading Friday AI package...", 5)

            def _reporthook(block_num, block_size, total_size):
                if total_size > 0:
                    pct = 5 + (block_num * block_size / float(total_size)) * 65.0
                    self._set_status(f"Downloading... {min(100, int((block_num * block_size / float(total_size)) * 100))}%", pct)

            urllib.request.urlretrieve(url, tmp_zip, reporthook=_reporthook)

            self._set_status("Extracting files...", 75)
            os.makedirs(INSTALL_DIR, exist_ok=True)
            with zipfile.ZipFile(tmp_zip, "r") as zf:
                zf.extractall(INSTALL_DIR)

            setup_exe = os.path.join(INSTALL_DIR, "FridaySetup.exe")
            friday_exe = os.path.join(INSTALL_DIR, "Friday.exe")

            if os.path.exists(setup_exe):
                self._set_status("Waiting for API & Telegram key setup...", 90)
                subprocess.run([setup_exe, "--check"], check=False)

            if os.path.exists(friday_exe):
                create_desktop_shortcut(friday_exe)
                self._set_status("Installation complete! Launching Friday...", 100)
                subprocess.Popen([friday_exe], cwd=INSTALL_DIR)
                self.root.after(1200, self.root.destroy)
            else:
                self._set_status("Extracted! Run Start_Friday.bat in install folder.", 100)
                self.root.after(0, lambda: self.btn_install.config(state="normal"))
        except Exception as e:
            self._set_status(f"Error: {str(e)[:55]}", 0)
            self.root.after(0, lambda: [
                messagebox.showerror("Install Failed", str(e)),
                self.btn_install.config(state="normal"),
            ])
        finally:
            if os.path.exists(tmp_zip):
                try:
                    os.remove(tmp_zip)
                except Exception:
                    pass

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    WebBootstrapperApp().run()
