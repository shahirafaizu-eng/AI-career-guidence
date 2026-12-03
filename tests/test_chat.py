import pytest

from app import create_app
from app.models import ChatMessage, ChatSession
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

    yield app

    with app.app_context():
        db.session.remove()
        db.drop_all()


def register(client, email, education):
    client.post(
        "/auth/register",
        data={
            "full_name": "Student",
            "email": email,
            "password": "a-long-test-password",
            "confirm_password": "a-long-test-password",
        },
    )
    client.post(
        "/auth/profile",
        data={
            "full_name": "Student",
            "education": education,
            "interests": "Learning about technology",
            "experience_level": "beginner",
            "career_goals": "Explore potential careers",
        },
    )


def test_chat_saves_messages_and_uses_only_the_students_context(app, monkeypatch):
    from app.chat import routes

    captured = {}

    def mock_reply(profile_context, conversation):
        captured["profile"] = profile_context
        captured["conversation"] = conversation
        return "Start with a small, verifiable learning project."

    monkeypatch.setattr(routes, "generate_chat_reply", mock_reply)
    client = app.test_client()
    register(client, "first@example.com", "Computer Science")
    response = client.post("/chat/", data={"message": "How do I start in data?"})
    assert response.status_code == 302
    chat_path = response.headers["Location"]
    assert b"verifiable learning project" in client.get(chat_path).data
    assert captured["profile"]["education"] == "Computer Science"
    assert captured["conversation"] == [{"role": "user", "content": "How do I start in data?"}]
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(ChatSession)) == 1
        assert db.session.scalar(db.select(db.func.count()).select_from(ChatMessage)) == 2
    other = app.test_client()
    register(other, "second@example.com", "Physics")
    assert other.get(chat_path).status_code == 404


def test_chat_data_is_private_and_missing_key_is_reported(app, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    client = app.test_client()
    register(client, "first@example.com", "Mathematics")
    response = client.post("/chat/", data={"message": "What should I learn first?"})
    assert response.status_code == 503
    assert b"OPENAI_API_KEY" in response.data
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(ChatSession)) == 0

def test_chat_message_limit(app):
    client = app.test_client()
    register(client, "student@example.com", "Biology")
    response = client.post("/chat/", data={"message": "x" * 4001})
    assert response.status_code == 302
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(ChatSession)) == 0
