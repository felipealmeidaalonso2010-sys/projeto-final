import pytest

from app import create_app
from models import Category, db


@pytest.fixture()
def app():
    test_app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite://",
        "JWT_SECRET_KEY": "test-secret",
        "SECRET_KEY": "test-secret",
    })
    with test_app.app_context():
        db.create_all()
        db.session.add(Category(name="Natureza"))
        db.session.commit()
        yield test_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()
