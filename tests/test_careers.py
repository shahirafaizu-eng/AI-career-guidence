import pytest

from app import create_app
from app.models import Career, CareerSkill, FavoriteCareer, Skill, StudentSkill, User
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
        career = Career(
            title="Data Analyst",
            category="Data",
            summary="Explore datasets and explain findings.",
        )
        skill = Skill(name="SQL", category="Data")
        db.session.add_all([career, skill])
        db.session.flush()
        db.session.add(CareerSkill(career_id=career.id, skill_id=skill.id, required_level=2, priority=1))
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


def test_career_search_and_detail(app):
    client = app.test_client()
    response = client.get("/careers?q=analyst&category=Data")
    assert response.status_code == 200
    assert b"Data Analyst" in response.data

    with app.app_context():
        career = db.session.scalar(db.select(Career).where(Career.title == "Data Analyst"))
        career_id = career.id
    assert client.get(f"/careers/{career_id}").status_code == 200
    assert client.get("/careers?q=unmatched").status_code == 200
    assert b"No careers match" in client.get("/careers?q=unmatched").data


def test_favorites_are_login_required_and_scoped_to_the_student(app):
    client = app.test_client()
    with app.app_context():
        career_id = db.session.scalar(db.select(Career.id))
    assert client.post(f"/careers/{career_id}/favorite").status_code == 302

    register(client, "one@example.com")
    assert client.post(f"/careers/{career_id}/favorite").status_code == 302
    assert b"Data Analyst" in client.get("/student/", follow_redirects=True).data

    second_client = app.test_client()
    register(second_client, "two@example.com")
    assert b"No saved careers yet" in second_client.get("/student/").data

    with app.app_context():
        users = db.session.scalars(db.select(User).order_by(User.id)).all()
        assert db.session.get(FavoriteCareer, (users[0].id, career_id)) is not None
        assert db.session.get(FavoriteCareer, (users[1].id, career_id)) is None


def test_skill_inventory_and_gap_are_scoped_to_the_student(app):
    client = app.test_client()
    register(client, "one@example.com")
    with app.app_context():
        skill_id = db.session.scalar(db.select(Skill.id))
        career_id = db.session.scalar(db.select(Career.id))

    response = client.post(
        "/student/skills",
        data={"skill_id": [str(skill_id)], f"proficiency_{skill_id}": "3"},
    )
    assert response.status_code == 302
    assert b"100%" in client.get(f"/careers/{career_id}").data

    other = app.test_client()
    register(other, "two@example.com")
    assert b"0% of weighted required skills" in other.get(f"/careers/{career_id}").data
    with app.app_context():
        first = db.session.scalar(db.select(User).where(User.email == "one@example.com"))
        second = db.session.scalar(db.select(User).where(User.email == "two@example.com"))
        assert db.session.get(StudentSkill, (first.id, skill_id)) is not None
        assert db.session.get(StudentSkill, (second.id, skill_id)) is None
