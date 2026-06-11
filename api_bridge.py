"""
api_bridge.py — NEXUS API Bridge v4.0
"""
import json, threading, os, subprocess
from pathlib import Path
from brain import NexusBrain

# Common app locations — NEXUS will search these automatically
SEARCH_PATHS = [
    r"C:\Program Files", r"C:\Program Files (x86)",
    r"C:\Windows\System32",
    os.path.expandvars(r"%LOCALAPPDATA%"),
    os.path.expandvars(r"%APPDATA%"),
    os.path.expandvars(r"%USERPROFILE%\Desktop"),
    os.path.expandvars(r"%USERPROFILE%\AppData\Local\Programs"),
]

APP_ALIASES = {
    "chrome": ["chrome.exe", "Google Chrome"],
    "firefox": ["firefox.exe"],
    "edge": ["msedge.exe"],
    "notepad": ["notepad.exe"],
    "vscode": ["Code.exe", "code.exe"],
    "vs code": ["Code.exe"],
    "terminal": ["wt.exe", "cmd.exe"],
    "cmd": ["cmd.exe"],
    "powershell": ["powershell.exe"],
    "explorer": ["explorer.exe"],
    "spotify": ["Spotify.exe"],
    "discord": ["Discord.exe"],
    "steam": ["steam.exe"],
    "calculator": ["calc.exe"],
    "paint": ["mspaint.exe"],
    "word": ["WINWORD.EXE"],
    "excel": ["EXCEL.EXE"],
    "powerpoint": ["POWERPNT.EXE"],
    "vlc": ["vlc.exe"],
    "zoom": ["Zoom.exe"],
    "teams": ["Teams.exe", "ms-teams.exe"],
    "whatsapp": ["WhatsApp.exe"],
    "task manager": ["taskmgr.exe"],
    "settings": ["ms-settings:"],
}


class NexusAPI:
    def __init__(self):
        self._window  = None
        self._brain   = NexusBrain()
        self._speak   = None
        self._listen  = None
        self._lock    = threading.Lock()

    def set_window(self, w):  self._window = w
    def set_speak_fn(self, fn): self._speak = fn
    def set_listen_fn(self, fn): self._listen = fn

    # ── Chat ──────────────────────────────────────────────────────────────
    def send_message(self, text: str) -> dict:
        text = (text or "").strip()
        if not text: return {"text": "", "actions": []}
        try:
            response_text, actions = self._brain.process(text)
            action_summaries = []
            for a in actions:
                s = {"tool": a["tool"], "status": a["status"]}
                r = a.get("result", {})
                if isinstance(r, dict):
                    if r.get("error"): s["error"] = r["error"]
                    elif r.get("success"): s["success"] = True
                action_summaries.append(s)
            return {"text": response_text, "actions": action_summaries}
        except Exception as e:
            return {"text": f"⚠️ Error: {e}", "actions": []}

    def send_voice_message(self, text: str) -> dict:
        """Same as send_message but also speaks the response."""
        result = self.send_message(text)
        if result.get("text") and self._speak:
            self._speak(result["text"])
        return result

    # ── Smart App Launch ──────────────────────────────────────────────────
    def smart_open_app(self, name: str) -> dict:
        """Open any app by name — searches common locations automatically."""
        name_lower = name.lower().strip()

        # Check aliases first
        for alias, exes in APP_ALIASES.items():
            if alias in name_lower:
                for exe in exes:
                    # ms-settings shortcut
                    if exe.startswith("ms-"):
                        try:
                            subprocess.Popen(["explorer", exe])
                            return {"success": True, "app": exe}
                        except: pass
                    # Try direct launch
                    try:
                        subprocess.Popen(exe)
                        return {"success": True, "app": exe}
                    except:
                        pass
                break

        # Search PATH and common dirs
        for search_dir in SEARCH_PATHS:
            if not os.path.exists(search_dir): continue
            try:
                for root, dirs, files in os.walk(search_dir):
                    for f in files:
                        if name_lower in f.lower() and f.endswith('.exe'):
                            full = os.path.join(root, f)
                            try:
                                subprocess.Popen(full)
                                return {"success": True, "app": full}
                            except: pass
                    # Don't go too deep
                    if root.count(os.sep) - search_dir.count(os.sep) > 3:
                        dirs.clear()
            except PermissionError:
                continue

        # Last resort: ShellExecute
        try:
            os.startfile(name)
            return {"success": True, "app": name}
        except Exception as e:
            return {"error": f"Could not find or open '{name}': {e}"}

    def smart_open_folder(self, path: str) -> dict:
        """Open any folder — resolves common aliases like Desktop, Downloads."""
        aliases = {
            "desktop":   os.path.expandvars(r"%USERPROFILE%\Desktop"),
            "downloads": os.path.expandvars(r"%USERPROFILE%\Downloads"),
            "documents": os.path.expandvars(r"%USERPROFILE%\Documents"),
            "pictures":  os.path.expandvars(r"%USERPROFILE%\Pictures"),
            "music":     os.path.expandvars(r"%USERPROFILE%\Music"),
            "videos":    os.path.expandvars(r"%USERPROFILE%\Videos"),
            "appdata":   os.path.expandvars(r"%APPDATA%"),
            "temp":      os.path.expandvars(r"%TEMP%"),
            "c:":        r"C:\\",
        }
        resolved = aliases.get(path.lower().strip(), path)
        try:
            subprocess.Popen(["explorer", resolved])
            return {"success": True, "path": resolved}
        except Exception as e:
            return {"error": str(e)}

    # ── Greeting ──────────────────────────────────────────────────────────
    def get_greeting(self) -> dict:
        from datetime import datetime
        h = datetime.now().hour
        if 5 <= h < 12:   msg = "Good morning, Shivam."
        elif 12 <= h < 17: msg = "Good afternoon, Shivam."
        elif 17 <= h < 21: msg = "Good evening, Shivam."
        else:              msg = "Working late, Shivam."
        return {"greeting": msg, "hour": h}

    # ── System Stats ──────────────────────────────────────────────────────
    def get_live_stats(self) -> dict:
        try:
            from tools.system_tools import get_live_stats
            return get_live_stats()
        except Exception as e:
            return {"error": str(e)}

    def get_disk_info(self) -> dict:
        try:
            from tools.storage_tools import storage_info
            return storage_info()
        except Exception as e:
            return {"error": str(e)}

    # ── AI Status ─────────────────────────────────────────────────────────
    def get_ai_status(self) -> dict:
        return self._brain.get_status()

    # ── Voice ─────────────────────────────────────────────────────────────
    def start_voice_listen(self):
        """Called from JS to start Python microphone listening."""
        if self._listen:
            self._listen()

    # ── Speak ─────────────────────────────────────────────────────────────
    def speak_text(self, text: str):
        if self._speak: self._speak(text)

    # ── Window Controls ───────────────────────────────────────────────────
    def minimize_window(self):
        if self._window: self._window.minimize()

    def maximize_window(self):
        if self._window: self._window.maximize()

    def hide_to_tray(self):
        if self._window: self._window.hide()

    def close_window(self):
        if self._window: self._window.hide()
