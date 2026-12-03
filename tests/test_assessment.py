import pytest

from app import create_app
from app.models import Assessment, Career, User
from app.services.ai import AIServiceError, _validate_assessment_result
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
        db.session.add(Career(title="Data Analyst", category="Data", summary="Work with data."))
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


def sample_result():
    return {
        "recommendations": [
            {
                "career_title": "Data Analyst",
                "why": "Your interest in data aligns with this path.",
                "strengths": ["Analytical thinking"],
                "missing_skills": ["SQL"],
                "next_steps": ["Build a small analysis project"],
            },
            {
                "career_title": "Backend Developer",
                "why": "Your technical interests support exploring backend work.",
                "strengths": ["Problem solving"],
                "missing_skills": ["REST APIs"],
                "next_steps": ["Build a simple API"],
            },
            {
                "career_title": "UX Designer",
                "why": "Your goals may align with user-centered product work.",
                "strengths": ["Curiosity"],
                "missing_skills": ["User research"],
                "next_steps": ["Interview potential users"],
            },
        ]
    }


def test_assessment_handles_missing_api_key_without_saving(app, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    client = app.test_client()
    register(client, "first@example.com")
    response = client.post(
        "/careers/assessment",
        data={
            "education": "Computer Science",
            "interests": "Data, design, and technology",
            "skills": "Python, communication",
            "experience_level": "beginner",
            "career_goals": "Find meaningful early-career work",
        },
    )
    assert response.status_code == 503
    assert b"OPENAI_API_KEY" in response.data
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(Assessment)) == 0


def test_assessment_saves_three_mocked_results_and_is_private(app, monkeypatch):
    from app.career import assessment_routes

    monkeypatch.setattr(assessment_routes, "generate_career_assessment", lambda answers: sample_result())
    client = app.test_client()
    register(client, "first@example.com")
    response = client.post(
        "/careers/assessment",
        data={
            "education": "Computer Science",
            "interests": "Data, design, and technology",
            "skills": "Python, communication",
            "experience_level": "beginner",
            "career_goals": "Find meaningful early-career work",
        },
    )
    assert response.status_code == 302
    result_path = response.headers["Location"]
    assert b"Data Analyst" in client.get(result_path).data
    assert b"does not guarantee" in client.get(result_path).data

    second_client = app.test_client()
    register(second_client, "second@example.com")
    assert second_client.get(result_path).status_code == 404

    with app.app_context():
        record = db.session.scalar(db.select(Assessment))
        assert len(record.recommendations) == 3
        assert record.recommendations[0].career_id is not None
        assert db.session.scalar(db.select(User).where(User.email == "first@example.com"))


def test_ai_result_validation_requires_three_structured_recommendations():
    with pytest.raises(AIServiceError, match="exactly three"):
        _validate_assessment_result({"recommendations": []})


def test_ai_timeout_is_reported_without_leaking_provider_details(monkeypatch):
    import httpx

    import app.services.ai as ai_service

    class FailingCompletions:
        @staticmethod
        def create(**kwargs):
            from openai import APITimeoutError

            raise APITimeoutError(request=httpx.Request("POST", "https://api.openai.com"))

    class FakeClient:
        def __init__(self, **kwargs):
            self.chat = type("Chat", (), {"completions": FailingCompletions})()

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(ai_service, "OpenAI", FakeClient)
    with pytest.raises(AIServiceError, match="temporarily unavailable"):
        ai_service.generate_career_assessment({"education": "Test"})
