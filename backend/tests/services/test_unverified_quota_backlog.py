"""The fifth pipeline run fills its quota from cards still waiting."""

from datetime import datetime, timedelta

import pytest

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine, init_database
from app.models.news import CoverTag, ImpactPresentation, NewsTopic, PipelineStatus, ProcessedNews
from app.repositories.news_repository import NewsRepository
from app.services.pipeline_service import PipelineService
from app.services.relevance_filter_service import RelevanceResult
from app.services.unverified_publish_quota import (
    UNVERIFIED_INCIDENT_LOOKBACK,
    UNVERIFIED_QUOTA_PUBLISHED_LOOKBACK,
)


@pytest.fixture(autouse=True)
def _reset_db() -> None:
    Base.metadata.drop_all(bind=engine)
    init_database()


def _add_review(
    repo: NewsRepository,
    *,
    guid: str,
    title: str,
    cluster_key: str,
    importance: int,
    published_at: datetime,
    summary: str = "Die Grenze für Minijobs wird angepasst.",
    topic: NewsTopic = NewsTopic.POLITICS,
    primary_source_url: str | None = "https://www.bundesregierung.de/example",
    source_key: str = "welt",
    cover_tag: CoverTag | None = None,
) -> ProcessedNews:
    source = repo.upsert_source(source_key, source_key, f"http://example.com/{source_key}/rss")
    raw = repo.create_raw_item(
        source_id=source.id,
        guid=guid,
        title=title,
        summary=summary,
        url=f"http://example.com/{guid}",
        published_at=published_at,
        rights_verified=False,
        primary_source_url=primary_source_url,
    )
    cluster = repo.upsert_cluster(cluster_key, title, summary)
    repo.attach_raw_to_cluster(raw, cluster)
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
        source_url="",
        publication_status=PipelineStatus.NEEDS_REVIEW,
        topic=topic,
        cover_tag=cover_tag,
        importance_ai_score=importance,
        confidence_score=0.5,
        is_urgent=False,
        rights_verified=False,
        cluster_id=cluster.id,
    )
    return repo.create_processed_news(processed)


def _status(repo: NewsRepository, news_id: int) -> PipelineStatus:
    row: ProcessedNews | None = repo.get_processed_by_id(news_id)
    assert row is not None
    return row.publication_status


def test_quota_publishes_waiting_cards_up_to_three_per_topic(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "unverified_auto_publish_per_topic", 3)
    monkeypatch.setattr(settings, "auto_publish_review_on_duplicate_cluster", True)
    now: datetime = datetime.utcnow()
    with SessionLocal() as db:
        repo: NewsRepository = NewsRepository(db)
        high: ProcessedNews = _add_review(
            repo, guid="p-high", title="Mindestlohn steigt", cluster_key="p-high", importance=9, published_at=now
        )
        mid: ProcessedNews = _add_review(
            repo, guid="p-mid", title="Rente steigt", cluster_key="p-mid", importance=8, published_at=now
        )
        low: ProcessedNews = _add_review(
            repo, guid="p-low", title="Kindergeld steigt", cluster_key="p-low", importance=2, published_at=now
        )
        dropped: ProcessedNews = _add_review(
            repo, guid="p-drop", title="Ticket wird teurer", cluster_key="p-drop", importance=1, published_at=now
        )
        follow_up: ProcessedNews = _add_review(
            repo,
            guid="p-follow",
            title="Mindestlohn, neue Details",
            cluster_key="p-high",
            importance=10,
            published_at=now,
        )
        sensitive: ProcessedNews = _add_review(
            repo,
            guid="p-sensitive",
            title="Messerangriff in Berlin",
            summary="Die Polizei sucht den Täter.",
            cluster_key="p-sensitive",
            importance=10,
            published_at=now,
        )
        stale: ProcessedNews = _add_review(
            repo,
            guid="p-stale",
            title="Alte Meldung",
            cluster_key="p-stale",
            importance=10,
            published_at=now - UNVERIFIED_QUOTA_PUBLISHED_LOOKBACK - timedelta(days=1),
        )
        economy: ProcessedNews = _add_review(
            repo,
            guid="e-1",
            title="Preise steigen",
            cluster_key="e-1",
            importance=6,
            published_at=now,
            topic=NewsTopic.ECONOMY,
        )
        licensed_hold: ProcessedNews = _add_review(
            repo,
            guid="destatis-hold",
            title="Amtliche Zahl",
            cluster_key="destatis-hold",
            importance=10,
            published_at=now,
            source_key="destatis",
        )
        service: PipelineService = PipelineService(repo)
        promoted_this_run: int = service._publish_unverified_quota(
            quota_due=True,
            run_id="quota-backlog",
            review_ids_this_run=set(),
        )

        assert promoted_this_run == 0
        assert _status(repo, high.id) == PipelineStatus.PUBLISHED
        assert _status(repo, mid.id) == PipelineStatus.PUBLISHED
        assert _status(repo, low.id) == PipelineStatus.PUBLISHED
        assert _status(repo, economy.id) == PipelineStatus.PUBLISHED
        assert _status(repo, dropped.id) == PipelineStatus.NEEDS_REVIEW
        assert _status(repo, follow_up.id) == PipelineStatus.NEEDS_REVIEW
        assert _status(repo, sensitive.id) == PipelineStatus.NEEDS_REVIEW
        assert _status(repo, stale.id) == PipelineStatus.NEEDS_REVIEW
        assert _status(repo, licensed_hold.id) == PipelineStatus.NEEDS_REVIEW


