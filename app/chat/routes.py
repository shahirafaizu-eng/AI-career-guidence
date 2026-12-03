from datetime import datetime, timezone

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.chat import bp
from app.models import ChatMessage, ChatSession
from app.services.ai import AIServiceError, generate_chat_reply
from extensions import db, limiter


def _profile_context():
    profile = current_user.profile
    if profile is None:
        return {}
    return {
        "education": profile.education,
        "interests": profile.interests,
        "experience_level": profile.experience_level,
        "career_goals": profile.career_goals,
    }


def _owned_session(session_id):
    chat_session = db.session.scalar(
        db.select(ChatSession).where(
            ChatSession.id == session_id,
            ChatSession.user_id == current_user.id,
        )
    )
    if chat_session is None:
        abort(404)
    return chat_session


@bp.get("/")
@login_required
def index():
    sessions = db.session.scalars(
        db.select(ChatSession)
        .where(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.updated_at.desc())
    ).all()
    return render_template("chat/index.html", sessions=sessions, chat_session=None)


@bp.post("/")
@login_required
@limiter.limit("10 per minute")
def start_chat():
    message = request.form.get("message", "").strip()
    if not message or len(message) > 4000:
        flash("Enter a message of 1 to 4,000 characters.", "error")
        return redirect(url_for("chat.index"))
    chat_session = ChatSession(user_id=current_user.id, title=message[:120])
    db.session.add(chat_session)
    db.session.flush()
    return _respond(chat_session, message)


@bp.route("/<int:session_id>", methods=["GET", "POST"])
@login_required
@limiter.limit("10 per minute", methods=["POST"])
def detail(session_id):
    chat_session = _owned_session(session_id)
    if request.method == "POST":
        message = request.form.get("message", "").strip()
        if not message or len(message) > 4000:
            flash("Enter a message of 1 to 4,000 characters.", "error")
            return render_template(
                "chat/index.html",
                sessions=[chat_session],
                chat_session=chat_session,
            )
        return _respond(chat_session, message)
    sessions = db.session.scalars(
        db.select(ChatSession)
        .where(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.updated_at.desc())
    ).all()
    return render_template(
        "chat/index.html",
        sessions=sessions,
        chat_session=chat_session,
    )


def _respond(chat_session, message):
    session_id = chat_session.id
    conversation = [
        {"role": item.role, "content": item.content}
        for item in reversed(
            db.session.scalars(
                db.select(ChatMessage)
                .where(ChatMessage.session_id == session_id)
                .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
                .limit(10)
            ).all()
        )
    ]
    is_new = not conversation
    conversation.append({"role": "user", "content": message})
    try:
        reply = generate_chat_reply(_profile_context(), conversation)
    except AIServiceError as error:
        db.session.rollback()
        flash(str(error), "error")
        if is_new:
            sessions = db.session.scalars(
                db.select(ChatSession)
                .where(ChatSession.user_id == current_user.id)
                .order_by(ChatSession.updated_at.desc())
            ).all()
            return render_template(
                "chat/index.html",
                sessions=sessions,
                chat_session=None,
            ), 503
        chat_session = _owned_session(session_id)
        return render_template(
            "chat/index.html",
            sessions=[chat_session],
            chat_session=chat_session,
        ), 503

    if is_new:
        chat_session.title = message[:120]
    chat_session.updated_at = datetime.now(timezone.utc)
    db.session.add_all(
        [
            ChatMessage(chat_session=chat_session, role="user", content=message),
            ChatMessage(chat_session=chat_session, role="assistant", content=reply),
        ]
    )
    db.session.commit()
    return redirect(url_for("chat.detail", session_id=chat_session.id))
