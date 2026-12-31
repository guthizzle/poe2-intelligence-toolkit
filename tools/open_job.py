"""The job this copy of the toolkit is on: its record in the private folder, which task.py starts and ends and other tools add to. Stdlib only."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402

CURRENT = paths.ROOT / "local" / "job.json"   # which job that is


def job_file(job_id: str) -> Path:
    return paths.private("jobs", f"{job_id}.json")


def current(subject: str | None = None) -> dict | None:
    """The job started in this copy and not finished yet. One that finished with this very result counts too: a result is
    often finished again after a fix or an update."""
    try:
        job = json.loads(job_file(json.loads(CURRENT.read_text(encoding="utf-8"))["id"]).read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError):
        return None
    if job.get("outcome") == "stopped":
        return None
    return None if job.get("finished") and (subject is None or job.get("subject") != subject) else job


def save_job(job: dict) -> None:
    path = job_file(job["id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(job, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
