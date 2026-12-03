from io import BytesIO

import pytest
from docx import Document

from app import create_app
from app.models import Career, ResumeReview
from app.resume.extract import ResumeFileError, extract_resume_text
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
        db.session.add(Career(title="Data Analyst", category="Data", summary="Analyze information."))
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


def test_resume_file_type_and_signature_validation():
    with pytest.raises(ResumeFileError, match="PDF or DOCX"):
        extract_resume_text("resume.txt", b"hello", 100)
    with pytest.raises(ResumeFileError, match="valid PDF"):
        extract_resume_text("resume.pdf", b"not a pdf", 100)
    with pytest.raises(ResumeFileError, match="smaller than"):
        extract_resume_text("resume.pdf", b"x" * 101, 100)


def test_docx_text_extraction_and_private_mocked_review(app, monkeypatch):
    from app.resume import routes

    document = Document()
    document.add_paragraph("Built a Python project using public datasets.")
    buffer = BytesIO()
    document.save(buffer)
    content = buffer.getvalue()
    assert "public datasets" in extract_resume_text("resume.docx", content, 5 * 1024 * 1024)

    monkeypatch.setattr(
        routes,
        "analyze_resume_text",
        lambda text, career: {
            "skills_found": ["Python"],
            "project_feedback": ["Explain your method"],
            "structure_feedback": ["Use clear headings"],
            "missing_skills": ["SQL"],
            "suggestions": ["Add evidence for project decisions"],
        },
    )
    client = app.test_client()
    register(client, "first@example.com")
    with app.app_context():
        career_id = db.session.scalar(db.select(Career.id))
    response = client.post(
        "/resume/",
        data={"career_id": str(career_id), "resume": (BytesIO(content), "resume.docx")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 302
    review_path = response.headers["Location"]
    assert b"Python" in client.get(review_path).data
    with app.app_context():
        review = db.session.scalar(db.select(ResumeReview))
        assert "resume_text" not in review.result_data

    other = app.test_client()
    register(other, "second@example.com")
    assert other.get(review_path).status_code == 404


def test_resume_rejects_wrong_extension_before_ai_call(app, monkeypatch):
    from app.resume import routes

    def unexpected_call(*args):
        pytest.fail("AI must not be called for an invalid upload.")

    monkeypatch.setattr(routes, "analyze_resume_text", unexpected_call)
    client = app.test_client()
    register(client, "student@example.com")
    with app.app_context():
        career_id = db.session.scalar(db.select(Career.id))
    response = client.post(
        "/resume/",
        data={"career_id": str(career_id), "resume": (BytesIO(b"no"), "resume.txt")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
