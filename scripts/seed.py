"""Create the database tables and load all content (lessons, questions, scenarios, videos).

Usage:  python scripts/seed.py                    (add/update content)
        python scripts/seed.py --demo             (also create a demo learner account)
        python scripts/seed.py --admin            (also create an admin account)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app, db  # noqa: E402
from app.models import User  # noqa: E402
from app.seed import seed_all  # noqa: E402

ACCOUNTS = {
    "--demo": ("Demo Learner", "demo@example.com", "Demo@1234", "user"),
    "--admin": ("Portal Admin", "admin@example.com", "Admin@1234", "admin"),
}

app = create_app()
with app.app_context():
    print(seed_all())
    for flag, (name, email, password, role) in ACCOUNTS.items():
        if flag not in sys.argv:
            continue
        if User.query.filter_by(email=email).first():
            print(f"Account already exists: {email}")
            continue
        u = User(name=name, email=email, role=role, email_verified=True)
        u.set_password(password)
        db.session.add(u)
        db.session.commit()
        print(f"{role.capitalize()} account created: {email} / {password}")
