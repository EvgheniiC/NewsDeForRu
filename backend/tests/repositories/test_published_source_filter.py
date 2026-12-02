from __future__ import annotations

from datetime import datetime

import pytest

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine, init_database
from app.models.news import ImpactPresentation, ModerationEvent, NewsTopic, PipelineStatus, ProcessedNews
from app.repositories.news_repository import NewsRepository


@pytest.fixture(autouse=True)
def _reset_db() -> None:
    Base.metadata.drop_all(bind=engine)
    init_database()


def _make_published(
    repo: NewsRepository,
    *,
    source_key: str,
    name: str,
    guid: str,
    title: str,
    rights_verified: bool,
    publication_status: PipelineStatus = PipelineStatus.PUBLISHED,
) -> ProcessedNews:
    src = repo.upsert_source(source_key, name, f"http://example.com/{source_key}/rss")
    raw = repo.create_raw_item(
        source_id=src.id,
        guid=guid,
        title=title,
        summary="summary",
        url=f"http://example.com/{guid}",
        published_at=datetime.utcnow(),
        rights_verified=rights_verified,
    )
    processed: ProcessedNews = ProcessedNews(
        raw_item_id=raw.id,
        title=title,
        one_sentence_summary="one",
        plain_language="plain",
        impact_presentation=ImpactPresentation.MULTI,
        impact_owner="",
        impact_tenant="",
        impact_buyer="",
        action_items="",
        spoiler="",
        source_url=f"http://example.com/{guid}",
        publication_status=publication_status,
        topic=NewsTopic.LIFE,
        importance_ai_score=8,
        is_urgent=False,
        rights_verified=rights_verified,
    )
    return repo.create_processed_news(processed)


def test_list_published_hides_disabled_catalog_sources(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "rss_enabled_source_keys", "destatis")
    monkeypatch.setattr(settings, "rss_allow_unverified_catalog_sources", False)
    with SessionLocal() as db:
        repo: NewsRepository = NewsRepository(db)
        _make_published(
            repo,
            source_key="welt",
            name="WELT",
            guid="welt-1",
            title="Welt story",
            rights_verified=False,
        )
        _make_published(
            repo,
            source_key="destatis",
            name="Destatis",
            guid="destatis-1",
            title="Destatis story",
            rights_verified=True,
        )
        rows, _has_more = repo.list_published(limit=20)
        titles: set[str] = {row.title for row in rows}
        assert titles == {"Destatis story"}


def test_list_telegram_digest_hides_disabled_catalog_sources(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "rss_enabled_source_keys", "")
    monkeypatch.setattr(settings, "rss_allow_unverified_catalog_sources", False)
    with SessionLocal() as db:
        repo: NewsRepository = NewsRepository(db)
        _make_published(
            repo,
            source_key="die_zeit",
            name="Die Zeit",
            guid="zeit-1",
            title="Zeit story",
            rights_verified=False,
        )
        _make_published(
            repo,
            source_key="custom_ok",
            name="Custom",
            guid="custom-1",
            title="Custom story",
            rights_verified=True,
        )
        picked: list[ProcessedNews] = repo.list_telegram_digest_candidates(
            min_importance=6,
            limit=10,
            max_scan=100,
        )
        titles: set[str] = {row.title for row in picked}
        assert titles == {"Custom story"}


def test_moderator_approval_shows_unlicensed_publisher(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "rss_enabled_source_keys", "destatis")
    monkeypatch.setattr(settings, "rss_allow_unverified_catalog_sources", False)
    with SessionLocal() as db:
        repo: NewsRepository = NewsRepository(db)
        published: ProcessedNews = _make_published(
            repo,
            source_key="bild",
            name="BILD",
            guid="bild-approved",
            title="Approved Bild story",
            rights_verified=False,
        )
        hidden, _has_more = repo.list_published(limit=20)
        assert "Approved Bild story" not in {row.title for row in hidden}

        db.add(ModerationEvent(processed_news_id=published.id, action="approve"))
        db.commit()

        shown, _shown_more = repo.list_published(limit=20)
        assert "Approved Bild story" in {row.title for row in shown}
        loaded: ProcessedNews | None = repo.get_processed_by_id_with_raw(published.id)
        assert loaded is not None
        assert repo.is_processed_visible_in_feed(loaded) is True


def test_published_unlicensed_publishers_show_when_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "rss_enabled_source_keys", "die_zeit,welt,zdf,bild")
    monkeypatch.setattr(settings, "rss_allow_unverified_catalog_sources", True)
    with SessionLocal() as db:
        repo: NewsRepository = NewsRepository(db)
        for source_key, name, title in (
            ("die_zeit", "Die Zeit", "Zeit story"),
            ("welt", "WELT", "Welt story"),
            ("zdf", "ZDF", "ZDF story"),
        ):
            _make_published(
                repo,
                source_key=source_key,
                name=name,
                guid=f"{source_key}-published",
                title=title,
                rights_verified=False,
            )
        _make_published(
            repo,
            source_key="bild",
            name="BILD",
            guid="bild-1",
            title="Bild story",
            rights_verified=False,
        )
        _make_published(
            repo,
            source_key="bild",
            name="BILD",
            guid="bild-queue",
            title="Bild draft",
            rights_verified=False,
            publication_status=PipelineStatus.NEEDS_REVIEW,
        )

        rows, _has_more = repo.list_published(limit=20)
        assert {row.title for row in rows} == {
            "Zeit story",
            "Welt story",
            "ZDF story",
            "Bild story",
        }


def test_publish_without_moderation_promotes_review_rows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "rss_enabled_source_keys", "welt")
    monkeypatch.setattr(settings, "rss_allow_unverified_catalog_sources", True)
    with SessionLocal() as db:
        repo: NewsRepository = NewsRepository(db)
        draft: ProcessedNews = _make_published(
            repo,
            source_key="welt",
            name="WELT",
            guid="welt-draft",
            title="Welt draft",
            rights_verified=False,
            publication_status=PipelineStatus.NEEDS_REVIEW,
        )
        hidden, _hidden_more = repo.list_published(limit=20)
        assert "Welt draft" not in {row.title for row in hidden}

        promoted: int = repo.publish_without_moderation([draft.id])

        assert promoted == 1
        shown, _shown_more = repo.list_published(limit=20)
        assert "Welt draft" in {row.title for row in shown}


def test_pending_permission_stays_hidden_after_approval(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "rss_enabled_source_keys", "ausnews")
    monkeypatch.setattr(settings, "rss_allow_unverified_catalog_sources", True)
    with SessionLocal() as db:
        repo: NewsRepository = NewsRepository(db)
        published: ProcessedNews = _make_published(
            repo,
            source_key="ausnews",
            name="AUSNEWS",
            guid="ausnews-approved",
            title="Ausnews story",
            rights_verified=False,
        )
        db.add(ModerationEvent(processed_news_id=published.id, action="approve"))
        db.commit()

        rows, _has_more = repo.list_published(limit=20)
        assert "Ausnews story" not in {row.title for row in rows}
        loaded: ProcessedNews | None = repo.get_processed_by_id_with_raw(published.id)
        assert loaded is not None
        assert repo.is_processed_visible_in_feed(loaded) is False