def test_quota_skips_a_weak_story_without_a_primary_source(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "unverified_auto_publish_per_topic", 3)
    monkeypatch.setattr(settings, "auto_publish_min_relevance", 0.5)

    def _weak(
        title: str,
        summary: str,
        *,
        source_key: str | None = None,
        apply_publisher_bypass: bool = True,
    ) -> RelevanceResult:
        del title, summary, source_key, apply_publisher_bypass
        return RelevanceResult(is_relevant=True, score=0.2, reason="weak")

    now: datetime = datetime.utcnow()
    with SessionLocal() as db:
        repo: NewsRepository = NewsRepository(db)
        weak: ProcessedNews = _add_review(
            repo,
            guid="weak",
            title="Kurze Meldung",
            cluster_key="weak",
            importance=9,
            published_at=now,
            primary_source_url=None,
        )
        service: PipelineService = PipelineService(repo)
        monkeypatch.setattr(service.context.relevance_filter, "evaluate", _weak)
        service._publish_unverified_quota(
            quota_due=True,
            run_id="quota-weak",
            review_ids_this_run=set(),
        )

        assert _status(repo, weak.id) == PipelineStatus.NEEDS_REVIEW


def test_quota_run_that_is_not_due_leaves_the_queue(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "unverified_auto_publish_per_topic", 3)
    now: datetime = datetime.utcnow()
    with SessionLocal() as db:
        repo: NewsRepository = NewsRepository(db)
        waiting: ProcessedNews = _add_review(
            repo,
            guid="waiting",
            title="Mindestlohn steigt",
            cluster_key="waiting",
            importance=9,
            published_at=now,
        )
        service: PipelineService = PipelineService(repo)
        promoted_this_run: int = service._publish_unverified_quota(
            quota_due=False,
            run_id="quota-skip",
            review_ids_this_run={waiting.id},
        )

        assert promoted_this_run == 0
        assert _status(repo, waiting.id) == PipelineStatus.NEEDS_REVIEW


