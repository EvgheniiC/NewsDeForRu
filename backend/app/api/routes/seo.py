"""Crawler documents. nginx serves these only to bots; browsers keep the SPA shell."""

from datetime import datetime

from fastapi import APIRouter, Depends, Response
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db_session
from app.models.news import ProcessedNews
from app.repositories.news_repository import NewsRepository
from app.schemas.news import ProcessedNewsResponse
from app.services.news_attribution import build_processed_news_response
from app.services.public_seo import (
    SITEMAP_NEWS_LIMIT,
    PublicArticle,
    SitemapNewsRow,
    public_site_origin,
    render_article_not_found_html,
    render_public_article_html,
    render_public_sitemap,
)
from app.utils.feed_period import BERLIN_TZ

router: APIRouter = APIRouter(prefix="/seo", tags=["seo"])

_ARTICLE_CACHE: str = "public, max-age=300"
_SITEMAP_CACHE: str = "public, max-age=600"


@router.get("/articles/{news_id}", response_class=HTMLResponse)
def public_article_html(news_id: int, db_session: Session = Depends(get_db_session)) -> HTMLResponse:
    repository: NewsRepository = NewsRepository(db_session)
    item: ProcessedNews | None = repository.get_processed_by_id_with_raw(news_id)
    if item is None or not repository.is_processed_visible_in_feed(item):
        return HTMLResponse(
            render_article_not_found_html(),
            status_code=404,
            headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow"},
        )
    payload: ProcessedNewsResponse = build_processed_news_response(item)
    article: PublicArticle = PublicArticle(
        news_id=payload.id,
        title=payload.title,
        summary=payload.one_sentence_summary,
        plain_language=payload.plain_language,
        impact_presentation=payload.impact_presentation.value,
        impact_unified=payload.impact_unified,
        impact_owner=payload.impact_owner,
        impact_tenant=payload.impact_tenant,
        impact_buyer=payload.impact_buyer,
        action_items=payload.action_items,
        bonus_block=payload.bonus_block,
        spoiler=payload.spoiler,
        key_figures=payload.key_figures,
        source_name=payload.source_name,
        published_at=payload.published_at,
    )
    html: str = render_public_article_html(article, public_site_origin(settings.public_app_base_url))
    return HTMLResponse(html, headers={"Cache-Control": _ARTICLE_CACHE})


@router.get("/sitemap.xml")
def public_sitemap(db_session: Session = Depends(get_db_session)) -> Response:
    repository: NewsRepository = NewsRepository(db_session)
    rows: list[tuple[int, datetime]] = repository.list_published_sitemap_rows(SITEMAP_NEWS_LIMIT)
    news_rows: list[SitemapNewsRow] = [
        SitemapNewsRow(news_id=news_id, published_at=published_at) for news_id, published_at in rows
    ]
    today: str = datetime.now(BERLIN_TZ).date().isoformat()
    xml: str = render_public_sitemap(public_site_origin(settings.public_app_base_url), news_rows, today)
    return Response(content=xml, media_type="application/xml", headers={"Cache-Control": _SITEMAP_CACHE})
