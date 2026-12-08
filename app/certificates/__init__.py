from flask import Blueprint

bp = Blueprint("certs", __name__)

from . import routes  # noqa: E402,F401
