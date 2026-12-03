from flask import Blueprint

bp = Blueprint("career", __name__, url_prefix="/careers")

from app.career import assessment_routes, routes
