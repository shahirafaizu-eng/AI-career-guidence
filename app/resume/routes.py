from flask import abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.models import Career, ResumeReview
from app.resume import bp
from app.resume.extract import ResumeFileError, extract_resume_text
from app.services.ai import AIServiceError, analyze_resume_text
from extensions import db, limiter


def _page(careers, reviews):
    return render_template("resume/index.html", careers=careers, reviews=reviews)


@bp.route("/", methods=["GET", "POST"])
@login_required
@limiter.limit("5 per minute", methods=["POST"])
def index():
    careers = db.session.scalars(db.select(Career).order_by(Career.title)).all()
    reviews = db.session.scalars(
        db.select(ResumeReview)
        .where(ResumeReview.user_id == current_user.id)
        .order_by(ResumeReview.created_at.desc())
        .limit(10)
    ).all()
    if request.method == "GET":
        return _page(careers, reviews)

    career_id = request.form.get("career_id", type=int)
    career = db.session.get(Career, career_id) if career_id else None
    upload = request.files.get("resume")
    if career is None or upload is None:
        flash("Choose a target career and resume file.", "error")
        return _page(careers, reviews), 400
    try:
        max_resume_size = current_app.config["MAX_RESUME_SIZE"]
        content = upload.stream.read(max_resume_size + 1)
        resume_text = extract_resume_text(
            upload.filename or "",
            content,
            max_resume_size,
        )
    except ResumeFileError as error:
        flash(str(error), "error")
        return _page(careers, reviews), 400

    try:
        result = analyze_resume_text(resume_text, career.title)
    except AIServiceError as error:
        flash(str(error), "error")
        return _page(careers, reviews), 503

    review = ResumeReview(user_id=current_user.id, career_id=career.id, result_data=result)
    db.session.add(review)
    db.session.commit()
    flash("Resume review completed. The uploaded file was not retained.", "success")
    return redirect(url_for("resume.detail", review_id=review.id))


@bp.get("/reviews/<int:review_id>")
@login_required
def detail(review_id):
    review = db.session.scalar(
        db.select(ResumeReview).where(
            ResumeReview.id == review_id,
            ResumeReview.user_id == current_user.id,
        )
    )
    if review is None:
        abort(404)
    return render_template("resume/detail.html", review=review)
