from flask import Blueprint

bp = Blueprint("roadmap", __name__, url_prefix="/roadmaps")

from app.roadmap import routes
