"""Job engine: runs the repository's tools on parameters sent from the site.

Flow: POST /api/jobs {tool, params} -> the tool validates the params (numbers within
limits, nothing that becomes code) and builds an argv list -> the job waits in a FIFO
queue -> one worker runs it as a subprocess (no shell) in its own process group, with
a wall-clock cap -> stdout and stderr go to runs/<id>/log.txt, readable while it runs
-> the tool parses its output into a result with an evidence label and provenance.

The server is the team PC exposed to the internet, so:
  * job ids are random (uuid4); there is no endpoint listing other people's jobs;
  * MAX_RUNNING jobs at a time (default 1: G6K uses every core), the rest wait;
  * a cap on queued jobs, overall and per client address;
  * optional access code (env QUOMMS_ACCESS_CODE), checked in api/main.py.
"""
import json
import os
import signal
import subprocess
import threading
import time
import uuid
from collections import deque
from typing import Dict, Optional

from . import data

RUNS_DIR = os.environ.get("QUOMMS_RUNS_DIR", os.path.join(data.ROOT, "runs"))
MAX_RUNNING = int(os.environ.get("QUOMMS_MAX_RUNNING", "1"))
MAX_QUEUED = int(os.environ.get("QUOMMS_MAX_QUEUED", "20"))
MAX_QUEUED_PER_CLIENT = int(os.environ.get("QUOMMS_MAX_QUEUED_PER_CLIENT", "3"))
LOG_CHUNK = 64 * 1024

TERMINAL = ("done", "failed", "cancelled", "timeout")


class QueueFull(Exception):
    pass


class Job:
    def __init__(self, tool, params: dict, client: str):
        self.id = uuid.uuid4().hex
        self.tool = tool
        self.params = params
        self.client = client
        self.status = "queued"
        self.created = time.time()
        self.started: Optional[float] = None
        self.finished: Optional[float] = None
        self.exit_code: Optional[int] = None
        self.result: Optional[dict] = None
        self.error: Optional[str] = None
        self.proc: Optional[subprocess.Popen] = None
        self.cancel_requested = False
        self.dir = os.path.join(RUNS_DIR, self.id)

    @property
    def log_path(self):
        return os.path.join(self.dir, "log.txt")

    def public(self, position: Optional[int] = None) -> dict:
        out = {
            "id": self.id, "tool": self.tool.name, "params": self.params, "status": self.status,
            "created": self.created, "started": self.started, "finished": self.finished,
            "elapsed_s": (self.finished or time.time()) - self.started if self.started else None,
            "max_seconds": self.tool.max_seconds(self.params),
            "expected_seconds": self.tool.expected_seconds(self.params),
            "exit_code": self.exit_code, "result": self.result, "error": self.error,
        }
        if position is not None:
            out["queue_position"] = position
        return out

    def save(self):
        os.makedirs(self.dir, exist_ok=True)
        with open(os.path.join(self.dir, "job.json"), "w") as f:
            json.dump(self.public(), f, indent=1)


