import os

from app import create_app
from app.scheduler import start as start_scheduler

app = create_app()

if __name__ == "__main__":
    # Daily renewal-reminder job (skipped in the reloader's parent process)
    app.debug = True
    start_scheduler(app)
    # Port 5000 is used by AirPlay on macOS, so default to 5001
    app.run(debug=True, port=int(os.environ.get("PORT", 5001)))
