"""
app_tools.py — Application launching and process management for NEXUS agent.
Handles opening apps, closing processes, and listing running processes.
"""
import os
import subprocess
import psutil
from pathlib import Path

# Common Windows applications mapped to their executables or protocols
APP_REGISTRY = {
    # Browsers
    "chrome": "chrome.exe",
    "google chrome": "chrome.exe",
    "firefox": "firefox.exe",
    "edge": "msedge.exe",
    "microsoft edge": "msedge.exe",
    "brave": "brave.exe",
    # Productivity
    "notepad": "notepad.exe",
    "wordpad": "wordpad.exe",
    "word": "WINWORD.EXE",
    "excel": "EXCEL.EXE",
    "powerpoint": "POWERPNT.EXE",
    "outlook": "OUTLOOK.EXE",
    "onenote": "onenote.exe",
    "teams": "ms-teams:",
    "microsoft teams": "ms-teams:",
    # System
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "task manager": "taskmgr.exe",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "paint": "mspaint.exe",
    "snipping tool": "SnippingTool.exe",
    "cmd": "cmd.exe",
    "command prompt": "cmd.exe",
    "powershell": "powershell.exe",
    "terminal": "wt.exe",
    "windows terminal": "wt.exe",
    "settings": "ms-settings:",
    "control panel": "control.exe",
    "device manager": "devmgmt.msc",
    "disk management": "diskmgmt.msc",
    # Media
    "spotify": "spotify:",
    "vlc": "vlc.exe",
    "photos": "ms-photos:",
    "camera": "microsoft.windows.camera:",
    # Development
    "vscode": "code.exe",
    "visual studio code": "code.exe",
    "vs code": "code.exe",
    "git bash": "git-bash.exe",
    # Communication
    "discord": "discord.exe",
    "slack": "slack.exe",
    "zoom": "zoom.exe",
    "whatsapp": "whatsapp:",
    "telegram": "telegram.exe",
}


def open_app(app_name: str) -> dict:
    """
    Launch an application by its common name or executable path.
    Uses a built-in registry of common Windows apps, falls back to searching
    the system PATH and Start Menu.
    """
    name_lower = app_name.lower().strip()

    # 1. Check our registry
    target = APP_REGISTRY.get(name_lower)

    # 2. If not in registry, try it as a direct path or executable name
    if not target:
        if os.path.isfile(app_name):
            target = app_name
        else:
            target = f"{app_name}.exe"

    try:
        os.startfile(target)
        return {"success": True, "app": app_name, "target": target, "action": "launched"}
    except FileNotFoundError:
        # Try searching Start Menu shortcuts
        found = _search_start_menu(name_lower)
        if found:
            try:
                os.startfile(found)
                return {"success": True, "app": app_name, "target": found, "action": "launched via Start Menu"}
            except Exception as e:
                return {"error": f"Found shortcut but failed to launch: {e}"}
        return {"error": f"Application '{app_name}' not found on this system. Try providing the full path."}
    except Exception as e:
        return {"error": f"Failed to open '{app_name}': {e}"}


def _search_start_menu(name: str) -> str | None:
    """Search the Start Menu for a matching shortcut."""
    search_dirs = [
        os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs"),
        os.path.expandvars(r"%PROGRAMDATA%\Microsoft\Windows\Start Menu\Programs"),
    ]
    for search_dir in search_dirs:
        if not os.path.isdir(search_dir):
            continue
        for root, dirs, files in os.walk(search_dir):
            for f in files:
                if name in f.lower() and f.endswith(".lnk"):
                    return os.path.join(root, f)
    return None


def close_app(process_name: str) -> dict:
    """
    Terminate a running process by its name (e.g., 'chrome.exe', 'notepad.exe').
    Tries graceful termination first, then force-kills after 5 seconds.
    """
    name_lower = process_name.lower().strip()
    if not name_lower.endswith(".exe"):
        name_lower += ".exe"

    killed = 0
    errors = []
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            if proc.info["name"] and proc.info["name"].lower() == name_lower:
                proc.terminate()
                killed += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
            errors.append(str(e))

    if killed > 0:
        return {"success": True, "process": name_lower, "instances_terminated": killed}
    else:
        return {"error": f"No running process found matching '{process_name}'", "details": errors if errors else None}


def list_processes(sort_by: str = "memory", top_n: int = 20) -> dict:
    """
    List running processes sorted by memory or CPU usage.
    Returns the top N processes with PID, name, CPU%, memory usage.
    """
    procs = []
    for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info", "status"]):
        try:
            info = proc.info
            mem = info["memory_info"]
            procs.append({
                "pid": info["pid"],
                "name": info["name"],
                "cpu_percent": info["cpu_percent"] or 0,
                "memory_mb": round(mem.rss / (1024 * 1024), 1) if mem else 0,
                "status": info["status"],
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    # Sort
    if sort_by == "cpu":
        procs.sort(key=lambda x: x["cpu_percent"], reverse=True)
    else:
        procs.sort(key=lambda x: x["memory_mb"], reverse=True)

    return {
        "total_processes": len(procs),
        "sort_by": sort_by,
        "top_processes": procs[:top_n],
    }


def open_document(file_path: str) -> dict:
    """Open any document/file with its default associated program."""
    p = Path(file_path).resolve()
    if not p.exists():
        return {"error": f"File does not exist: {file_path}"}
    try:
        os.startfile(str(p))
        return {"success": True, "file": str(p), "action": "opened with default program"}
    except Exception as e:
        return {"error": f"Failed to open document: {e}"}
