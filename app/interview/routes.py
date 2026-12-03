from datetime import datetime, timezone

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.interview import bp
from app.models import Career, InterviewSession
from app.services.ai import (
    AIServiceError,
    evaluate_interview_answer,
    generate_interview_questions,
)
from extensions import db, limiter


def _owned_interview(session_id):
    interview = db.session.scalar(
        db.select(InterviewSession).where(
            InterviewSession.id == session_id,
            InterviewSession.user_id == current_user.id,
        )
    )
    if interview is None:
        abort(404)
    return interview


@bp.get("/")
@login_required
def index():
    careers = db.session.scalars(db.select(Career).order_by(Career.title)).all()
    sessions = db.session.scalars(
        db.select(InterviewSession)
        .where(InterviewSession.user_id == current_user.id)
        .order_by(InterviewSession.created_at.desc())
    ).all()
    return render_template("interview/index.html", careers=careers, sessions=sessions)


@bp.post("/")
@login_required
@limiter.limit("5 per minute")
def start():
    career_id = request.form.get("career_id", type=int)
    career = db.session.get(Career, career_id) if career_id else None
    if career is None:
        flash("Choose a career for interview practice.", "error")
        return redirect(url_for("interview.index"))
    try:
        questions = generate_interview_questions(career.title)
    except AIServiceError as error:
        flash(str(error), "error")
        return redirect(url_for("interview.index")), 503
    session = InterviewSession(
        user_id=current_user.id,
        career_id=career.id,
        questions_data=questions["questions"],
        answers_data=[None] * len(questions["questions"]),
        feedback_data=[None] * len(questions["questions"]),
    )
    db.session.add(session)
    db.session.commit()
    return redirect(url_for("interview.detail", session_id=session.id))


@bp.get("/<int:session_id>")
@login_required
def detail(session_id):
    interview = _owned_interview(session_id)
    return render_template("interview/detail.html", interview=interview)


@bp.post("/<int:session_id>/answers/<int:position>")
@login_required
@limiter.limit("10 per minute")
def answer(session_id, position):
    interview = _owned_interview(session_id)
    if position < 0 or position >= len(interview.questions_data):
        abort(404)
    if interview.answers_data[position] is not None:
        flash("An answer has already been submitted for this question.", "error")
        return redirect(url_for("interview.detail", session_id=session_id))

    student_answer = request.form.get("answer", "").strip()
    if not student_answer or len(student_answer) > 4000:
        flash("Enter an answer of 1 to 4,000 characters.", "error")
        return redirect(url_for("interview.detail", session_id=session_id))
    try:
        feedback = evaluate_interview_answer(
            interview.questions_data[position]["question"],
            student_answer,
        )
    except AIServiceError as error:
        flash(str(error), "error")
        return redirect(url_for("interview.detail", session_id=session_id)), 503

    answers = list(interview.answers_data)
    feedback_items = list(interview.feedback_data)
    answers[position] = student_answer
    feedback_items[position] = feedback
    interview.answers_data = answers
    interview.feedback_data = feedback_items
    if all(item is not None for item in answers):
        interview.completed_at = datetime.now(timezone.utc)
    db.session.commit()
    return redirect(url_for("interview.detail", session_id=session_id))
