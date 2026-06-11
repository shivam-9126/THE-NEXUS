"""
file_tools.py — File system operations for NEXUS agent.
Handles listing, reading, writing, moving, copying, deleting, and searching files.
"""
import os
import shutil
import stat
import time
from pathlib import Path
from datetime import datetime
from send2trash import send2trash


def _file_info(path: str) -> dict:
    """Get metadata for a single file/folder."""
    p = Path(path)
    try:
        s = p.stat()
        return {
            "name": p.name,
            "path": str(p.resolve()),
            "is_dir": p.is_dir(),
            "size_bytes": s.st_size if p.is_file() else None,
            "size_human": _human_size(s.st_size) if p.is_file() else None,
            "modified": datetime.fromtimestamp(s.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            "created": datetime.fromtimestamp(s.st_ctime).strftime("%Y-%m-%d %H:%M:%S"),
            "extension": p.suffix.lower() if p.is_file() else None,
        }
    except (PermissionError, OSError) as e:
        return {"name": p.name, "path": str(p), "error": str(e)}


def _human_size(size_bytes: int) -> str:
    """Convert bytes to human-readable string."""
    if size_bytes is None:
        return "N/A"
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if abs(size_bytes) < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"


def file_list(path: str) -> dict:
    """
    List files and folders at the given directory path.
    Returns a structured listing with metadata for each item.
    """
    p = Path(path).resolve()
    if not p.exists():
        return {"error": f"Path does not exist: {path}"}
    if not p.is_dir():
        return {"error": f"Path is not a directory: {path}", "file_info": _file_info(str(p))}

    items = []
    try:
        for child in sorted(p.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
            items.append(_file_info(str(child)))
    except PermissionError:
        return {"error": f"Permission denied: {path}"}

    return {
        "path": str(p),
        "total_items": len(items),
        "items": items[:100],  # Cap at 100 to avoid overwhelming the LLM
        "truncated": len(items) > 100,
    }


def file_read(path: str, max_lines: int = 200) -> dict:
    """Read contents of a text file. Caps at max_lines to avoid flooding context."""
    p = Path(path).resolve()
    if not p.exists():
        return {"error": f"File does not exist: {path}"}
    if not p.is_file():
        return {"error": f"Path is not a file: {path}"}

    try:
        with open(p, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        total = len(lines)
        content = "".join(lines[:max_lines])
        return {
            "path": str(p),
            "total_lines": total,
            "lines_shown": min(total, max_lines),
            "truncated": total > max_lines,
            "content": content,
        }
    except Exception as e:
        return {"error": f"Failed to read file: {e}"}


def file_write(path: str, content: str) -> dict:
    """Create or overwrite a file with the given content."""
    p = Path(path).resolve()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(content)
        return {"success": True, "path": str(p), "size": _human_size(p.stat().st_size)}
    except Exception as e:
        return {"error": f"Failed to write file: {e}"}


def file_move(source: str, destination: str) -> dict:
    """Move or rename a file/folder."""
    src = Path(source).resolve()
    dst = Path(destination).resolve()
    if not src.exists():
        return {"error": f"Source does not exist: {source}"}
    try:
        shutil.move(str(src), str(dst))
        return {"success": True, "from": str(src), "to": str(dst)}
    except Exception as e:
        return {"error": f"Failed to move: {e}"}


def file_copy(source: str, destination: str) -> dict:
    """Copy a file or folder."""
    src = Path(source).resolve()
    dst = Path(destination).resolve()
    if not src.exists():
        return {"error": f"Source does not exist: {source}"}
    try:
        if src.is_dir():
            shutil.copytree(str(src), str(dst))
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(str(src), str(dst))
        return {"success": True, "from": str(src), "to": str(dst)}
    except Exception as e:
        return {"error": f"Failed to copy: {e}"}


def file_delete(path: str) -> dict:
    """Delete a file or folder by sending it to the Recycle Bin (safe delete)."""
    p = Path(path).resolve()
    if not p.exists():
        return {"error": f"Path does not exist: {path}"}
    try:
        send2trash(str(p))
        return {"success": True, "deleted": str(p), "method": "sent to Recycle Bin"}
    except Exception as e:
        return {"error": f"Failed to delete: {e}"}


def file_search(directory: str, pattern: str, max_results: int = 50) -> dict:
    """
    Recursively search for files matching a glob pattern within a directory.
    Example patterns: '*.pdf', '*.py', 'report*', '**/*.docx'
    """
    d = Path(directory).resolve()
    if not d.exists() or not d.is_dir():
        return {"error": f"Directory does not exist: {directory}"}

    results = []
    try:
        for match in d.rglob(pattern):
            results.append(_file_info(str(match)))
            if len(results) >= max_results:
                break
    except PermissionError:
        pass

    return {
        "search_path": str(d),
        "pattern": pattern,
        "total_found": len(results),
        "truncated": len(results) >= max_results,
        "results": results,
    }
