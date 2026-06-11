"""
task_tools.py — Background & Scheduled Task Manager for NEXUS agent.
Supports one-shot background tasks, scheduled tasks, and recurring tasks.
Persists tasks to disk so they survive app restarts.
"""
import json, os, time, threading, uuid
from datetime import datetime, timedelta
from pathlib import Path

_TASKS_DIR = Path.home() / ".nexus"
_TASKS_FILE = _TASKS_DIR / "tasks.json"


class Task:
    def __init__(self, prompt, run_at=None, repeat_seconds=None, task_id=None):
        self.id = task_id or str(uuid.uuid4())[:8]
        self.prompt = prompt
        self.created_at = datetime.now().isoformat()
        self.run_at = run_at  # ISO string or None (immediate)
        self.repeat_seconds = repeat_seconds  # None = one-shot
        self.status = "pending"  # pending | running | completed | cancelled | failed
        self.result = None
        self.error = None
        self.completed_at = None

    def to_dict(self):
        return {
            "id": self.id, "prompt": self.prompt, "created_at": self.created_at,
            "run_at": self.run_at, "repeat_seconds": self.repeat_seconds,
            "status": self.status, "result": self.result, "error": self.error,
            "completed_at": self.completed_at,
        }

    @staticmethod
    def from_dict(d):
        t = Task(d["prompt"], d.get("run_at"), d.get("repeat_seconds"), d.get("id"))
        t.created_at = d.get("created_at", t.created_at)
        t.status = d.get("status", "pending")
        t.result = d.get("result")
        t.error = d.get("error")
        t.completed_at = d.get("completed_at")
        return t


