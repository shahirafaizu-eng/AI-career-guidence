from flask import abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from app.career import bp
from app.career.forms import AssessmentForm
from app.models import Assessment, Career, CareerRecommendation
from app.services.ai import AIServiceError, generate_career_assessment
from extensions import db, limiter


@bp.route("/assessment", methods=["GET", "POST"])
@login_required
@limiter.limit("10 per minute", methods=["POST"])
def assessment():
    form = AssessmentForm()
    if form.validate_on_submit():
        answers = {
            "education": form.education.data.strip(),
            "interests": form.interests.data.strip(),
            "skills": form.skills.data.strip(),
            "experience_level": form.experience_level.data,
            "career_goals": form.career_goals.data.strip(),
        }
        if len(answers["interests"]) < 10 or len(answers["career_goals"]) < 10:
            flash("Please provide a little more detail so the assessment can be useful.", "error")
            return render_template("career/assessment.html", form=form)
        try:
            result = generate_career_assessment(answers)
        except AIServiceError as error:
            flash(str(error), "error")
            return render_template("career/assessment.html", form=form), 503

        assessment_record = Assessment(user_id=current_user.id, input_data=answers, result_data=result)
        db.session.add(assessment_record)
        db.session.flush()
        for item in result["recommendations"]:
            career = db.session.scalar(db.select(Career).where(Career.title.ilike(item["career_title"])))
            db.session.add(
                CareerRecommendation(
                    assessment_id=assessment_record.id,
                    career_id=career.id if career else None,
                    career_title=item["career_title"],
                    rationale=item["why"],
                    strengths=item["strengths"],
                    missing_skills=item["missing_skills"],
                    next_steps=item["next_steps"],
                )
            )
        db.session.commit()
        return redirect(url_for("career.assessment_detail", assessment_id=assessment_record.id))

    return render_template("career/assessment.html", form=form)


@bp.get("/assessments")
@login_required
def assessment_history():
    assessments = db.session.scalars(
        db.select(Assessment)
        .where(Assessment.user_id == current_user.id)
        .order_by(Assessment.created_at.desc())
    ).all()
    return render_template("career/assessment_history.html", assessments=assessments)


@bp.get("/assessments/<int:assessment_id>")
@login_required
def assessment_detail(assessment_id):
    assessment_record = db.session.scalar(
        db.select(Assessment).where(
            Assessment.id == assessment_id,
            Assessment.user_id == current_user.id,
        )
    )
    if assessment_record is None:
        abort(404)
    return render_template("career/assessment_detail.html", assessment=assessment_record)
