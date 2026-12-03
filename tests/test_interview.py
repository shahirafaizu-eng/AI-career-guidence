import pytest

from app import create_app
from app.models import Career, InterviewSession
from extensions import db


@pytest.fixture()
def app():
    app = create_app(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
            "SECRET_KEY": "test-secret",
        }
    )
    with app.app_context():
        db.create_all()
        db.session.add(Career(title="Backend Developer", category="Engineering", summary="Build APIs."))
        db.session.commit()

    yield app

    with app.app_context():
        db.session.remove()
        db.drop_all()


def register(client, email):
    client.post(
        "/auth/register",
        data={
            "full_name": "Student",
            "email": email,
            "password": "a-long-test-password",
            "confirm_password": "a-long-test-password",
        },
    )


def questions():
    return [
        {
            "category": "technical",
            "question": f"How would you approach backend problem {i}?",
            "sample_answer": "I would clarify requirements and validate the result.",
            "explanation": "Shows a structured approach.",
        }
        for i in range(5)
    ]


def test_interview_session_answers_and_feedback_are_saved(app, monkeypatch):
    from app.interview import routes

    monkeypatch.setattr(routes, "generate_interview_questions", lambda title: {"questions": questions()})
    monkeypatch.setattr(
        routes,
        "evaluate_interview_answer",
        lambda question, answer: {
            "strengths": ["Clear reasoning"],
            "improvements": ["Give a concrete example"],
            "example_reframe": "Describe a real example you can support.",
        },
    )
    client = app.test_client()
    register(client, "first@example.com")
    with app.app_context():
        career_id = db.session.scalar(db.select(Career.id))
    response = client.post("/interviews/", data={"career_id": career_id})
    assert response.status_code == 302
    path = response.headers["Location"]
    assert b"View sample answer" in client.get(path).data
    response = client.post(path + "/answers/0", data={"answer": "I would clarify the problem first."})
    assert response.status_code == 302
    assert b"Clear reasoning" in client.get(path).data

    other = app.test_client()
    register(other, "second@example.com")
    assert other.get(path).status_code == 404

    with app.app_context():
        session = db.session.scalar(db.select(InterviewSession))
        assert session.answers_data[0] == "I would clarify the problem first."
        assert session.feedback_data[0]["strengths"] == ["Clear reasoning"]
        assert session.completed_at is None


def test_interview_handles_missing_key_without_creating_session(app, monkeypatch):
    from app.interview import routes
    from app.services.ai import AIServiceError

    def unavailable(title):
        raise AIServiceError("Interview preparation is unavailable.")

    monkeypatch.setattr(routes, "generate_interview_questions", unavailable)
    client = app.test_client()
    register(client, "student@example.com")
    with app.app_context():
        career_id = db.session.scalar(db.select(Career.id))
    response = client.post("/interviews/", data={"career_id": career_id})
    assert response.status_code == 503
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(InterviewSession)) == 0
