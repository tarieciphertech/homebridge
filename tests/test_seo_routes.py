from datetime import datetime

import pytest


@pytest.fixture()
def app(tmp_path, monkeypatch):
    import importlib
    monkeypatch.setenv("FLASK_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'seo-test.sqlite'}")
    monkeypatch.setenv("ADMIN_EMAIL", "admin@seo-test.homebridge")
    monkeypatch.setenv("ADMIN_PASSWORD", "test-admin-password-12345")
    import config
    importlib.reload(config)
    from app import create_app
    from app.models import db
    application = create_app()
    application.config.update(TESTING=True, WTF_CSRF_ENABLED=False, PRIVATE_UPLOAD_FOLDER=str(tmp_path / "private"))
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


def test_sitemap_lists_public_properties_only(app):
    from app.models import Property, User, db
    with app.app_context():
        landlord = User(name="Landlord", email="landlord@seo-test.homebridge", password="hash", role="landlord", is_approved=True)
        db.session.add(landlord)
        db.session.flush()
        public_property = Property(
            landlord_id=landlord.id, title="Public home", property_type="house",
            listing_type="rent", price=500, location="Town", city="Harare",
            country="Zimbabwe", is_published=True,
        )
        hidden_property = Property(
            landlord_id=landlord.id, title="Private draft", property_type="house",
            listing_type="rent", price=500, location="Town", city="Harare",
            country="Zimbabwe", is_published=False,
        )
        db.session.add_all([public_property, hidden_property])
        db.session.commit()
        public_id = public_property.id

    response = app.test_client().get("/sitemap.xml")
    assert response.status_code == 200
    assert response.mimetype == "application/xml"
    assert f"/properties/{public_id}".encode() in response.data
    assert b"Private draft" not in response.data
    assert b"/login" not in response.data


def test_robots_txt_points_to_sitemap_and_disallows_private_areas(app):
    response = app.test_client().get("/robots.txt")
    assert response.status_code == 200
    assert response.mimetype == "text/plain"
    assert b"Sitemap: https://homebridge.synexistech.co.zw/sitemap.xml" in response.data
    assert b"Disallow: /admin/" in response.data
    assert b"Disallow: /student/" in response.data
    assert b"Disallow: /landlord/" in response.data
