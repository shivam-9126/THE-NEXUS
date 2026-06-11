"""
system_tools.py — System information, clipboard, screenshot, and shell commands for NEXUS agent.
"""
import os
import platform
import subprocess
import base64
from pathlib import Path
from datetime import datetime
import psutil

try:
    import pyperclip
    HAS_PYPERCLIP = True
except ImportError:
    HAS_PYPERCLIP = False

try:
    from PIL import ImageGrab
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


def _human_size(size_bytes: int) -> str:
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if abs(size_bytes) < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"


def system_info() -> dict:
    """
    Get comprehensive system information:
    CPU, RAM, battery, network interfaces, OS details.
    """
    # CPU
    cpu_freq = psutil.cpu_freq()
    cpu = {
        "physical_cores": psutil.cpu_count(logical=False),
        "logical_cores": psutil.cpu_count(logical=True),
        "current_freq_mhz": round(cpu_freq.current, 0) if cpu_freq else None,
        "usage_percent": psutil.cpu_percent(interval=0.5),
    }

    # Memory
    mem = psutil.virtual_memory()
    memory = {
        "total": _human_size(mem.total),
        "available": _human_size(mem.available),
        "used": _human_size(mem.used),
        "percent_used": mem.percent,
    }

    # Battery
    batt = psutil.sensors_battery()
    battery = None
    if batt:
        battery = {
            "percent": batt.percent,
            "plugged_in": batt.power_plugged,
            "time_left_min": round(batt.secsleft / 60, 0) if batt.secsleft > 0 else "Charging" if batt.power_plugged else "Unknown",
        }

    # Network
    net = psutil.net_if_addrs()
    interfaces = []
    for iface, addrs in net.items():
        for addr in addrs:
            if addr.family.name == "AF_INET":
                interfaces.append({"interface": iface, "ip": addr.address})

    # OS
    os_info = {
        "system": platform.system(),
        "release": platform.release(),
        "version": platform.version(),
        "machine": platform.machine(),
        "hostname": platform.node(),
        "username": os.getlogin(),
    }

    return {
        "cpu": cpu,
        "memory": memory,
        "battery": battery,
        "network": interfaces,
        "os": os_info,
    }


def get_live_stats() -> dict:
    """Get quick live stats for dashboard (lightweight, called every few seconds)."""
    mem = psutil.virtual_memory()
    batt = psutil.sensors_battery()
    return {
        "cpu_percent": psutil.cpu_percent(interval=0),
        "ram_percent": mem.percent,
        "ram_used": _human_size(mem.used),
        "ram_total": _human_size(mem.total),
        "battery_percent": batt.percent if batt else None,
        "battery_plugged": batt.power_plugged if batt else None,
    }


def run_command(command: str, timeout: int = 30) -> dict:
    """
    Execute a shell command and return its output.
    Has a timeout to prevent hanging. Captures both stdout and stderr.
    """
    # Block extremely dangerous commands
    BLOCKED = ["format", "del /s", "rd /s", "rmdir /s", "reg delete", "bcdedit"]
    cmd_lower = command.lower().strip()
    for blocked in BLOCKED:
        if cmd_lower.startswith(blocked):
            return {"error": f"Command '{blocked}' is blocked for safety. This could cause system damage."}

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=os.path.expanduser("~"),
        )
        output = result.stdout.strip()
        error = result.stderr.strip()

        # Cap output length
        if len(output) > 5000:
            output = output[:5000] + "\n... [output truncated]"
        if len(error) > 2000:
            error = error[:2000] + "\n... [error truncated]"

        return {
            "command": command,
            "return_code": result.returncode,
            "stdout": output,
            "stderr": error if error else None,
        }
    except subprocess.TimeoutExpired:
        return {"error": f"Command timed out after {timeout} seconds", "command": command}
    except Exception as e:
        return {"error": f"Failed to execute command: {e}"}


def clipboard_get() -> dict:
    """Read the current clipboard contents."""
    if not HAS_PYPERCLIP:
        return {"error": "pyperclip not installed. Run: pip install pyperclip"}
    try:
        content = pyperclip.paste()
        if len(content) > 5000:
            content = content[:5000] + "\n... [truncated]"
        return {"content": content, "length": len(content)}
    except Exception as e:
        return {"error": f"Failed to read clipboard: {e}"}


def clipboard_set(text: str) -> dict:
    """Set the clipboard contents to the given text."""
    if not HAS_PYPERCLIP:
        return {"error": "pyperclip not installed. Run: pip install pyperclip"}
    try:
        pyperclip.copy(text)
        return {"success": True, "length": len(text)}
    except Exception as e:
        return {"error": f"Failed to set clipboard: {e}"}


def screenshot() -> dict:
    """Take a screenshot and save it to the user's Desktop."""
    if not HAS_PIL:
        return {"error": "Pillow not installed. Run: pip install Pillow"}
    try:
        img = ImageGrab.grab()
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        desktop = Path.home() / "Desktop"
        save_path = desktop / f"nexus_screenshot_{ts}.png"
        img.save(str(save_path))
        return {
            "success": True,
            "path": str(save_path),
            "resolution": f"{img.width}x{img.height}",
        }
    except Exception as e:
        return {"error": f"Screenshot failed: {e}"}
