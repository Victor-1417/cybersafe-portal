from flask import Blueprint

bp = Blueprint("simulation", __name__)

from . import routes  # noqa: E402,F401
