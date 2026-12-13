from app.core.config import Settings
from app.models.news import PipelineStatus
from app.services.publication_service import (
    PublicationDecisionInput,
    PublicationReviewReason,
    PublicationService,
)


def _inp(
    *,
    confidence: float = 0.99,
    relevance: float = 0.75,
    new_cluster: bool = True,
    title: str = "Titel",
    summary: str = "Kurz",
    source_key: str | None = None,
) -> PublicationDecisionInput:
    return PublicationDecisionInput(
        confidence_score=confidence,
        relevance_score=relevance,
        is_new_cluster=new_cluster,
        title=title,
        summary=summary,
        licence="CC BY 4.0",
        licence_url="https://creativecommons.org/licenses/by/4.0/",
        rights_verified=True,
        source_key=source_key,
    )


def test_publication_service_auto_publish_when_confident_and_clear() -> None:
    service = PublicationService(
        app_settings=Settings(
            auto_publish_threshold=0.85,
            auto_publish_min_relevance=0.5,
            auto_publish_review_on_duplicate_cluster=True,
        )
    )
    status, reason = service.decide_status(_inp())
    assert status == PipelineStatus.PUBLISHED
    assert reason is None


def test_publication_service_sends_to_review_when_low_confidence() -> None:
    service = PublicationService(app_settings=Settings(auto_publish_threshold=0.85))
    status, reason = service.decide_status(_inp(confidence=0.2))
    assert status == PipelineStatus.NEEDS_REVIEW
    assert reason == PublicationReviewReason.LOW_CONFIDENCE


def test_publication_service_sends_to_review_when_low_relevance() -> None:
    service = PublicationService(
        app_settings=Settings(
            auto_publish_threshold=0.85,
            auto_publish_min_relevance=0.5,
        )
    )
    status, reason = service.decide_status(_inp(confidence=0.99, relevance=0.4))
    assert status == PipelineStatus.NEEDS_REVIEW
    assert reason == PublicationReviewReason.LOW_RELEVANCE


def test_publication_service_sends_to_review_when_joins_existing_cluster() -> None:
    service = PublicationService(
        app_settings=Settings(
            auto_publish_threshold=0.85,
            auto_publish_min_relevance=0.5,
            auto_publish_review_on_duplicate_cluster=True,
        )
    )
    status, reason = service.decide_status(_inp(new_cluster=False))
    assert status == PipelineStatus.NEEDS_REVIEW
    assert reason == PublicationReviewReason.DUPLICATE_CLUSTER


def test_publication_service_auto_publish_when_duplicate_cluster_policy_off() -> None:
    service = PublicationService(
        app_settings=Settings(
            auto_publish_threshold=0.85,
            auto_publish_min_relevance=0.5,
            auto_publish_review_on_duplicate_cluster=False,
        )
    )
    status, reason = service.decide_status(_inp(new_cluster=False))
    assert status == PipelineStatus.PUBLISHED
    assert reason is None


def test_publication_service_keyword_forces_review() -> None:
    service = PublicationService(
        app_settings=Settings(
            auto_publish_threshold=0.85,
            auto_publish_min_relevance=0.5,
            moderation_extra_review_keywords="achtung",
        )
    )
    status, reason = service.decide_status(_inp(title="ACHTUNG im Titel"))
    assert status == PipelineStatus.NEEDS_REVIEW
    assert reason == PublicationReviewReason.KEYWORD


def test_publication_service_fails_closed_without_verified_licence() -> None:
    service: PublicationService = PublicationService(
        app_settings=Settings(rss_allow_unverified_catalog_sources=False)
    )
    inp: PublicationDecisionInput = _inp()
    unsafe: PublicationDecisionInput = PublicationDecisionInput(
        confidence_score=inp.confidence_score,
        relevance_score=inp.relevance_score,
        is_new_cluster=inp.is_new_cluster,
        title=inp.title,
        summary=inp.summary,
        licence=None,
        licence_url=None,
        rights_verified=False,
        source_key="custom_feed",
    )

    status, reason = service.decide_status(unsafe)

    assert status == PipelineStatus.NEEDS_REVIEW
    assert reason == PublicationReviewReason.LICENCE


