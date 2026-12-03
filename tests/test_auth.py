import pytest

from app import create_app
from app.models import User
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


def test_registration_hashes_password_and_creates_profile(app):
    response = app.test_client().post(
        "/auth/register",
        data={
            "full_name": "Alex Student",
            "email": "ALEX@example.com",
            "password": "a-long-test-password",
            "confirm_password": "a-long-test-password",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.email == "alex@example.com"))
        assert user is not None
        assert user.password_hash != "a-long-test-password"
        assert user.check_password("a-long-test-password")
        assert user.profile.full_name == "Alex Student"


def test_login_and_logout(app):
    client = app.test_client()
    client.post(
        "/auth/register",
        data={
            "full_name": "Alex Student",
            "email": "alex@example.com",
            "password": "a-long-test-password",
            "confirm_password": "a-long-test-password",
        },
    )
    client.post("/auth/logout")

    response = client.post(
        "/auth/login",
        data={"email": "alex@example.com", "password": "a-long-test-password"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert b"Welcome back." in response.data
    response = client.post("/auth/logout", follow_redirects=True)
    assert b"You have been signed out." in response.data


def test_profile_requires_login_and_can_be_updated(app):
    client = app.test_client()
    assert client.get("/auth/profile").status_code == 302

    client.post(
        "/auth/register",
        data={
            "full_name": "Alex Student",
            "email": "alex@example.com",
            "password": "a-long-test-password",
            "confirm_password": "a-long-test-password",
        },
    )
    response = client.post(
        "/auth/profile",
        data={
            "full_name": "Alex Updated",
            "education": "Computer Science",
            "interests": "Data and software",
            "experience_level": "beginner",
            "career_goals": "Become a data analyst",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.email == "alex@example.com"))
        assert user.profile.full_name == "Alex Updated"
        assert user.profile.education == "Computer Science"
