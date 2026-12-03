import pytest

from app import create_app
from app.models import Career, CareerSkill, Roadmap, RoadmapStep, Skill, User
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
        career = Career(title="Backend Developer", category="Engineering", summary="Build services.")
        skill = Skill(name="Python")
        db.session.add_all([career, skill])
        db.session.flush()
        db.session.add(CareerSkill(career_id=career.id, skill_id=skill.id, required_level=2, priority=1))
        db.session.commit()

    yield app

    with app.app_context():
        db.session.remove()
        db.drop_all()


def test_roadmap_creation_and_progress_are_owner_scoped(app):
    client = app.test_client()
    client.post(
        "/auth/register",
        data={
            "full_name": "Student",
            "email": "student@example.com",
            "password": "a-long-test-password",
            "confirm_password": "a-long-test-password",
        },
    )
    with app.app_context():
        career_id = db.session.scalar(db.select(Career.id))
    response = client.post(f"/roadmaps/from-career/{career_id}")
    assert response.status_code == 302
    roadmap_path = response.headers["Location"]
    response = client.get(roadmap_path)
    assert b"0% complete" in response.data

    with app.app_context():
        roadmap = db.session.scalar(db.select(Roadmap))
        step = db.session.scalar(db.select(RoadmapStep).where(RoadmapStep.roadmap_id == roadmap.id))
        roadmap_id, step_id = roadmap.id, step.id
    response = client.post(f"/roadmaps/{roadmap_id}/steps/{step_id}/toggle")
    assert response.status_code == 302
    assert b"50% complete" in client.get(roadmap_path).data

    other = app.test_client()
    other.post(
        "/auth/register",
        data={
            "full_name": "Other",
            "email": "other@example.com",
            "password": "a-long-test-password",
            "confirm_password": "a-long-test-password",
        },
    )
    assert other.get(roadmap_path).status_code == 404
    assert other.post(f"/roadmaps/{roadmap_id}/steps/{step_id}/toggle").status_code == 404
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.email == "student@example.com"))
        assert db.session.get(Roadmap, roadmap_id).user_id == user.id
