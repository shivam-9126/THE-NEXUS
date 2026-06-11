"""
storage_tools.py — Disk and storage monitoring for NEXUS agent.
Reports disk usage, finds large files, calculates folder sizes.
"""
import os
from pathlib import Path
from datetime import datetime
import psutil


def _human_size(size_bytes: int) -> str:
    """Convert bytes to human-readable string."""
    if size_bytes is None or size_bytes == 0:
        return "0 B"
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if abs(size_bytes) < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"


def storage_info() -> dict:
    """
    Get disk usage information for all mounted drives/partitions.
    Returns total, used, free space and usage percentage for each drive.
    """
    drives = []
    for part in psutil.disk_partitions(all=False):
        try:
            usage = psutil.disk_usage(part.mountpoint)
            drives.append({
                "drive": part.device,
                "mountpoint": part.mountpoint,
                "fstype": part.fstype,
                "total": _human_size(usage.total),
                "used": _human_size(usage.used),
                "free": _human_size(usage.free),
                "percent_used": usage.percent,
                "total_bytes": usage.total,
                "free_bytes": usage.free,
            })
        except (PermissionError, OSError):
            drives.append({
                "drive": part.device,
                "mountpoint": part.mountpoint,
                "error": "Could not read usage",
            })

    return {"drives": drives, "total_drives": len(drives)}


def storage_large_files(directory: str, top_n: int = 20) -> dict:
    """
    Find the largest files under a directory tree.
    Useful for identifying what's consuming disk space.
    """
    d = Path(directory).resolve()
    if not d.exists() or not d.is_dir():
        return {"error": f"Directory does not exist: {directory}"}

    files = []
    errors = 0
    scanned = 0

    for root, dirs, filenames in os.walk(str(d)):
        # Skip hidden and system directories
        dirs[:] = [d for d in dirs if not d.startswith('.') and d not in (
            '$Recycle.Bin', 'System Volume Information', 'node_modules', '.git', '__pycache__'
        )]
        for fname in filenames:
            scanned += 1
            fpath = os.path.join(root, fname)
            try:
                size = os.path.getsize(fpath)
                files.append((fpath, size))
            except (PermissionError, OSError):
                errors += 1
            if scanned > 100000:  # Safety cap
                break
        if scanned > 100000:
            break

    # Sort by size descending and take top N
    files.sort(key=lambda x: x[1], reverse=True)
    top = files[:top_n]

    return {
        "search_path": str(d),
        "files_scanned": scanned,
        "permission_errors": errors,
        "largest_files": [
            {
                "path": f[0],
                "name": os.path.basename(f[0]),
                "size": _human_size(f[1]),
                "size_bytes": f[1],
            }
            for f in top
        ],
    }


def folder_size(path: str) -> dict:
    """Calculate the total size of a folder recursively."""
    d = Path(path).resolve()
    if not d.exists():
        return {"error": f"Path does not exist: {path}"}

    total = 0
    file_count = 0
    dir_count = 0
    errors = 0

    for root, dirs, files in os.walk(str(d)):
        dir_count += len(dirs)
        for f in files:
            file_count += 1
            try:
                total += os.path.getsize(os.path.join(root, f))
            except (PermissionError, OSError):
                errors += 1

    return {
        "path": str(d),
        "total_size": _human_size(total),
        "total_bytes": total,
        "file_count": file_count,
        "folder_count": dir_count,
        "permission_errors": errors,
    }
