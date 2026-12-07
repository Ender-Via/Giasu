import argparse
import logging
import signal
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from threading import Event

from sqlalchemy.orm import Session

from app.core.email_sender import EmailSender, get_email_sender
from app.db.session import SessionLocal
from app.worker.jobs import PeriodicJob, build_default_jobs

logger = logging.getLogger(__name__)

DEFAULT_POLL_SECONDS = 60
SessionFactory = Callable[[], Session]


@dataclass(frozen=True)
class JobRunResult:
    name: str
    processed: int
    succeeded: bool


def _positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Giá trị phải là số nguyên.") from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError("Giá trị phải là số nguyên lớn hơn hoặc bằng 1.")
    return parsed


def run_job_once(
    job: PeriodicJob,
    *,
    session_factory: SessionFactory | None = None,
    email_sender: EmailSender | None = None,
) -> JobRunResult:
    sender = email_sender or get_email_sender()
    factory = session_factory or SessionLocal
    with factory() as db:
        try:
            processed = job.handler(db, sender)
        except Exception:
            db.rollback()
            logger.exception("Tác vụ định kỳ '%s' gặp lỗi khi thực thi.", job.name)
            return JobRunResult(name=job.name, processed=0, succeeded=False)
    logger.info("Tác vụ định kỳ '%s' hoàn tất: đã xử lý %d bản ghi.", job.name, processed)
    return JobRunResult(name=job.name, processed=processed, succeeded=True)


def run_due_jobs(
    jobs: Sequence[PeriodicJob],
    *,
    last_runs: dict[str, float],
    now_monotonic: float | None = None,
    session_factory: SessionFactory | None = None,
    email_sender: EmailSender | None = None,
    force: bool = False,
) -> list[JobRunResult]:
    current_tick = time.monotonic() if now_monotonic is None else now_monotonic
    results: list[JobRunResult] = []
    for job in jobs:
        previous_run = last_runs.get(job.name)
        is_due = (
            force
            or previous_run is None
            or (current_tick - previous_run) >= job.interval_seconds
        )
        if not is_due:
            continue
        result = run_job_once(job, session_factory=session_factory, email_sender=email_sender)
        last_runs[job.name] = current_tick
        results.append(result)
    return results


def run_worker_loop(
    *,
    jobs: Sequence[PeriodicJob] | None = None,
    poll_seconds: int = DEFAULT_POLL_SECONDS,
    stop_event: Event | None = None,
    session_factory: SessionFactory | None = None,
    email_sender: EmailSender | None = None,
) -> None:
    if poll_seconds < 1:
        raise ValueError("poll_seconds phải lớn hơn hoặc bằng 1.")

    registered_jobs = tuple(jobs) if jobs is not None else build_default_jobs()
    shutdown_event = stop_event or Event()
    last_runs: dict[str, float] = {}

    logger.info(
        "Khởi động worker định kỳ với %d tác vụ (chu kỳ kiểm tra %ds).",
        len(registered_jobs),
        poll_seconds,
    )
    while not shutdown_event.is_set():
        run_due_jobs(
            registered_jobs,
            last_runs=last_runs,
            session_factory=session_factory,
            email_sender=email_sender,
        )
        if shutdown_event.wait(poll_seconds):
            break
    logger.info("Worker định kỳ đã dừng.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Worker tác vụ định kỳ cho nền tảng Gia Sư Kết Nối (D15)."
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Chạy toàn bộ tác vụ định kỳ một lượt rồi thoát.",
    )
    parser.add_argument(
        "--poll-seconds",
        type=_positive_int,
        default=DEFAULT_POLL_SECONDS,
        help="Khoảng nghỉ giữa các lần kiểm tra lịch chạy (tính bằng giây, mặc định 60 giây).",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    jobs = build_default_jobs()
    if args.once:
        results = run_due_jobs(jobs, last_runs={}, force=True)
        return 0 if all(item.succeeded for item in results) else 1

    stop_event = Event()

    def handle_signal(signum: int, frame: object) -> None:
        del signum, frame
        stop_event.set()

    signal.signal(signal.SIGINT, handle_signal)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, handle_signal)

    run_worker_loop(jobs=jobs, poll_seconds=args.poll_seconds, stop_event=stop_event)
    return 0