class TaskManager:
    """Singleton task manager for background and scheduled tasks."""
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._tasks = {}  # id -> Task
        self._timers = {}  # id -> threading.Timer
        self._brain_fn = None  # callable: (prompt) -> (text, actions)
        self._notify_fn = None  # callable: (task_id, result) -> None
        self._load()
        self._start_scheduler()

    def set_brain(self, brain_fn):
        """Set the brain function for processing task prompts."""
        self._brain_fn = brain_fn

    def set_notify(self, notify_fn):
        """Set notification callback for completed tasks."""
        self._notify_fn = notify_fn

    def schedule_task(self, prompt: str, delay_seconds: int = 0,
                      run_at_time: str = None, repeat_seconds: int = None) -> dict:
        """
        Schedule a task to run later or immediately in the background.
        - delay_seconds: run after N seconds (e.g., 120 for 2 min)
        - run_at_time: ISO datetime string (e.g., "2025-01-01T14:30:00")
        - repeat_seconds: repeat every N seconds (0 = one-shot)
        """
        if run_at_time:
            try:
                run_at = datetime.fromisoformat(run_at_time)
            except ValueError:
                return {"error": f"Invalid time format: {run_at_time}. Use ISO format."}
            delay = max(0, (run_at - datetime.now()).total_seconds())
        else:
            delay = max(0, delay_seconds)
            run_at = datetime.now() + timedelta(seconds=delay)

        task = Task(prompt, run_at.isoformat(), repeat_seconds)
        self._tasks[task.id] = task
        self._save()

        self._schedule_timer(task, delay)

        return {
            "success": True, "task_id": task.id,
            "scheduled_for": run_at.strftime("%H:%M:%S %d-%b-%Y"),
            "repeat": f"every {repeat_seconds}s" if repeat_seconds else "one-shot",
            "prompt": prompt[:100],
        }

    def run_background_task(self, prompt: str) -> dict:
        """Run a task immediately in the background."""
        return self.schedule_task(prompt, delay_seconds=0)

    def list_tasks(self) -> dict:
        """List all tasks with their status."""
        tasks = []
        for t in self._tasks.values():
            tasks.append(t.to_dict())
        tasks.sort(key=lambda x: x["created_at"], reverse=True)
        return {"total": len(tasks), "tasks": tasks[:20]}

    def cancel_task(self, task_id: str) -> dict:
        """Cancel a pending or running task."""
        task = self._tasks.get(task_id)
        if not task:
            return {"error": f"Task {task_id} not found"}
        if task.status in ("completed", "cancelled"):
            return {"error": f"Task {task_id} already {task.status}"}
        task.status = "cancelled"
        if task_id in self._timers:
            self._timers[task_id].cancel()
            del self._timers[task_id]
        self._save()
        return {"success": True, "task_id": task_id, "status": "cancelled"}

    def get_task_result(self, task_id: str) -> dict:
        """Get the result of a task."""
        task = self._tasks.get(task_id)
        if not task:
            return {"error": f"Task {task_id} not found"}
        return task.to_dict()

    # ── Internal ──────────────────────────────────────────────────────────
    def _schedule_timer(self, task, delay):
        """Schedule a timer to execute the task."""
        timer = threading.Timer(delay, self._execute_task, args=[task.id])
        timer.daemon = True
        timer.start()
        self._timers[task.id] = timer

    def _execute_task(self, task_id):
        """Execute a task using the brain."""
        task = self._tasks.get(task_id)
        if not task or task.status == "cancelled":
            return

        task.status = "running"
        self._save()

        try:
            if self._brain_fn:
                text, actions = self._brain_fn(task.prompt)
                task.result = text[:2000] if text else "No response"
                task.status = "completed"
            else:
                task.result = "Brain not connected — task manager not fully initialized."
                task.status = "failed"
        except Exception as e:
            task.error = str(e)[:500]
            task.status = "failed"

        task.completed_at = datetime.now().isoformat()
        self._save()

        # Notify UI
        if self._notify_fn:
            try:
                self._notify_fn(task_id, task.to_dict())
            except Exception:
                pass

        # Handle repeat
        if task.repeat_seconds and task.repeat_seconds > 0 and task.status != "cancelled":
            # Create a new task for the next iteration
            next_task = Task(task.prompt, None, task.repeat_seconds)
            next_task.status = "pending"
            self._tasks[next_task.id] = next_task
            self._schedule_timer(next_task, task.repeat_seconds)
            self._save()

    def _save(self):
        """Persist tasks to disk."""
        try:
            _TASKS_DIR.mkdir(parents=True, exist_ok=True)
            data = {tid: t.to_dict() for tid, t in self._tasks.items()}
            _TASKS_FILE.write_text(json.dumps(data, indent=2))
        except Exception as e:
            print(f"[TASKS] Save error: {e}")

    def _load(self):
        """Load tasks from disk."""
        try:
            if _TASKS_FILE.exists():
                data = json.loads(_TASKS_FILE.read_text())
                for tid, tdict in data.items():
                    self._tasks[tid] = Task.from_dict(tdict)
                print(f"[TASKS] Loaded {len(self._tasks)} tasks from disk")
        except Exception as e:
            print(f"[TASKS] Load error: {e}")

    def _start_scheduler(self):
        """Re-schedule any pending tasks that haven't run yet."""
        now = datetime.now()
        for task in list(self._tasks.values()):
            if task.status == "pending" and task.run_at:
                try:
                    run_at = datetime.fromisoformat(task.run_at)
                    delay = max(0, (run_at - now).total_seconds())
                    self._schedule_timer(task, delay)
                except (ValueError, TypeError):
                    pass


# ── Module-level convenience functions (called by brain tools) ────────────────
_manager = TaskManager()

def schedule_task(prompt: str, delay_seconds: int = 0,
                  run_at_time: str = None, repeat_seconds: int = None) -> dict:
    return _manager.schedule_task(prompt, delay_seconds, run_at_time, repeat_seconds)

def run_background_task(prompt: str) -> dict:
    return _manager.run_background_task(prompt)

def list_tasks() -> dict:
    return _manager.list_tasks()

def cancel_task(task_id: str) -> dict:
    return _manager.cancel_task(task_id)

def get_task_result(task_id: str) -> dict:
    return _manager.get_task_result(task_id)
