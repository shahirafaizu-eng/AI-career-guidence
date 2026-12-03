from flask import Blueprint

bp = Blueprint("interview", __name__, url_prefix="/interviews")

from app.interview import routes