def test_attack_stories_publish_as_urgent_without_waiting_for_the_fifth_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "unverified_auto_publish_per_topic", 3)
    monkeypatch.setattr(settings, "auto_publish_review_on_duplicate_cluster", True)
    monkeypatch.setattr(settings, "telegram_notifications_enabled", False)
    monkeypatch.setattr(settings, "push_notifications_enabled", False)
    now: datetime = datetime.utcnow()
    with SessionLocal() as db:
        repo: NewsRepository = NewsRepository(db)
        first: ProcessedNews = _add_review(
            repo,
            guid="attack-1",
            title="Messerangriff in Berlin",
            summary="Die Polizei sucht den Täter.",
            cluster_key="attack-1",
            importance=9,
            published_at=now,
            primary_source_url=None,
        )
        second: ProcessedNews = _add_review(
            repo,
            guid="attack-2",
            title="Schießerei in Hamburg",
            summary="Mehrere Menschen wurden verletzt.",
            cluster_key="attack-2",
            importance=8,
            published_at=now,
            primary_source_url=None,
        )
        third: ProcessedNews = _add_review(
            repo,
            guid="attack-3",
            title="Explosion in einem Wohnhaus",
            summary="Die Straße ist gesperrt.",
            cluster_key="attack-3",
            importance=7,
            published_at=now,
            primary_source_url=None,
        )
        dropped: ProcessedNews = _add_review(
            repo,
            guid="attack-4",
            title="Mord in München",
            summary="Die Ermittlungen laufen.",
            cluster_key="attack-4",
            importance=1,
            published_at=now,
            primary_source_url=None,
        )
        follow_up: ProcessedNews = _add_review(
            repo,
            guid="attack-1-follow",
            title="Messerangriff, neue Details",
            summary="Die Polizei sucht weiter.",
            cluster_key="attack-1",
            importance=10,
            published_at=now,
            primary_source_url=None,
        )
        ordinary: ProcessedNews = _add_review(
            repo,
            guid="rent",
            title="Miete steigt",
            cluster_key="rent",
            importance=10,
            published_at=now,
        )
        stale: ProcessedNews = _add_review(
            repo,
            guid="attack-old",
            title="Anschlag in Köln",
            summary="Die Lage ist unklar.",
            cluster_key="attack-old",
            importance=10,
            published_at=now - UNVERIFIED_INCIDENT_LOOKBACK - timedelta(days=1),
            primary_source_url=None,
        )
        service: PipelineService = PipelineService(repo)
        promoted_this_run: int = service._publish_sensitive_incidents(
            run_id="incidents",
            review_ids_this_run=set(),
        )

        assert promoted_this_run == 0
        for news_id in (first.id, second.id, third.id):
            row: ProcessedNews | None = repo.get_processed_by_id(news_id)
            assert row is not None
            assert row.publication_status == PipelineStatus.PUBLISHED
            assert row.is_urgent is True
        assert _status(repo, dropped.id) == PipelineStatus.NEEDS_REVIEW
        assert _status(repo, follow_up.id) == PipelineStatus.NEEDS_REVIEW
        assert _status(repo, ordinary.id) == PipelineStatus.NEEDS_REVIEW
        assert _status(repo, stale.id) == PipelineStatus.NEEDS_REVIEW


def test_incident_publish_skips_meisterkampf_and_sport(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "unverified_auto_publish_per_topic", 3)
    now: datetime = datetime.utcnow()
    with SessionLocal() as db:
        repo: NewsRepository = NewsRepository(db)
        title_race: ProcessedNews = _add_review(
            repo,
            guid="bvb-title",
            title="BVB: Schwankende Stars werden zum Problem im Meisterkampf",
            summary="Dortmund braucht konstantere Stars.",
            cluster_key="bvb-title",
            importance=8,
            published_at=now,
            topic=NewsTopic.LIFE,
            primary_source_url=None,
            cover_tag=CoverTag.SPORT,
        )
        sport_attack_word: ProcessedNews = _add_review(
            repo,
            guid="sport-attacke",
            title="Klopp erinnert an legendäre Attacken",
            summary="Der Trainer spricht über frühere Spiele.",
            cluster_key="sport-attacke",
            importance=8,
            published_at=now,
            topic=NewsTopic.LIFE,
            primary_source_url=None,
            cover_tag=CoverTag.SPORT,
        )
        service: PipelineService = PipelineService(repo)
        service._publish_sensitive_incidents(run_id="incidents-sport", review_ids_this_run=set())
        assert _status(repo, title_race.id) == PipelineStatus.NEEDS_REVIEW
        sport_row: ProcessedNews | None = repo.get_processed_by_id(sport_attack_word.id)
        assert sport_row is not None
        assert sport_row.publication_status == PipelineStatus.NEEDS_REVIEW
        assert sport_row.is_urgent is False
