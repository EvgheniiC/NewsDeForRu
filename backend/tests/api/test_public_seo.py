from fastapi.testclient import TestClient

from app.core.database import init_database
from app.main import app

client: TestClient = TestClient(app)


def test_public_sitemap_lists_static_pages() -> None:
    init_database()
    response = client.get("/seo/sitemap.xml")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/xml")
    body: str = response.text
    assert "/impressum</loc>" in body
    assert "/contact</loc>" in body


def test_missing_article_html_is_not_indexed() -> None:
    init_database()
    response = client.get("/seo/articles/999999999")
    assert response.status_code == 404
    assert "noindex" in response.text
    assert response.headers.get("x-robots-tag") == "noindex, nofollow"
