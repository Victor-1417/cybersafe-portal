"""Background scheduler: runs the renewal-reminder check every day at REMINDER_HOUR (in TIMEZONE)
and once shortly after start-up (to catch up if the server was off)."""
import os
from datetime import datetime, timedelta

_scheduler = None


def start(app):
    global _scheduler
    if _scheduler is not None or not app.config.get("SCHEDULER_ENABLED") or app.testing:
        return None
    # With the debug reloader, only the child process (WERKZEUG_RUN_MAIN=true) should schedule.
    if app.debug and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        return None
    from apscheduler.schedulers.background import BackgroundScheduler

    def job():
        with app.app_context():
            from .reminders import run
            result = run()
            app.logger.info("Renewal check: %s", result)
            from .throttle import cleanup
            cleanup()

    from .timeutil import tz
    zone = tz(app.config.get("TIMEZONE"))
    _scheduler = BackgroundScheduler(daemon=True, timezone=zone)
    _scheduler.add_job(job, "cron", hour=app.config.get("REMINDER_HOUR", 8), minute=0,
                       id="renewal_check", replace_existing=True)
    _scheduler.add_job(job, "date", run_date=datetime.now(zone) + timedelta(seconds=5),
                       id="renewal_check_startup")
    _scheduler.start()
    return _scheduler
