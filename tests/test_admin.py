import pytest

from app import create_app
from app.models import Career, LearningResource, Skill, User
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
        admin = User(email="admin@example.com", role="admin")
        admin.set_password("a-long-admin-password")
        db.session.add(admin)
        db.session.commit()

    yield app

    with app.app_context():
        db.session.remove()
        db.drop_all()


def test_admin_routes_require_admin_role(app):
    student = app.test_client()
    student.post(
        "/auth/register",
        data={
            "full_name": "Student",
            "email": "student@example.com",
            "password": "a-long-test-password",
            "confirm_password": "a-long-test-password",
        },
    )
    assert student.get("/admin/").status_code == 302
    assert student.post(
        "/admin/careers",
        data={"title": "Restricted Role", "category": "Testing", "summary": "This should not be added."},
    ).status_code == 302
    with app.app_context():
        assert db.session.scalar(db.select(Career).where(Career.title == "Restricted Role")) is None


def test_admin_manages_careers_skills_resources_and_real_statistics(app):
    admin = app.test_client()
    assert admin.post(
        "/auth/login",
        data={"email": "admin@example.com", "password": "a-long-admin-password"},
    ).status_code == 302
    assert b"Users: 1" in admin.get("/admin/").data

    assert admin.post(
        "/admin/careers",
        data={
            "title": "Product Analyst",
            "category": "Analytics",
            "summary": "Connect product questions to customer data.",
            "skills": "SQL, Product metrics",
        },
    ).status_code == 302
    with app.app_context():
        career = db.session.scalar(db.select(Career).where(Career.title == "Product Analyst"))
        career_id = career.id
        assert {link.skill.name for link in career.skills} == {"SQL", "Product metrics"}

    assert admin.post(
        f"/admin/careers/{career_id}",
        data={
            "title": "Product Data Analyst",
            "category": "Data",
            "summary": "Analyze product data to inform decisions.",
            "skills": "SQL, Python",
        },
    ).status_code == 302
    assert b"Product Data Analyst" in admin.get("/admin/").data

    assert admin.post(
        "/admin/resources",
        data={
            "title": "Official Python",
            "url": "https://docs.python.org/3/tutorial/",
            "category": "Programming",
            "description": "Learn Python.",
        },
    ).status_code == 302
    assert b"Official Python" in admin.get("/resources/").data
    with app.app_context():
        resource = db.session.scalar(db.select(LearningResource))
        resource_id = resource.id
        assert db.session.scalar(db.select(Skill).where(Skill.name == "Python")) is not None
    assert admin.post(f"/admin/resources/{resource_id}/delete").status_code == 302
    assert b"No resources match" in admin.get("/resources/").data


def test_admin_cli_creates_admin_without_printing_password(app):
    runner = app.test_cli_runner()
    result = runner.invoke(
        args=["create-admin"],
        input="new-admin@example.com\nnew-admin-password-123\nnew-admin-password-123\n",
    )
    assert result.exit_code == 0
    assert "Administrator account created" in result.output
    assert "new-admin-password-123" not in result.output
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.email == "new-admin@example.com"))
        assert user.role == "admin"
        assert user.check_password("new-admin-password-123")