def test_licensed_publisher_can_auto_publish() -> None:
    service: PublicationService = PublicationService(
        app_settings=Settings(
            auto_publish_threshold=0.85,
            auto_publish_min_relevance=0.5,
            auto_publish_review_on_duplicate_cluster=False,
        )
    )

    status, reason = service.decide_status(_inp(source_key="bild"))

    assert status == PipelineStatus.PUBLISHED
    assert reason is None


def test_unlicensed_publisher_with_primary_source_stays_in_moderation() -> None:
    service: PublicationService = PublicationService(
        app_settings=Settings(
            auto_publish_threshold=0.1,
            auto_publish_min_relevance=0.1,
            auto_publish_review_on_duplicate_cluster=False,
            rss_allow_unverified_catalog_sources=True,
        )
    )

    for source_key in ("bild", "die_zeit", "spiegel", "tagesschau", "welt", "zdf"):
        status, reason = service.decide_status(
            PublicationDecisionInput(
                confidence_score=0.99,
                relevance_score=0.9,
                is_new_cluster=True,
                title="Titel",
                summary="Kurz",
                licence=None,
                licence_url=None,
                rights_verified=False,
                source_key=source_key,
                has_primary_source=True,
            )
        )

        assert status == PipelineStatus.NEEDS_REVIEW
        assert reason == PublicationReviewReason.LICENCE


def test_unlicensed_publisher_with_primary_source_still_reviews_low_confidence() -> None:
    service: PublicationService = PublicationService(
        app_settings=Settings(
            auto_publish_threshold=0.85,
            auto_publish_min_relevance=0.5,
            auto_publish_review_on_duplicate_cluster=False,
        )
    )
    status, reason = service.decide_status(
        PublicationDecisionInput(
            confidence_score=0.2,
            relevance_score=0.9,
            is_new_cluster=True,
            title="Titel",
            summary="Kurz",
            licence=None,
            licence_url=None,
            rights_verified=False,
            source_key="bild",
            has_primary_source=True,
        )
    )

    assert status == PipelineStatus.NEEDS_REVIEW
    assert reason == PublicationReviewReason.LICENCE


def test_publisher_without_primary_source_stays_in_moderation() -> None:
    service: PublicationService = PublicationService(
        app_settings=Settings(
            auto_publish_threshold=0.85,
            auto_publish_min_relevance=0.5,
            auto_publish_review_on_duplicate_cluster=False,
            rss_allow_unverified_catalog_sources=True,
        )
    )
    status, reason = service.decide_status(
        PublicationDecisionInput(
            confidence_score=0.99,
            relevance_score=0.9,
            is_new_cluster=True,
            title="Mindestlohn steigt",
            summary="Die Minijob-Grenze wird angepasst.",
            licence=None,
            licence_url=None,
            rights_verified=False,
            source_key="welt",
            has_primary_source=False,
        )
    )

    assert status == PipelineStatus.NEEDS_REVIEW
    assert reason == PublicationReviewReason.LICENCE


def test_sensitive_publisher_without_primary_source_needs_review() -> None:
    service: PublicationService = PublicationService(
        app_settings=Settings(
            auto_publish_threshold=0.1,
            auto_publish_min_relevance=0.1,
            auto_publish_review_on_duplicate_cluster=False,
            rss_allow_unverified_catalog_sources=True,
        )
    )
    status, reason = service.decide_status(
        PublicationDecisionInput(
            confidence_score=0.99,
            relevance_score=0.9,
            is_new_cluster=True,
            title="Messerangriff in Berlin",
            summary="Die Polizei sucht den Täter.",
            licence=None,
            licence_url=None,
            rights_verified=False,
            source_key="welt",
            has_primary_source=False,
        )
    )

    assert status == PipelineStatus.NEEDS_REVIEW
    assert reason == PublicationReviewReason.LICENCE


def test_sensitive_publisher_with_primary_source_stays_in_moderation() -> None:
    service: PublicationService = PublicationService(
        app_settings=Settings(
            auto_publish_threshold=0.85,
            auto_publish_min_relevance=0.5,
            auto_publish_review_on_duplicate_cluster=False,
        )
    )
    status, reason = service.decide_status(
        PublicationDecisionInput(
            confidence_score=0.99,
            relevance_score=0.9,
            is_new_cluster=True,
            title="Messerangriff in Berlin",
            summary="Die Polizei sucht den Täter.",
            licence=None,
            licence_url=None,
            rights_verified=False,
            source_key="welt",
            has_primary_source=True,
        )
    )

    assert status == PipelineStatus.NEEDS_REVIEW
    assert reason == PublicationReviewReason.LICENCE


