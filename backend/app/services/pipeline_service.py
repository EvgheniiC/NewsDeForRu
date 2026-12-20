import logging
import re
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.core.config import settings as app_settings
from app.core.database import SessionLocal
from app.models.news import CoverTag, ImpactPresentation, NewsTopic, PipelineStatus, ProcessedNews, RawNewsItem
from app.repositories.job_lock_repository import JobLockRepository
from app.repositories.news_repository import NewsRepository
from app.schemas.llm_output import (
    fallback_after_validation_failure,
    is_denied_story_kind,
    is_validation_fallback,
)
from app.schemas.news import PipelineItemErrorDetail, PipelineRunResponse
from app.services.dedup_service import DedupService
from app.services.embedding_service import create_embedding_encoder
from app.services.llm_provider import LLMProvider, create_llm_provider
from app.services.data_europa_ingestion import DataEuropaIngestionService
from app.services.govdata_ingestion import GovDataIngestionService
from app.services.official_data_ingestion import (
    EurostatIngestionService,
    GenesisIngestionService,
    IngestionProvider,
)
from app.services.news_attribution import public_source_fields
from app.services.news_origin_policy import has_verified_licence
from app.services.publication_service import PublicationDecisionInput, PublicationService
from app.services.publisher_editorial import is_publisher_editorial_source, is_sensitive_incident
from app.services.unverified_publish_quota import (
    UNVERIFIED_INCIDENT_LOOKBACK,
    UNVERIFIED_QUOTA_COUNTER_KEY,
    UNVERIFIED_QUOTA_PUBLISHED_LOOKBACK,
    UnverifiedQuotaCandidate,
    select_incident_publish_ids,
    select_unverified_auto_publish_ids,
    unverified_quota_is_due,
)
from app.services.publisher_text_guard import guard_llm_output
from app.services.telegram_notifier import send_auto_published_notice
from app.services.push_notifier import send_urgent_push_notice
from app.services.relevance_filter_service import RelevanceFilterService, RelevanceResult
from app.services.rss_ingestion_service import IngestionStats, RSSIngestionService
from app.services.rss_sources import is_source_eligible_for_processing
from app.services.urgent_news import cover_allows_urgent, ev_is_urgent_news
from app.utils.url_fingerprint import url_fingerprint

logger: logging.Logger = logging.getLogger(__name__)

_MAX_ITEM_ERROR_DETAILS: int = 100
_STATISTIC_NUMBER_RE: re.Pattern[str] = re.compile(
    r"(?<![\w])(?P<number>\d[\d \u00a0]*(?:[.,]\d+)?)\s*(?P<percent>%?)"
)


def has_concrete_statistic(*texts: str) -> bool:
    """Reject date-only Eurostat copy while accepting values, indexes, and percentages."""
    for text in texts:
        for match in _STATISTIC_NUMBER_RE.finditer(text):
            raw_number: str = match.group("number").replace(" ", "").replace("\u00a0", "")
            if match.group("percent") or "," in raw_number or "." in raw_number:
                return True
            try:
                value: int = int(raw_number)
            except ValueError:
                continue
            if value > 31 and not 1900 <= value <= 2100:
                return True
    return False


@dataclass(frozen=True)
class _QuotaDraft:
    """Unlicensed card held for the end-of-run per-topic quota."""

    processed_id: int
    topic: str
    importance_score: float
    confidence_score: float
    is_urgent: bool
    title: str
    cover_tag: CoverTag | None
    summary: str
    source_url: str
    source_name: str
    changes_notice: str


def _quota_decision_input(
    row: ProcessedNews,
    raw: RawNewsItem,
    *,
    source_key: str,
    relevance_score: float,
    is_first_story: bool,
    has_primary_source: bool,
) -> PublicationDecisionInput:
    """Build the quota gate input from a card already stored for moderation."""
    return PublicationDecisionInput(
        confidence_score=row.confidence_score,
        relevance_score=relevance_score,
        is_new_cluster=is_first_story,
        title=raw.title,
        summary=raw.summary,
        licence=row.licence,
        licence_url=row.licence_url,
        rights_verified=row.rights_verified,
        source_key=source_key,
        has_primary_source=has_primary_source,
    )


