from apscheduler.schedulers.background import BackgroundScheduler

from app.core.config import IST_TZ, settings
from app.core.logging import get_logger
from app.database.session import SessionLocal
from app.devices.command_service import sweep_timed_out_commands

logger = get_logger("scheduler")

_scheduler: BackgroundScheduler | None = None


def _timeout_sweep_job() -> None:
    db = SessionLocal()
    try:
        sweep_timed_out_commands(db)
    except Exception as exc:
        logger.warning("Command timeout sweep failed: %s", exc)
    finally:
        db.close()


def start_scheduler() -> None:
    global _scheduler
    if not settings.ENABLE_BACKGROUND_SCHEDULER or _scheduler is not None:
        return
    sched = BackgroundScheduler(timezone=IST_TZ)
    sched.add_job(_timeout_sweep_job, "interval", seconds=10, id="command_timeout_sweep", replace_existing=True)
    sched.start()
    _scheduler = sched
    logger.info("Background APScheduler started (timezone=%s).", settings.TIMEZONE)


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("Background APScheduler stopped.")
