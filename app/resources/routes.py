from flask import render_template, request

from app.models import LearningResource
from app.resources import bp
from extensions import db


@bp.get("/")
def index():
    query = request.args.get("q", "").strip()[:100]
    statement = db.select(LearningResource).order_by(LearningResource.category, LearningResource.title)
    if query:
        statement = statement.where(
            db.or_(
                LearningResource.title.ilike(f"%{query}%"),
                LearningResource.description.ilike(f"%{query}%"),
                LearningResource.category.ilike(f"%{query}%"),
            )
        )
    resources = db.session.scalars(statement).all()
    return render_template("resources/index.html", resources=resources, query=query)
