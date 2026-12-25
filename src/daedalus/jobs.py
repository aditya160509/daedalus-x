"""Durable local jobs; the API enqueues, a separate worker owns subprocess groups."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import signal
import sqlite3
import subprocess
import sys
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

from daedalus import jobspecs
from daedalus.contracts import JobState
from daedalus.contracts import LocalJob as Job
from daedalus.jobspecs import KINDS
from daedalus.paths import NEW_ITEM_ID, data_root

LOG_LIMIT = 64 * 1024


def now() -> str:
    return datetime.now(UTC).isoformat()


def alive(pid: int | None) -> bool:
    if pid is None:
        return False
    try:
        waited, _ = os.waitpid(pid, os.WNOHANG)
        if waited == pid:
            return False
    except ChildProcessError:
        # The API and a restarted worker are not parents of the original subprocess.
        waited = 0
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class JobQueue:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "jobs").mkdir(exist_ok=True)
        self.path = self.root / "jobs.sqlite"
        with self.connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY, kind TEXT NOT NULL, params_json TEXT NOT NULL,
                    state TEXT NOT NULL CHECK(
                        state IN ('queued','running','succeeded','failed','cancelled')),
                    created_at TEXT NOT NULL, started_at TEXT, finished_at TEXT, pid INTEGER,
                    log_path TEXT NOT NULL, result_path TEXT, error TEXT
                );
                CREATE UNIQUE INDEX IF NOT EXISTS jobs_new_output ON jobs(kind, result_path)
                    WHERE kind IN ('cfd_run', 'geometry_import');
            """)

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def path_under_root(self, relative: str) -> Path:
        path = (self.root / relative).resolve()
        if not path.is_relative_to(self.root) or path == self.root:
            raise ValueError("job paths must remain inside the local data directory")
        return path

    def item_path(self, kind: str, item_id: object) -> Path:
        if not isinstance(item_id, str) or not NEW_ITEM_ID.fullmatch(item_id):
            raise ValueError(f"IDs must match {NEW_ITEM_ID.pattern}")
        return self.path_under_root(f"{kind}/{item_id}")

    def submit(self, kind: str, params: Mapping[str, object]) -> Job:
        spec = jobspecs.JOB_KINDS.get(kind)
        if spec is None:
            raise ValueError(f"unknown job kind {kind!r}")
        parsed = spec.prepare(self, spec.params.model_validate(dict(params)))
        output = spec.output(self, parsed) if spec.output else None
        if output is not None and output.exists():
            raise FileExistsError(f"{output.name} already exists; choose a new output ID")
        job_id = "job_" + uuid4().hex[:16]
        if spec.run is not None:
            output = self.root / "jobs" / f"{job_id}.result.json"
        job = Job(
            id=job_id,
            kind=cast(Any, kind),  # checked against JOB_KINDS above
            params_json=json.dumps(parsed.model_dump(mode="json"), allow_nan=False),
            state=JobState.QUEUED,
            created_at=now(),
            started_at=None,
            finished_at=None,
            pid=None,
            log_path=str(self.root / "jobs" / f"{job_id}.log"),
            result_path=str(output) if output else None,
            error=None,
        )
        try:
            with self.connection() as db:
                db.execute(
                    "INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    tuple(job.model_dump(mode="json").values()),
                )
        except sqlite3.IntegrityError as exc:
            raise FileExistsError("an existing job already reserves this output ID") from exc
        return job

    def get(self, job_id: str) -> Job:
        with self.connection() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise KeyError(job_id)
        return Job(**dict(row))

    def list(self, state: JobState | None = None) -> list[Job]:
        with self.connection() as db:
            if state:
                query = "SELECT * FROM jobs WHERE state=? ORDER BY created_at DESC, id"
                rows = db.execute(query, (state,)).fetchall()
            else:
                rows = db.execute("SELECT * FROM jobs ORDER BY created_at DESC, id").fetchall()
        return [Job(**dict(row)) for row in rows]

    def claim(self) -> Job | None:
        """Mark the oldest runnable queued job as running and return it.

        The transaction is immediate, so two workers can never claim the same row. A kind
        marked exclusive in the registry runs alone; everything else shares the worker.
        """
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            busy = any(
                jobspecs.JOB_KINDS[str(row[0])].exclusive
                for row in db.execute("SELECT kind FROM jobs WHERE state='running'")
            )
            queued = db.execute(
                "SELECT * FROM jobs WHERE state='queued' ORDER BY created_at, id"
            ).fetchall()
            job = next(
                (
                    Job(**dict(row))
                    for row in queued
                    if not (busy and jobspecs.JOB_KINDS[str(row["kind"])].exclusive)
                ),
                None,
            )
            if job is None:
                return None
            db.execute(
                "UPDATE jobs SET state='running', started_at=?, pid=? WHERE id=?",
                (now(), os.getpid(), job.id),
            )
        return self.get(job.id)

    def start(self, job_id: str) -> Job:
        """Run one chosen queued job now, without a worker and without waking older jobs."""
        self.recover()
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                raise KeyError(job_id)
            job = Job(**dict(row))
            if job.state != JobState.QUEUED:
                raise ValueError(f"this job is already {job.state}")
            running = [str(r[0]) for r in db.execute("SELECT kind FROM jobs WHERE state='running'")]
            if jobspecs.JOB_KINDS[job.kind].exclusive and any(
                jobspecs.JOB_KINDS[kind].exclusive for kind in running
            ):
                raise ValueError("another solver run is using the computer; wait or cancel it")
            db.execute(
                "UPDATE jobs SET state='running', started_at=?, pid=? WHERE id=?",
                (now(), os.getpid(), job.id),
            )
        try:
            start_process(self, self.get(job_id), execute_command(self, job_id))
        except OSError as exc:
            self.finish(job_id, JobState.FAILED, f"cannot start job: {exc}")
        return self.get(job_id)

    def finish(self, job_id: str, state: JobState, error: str | None = None) -> None:
        if state not in (JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED):
            raise ValueError("finish requires a terminal state")
        with self.connection() as db:
            db.execute(
                "UPDATE jobs SET state=?, finished_at=?, error=? WHERE id=? AND state='running' "
                "AND (error IS NULL OR ?='cancelled')",
                (state, now(), error, job_id, state),
            )

    def recover(self) -> int:
        recovered = 0
        for job in self.list(JobState.RUNNING):
            pid_file = self.root / "jobs" / f"{job.id}.pid"
            pid = int(pid_file.read_text()) if pid_file.exists() else job.pid
            if not alive(pid):
                self.finish(job.id, JobState.FAILED, "worker restarted")
                recovered += 1
            elif pid != job.pid:
                with self.connection() as db:
                    db.execute(
                        "UPDATE jobs SET pid=? WHERE id=? AND state='running'", (pid, job.id)
                    )
        return recovered

    def cancel(self, job_id: str, grace_seconds: float = 10.0) -> Job:
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            if row is None:
                raise KeyError(job_id)
            job = Job(**dict(row))
            if job.state == JobState.QUEUED:
                db.execute(
                    "UPDATE jobs SET state='cancelled',finished_at=? WHERE id=?", (now(), job_id)
                )
            elif job.state == JobState.RUNNING:
                db.execute("UPDATE jobs SET error='cancellation requested' WHERE id=?", (job_id,))
        if job.state == JobState.RUNNING:
            pid = job.pid
            try:
                group = os.getpgid(pid) if pid is not None and alive(pid) else None
            except ProcessLookupError:
                group = None
            if pid is not None and group == pid:
                try:
                    os.killpg(pid, signal.SIGTERM)
                    until = time.monotonic() + grace_seconds
                    while alive(pid) and time.monotonic() < until:
                        time.sleep(0.05)
                    if alive(pid):
                        os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pid = None
            if job.kind == "cfd_run" and job.result_path:
                case = Path(job.result_path)
                case.mkdir(parents=True, exist_ok=True)
                (case / "CANCELLED").write_text(now())
            self.finish(job.id, JobState.CANCELLED, "cancelled by user")
        return self.get(job_id)

    def log(self, job_id: str, offset: int = 0) -> dict[str, object]:
        if offset < 0:
            raise ValueError("offset must be non-negative")
        job = self.get(job_id)
        path = Path(job.log_path)
        size = path.stat().st_size if path.exists() else 0
        if offset > size:
            raise ValueError("offset exceeds current log size; restart at zero")
        payload = b""
        if path.exists():
            with path.open("rb") as stream:
                stream.seek(offset)
                payload = stream.read(LOG_LIMIT // 2)
        text = payload.decode("utf-8", errors="replace")
        stage_log = ""
        iteration: int | None = None
        end_time: int | None = None
        if job.kind == "cfd_run" and job.result_path:
            case = Path(job.result_path)
            manifest = case / "daedalus_manifest.json"
            if manifest.exists():
                end_time = int(json.loads(manifest.read_text())["config"]["max_iterations"])
            stages = sorted(case.glob("log.*"), key=lambda p: p.stat().st_mtime)
            if stages:
                with stages[-1].open("rb") as stream:
                    stream.seek(max(0, stages[-1].stat().st_size - LOG_LIMIT // 2))
                    stage_log = (
                        stages[-1].name
                        + "\n"
                        + stream.read(LOG_LIMIT // 2 - 100).decode("utf-8", errors="replace")
                    )
            solver_log = case / "log.simpleFoam"
            if solver_log.exists():
                with solver_log.open("rb") as stream:
                    stream.seek(max(0, solver_log.stat().st_size - LOG_LIMIT))
                    tail = stream.read(LOG_LIMIT).decode("utf-8", errors="replace")
                times = re.findall(r"^Time = ([0-9]+)", tail, re.MULTILINE)
                iteration = int(times[-1]) if times else None
        return {
            "text": text,
            "offset": offset + len(payload),
            "has_more": offset + len(payload) < size,
            "stage_log": stage_log,
            "iteration": iteration,
            "end_time": end_time,
        }


def execute_command(queue: JobQueue, job_id: str) -> list[str]:
    return [sys.executable, "-m", "daedalus.jobs", "execute", str(queue.root), job_id]


def start_process(queue: JobQueue, job: Job, command: list[str]) -> subprocess.Popen[bytes] | None:
    """Persist the subprocess group before a concurrent cancel can select it."""
    with queue.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT state,error FROM jobs WHERE id=?", (job.id,)).fetchone()
        if row is None or row[0] != JobState.RUNNING or row[1] is not None:
            return None
        with Path(job.log_path).open("ab") as log:
            proc = subprocess.Popen(
                command,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
                env={
                    **os.environ,
                    "PYTHONUNBUFFERED": "1",
                    **(
                        {
                            "OMP_NUM_THREADS": "1",
                            "OPENBLAS_NUM_THREADS": "1",
                            "MKL_NUM_THREADS": "1",
                            "VECLIB_MAXIMUM_THREADS": "1",
                        }
                        if jobspecs.JOB_KINDS[job.kind].single_threaded
                        else {}
                    ),
                },
            )
        try:
            (queue.root / "jobs" / f"{job.id}.pid").write_text(str(proc.pid))
            db.execute("UPDATE jobs SET pid=? WHERE id=?", (proc.pid, job.id))
        except BaseException:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            raise
    return proc


def worker(queue: JobQueue, poll_seconds: float = 0.25) -> None:
    processes: dict[str, subprocess.Popen[bytes]] = {}
    with (queue.root / "jobs" / "worker.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("a jobs worker already owns this data directory") from exc
        queue.recover()
        try:
            while True:
                for job_id, proc in list(processes.items()):
                    code = proc.poll()
                    if code is not None:
                        queue.finish(
                            job_id,
                            JobState.SUCCEEDED if code == 0 else JobState.FAILED,
                            None if code == 0 else f"process exited {code}; inspect log",
                        )
                        del processes[job_id]
                if len(processes) < 2:
                    job = queue.claim()
                    if job:
                        try:
                            proc = start_process(queue, job, execute_command(queue, job.id))
                            if proc:
                                processes[job.id] = proc
                        except OSError as exc:
                            queue.finish(job.id, JobState.FAILED, f"cannot start job: {exc}")
                time.sleep(poll_seconds)
        finally:
            for job_id in processes:
                queue.cancel(job_id)


def execute(queue: JobQueue, job: Job) -> None:
    spec = jobspecs.JOB_KINDS[job.kind]
    params = spec.params.model_validate_json(job.params_json)
    if spec.run is not None:
        spec.run(queue.root, job, params)
        return
    if spec.argv is None:
        raise ValueError(f"job kind {job.kind!r} has no command")
    command = [sys.executable, "-m", "daedalus.cli", *spec.argv(queue, params)]
    subprocess.run(command, check=True, env={**os.environ, "DAEDALUS_DATA": str(queue.root)})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="daedalus jobs")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("worker")
    sub.add_parser("ls")
    submit = sub.add_parser("submit")
    submit.add_argument("kind", choices=KINDS)
    submit.add_argument("--design")
    submit.add_argument("--run")
    submit.add_argument("--fidelity", choices=("quick", "final"), default="quick")
    submit.add_argument("--speed", type=float, default=20)
    submit.add_argument("--procs", type=int, default=8)
    submit.add_argument("--step")
    submit.add_argument("--forward")
    submit.add_argument("--up")
    submit.add_argument("--request", type=Path, help="Numerical job request JSON")
    internal = sub.add_parser("execute")
    internal.add_argument("root", type=Path)
    internal.add_argument("id")
    args = parser.parse_args(argv)
    queue = JobQueue(args.root if args.action == "execute" else data_root())
    if args.action == "execute":
        job = queue.get(args.id)
        if job.state != JobState.RUNNING:
            return 1
        try:
            execute(queue, job)
        except Exception as exc:
            queue.finish(job.id, JobState.FAILED, str(exc))
            raise
        queue.finish(job.id, JobState.SUCCEEDED)
    elif args.action == "worker":
        worker(queue)
    elif args.action == "ls":
        print(json.dumps([j.public() for j in queue.list()], indent=2))
    else:
        if args.kind in ("montecarlo_batch", "oracle_benchmark"):
            if args.request is None:
                parser.error(f"{args.kind} requires --request JSON")
            params = json.loads(args.request.read_text())
        elif args.kind == "cfd_run":
            params = {
                "design": args.design,
                "run": args.run,
                "speed": args.speed,
                "procs": args.procs,
                "fidelity": args.fidelity,
            }
        elif args.kind == "cfd_viz":
            params = {"run": args.run}
        else:
            params = {
                "design": args.design,
                "step": args.step,
                "forward": args.forward,
                "up": args.up,
            }
        print(json.dumps(queue.submit(args.kind, params).public(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
