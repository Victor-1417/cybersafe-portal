import mimetypes

# Windows reads file types from its registry, where .js is often "text/plain".
# The browser then refuses to run the scripts (menu, quiz), so set them here.
for _type, _ext in (("text/javascript", ".js"), ("text/css", ".css"),
                    ("image/svg+xml", ".svg"), ("video/mp4", ".mp4")):
    mimetypes.add_type(_type, _ext)

from flask import Flask, render_template, url_for
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect

from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    if app.config.get("TRUST_PROXY"):
        # Render sits in front of the app: take the visitor's address and https from its headers
        from werkzeug.middleware.proxy_fix import ProxyFix
        n = app.config["TRUST_PROXY"]
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=n, x_proto=n)

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to continue."
    login_manager.login_message_category = "info"

    from .models import User

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    from .auth import bp as auth_bp
    from .main import bp as main_bp
    from .learning import bp as learning_bp
    from .quiz import bp as quiz_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(learning_bp, url_prefix="/learn")
    app.register_blueprint(quiz_bp, url_prefix="/quiz")

    from .topics import bp as topics_bp
    from .intelligence.routes import bp as recommend_bp
    from .simulation import bp as simulation_bp
    from .certificates import bp as certs_bp
    from .renewal import bp as renewal_bp
    from .admin import bp as admin_bp

    app.register_blueprint(topics_bp, url_prefix="/topics")
    app.register_blueprint(recommend_bp, url_prefix="/recommendations")
    app.register_blueprint(simulation_bp, url_prefix="/simulation")
    app.register_blueprint(certs_bp)
    app.register_blueprint(renewal_bp, url_prefix="/renewal")
    app.register_blueprint(admin_bp, url_prefix="/admin")

    @app.context_processor
    def nav_helpers():
        def nav_journey():
            """Which sidebar stages are open, keyed by journey step."""
            from flask_login import current_user
            from .journey import journey
            if not current_user.is_authenticated:
                return {}
            return {s["key"]: s for s in journey(current_user.id)}
        def media_url(path):
            if path and path.startswith("uploads/"):
                return url_for("main.upload", name=path[len("uploads/"):])
            return url_for("static", filename=path)
        return {"nav_journey": nav_journey, "media_url": media_url}

    @app.errorhandler(404)
    def not_found(e):
        return render_template("errors/error.html", code=404,
                               title="Page not found",
                               message="That page doesn't exist or has moved."), 404

    @app.errorhandler(403)
    def forbidden(e):
        return render_template("errors/error.html", code=403, title="Not allowed",
                               message="You don't have access to this page."), 403

    @app.errorhandler(413)
    def too_large(e):
        return render_template("errors/error.html", code=413, title="File too large",
                               message="Uploads can be at most 200 MB."), 413

    @app.errorhandler(500)
    def server_error(e):
        db.session.rollback()
        return render_template("errors/error.html", code=500,
                               title="Something went wrong",
                               message="Please try again in a moment."), 500

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        return resp

    if app.config.get("AUTO_UPDATE_CONTENT") and not app.testing:
        _update_content(app)

    @app.cli.command("seed")
    def seed_command():
        """Create tables and load lessons and questions."""
        from .seed import seed_all
        print(seed_all())

    @app.cli.command("check-renewals")
    def check_renewals_command():
        """Send due certificate renewal reminders (same job the scheduler runs daily)."""
        from .reminders import run
        print(run())

    @app.cli.command("train-model")
    def train_model_command():
        """Generate the synthetic dataset if needed and retrain the Decision Tree."""
        from ml.train_model import train
        info = train()
        print(f"Accuracy {info['accuracy']:.1%}; importance {info['importance']}")

    return app


def _update_content(app):
    """Bring the database up to date with the code: new columns/tables and the latest content
    from data/ and the video manifest. Only content rows are inserted or updated; users,
    progress, attempts and certificates are left exactly as they are."""
    from .seed import seed_all
    with app.app_context():
        try:
            app.logger.info(seed_all())
            _promote_admins(app)
        except Exception:  # a content problem must not stop the site from starting
            db.session.rollback()
            app.logger.exception("Content update on start-up failed")


def _promote_admins(app):
    """Give the admin role to the accounts listed in ADMIN_EMAIL (comma-separated) once they
    have signed up and verified their email. No default password ever exists on a live site."""
    from .models import User
    emails = [e.strip().lower() for e in app.config.get("ADMIN_EMAIL", "").split(",") if e.strip()]
    for e in emails:
        u = User.query.filter_by(email=e).first()
        if u and u.email_verified and u.role != "admin":
            u.role = "admin"
            app.logger.info("Admin role given to %s", e)
    db.session.commit()