def _is_first_story_card(row: ProcessedNews) -> bool:
    """True when this card opened the story cluster.

    A later retelling of the same story stays in moderation and does not take
    a second quota slot.
    """
    raw: RawNewsItem | None = row.raw_item
    if raw is None:
        return False
    if any(link.is_primary for link in raw.cluster_items):
        return True
    return row.cluster_id is None and not raw.cluster_items


@dataclass(frozen=True)
class PipelineContext:
    ingestion_providers: tuple[IngestionProvider, ...]
    relevance_filter: RelevanceFilterService
    dedup: DedupService
    llm_provider: LLMProvider
    publication: PublicationService


class PipelineService:
    def __init__(self, repository: NewsRepository) -> None:
        self.repository: NewsRepository = repository
        encoder = create_embedding_encoder()
        self.context: PipelineContext = PipelineContext(
            ingestion_providers=(
                RSSIngestionService(repository),
                GenesisIngestionService(repository),
                EurostatIngestionService(repository),
                GovDataIngestionService(repository),
                DataEuropaIngestionService(repository),
            ),
            relevance_filter=RelevanceFilterService(encoder),
            dedup=DedupService(encoder),
            llm_provider=create_llm_provider(),
            publication=PublicationService(),
        )

    def _dispatch_urgent_notice(
        self,
        *,
        processed_id: int,
        title: str,
        topic: NewsTopic,
        cover_tag: CoverTag | None,
        summary: str,
        source_url: str,
        source_name: str,
        changes_notice: str,
    ) -> None:
        """Send breaking-news Telegram and push for one card that just became public."""
        if app_settings.telegram_urgent_background_enabled:
            urgent_id: int = processed_id
            urgent_title: str = title
            urgent_topic: NewsTopic = topic
            urgent_cover_tag: CoverTag | None = cover_tag
            urgent_summary: str = summary
            urgent_source_url: str = source_url
            urgent_source_name: str = source_name
            urgent_changes_notice: str = changes_notice

            def _urgent_telegram_worker() -> None:
                try:
                    sent_bg: bool = send_auto_published_notice(
                        title_ru=urgent_title,
                        topic=urgent_topic,
                        cover_tag=urgent_cover_tag,
                        one_sentence_summary=urgent_summary,
                        source_url=urgent_source_url,
                        source_name=urgent_source_name,
                        changes_notice=urgent_changes_notice,
                        processed_id=urgent_id,
                        use_urgent_retries=True,
                    )
                    if not sent_bg:
                        return
                    with SessionLocal() as bg_session:
                        NewsRepository(bg_session).mark_telegram_notified(urgent_id)
                except Exception:
                    logger.exception(
                        "Background urgent Telegram failed processed_news_id=%s",
                        urgent_id,
                    )

            threading.Thread(
                target=_urgent_telegram_worker,
                daemon=True,
                name=f"telegram-urgent-{urgent_id}",
            ).start()
        else:
            sent_breaking: bool = send_auto_published_notice(
                title_ru=title,
                topic=topic,
                cover_tag=cover_tag,
                one_sentence_summary=summary,
                source_url=source_url,
                source_name=source_name,
                changes_notice=changes_notice,
                processed_id=processed_id,
                use_urgent_retries=True,
            )
            if sent_breaking:
                self.repository.mark_telegram_notified(processed_id)
        if app_settings.push_urgent_background_enabled:
            push_id: int = processed_id
            push_title: str = title
            push_summary: str = summary
            push_source_name: str = source_name
            push_source_url: str = source_url

            def _urgent_push_worker() -> None:
                try:
                    sent_push_bg: bool = send_urgent_push_notice(
                        title_ru=push_title,
                        one_sentence_summary=push_summary,
                        processed_id=push_id,
                        source_name=push_source_name,
                        source_url=push_source_url,
                        use_urgent_retries=True,
                    )
                    if not sent_push_bg:
                        return
                    with SessionLocal() as bg_session:
                        NewsRepository(bg_session).mark_push_notified(push_id)
                except Exception:
                    logger.exception(
                        "Background urgent push failed processed_news_id=%s",
                        push_id,
                    )

            threading.Thread(
                target=_urgent_push_worker,
                daemon=True,
                name=f"push-urgent-{push_id}",
            ).start()
        else:
            sent_push: bool = send_urgent_push_notice(
                title_ru=title,
                one_sentence_summary=summary,
                processed_id=processed_id,
                source_name=source_name,
                source_url=source_url,
                use_urgent_retries=True,
            )
            if sent_push:
                self.repository.mark_push_notified(processed_id)

    def _quota_draft_from_review(self, row: ProcessedNews) -> _QuotaDraft | None:
        """Return a quota candidate, or None when the waiting card fails a gate.

        The stored relevance score is the publisher bypass (always 1.0). Cards
        without a confirmed primary source are scored again so sport and
        celebrity items do not fill the quota.
        """
        raw: RawNewsItem | None = row.raw_item
        if raw is None or raw.source is None:
            return None
        source_key: str = raw.source.source_key
        if not is_publisher_editorial_source(source_key):
            return None
        if has_verified_licence(
            rights_verified=row.rights_verified,
            licence=row.licence,
            licence_url=row.licence_url,
        ):
            return None
        has_primary_source: bool = bool((raw.primary_source_url or "").strip())
        is_first_story: bool = _is_first_story_card(row)
        if self.context.publication.blocks_unverified_quota(
            _quota_decision_input(
                row,
                raw,
                source_key=source_key,
                relevance_score=1.0,
                is_first_story=is_first_story,
                has_primary_source=has_primary_source,
            )
        ):
            return None
        if not has_primary_source:
            measured: RelevanceResult = self.context.relevance_filter.evaluate(
                raw.title,
                raw.summary,
                source_key=source_key,
                apply_publisher_bypass=False,
            )
            if self.context.publication.blocks_unverified_quota(
                _quota_decision_input(
                    row,
                    raw,
                    source_key=source_key,
                    relevance_score=measured.score,
                    is_first_story=is_first_story,
                    has_primary_source=False,
                )
            ):
                return None
        public_name: str
        public_url: str
        public_name, public_url = public_source_fields(
            source_key=source_key,
            publisher_name=raw.source.name,
            publisher_url=raw.url,
            primary_source_url=raw.primary_source_url,
            primary_source_name=raw.primary_source_name,
            rights_verified=row.rights_verified,
            licence=row.licence,
            licence_url=row.licence_url,
        )
        return _QuotaDraft(
            processed_id=row.id,
            topic=row.topic.value,
            importance_score=float(row.importance_ai_score),
            confidence_score=row.confidence_score,
            is_urgent=row.is_urgent and cover_allows_urgent(row.cover_tag),
            title=row.title,
            cover_tag=row.cover_tag,
            summary=row.one_sentence_summary,
            source_url=public_url,
            source_name=public_name,
            changes_notice=row.changes_notice or "",
        )

    def _load_quota_drafts(self, published_since: datetime) -> list[_QuotaDraft]:
        """Load waiting publisher cards the feed can still show."""
        rows: list[ProcessedNews] = self.repository.list_unlicensed_publisher_reviews(
            published_since=published_since
        )
        drafts: list[_QuotaDraft] = []
        for row in rows:
            draft: _QuotaDraft | None = self._quota_draft_from_review(row)
            if draft is not None:
                drafts.append(draft)
        return drafts

    def _publish_unverified_quota(
        self,
        *,
        quota_due: bool,
        run_id: str,
        review_ids_this_run: set[int],
    ) -> int:
        """Publish the per-topic quota from the waiting queue.

        Returns how many of this run's own review cards were promoted. Cards
        drafted on earlier passes are published too, but they are not part of
        this run's processed counters.
        """
        if not quota_due:
            return 0
        per_topic: int = app_settings.unverified_auto_publish_per_topic
        if per_topic <= 0:
            return 0
        published_since: datetime = datetime.utcnow() - UNVERIFIED_QUOTA_PUBLISHED_LOOKBACK
        drafts: list[_QuotaDraft] = self._load_quota_drafts(published_since)
        selected_ids: list[int] = select_unverified_auto_publish_ids(
            [
                UnverifiedQuotaCandidate(
                    processed_id=draft.processed_id,
                    topic=draft.topic,
                    importance_score=draft.importance_score,
                    confidence_score=draft.confidence_score,
                    is_urgent=draft.is_urgent,
                )
                for draft in drafts
            ],
            per_topic=per_topic,
            per_urgent=per_topic,
        )
        promoted: int = self.repository.publish_without_moderation(selected_ids)
        this_run_promoted: int = min(
            promoted,
            sum(1 for item_id in selected_ids if item_id in review_ids_this_run),
        )
        if promoted:
            logger.info(
                "Unverified publisher quota published=%s backlog=%s per_topic=%s run_id=%s",
                promoted,
                promoted - this_run_promoted,
                per_topic,
                run_id,
            )
        selected_set: set[int] = set(selected_ids)
        for draft in drafts:
            if draft.processed_id not in selected_set or not draft.is_urgent:
                continue
            self._dispatch_urgent_notice(
                processed_id=draft.processed_id,
                title=draft.title,
                topic=NewsTopic(draft.topic),
                cover_tag=draft.cover_tag,
                summary=draft.summary,
                source_url=draft.source_url,
                source_name=draft.source_name,
                changes_notice=draft.changes_notice,
            )
        return this_run_promoted

    def _incident_draft_from_review(self, row: ProcessedNews) -> _QuotaDraft | None:
        """Return an attack card for the urgent feed, or None when it stays in review.

        Life-impact scoring is skipped. The card is marked urgent even when the
        breaking-news detector did not flag the German RSS text.
        """
        raw: RawNewsItem | None = row.raw_item
        if raw is None or raw.source is None:
            return None
        source_key: str = raw.source.source_key
        if not is_publisher_editorial_source(source_key):
            return None
        if not is_sensitive_incident(raw.title, raw.summary):
            return None
        if not cover_allows_urgent(row.cover_tag):
            return None
        if has_verified_licence(
            rights_verified=row.rights_verified,
            licence=row.licence,
            licence_url=row.licence_url,
        ):
            return None
        has_primary_source: bool = bool((raw.primary_source_url or "").strip())
        is_first_story: bool = _is_first_story_card(row)
        if self.context.publication.blocks_sensitive_incident_publish(
            _quota_decision_input(
                row,
                raw,
                source_key=source_key,
                relevance_score=1.0,
                is_first_story=is_first_story,
                has_primary_source=has_primary_source,
            )
        ):
            return None
        public_name: str
        public_url: str
        public_name, public_url = public_source_fields(
            source_key=source_key,
            publisher_name=raw.source.name,
            publisher_url=raw.url,
            primary_source_url=raw.primary_source_url,
            primary_source_name=raw.primary_source_name,
            rights_verified=row.rights_verified,
            licence=row.licence,
            licence_url=row.licence_url,
        )
        return _QuotaDraft(
            processed_id=row.id,
            topic=row.topic.value,
            importance_score=float(row.importance_ai_score),
            confidence_score=row.confidence_score,
            is_urgent=True,
            title=row.title,
            cover_tag=row.cover_tag,
            summary=row.one_sentence_summary,
            source_url=public_url,
            source_name=public_name,
            changes_notice=row.changes_notice or "",
        )

    def _publish_sensitive_incidents(
        self,
        *,
        run_id: str,
        review_ids_this_run: set[int],
    ) -> int:
        """Publish waiting attack stories onto the urgent feed on every run.

        Returns how many of this run's own review cards were promoted.
        """
        limit: int = app_settings.unverified_auto_publish_per_topic
        if limit <= 0:
            return 0
        published_since: datetime = datetime.utcnow() - UNVERIFIED_INCIDENT_LOOKBACK
        rows: list[ProcessedNews] = self.repository.list_unlicensed_publisher_reviews(
            published_since=published_since
        )
        drafts: list[_QuotaDraft] = []
        for row in rows:
            draft: _QuotaDraft | None = self._incident_draft_from_review(row)
            if draft is not None:
                drafts.append(draft)
        selected_ids: list[int] = select_incident_publish_ids(
            [
                UnverifiedQuotaCandidate(
                    processed_id=draft.processed_id,
                    topic=draft.topic,
                    importance_score=draft.importance_score,
                    confidence_score=draft.confidence_score,
                    is_urgent=True,
                )
                for draft in drafts
            ],
            limit=limit,
        )
        promoted: int = self.repository.publish_without_moderation(selected_ids, mark_urgent=True)
        this_run_promoted: int = min(
            promoted,
            sum(1 for item_id in selected_ids if item_id in review_ids_this_run),
        )
        if promoted:
            logger.info(
                "Sensitive incidents published=%s backlog=%s limit=%s run_id=%s",
                promoted,
                promoted - this_run_promoted,
                limit,
                run_id,
            )
        selected_set: set[int] = set(selected_ids)
        for draft in drafts:
            if draft.processed_id not in selected_set:
                continue
            self._dispatch_urgent_notice(
                processed_id=draft.processed_id,
                title=draft.title,
                topic=NewsTopic(draft.topic),
                cover_tag=draft.cover_tag,
                summary=draft.summary,
                source_url=draft.source_url,
                source_name=draft.source_name,
                changes_notice=draft.changes_notice,
            )
        return this_run_promoted

    def run(self, run_id: str) -> PipelineRunResponse:
        provider_stats: tuple[IngestionStats, ...] = tuple(
            provider.run() for provider in self.context.ingestion_providers
        )
        ingestion_stats: IngestionStats = IngestionStats(
            fetched=sum(item.fetched for item in provider_stats),
            feeds_failed=sum(item.feeds_failed for item in provider_stats),
        )
        requeued_breaking: int = self.repository.requeue_filtered_breaking_news(
            lookback=timedelta(hours=48),
        )
        if requeued_breaking:
            logger.info(
                "requeued filtered breaking news count=%s run_id=%s",
                requeued_breaking,
                run_id,
            )
        requeued_official: int = self.repository.requeue_filtered_official_data(
            lookback=timedelta(hours=48),
        )
        if requeued_official:
            logger.info(
                "requeued filtered official data count=%s run_id=%s",
                requeued_official,
                run_id,
            )
        requeued_publishers: int = self.repository.requeue_filtered_publisher_sources(
            lookback=timedelta(hours=48),
        )
        if requeued_publishers:
            logger.info(
                "requeued filtered publisher rss count=%s run_id=%s",
                requeued_publishers,
                run_id,
            )
        filtered_out: int = 0
        clustered: int = 0
        processed_count: int = 0
        published: int = 0
        needs_review: int = 0
        review_ids_this_run: set[int] = set()
        item_errors: int = 0
        item_error_details: list[PipelineItemErrorDetail] = []
        details_truncated_logged: bool = False

        raw_items: list[RawNewsItem] = self.repository.list_raw_items_for_processing()
        for raw_item in raw_items:
            source_key: str | None = (
                raw_item.source.source_key if raw_item.source is not None else None
            )
            if not is_source_eligible_for_processing(
                source_key,
                rights_verified=raw_item.rights_verified,
                enabled_source_keys=app_settings.rss_enabled_source_keys,
                allow_unverified=app_settings.rss_allow_unverified_catalog_sources,
            ):
                filtered_out += 1
                self.repository.update_raw_status(
                    raw_item=raw_item,
                    status=PipelineStatus.FILTERED_OUT,
                    relevance_score=0.0,
                    relevance_reason="source_not_enabled",
                )
                continue
            relevance = self.context.relevance_filter.evaluate(
                raw_item.title,
                raw_item.summary,
                source_key=source_key,
            )
            if not relevance.is_relevant:
                filtered_out += 1
                self.repository.update_raw_status(
                    raw_item=raw_item,
                    status=PipelineStatus.FILTERED_OUT,
                    relevance_score=relevance.score,
                    relevance_reason=relevance.reason,
                )
                continue

            dedup_result = self.context.dedup.assign_cluster(
                self.repository,
                raw_item.title,
                raw_item.summary,
            )
            clustered += 1
            self.repository.update_raw_status(
                raw_item=raw_item,
                status=PipelineStatus.CLUSTERED,
                relevance_score=relevance.score,
                relevance_reason=relevance.reason,
                cluster_key=dedup_result.cluster_key,
            )
            cluster = self.repository.upsert_cluster(
                cluster_key=dedup_result.cluster_key,
                canonical_title=raw_item.title,
                summary=raw_item.summary,
            )
            previous_cluster_size: int = cluster.size
            self.repository.attach_raw_to_cluster(
                raw_item=raw_item,
                cluster=cluster,
                similarity_score=dedup_result.similarity,
            )
            embedding_list: list[float] = list(dedup_result.embedding)
            if dedup_result.is_new_cluster:
                self.repository.set_cluster_centroid_embedding(cluster.id, embedding_list)
            else:
                self.repository.merge_cluster_centroid_embedding(
                    cluster.id,
                    embedding_list,
                    previous_cluster_size,
                )

            publisher_item: bool = is_publisher_editorial_source(source_key)
            primary_url: str = (raw_item.primary_source_url or "").strip()
            primary_name: str = (raw_item.primary_source_name or "").strip()
            has_primary_source: bool = bool(primary_url) if publisher_item else True
            publisher_name: str = raw_item.source.name if raw_item.source is not None else ""
            public_name: str
            public_url: str
            public_name, public_url = public_source_fields(
                source_key=source_key,
                publisher_name=publisher_name,
                publisher_url=raw_item.url,
                primary_source_url=primary_url or None,
                primary_source_name=primary_name or None,
                rights_verified=raw_item.rights_verified,
                licence=raw_item.licence,
                licence_url=raw_item.licence_url,
            )
            try:
                llm_output = self.context.llm_provider.process_news(
                    raw_item.title,
                    raw_item.summary,
                    source_key=source_key,
                    primary_source_name=primary_name or None if publisher_item else None,
                    primary_source_url=primary_url or None if publisher_item else None,
                    rights_verified=raw_item.rights_verified,
                    licence=raw_item.licence,
                    licence_url=raw_item.licence_url,
                )
            except Exception as e:
                source_key: str = raw_item.source.source_key if raw_item.source is not None else ""
                fp: str = url_fingerprint(raw_item.url)
                err_name: str = type(e).__name__
                logger.exception(
                    "LLM step failed raw_item_id=%s source_key=%s pipeline_step=llm "
                    "error_type=%s url_fingerprint=%s",
                    raw_item.id,
                    source_key,
                    err_name,
                    fp,
                )
                llm_output = fallback_after_validation_failure()
                item_errors += 1
                if len(item_error_details) < _MAX_ITEM_ERROR_DETAILS:
                    item_error_details.append(
                        PipelineItemErrorDetail(
                            raw_item_id=raw_item.id,
                            source_key=source_key,
                            pipeline_step="llm",
                            error_type=err_name,
                            url_fingerprint=fp,
                            cluster_id=cluster.id,
                        )
                    )
                elif not details_truncated_logged:
                    logger.warning(
                        "pipeline item_error_details capped at %s for run_id=%s",
                        _MAX_ITEM_ERROR_DETAILS,
                        run_id,
                    )
                    details_truncated_logged = True
            llm_output, overlap = guard_llm_output(
                source_title=raw_item.title,
                source_summary=raw_item.summary,
                output=llm_output,
            )
            if overlap.is_suspicious:
                logger.warning(
                    "Publisher text overlap blocked raw_item_id=%s max_ratio=%.3f "
                    "longest_match_words=%s longest_match_chars=%s",
                    raw_item.id,
                    overlap.max_similarity_ratio,
                    overlap.longest_match_words,
                    overlap.longest_match_chars,
                )
            # Empty placeholder cards only clutter moderation; drop them instead.
            if is_validation_fallback(llm_output):
                fallback_reason: str = (
                    "llm_validation_fallback_overlap"
                    if overlap.is_suspicious
                    else "llm_validation_fallback"
                )
                logger.warning(
                    "Skipping unusable LLM fallback card raw_item_id=%s reason=%s",
                    raw_item.id,
                    fallback_reason,
                )
                filtered_out += 1
                self.repository.update_raw_status(
                    raw_item=raw_item,
                    status=PipelineStatus.FILTERED_OUT,
                    relevance_score=relevance.score,
                    relevance_reason=fallback_reason,
                    cluster_key=dedup_result.cluster_key,
                )
                continue
            if is_denied_story_kind(llm_output.story_kind):
                story_reason: str = f"story_kind:{llm_output.story_kind}"
                logger.info(
                    "Skipping non-news story kind raw_item_id=%s reason=%s",
                    raw_item.id,
                    story_reason,
                )
                filtered_out += 1
                self.repository.update_raw_status(
                    raw_item=raw_item,
                    status=PipelineStatus.FILTERED_OUT,
                    relevance_score=relevance.score,
                    relevance_reason=story_reason,
                    cluster_key=dedup_result.cluster_key,
                )
                continue
            # The publisher bypass marks every catalog item relevant so it can be
            # drafted. Auto-publish without a primary source still requires a real
            # life-impact score, otherwise sport and celebrity items would pass.
            publication_relevance: RelevanceResult = relevance
            if publisher_item and not has_primary_source:
                publication_relevance = self.context.relevance_filter.evaluate(
                    raw_item.title,
                    raw_item.summary,
                    source_key=source_key,
                    apply_publisher_bypass=False,
                )
            decision_inp = PublicationDecisionInput(
                confidence_score=llm_output.confidence_score,
                relevance_score=publication_relevance.score,
                is_new_cluster=dedup_result.is_new_cluster,
                title=raw_item.title,
                summary=raw_item.summary,
                licence=raw_item.licence,
                licence_url=raw_item.licence_url,
                rights_verified=raw_item.rights_verified,
                source_key=source_key,
                has_primary_source=has_primary_source,
            )
            publication_status, _reason = self.context.publication.decide_status(decision_inp)
            if (
                source_key == "eurostat"
                and publication_status == PipelineStatus.PUBLISHED
                and not has_concrete_statistic(
                    llm_output.one_sentence_summary,
                    llm_output.plain_language,
                    llm_output.bonus_block,
                    llm_output.impact_unified,
                )
            ):
                logger.warning(
                    "Eurostat card held for review: no concrete statistic raw_item_id=%s",
                    raw_item.id,
                )
                publication_status = PipelineStatus.NEEDS_REVIEW
            if publication_status == PipelineStatus.PUBLISHED:
                published += 1
            else:
                needs_review += 1

            topic: NewsTopic = NewsTopic(llm_output.topic)
            cover_tag: CoverTag = CoverTag(llm_output.cover_tag)
            is_urgent: bool = ev_is_urgent_news(
                raw_item.title,
                raw_item.summary,
                llm_output,
                published_at=raw_item.published_at,
            )
            if not cover_allows_urgent(cover_tag):
                is_urgent = False
            # Do not store publisher preview URLs (Urheberrecht); app uses topic stock covers.
            processed_item = ProcessedNews(
                raw_item_id=raw_item.id,
                title=llm_output.title,
                one_sentence_summary=llm_output.one_sentence_summary,
                plain_language=llm_output.plain_language,
                impact_presentation=ImpactPresentation(llm_output.impact_presentation),
                impact_unified=llm_output.impact_unified,
                impact_owner=llm_output.impact_owner,
                impact_tenant=llm_output.impact_tenant,
                impact_buyer=llm_output.impact_buyer,
                action_items=llm_output.action_items,
                bonus_block=llm_output.bonus_block,
                spoiler=llm_output.spoiler,
                source_url=public_url if publisher_item else (public_url or raw_item.url),
                original_title=raw_item.title,
                original_language=raw_item.original_language,
                retrieved_at=raw_item.retrieved_at,
                licence=raw_item.licence,
                licence_url=raw_item.licence_url,
                copyright_holder=raw_item.copyright_holder,
                is_translated=raw_item.is_translated,
                is_ai_summarised=raw_item.is_ai_summarised,
                changes_notice=raw_item.changes_notice,
                third_party_material_excluded=raw_item.third_party_material_excluded,
                source_revision=raw_item.source_revision,
                rights_verified=raw_item.rights_verified,
                image_url=None,
                confidence_score=llm_output.confidence_score,
                importance_ai_score=llm_output.importance_score,
                cluster_id=cluster.id,
                publication_status=publication_status,
                read_time_minutes=2,
                topic=topic,
                cover_tag=cover_tag,
                is_urgent=is_urgent,
                is_positive=llm_output.is_positive,
            )
            saved: ProcessedNews = self.repository.create_processed_news(processed_item)
            if publication_status != PipelineStatus.PUBLISHED:
                review_ids_this_run.add(saved.id)
            if publication_status == PipelineStatus.PUBLISHED and is_urgent:
                notice_url: str = public_url if publisher_item else saved.source_url
                notice_name: str = public_name if publisher_item else publisher_name
                self._dispatch_urgent_notice(
                    processed_id=saved.id,
                    title=saved.title,
                    topic=saved.topic,
                    cover_tag=saved.cover_tag,
                    summary=saved.one_sentence_summary,
                    source_url=notice_url,
                    source_name=notice_name,
                    changes_notice=saved.changes_notice or "",
                )
            self.repository.update_raw_status(
                raw_item=raw_item,
                status=PipelineStatus.PROCESSED,
                relevance_score=relevance.score,
                relevance_reason=relevance.reason,
                cluster_key=dedup_result.cluster_key,
            )
            processed_count += 1

        quota_run_index: int = JobLockRepository(self.repository.db_session).advance_counter(
            UNVERIFIED_QUOTA_COUNTER_KEY
        )
        quota_due: bool = unverified_quota_is_due(
            quota_run_index,
            every_n_runs=app_settings.unverified_auto_publish_every_n_runs,
        )
        if not quota_due:
            logger.info(
                "Unverified publisher quota skipped run_index=%s every_n_runs=%s run_id=%s",
                quota_run_index,
                app_settings.unverified_auto_publish_every_n_runs,
                run_id,
            )
        incident_promoted: int = self._publish_sensitive_incidents(
            run_id=run_id,
            review_ids_this_run=review_ids_this_run,
        )
        promoted_this_run: int = self._publish_unverified_quota(
            quota_due=quota_due,
            run_id=run_id,
            review_ids_this_run=review_ids_this_run,
        )
        published += incident_promoted + promoted_this_run
        needs_review -= incident_promoted + promoted_this_run

        out: PipelineRunResponse = PipelineRunResponse(
            fetched=ingestion_stats.fetched,
            feeds_failed=ingestion_stats.feeds_failed,
            filtered_out=filtered_out,
            clustered=clustered,
            processed=processed_count,
            published=published,
            needs_review=needs_review,
            item_errors=item_errors,
            run_id=run_id,
            item_error_details=item_error_details,
        )
        logger.info(
            "Pipeline finished run_id=%s fetched=%s feeds_failed=%s filtered=%s "
            "clustered=%s processed=%s published=%s needs_review=%s item_errors=%s",
            run_id,
            out.fetched,
            out.feeds_failed,
            out.filtered_out,
            out.clustered,
            out.processed,
            out.published,
            out.needs_review,
            out.item_errors,
        )
        return out
