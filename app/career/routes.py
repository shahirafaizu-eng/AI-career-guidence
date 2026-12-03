from flask import redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.career import bp
from app.models import Career, FavoriteCareer, StudentSkill
from app.services.skill_gap import analyze_skill_gap
from extensions import db


@bp.get("/", strict_slashes=False)
def index():
    query = request.args.get("q", "").strip()[:100]
    category = request.args.get("category", "").strip()[:100]
    statement = db.select(Career).order_by(Career.title)
    if query:
        statement = statement.where(
            db.or_(Career.title.ilike(f"%{query}%"), Career.summary.ilike(f"%{query}%"))
        )
    if category:
        statement = statement.where(Career.category == category)
    careers = db.session.scalars(statement).all()
    categories = db.session.scalars(db.select(Career.category).distinct().order_by(Career.category)).all()
    favorites = set()
    if current_user.is_authenticated:
        favorites = set(
            db.session.scalars(
                db.select(FavoriteCareer.career_id).where(FavoriteCareer.user_id == current_user.id)
            ).all()
        )
    return render_template(
        "career/index.html",
        careers=careers,
        categories=categories,
        selected_category=category,
        query=query,
        favorites=favorites,
    )


@bp.get("/<int:career_id>")
def detail(career_id):
    career = db.get_or_404(Career, career_id)
    is_favorite = False
    skill_gap = None
    if current_user.is_authenticated:
        is_favorite = db.session.get(FavoriteCareer, (current_user.id, career.id)) is not None
        student_levels = {
            row.skill.name: row.proficiency
            for row in db.session.scalars(
                db.select(StudentSkill).where(StudentSkill.user_id == current_user.id)
            ).all()
        }
        skill_gap = analyze_skill_gap(career.skills, student_levels)
    return render_template(
        "career/detail.html",
        career=career,
        is_favorite=is_favorite,
        skill_gap=skill_gap,
    )


@bp.post("/<int:career_id>/favorite")
@login_required
def toggle_favorite(career_id):
    career = db.get_or_404(Career, career_id)
    favorite = db.session.get(FavoriteCareer, (current_user.id, career.id))
    if favorite is None:
        db.session.add(FavoriteCareer(user_id=current_user.id, career_id=career.id))
    else:
        db.session.delete(favorite)
    db.session.commit()
    return redirect(url_for("career.detail", career_id=career.id))
