from datetime import datetime, timezone

from app.services.public_seo import (
    PublicArticle,
    SitemapNewsRow,
    additional_public_text,
    public_site_origin,
    render_public_article_html,
    render_public_sitemap,
)


def _article(**overrides: str) -> PublicArticle:
    base: PublicArticle = PublicArticle(
        news_id=42,
        title="Заголовок",
        summary="Коротко о событии.",
        plain_language="Текст простым языком.",
        impact_presentation="none",
        impact_unified="",
        impact_owner="",
        impact_tenant="",
        impact_buyer="",
        action_items="",
        bonus_block="",
        spoiler="",
        key_figures="",
        source_name="Destatis",
        published_at=datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc),
    )
    if not overrides:
        return base
    return PublicArticle(**{**base.__dict__, **overrides})


def test_public_site_origin_falls_back_and_strips_slash() -> None:
    assert public_site_origin("") == "https://simplenewsapp.de"
    assert public_site_origin("https://simplenewsapp.de/") == "https://simplenewsapp.de"


def test_article_html_contains_title_body_and_escapes_markup() -> None:
    html: str = render_public_article_html(
        _article(title='Новость <script>alert("x")</script>'),
        "https://simplenewsapp.de",
    )
    assert '<h1>Новость &lt;script&gt;alert("x")&lt;/script&gt;</h1>' in html
    assert "Текст простым языком." in html
    assert 'rel="canonical" href="https://simplenewsapp.de/news/42"' in html
    assert "Источник: Destatis" in html
    assert "<script>alert" not in html


def test_article_html_includes_single_impact_and_action() -> None:
    html: str = render_public_article_html(
        _article(
            impact_presentation="single",
            impact_unified="Вырастет плата.",
            action_items="Проверьте договор.",
        ),
        "https://simplenewsapp.de",
    )
    assert "Что это значит:" in html
    assert "Вырастет плата." in html
    assert "Что сделать:" in html
    assert "Проверьте договор." in html


def test_additional_text_drops_placeholders_and_duplicate_spoiler() -> None:
    assert additional_public_text(
        "Дополнительного редакционного блока не передано.",
        "Отдельной «интриги» нет — главное изложено в тексте выше.",
        "",
    ) == ""
    assert additional_public_text("Одна деталь.", "Одна деталь.", "") == "Одна деталь."


def test_sitemap_lists_static_pages_and_news() -> None:
    xml: str = render_public_sitemap(
        "https://simplenewsapp.de",
        [SitemapNewsRow(news_id=7, published_at=datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc))],
        "2026-12-15",
    )
    assert "<loc>https://simplenewsapp.de/</loc>" in xml
    assert "<loc>https://simplenewsapp.de/impressum</loc>" in xml
    assert "<loc>https://simplenewsapp.de/news/7</loc>" in xml
    assert "<lastmod>2026-12-15</lastmod>" in xml
