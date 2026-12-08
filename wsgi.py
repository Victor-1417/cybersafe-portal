"""Production entry point, e.g.  gunicorn wsgi:app --workers 1 --threads 4

Use ONE worker: the daily reminder scheduler and the start-up content update run once per
process. Threads handle concurrent visitors."""
from app import create_app
from app.scheduler import start as start_scheduler

app = create_app()
start_scheduler(app)