def test_unverified_quota_allows_a_clear_new_story() -> None:
    service: PublicationService = PublicationService(
        app_settings=Settings(
            auto_publish_min_relevance=0.5,
            auto_publish_review_on_duplicate_cluster=True,
        )
    )
    blocked: bool = service.blocks_unverified_quota(
        PublicationDecisionInput(
            confidence_score=0.4,
            relevance_score=0.8,
            is_new_cluster=True,
            title="Mindestlohn steigt",
            summary="Die Grenze für Minijobs wird angepasst.",
            licence=None,
            licence_url=None,
            rights_verified=False,
            source_key="welt",
            has_primary_source=False,
        )
    )
    assert blocked is False


def test_unverified_quota_keeps_sensitive_followups_and_weak_items() -> None:
    service: PublicationService = PublicationService(
        app_settings=Settings(
            auto_publish_min_relevance=0.5,
            auto_publish_review_on_duplicate_cluster=True,
            moderation_extra_review_keywords="achtung",
        )
    )
    sensitive: bool = service.blocks_unverified_quota(
        PublicationDecisionInput(
            confidence_score=0.99,
            relevance_score=0.9,
            is_new_cluster=True,
            title="Messerangriff in Berlin",
            summary="Die Polizei sucht den Täter.",
            licence=None,
            licence_url=None,
            rights_verified=False,
            source_key="welt",
        )
    )
    followup: bool = service.blocks_unverified_quota(
        PublicationDecisionInput(
            confidence_score=0.99,
            relevance_score=0.9,
            is_new_cluster=False,
            title="Mindestlohn steigt",
            summary="Neue Details zur Grenze.",
            licence=None,
            licence_url=None,
            rights_verified=False,
            source_key="welt",
        )
    )
    weak: bool = service.blocks_unverified_quota(
        PublicationDecisionInput(
            confidence_score=0.99,
            relevance_score=0.2,
            is_new_cluster=True,
            title="Mindestlohn steigt",
            summary="Kurze Meldung.",
            licence=None,
            licence_url=None,
            rights_verified=False,
            source_key="welt",
        )
    )
    keyword: bool = service.blocks_unverified_quota(
        PublicationDecisionInput(
            confidence_score=0.99,
            relevance_score=0.9,
            is_new_cluster=True,
            title="ACHTUNG Mindestlohn",
            summary="Kurze Meldung.",
            licence=None,
            licence_url=None,
            rights_verified=False,
            source_key="welt",
        )
    )
    assert sensitive is True
    assert followup is True
    assert weak is True
    assert keyword is True


def test_sensitive_incident_publish_allows_a_new_attack() -> None:
    service: PublicationService = PublicationService(
        app_settings=Settings(
            auto_publish_min_relevance=0.5,
            auto_publish_review_on_duplicate_cluster=True,
            moderation_extra_review_keywords="achtung",
        )
    )
    fresh: bool = service.blocks_sensitive_incident_publish(
        PublicationDecisionInput(
            confidence_score=0.4,
            relevance_score=0.1,
            is_new_cluster=True,
            title="Messerangriff in Berlin",
            summary="Die Polizei sucht den Täter.",
            licence=None,
            licence_url=None,
            rights_verified=False,
            source_key="welt",
            has_primary_source=False,
        )
    )
    followup: bool = service.blocks_sensitive_incident_publish(
        PublicationDecisionInput(
            confidence_score=0.99,
            relevance_score=0.9,
            is_new_cluster=False,
            title="Messerangriff in Berlin",
            summary="Neue Details.",
            licence=None,
            licence_url=None,
            rights_verified=False,
            source_key="welt",
        )
    )
    keyword: bool = service.blocks_sensitive_incident_publish(
        PublicationDecisionInput(
            confidence_score=0.99,
            relevance_score=0.9,
            is_new_cluster=True,
            title="ACHTUNG Messerangriff",
            summary="Die Polizei sucht den Täter.",
            licence=None,
            licence_url=None,
            rights_verified=False,
            source_key="welt",
        )
    )
    assert fresh is False
    assert followup is True
    assert keyword is True
