"""HTML and sitemap documents for crawlers. People still receive the SPA shell."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from html import escape

from app.utils.berlin_time import to_berlin_iso

DEFAULT_PUBLIC_ORIGIN: str = "https://simplenewsapp.de"
SITE_NAME: str = "newsForGermanyRU"
SITEMAP_NEWS_LIMIT: int = 5000

_LEGACY_EMPTY_BONUS: str = "Дополнительного редакционного блока не передано."
_LEGACY_EMPTY_SPOILER: str = "Отдельной «интриги» нет — главное изложено в тексте выше."

_IMPACT_LABELS: tuple[str, str, str] = (
    "Для собственника",
    "Для арендатора",
    "Для покупателя",
)


@dataclass(frozen=True)
class PublicArticle:
    news_id: int
    title: str
    summary: str
    plain_language: str
    impact_presentation: str
    impact_unified: str
    impact_owner: str
    impact_tenant: str
    impact_buyer: str
    action_items: str
    bonus_block: str
    spoiler: str
    key_figures: str
    source_name: str
    published_at: datetime


@dataclass(frozen=True)
class SitemapNewsRow:
    news_id: int
    published_at: datetime


def public_site_origin(raw: str) -> str:
    trimmed: str = raw.strip().rstrip("/")
    if trimmed == "":
        return DEFAULT_PUBLIC_ORIGIN
    return trimmed


def additional_public_text(bonus_block: str, spoiler: str, key_figures: str) -> str:
    """Match the extra paragraph readers see under the article."""
    figures: str = key_figures.strip()
    bonus_raw: str = "" if figures != "" and bonus_block.strip() == figures else bonus_block
    bonus: str = _without_legacy(bonus_raw, _LEGACY_EMPTY_BONUS)
    extra: str = _without_legacy(spoiler, _LEGACY_EMPTY_SPOILER)
    if bonus == "" and extra == "":
        return ""
    if bonus == extra:
        return bonus
    parts: list[str] = [part for part in (bonus, extra) if part != ""]
    return " ".join(parts)


def render_public_article_html(article: PublicArticle, origin: str) -> str:
    canonical: str = f"{origin}/news/{article.news_id}"
    title: str = f"{article.title} — {SITE_NAME}"
    summary: str = article.summary.strip()
    published: str = to_berlin_iso(article.published_at)
    paragraphs: list[str] = [_paragraph(article.plain_language)]
    paragraphs.extend(_impact_paragraphs(article))
    action: str = article.action_items.strip()
    if action != "":
        paragraphs.append(f"<p><strong>Что сделать:</strong> {_text(action)}</p>")
    additional: str = additional_public_text(article.bonus_block, article.spoiler, article.key_figures)
    if additional != "":
        paragraphs.append(f"<p><strong>Дополнительно:</strong> {_text(additional)}</p>")
    source_name: str = article.source_name.strip()
    if source_name != "":
        paragraphs.append(f"<p>Источник: {_text(source_name)}</p>")
    body: str = "\n".join(paragraphs)
    json_ld: str = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "NewsArticle",
            "headline": article.title,
            "description": summary,
            "datePublished": published,
            "inLanguage": "ru",
            "mainEntityOfPage": canonical,
            "publisher": {"@type": "Organization", "name": SITE_NAME},
        },
        ensure_ascii=False,
    ).replace("<", "\\u003c")
    return "\n".join(
        [
            "<!doctype html>",
            '<html lang="ru">',
            "<head>",
            '  <meta charset="utf-8" />',
            f"  <title>{_text(title)}</title>",
            f'  <meta name="description" content="{_attr(summary)}" />',
            '  <meta name="robots" content="index, follow" />',
            f'  <link rel="canonical" href="{_attr(canonical)}" />',
            '  <meta property="og:type" content="article" />',
            f'  <meta property="og:title" content="{_attr(article.title)}" />',
            f'  <meta property="og:description" content="{_attr(summary)}" />',
            f'  <meta property="og:url" content="{_attr(canonical)}" />',
            f'  <script type="application/ld+json">{json_ld}</script>',
            "</head>",
            "<body>",
            f"  <article><h1>{_text(article.title)}</h1>",
            f"  <p>{_text(summary)}</p>",
            f"  {body}",
            "  </article>",
            "</body>",
            "</html>",
            "",
        ]
    )


def render_article_not_found_html() -> str:
    return "\n".join(
        [
            "<!doctype html>",
            '<html lang="ru">',
            "<head>",
            '  <meta charset="utf-8" />',
            "  <title>Новость не найдена</title>",
            '  <meta name="robots" content="noindex, nofollow" />',
            "</head>",
            "<body><p>Новость не найдена.</p></body>",
            "</html>",
            "",
        ]
    )


def render_public_sitemap(origin: str, news_rows: list[SitemapNewsRow], static_lastmod: str) -> str:
    lines: list[str] = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    static_pages: tuple[tuple[str, str, str], ...] = (
        ("/", "hourly", "1.0"),
        ("/about", "monthly", "0.5"),
        ("/impressum", "monthly", "0.4"),
        ("/privacy", "monthly", "0.4"),
        ("/contact", "monthly", "0.3"),
    )
    for path, changefreq, priority in static_pages:
        lines.append(_sitemap_url(f"{origin}{path}", static_lastmod, changefreq, priority))
    for row in news_rows[:SITEMAP_NEWS_LIMIT]:
        lastmod: str = to_berlin_iso(row.published_at)[:10]
        lines.append(
            _sitemap_url(f"{origin}/news/{row.news_id}", lastmod, "daily", "0.8")
        )
    lines.append("</urlset>")
    lines.append("")
    return "\n".join(lines)


def _sitemap_url(loc: str, lastmod: str, changefreq: str, priority: str) -> str:
    return "\n".join(
        [
            "  <url>",
            f"    <loc>{_text(loc)}</loc>",
            f"    <lastmod>{_text(lastmod)}</lastmod>",
            f"    <changefreq>{changefreq}</changefreq>",
            f"    <priority>{priority}</priority>",
            "  </url>",
        ]
    )


def _impact_paragraphs(article: PublicArticle) -> list[str]:
    presentation: str = article.impact_presentation
    if presentation == "single":
        text: str = article.impact_unified.strip()
        if text == "":
            return []
        return [f"<p><strong>Что это значит:</strong> {_text(text)}</p>"]
    if presentation != "multi":
        return []
    parts: list[str] = []
    labeled: tuple[tuple[str, str], ...] = (
        (_IMPACT_LABELS[0], article.impact_owner),
        (_IMPACT_LABELS[1], article.impact_tenant),
        (_IMPACT_LABELS[2], article.impact_buyer),
    )
    for label, raw in labeled:
        cleaned: str = raw.strip()
        if cleaned == "":
            continue
        parts.append(f"<p><strong>{label}:</strong> {_text(cleaned)}</p>")
    return parts


def _paragraph(text: str) -> str:
    cleaned: str = text.strip()
    if cleaned == "":
        return ""
    return f"<p>{_text(cleaned)}</p>"


def _without_legacy(raw: str, placeholder: str) -> str:
    cleaned: str = raw.strip()
    if cleaned == "" or cleaned == placeholder:
        return ""
    return cleaned


def _text(value: str) -> str:
    return escape(value, quote=False)


def _attr(value: str) -> str:
    return escape(value, quote=True)
