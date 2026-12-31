"""The job this copy is on: tools/task.py starts and finishes it, others ask here."""
from __future__ import annotations

import json
from pathlib import Path

import paths
import runlog


def job_file(job_id: str) -> Path:
    return paths.private("jobs", f"{job_id}.json")


def current(subject: str | None = None) -> dict | None:
    """The job started in this copy and not finished yet. One that finished with this very result counts too: a result is
    often finished again after a fix or an update."""
    try:
        job = json.loads(job_file(json.loads(runlog.CURRENT.read_text(encoding="utf-8"))["id"]).read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError):
        return None
    if job.get("outcome") == "stopped":
        return None
    return None if job.get("finished") and (subject is None or job.get("subject") != subject) else job


def save_job(job: dict) -> None:
    path = job_file(job["id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(job, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
