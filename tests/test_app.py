from app import create_app
from config import ProductionConfig
import pytest


def test_homepage_loads():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})

    response = app.test_client().get("/")

    assert response.status_code == 200
    assert b"AI Career Guide" in response.data


def test_health_check():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})

    response = app.test_client().get("/healthz")

    assert response.status_code == 200
    assert response.json == {"status": "ok"}


def test_production_requires_a_long_secret(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)

    with pytest.raises(RuntimeError, match="at least 32 characters"):
        create_app(ProductionConfig)
