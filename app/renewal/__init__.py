from flask import Blueprint

bp = Blueprint("renewal", __name__)

from . import routes  # noqa: E402,F401
