from urllib.parse import urljoin, urlparse

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.auth import bp
from app.auth.forms import LoginForm, ProfileForm, RegistrationForm
from app.models import StudentProfile, User
from extensions import db


def _is_safe_redirect_target(target):
    if not target:
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return test_url.scheme in {"http", "https"} and ref_url.netloc == test_url.netloc


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("student.dashboard"))

    form = RegistrationForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        if db.session.scalar(db.select(User).where(User.email == email)):
            form.email.errors.append("An account with this email already exists.")
        else:
            user = User(email=email, role="student")
            user.set_password(form.password.data)
            user.profile = StudentProfile(full_name=form.full_name.data.strip())
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash("Your account is ready. Complete your profile to get started.", "success")
            return redirect(url_for("student.dashboard"))

    return render_template("auth/register.html", form=form)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("student.dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = db.session.scalar(db.select(User).where(User.email == email))
        if user is not None and user.check_password(form.password.data):
            login_user(user)
            flash("Welcome back.", "success")
            next_page = request.args.get("next")
            if _is_safe_redirect_target(next_page):
                return redirect(next_page)
            return redirect(url_for("student.dashboard"))
        flash("Invalid email or password.", "error")

    return render_template("auth/login.html", form=form)


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("auth.login"))


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    form = ProfileForm(obj=current_user.profile)
    if form.validate_on_submit():
        if form.experience_level.data not in {"beginner", "intermediate", "advanced"}:
            form.experience_level.errors.append("Choose beginner, intermediate, or advanced.")
        else:
            form.populate_obj(current_user.profile)
            current_user.profile.full_name = form.full_name.data.strip()
            db.session.commit()
            flash("Your profile has been updated.", "success")
            return redirect(url_for("auth.profile"))
    return render_template("auth/profile.html", form=form)


def admin_required(view):
    from functools import wraps

    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if current_user.role != "admin":
            flash("Administrator access is required.", "error")
            return redirect(url_for("student.dashboard"))
        return view(*args, **kwargs)

    return wrapped
