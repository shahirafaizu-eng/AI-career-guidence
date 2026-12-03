from urllib.parse import urlparse

from flask import abort, flash, redirect, render_template, request, url_for

from app.admin import bp
from app.auth.routes import admin_required
from app.models import (
    Assessment,
    Career,
    CareerSkill,
    ChatSession,
    InterviewSession,
    LearningResource,
    ResumeReview,
    Roadmap,
    Skill,
    StudentSkill,
    User,
)
from extensions import db


@bp.get("/")
@admin_required
def dashboard():
    statistics = {
        "users": db.session.scalar(db.select(db.func.count()).select_from(User)),
        "careers": db.session.scalar(db.select(db.func.count()).select_from(Career)),
        "assessments": db.session.scalar(db.select(db.func.count()).select_from(Assessment)),
        "roadmaps": db.session.scalar(db.select(db.func.count()).select_from(Roadmap)),
        "chats": db.session.scalar(db.select(db.func.count()).select_from(ChatSession)),
        "resume_reviews": db.session.scalar(db.select(db.func.count()).select_from(ResumeReview)),
        "interviews": db.session.scalar(db.select(db.func.count()).select_from(InterviewSession)),
    }
    careers = db.session.scalars(db.select(Career).order_by(Career.title)).all()
    skills = db.session.scalars(db.select(Skill).order_by(Skill.name)).all()
    resources = db.session.scalars(db.select(LearningResource).order_by(LearningResource.title)).all()
    return render_template(
        "admin/dashboard.html",
        statistics=statistics,
        careers=careers,
        skills=skills,
        resources=resources,
    )


@bp.post("/careers")
@admin_required
def create_career():
    title = request.form.get("title", "").strip()
    category = request.form.get("category", "").strip()
    summary = request.form.get("summary", "").strip()
    skills_input = request.form.get("skills", "").strip()
    if not 2 <= len(title) <= 140 or not 2 <= len(category) <= 100 or not 10 <= len(summary) <= 1000:
        flash("Provide a title, category, and summary within the indicated lengths.", "error")
        return redirect(url_for("admin.dashboard"))
    if len(skills_input) > 1000:
        flash("The required-skills list is too long.", "error")
        return redirect(url_for("admin.dashboard"))
    if db.session.scalar(db.select(Career).where(Career.title.ilike(title))):
        flash("A career with this title already exists.", "error")
        return redirect(url_for("admin.dashboard"))

    career = Career(title=title, category=category, summary=summary)
    db.session.add(career)
    db.session.flush()
    seen = set()
    for skill_name in skills_input.split(","):
        skill_name = skill_name.strip()[:100]
        normalized = skill_name.casefold()
        if not skill_name or normalized in seen:
            continue
        seen.add(normalized)
        skill = db.session.scalar(db.select(Skill).where(db.func.lower(Skill.name) == normalized))
        if skill is None:
            skill = Skill(name=skill_name)
            db.session.add(skill)
            db.session.flush()
        db.session.add(CareerSkill(career_id=career.id, skill_id=skill.id))
    db.session.commit()
    flash("Career and skill requirements added.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.post("/careers/<int:career_id>")
@admin_required
def update_career(career_id):
    career = db.get_or_404(Career, career_id)
    title = request.form.get("title", "").strip()
    category = request.form.get("category", "").strip()
    summary = request.form.get("summary", "").strip()
    skills_input = request.form.get("skills", "").strip()
    if (
        not 2 <= len(title) <= 140
        or not 2 <= len(category) <= 100
        or not 10 <= len(summary) <= 1000
        or len(skills_input) > 1000
    ):
        flash("Provide a title, category, summary, and skills within the indicated lengths.", "error")
        return redirect(url_for("admin.dashboard"))
    duplicate = db.session.scalar(
        db.select(Career).where(db.func.lower(Career.title) == title.casefold(), Career.id != career.id)
    )
    if duplicate:
        flash("A career with this title already exists.", "error")
        return redirect(url_for("admin.dashboard"))

    career.title = title
    career.category = category
    career.summary = summary
    career.skills.clear()
    seen = set()
    for skill_name in skills_input.split(","):
        skill_name = skill_name.strip()[:100]
        normalized = skill_name.casefold()
        if not skill_name or normalized in seen:
            continue
        seen.add(normalized)
        skill = db.session.scalar(db.select(Skill).where(db.func.lower(Skill.name) == normalized))
        if skill is None:
            skill = Skill(name=skill_name)
            db.session.add(skill)
            db.session.flush()
        career.skills.append(CareerSkill(skill=skill))
    db.session.commit()
    flash("Career details and skill requirements updated.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.post("/careers/<int:career_id>/delete")
@admin_required
def delete_career(career_id):
    career = db.get_or_404(Career, career_id)
    db.session.delete(career)
    db.session.commit()
    flash("Career removed. Existing assessment recommendations are retained.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.post("/resources")
@admin_required
def create_resource():
    title = request.form.get("title", "").strip()
    url = request.form.get("url", "").strip()
    category = request.form.get("category", "").strip()
    description = request.form.get("description", "").strip()
    parsed_url = urlparse(url)
    if (
        not 2 <= len(title) <= 180
        or not 2 <= len(category) <= 100
        or len(description) > 1000
        or len(url) > 2048
        or parsed_url.scheme != "https"
        or not parsed_url.netloc
        or parsed_url.username
        or parsed_url.password
    ):
        flash("Provide a title, category, and valid HTTPS learning resource URL.", "error")
        return redirect(url_for("admin.dashboard"))
    skill_id = request.form.get("skill_id", type=int)
    skill = db.session.get(Skill, skill_id) if skill_id else None
    if skill_id and skill is None:
        flash("Choose a skill from the catalog.", "error")
        return redirect(url_for("admin.dashboard"))
    db.session.add(
        LearningResource(
            title=title,
            url=url,
            category=category,
            description=description,
            skill=skill,
        )
    )
    db.session.commit()
    flash("Learning resource added.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.post("/resources/<int:resource_id>/delete")
@admin_required
def delete_resource(resource_id):
    resource = db.get_or_404(LearningResource, resource_id)
    db.session.delete(resource)
    db.session.commit()
    flash("Learning resource removed.", "success")
    return redirect(url_for("admin.dashboard"))