class JobManager:
    def __init__(self):
        self.jobs: Dict[str, Job] = {}
        self.queue: deque = deque()
        self.lock = threading.Lock()
        self.wake = threading.Condition(self.lock)
        self.running = 0
        self.workers = [threading.Thread(target=self._worker, daemon=True, name=f"job-worker-{i}")
                        for i in range(MAX_RUNNING)]
        for w in self.workers:
            w.start()

    # ---------------------------------------------------------------- public
    def submit(self, tool, params: dict, client: str) -> Job:
        with self.lock:
            if len(self.queue) >= MAX_QUEUED:
                raise QueueFull(f"the queue is full ({MAX_QUEUED} jobs); try again later")
            mine = sum(1 for j in self.jobs.values() if j.client == client and j.status in ("queued", "running"))
            if mine >= MAX_QUEUED_PER_CLIENT:
                raise QueueFull(f"you already have {mine} jobs queued or running")
            job = Job(tool, params, client)
            self.jobs[job.id] = job
            job.save()
            self.queue.append(job)
            self.wake.notify()
            return job

    def get(self, job_id: str) -> Optional[Job]:
        return self.jobs.get(job_id)

    def position(self, job: Job) -> Optional[int]:
        with self.lock:
            for i, j in enumerate(self.queue):
                if j is job:
                    return i + 1
        return None

    def cancel(self, job: Job) -> None:
        with self.lock:
            job.cancel_requested = True
            if job.status == "queued":
                self.queue.remove(job)
                job.status = "cancelled"
                job.finished = time.time()
                job.save()
                return
        if job.status == "running":
            self._kill(job)

    def read_log(self, job: Job, offset: int = 0) -> dict:
        try:
            with open(job.log_path, "rb") as f:
                f.seek(max(0, offset))
                chunk = f.read(LOG_CHUNK)
        except FileNotFoundError:
            chunk = b""
        return {"offset": offset, "next_offset": offset + len(chunk),
                "text": chunk.decode("utf-8", errors="replace"), "status": job.status}

    # ---------------------------------------------------------------- worker
    def _worker(self):
        while True:
            with self.lock:
                while not self.queue:
                    self.wake.wait()
                job = self.queue.popleft()
                job.status = "running"
                job.started = time.time()
                self.running += 1
            try:
                self._run(job)
            except Exception as ex:  # never let a bad job kill the worker
                job.status, job.error = "failed", f"internal error: {ex!r}"
            finally:
                job.finished = job.finished or time.time()
                job.proc = None
                job.save()
                with self.lock:
                    self.running -= 1

    def _run(self, job: Job):
        os.makedirs(job.dir, exist_ok=True)
        argv = job.tool.command(job.params, job.dir)
        cap = job.tool.max_seconds(job.params)
        job.save()
        with open(job.log_path, "ab", buffering=0) as log:
            # shown to visitors: no server paths (run folder and repository root are shortened)
            shown = [a.replace(job.dir, "<run>").replace(data.ROOT + os.sep, "") for a in argv]
            shown = [os.path.basename(a) if os.path.isabs(a) and not a.startswith("<run>") else a for a in shown]
            log.write(("$ " + " ".join(shown) + "\n").encode())
            job.proc = subprocess.Popen(argv, cwd=data.ROOT, stdout=log, stderr=subprocess.STDOUT,
                                        stdin=subprocess.DEVNULL, start_new_session=True,
                                        env=job.tool.env())
            try:
                job.exit_code = job.proc.wait(timeout=cap)
            except subprocess.TimeoutExpired:
                self._kill(job)
                job.exit_code = job.proc.wait()
                job.status = "timeout"
                job.error = f"stopped at the time limit ({cap:.0f} s)"
        job.finished = time.time()
        if job.cancel_requested and job.status == "running":
            job.status = "cancelled"
        if job.status in ("timeout", "cancelled"):
            job.result = job.tool.parse(job.params, job.dir, self._log_text(job), partial=True)
            return
        try:
            job.result = job.tool.parse(job.params, job.dir, self._log_text(job), partial=False)
            job.status = "done" if job.exit_code == 0 else "failed"
            if job.exit_code != 0:
                job.error = f"the tool exited with code {job.exit_code}; see the log"
        except Exception as ex:
            job.status, job.error = "failed", f"could not read the tool output: {ex}"

    def _log_text(self, job: Job) -> str:
        try:
            with open(job.log_path, encoding="utf-8", errors="replace") as f:
                return f.read()
        except FileNotFoundError:
            return ""

    @staticmethod
    def _kill(job: Job):
        p = job.proc
        if p is None or p.poll() is not None:
            return
        try:
            os.killpg(p.pid, signal.SIGTERM)
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


_manager: Optional[JobManager] = None


def manager() -> JobManager:
    global _manager
    if _manager is None:
        _manager = JobManager()
    return _manager
