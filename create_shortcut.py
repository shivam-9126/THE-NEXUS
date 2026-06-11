"""
create_shortcut.py — Creates NEXUS desktop shortcut with custom icon.
Run once after setup: .venv/Scripts/python.exe create_shortcut.py
"""
import os, sys
from pathlib import Path

def create():
    try:
        from win32com.client import Dispatch
        import winreg
        desktop = Path(os.path.expandvars(r"%USERPROFILE%\Desktop"))
        shortcut_path = desktop / "NEXUS.lnk"
        nexus_dir = Path(__file__).parent.resolve()
        shell = Dispatch('WScript.Shell')
        sc = shell.CreateShortCut(str(shortcut_path))
        sc.Targetpath = str(nexus_dir / "NEXUS.bat")
        sc.WorkingDirectory = str(nexus_dir)
        sc.Description = "NEXUS Autonomous System Agent — Shivam"
        sc.WindowStyle = 7
        ico = nexus_dir / "nexus.ico"
        if ico.exists():
            sc.IconLocation = str(ico)
        sc.save()
        print(f"✓ Shortcut created: {shortcut_path}")
        return True
    except ImportError:
        # Try installing pywin32
        os.system(f'"{sys.executable}" -m pip install pywin32 -q')
        try:
            from win32com.client import Dispatch
            return create()
        except:
            print("Could not create shortcut automatically.")
            print(f"Manually create a shortcut to: NEXUS.bat")
            return False
    except Exception as e:
        print(f"Shortcut error: {e}")
        return False

if __name__ == "__main__":
    if sys.platform != "win32":
        print("Windows only."); sys.exit(1)
    if create():
        print("Double-click NEXUS on your Desktop to launch anytime!")
    input("\nPress Enter to close...")
