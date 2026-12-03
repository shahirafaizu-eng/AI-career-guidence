from datetime import datetime, timezone

from flask import abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from app.models import Career, Roadmap, RoadmapStep, StudentSkill
from app.roadmap import bp
from app.services.roadmap import create_roadmap_steps
from extensions import db


@bp.post("/from-career/<int:career_id>")
@login_required
def create_from_career(career_id):
    career = db.get_or_404(Career, career_id)
    student_levels = {
        row.skill.name: row.proficiency
        for row in db.session.scalars(
            db.select(StudentSkill).where(StudentSkill.user_id == current_user.id)
        ).all()
    }
    roadmap = Roadmap(
        user_id=current_user.id,
        career_id=career.id,
        title=f"Learning roadmap: {career.title}",
    )
    db.session.add(roadmap)
    db.session.flush()
    for position, item in enumerate(create_roadmap_steps(career, student_levels), start=1):
        db.session.add(RoadmapStep(roadmap_id=roadmap.id, position=position, **item))
    db.session.commit()
    flash("Your learning roadmap is ready.", "success")
    return redirect(url_for("roadmap.detail", roadmap_id=roadmap.id))


@bp.get("/<int:roadmap_id>")
@login_required
def detail(roadmap_id):
    roadmap = db.session.scalar(
        db.select(Roadmap).where(Roadmap.id == roadmap_id, Roadmap.user_id == current_user.id)
    )
    if roadmap is None:
        abort(404)
    completed_count = sum(step.completed for step in roadmap.steps)
    progress = round(completed_count * 100 / len(roadmap.steps)) if roadmap.steps else 0
    return render_template("roadmap/detail.html", roadmap=roadmap, progress=progress)


@bp.post("/<int:roadmap_id>/steps/<int:step_id>/toggle")
@login_required
def toggle_step(roadmap_id, step_id):
    step = db.session.scalar(
        db.select(RoadmapStep)
        .join(Roadmap)
        .where(
            RoadmapStep.id == step_id,
            RoadmapStep.roadmap_id == roadmap_id,
            Roadmap.user_id == current_user.id,
        )
    )
    if step is None:
        abort(404)
    step.completed = not step.completed
    step.completed_at = datetime.now(timezone.utc) if step.completed else None
    db.session.commit()
    return redirect(url_for("roadmap.detail", roadmap_id=roadmap_id))
