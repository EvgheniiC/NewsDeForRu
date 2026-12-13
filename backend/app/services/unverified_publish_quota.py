"""Pick which unlicensed publisher cards leave moderation after one run."""

from dataclasses import dataclass
from datetime import timedelta

UNVERIFIED_QUOTA_COUNTER_KEY: str = "unverified_publish_quota"
# Topic tabs hide a card once its RSS time is older than this. Publishing
# anything older would leave it in the database and still off the feed.
UNVERIFIED_QUOTA_PUBLISHED_LOOKBACK: timedelta = timedelta(days=3)
# The urgent tab hides a card after two days. Incident cards published later
# than that would miss the tab they are meant for.
UNVERIFIED_INCIDENT_LOOKBACK: timedelta = timedelta(days=2)


@dataclass(frozen=True)
class UnverifiedQuotaCandidate:
    """One drafted card that may fill the per-topic or urgent auto-publish quota."""

    processed_id: int
    topic: str
    importance_score: float
    confidence_score: float
    is_urgent: bool = False


def unverified_quota_is_due(run_index: int, *, every_n_runs: int) -> bool:
    """Return True when this pipeline run should fill the unlicensed quota.

    ``run_index`` is 1 on the first completed run. A value of 1 for
    ``every_n_runs`` publishes on every run.
    """
    if every_n_runs <= 1:
        return run_index > 0
    return run_index > 0 and run_index % every_n_runs == 0


def _rank_quota_candidates(
    candidates: list[UnverifiedQuotaCandidate],
) -> list[UnverifiedQuotaCandidate]:
    """Highest importance first. Ties break on confidence, then on the smaller id."""
    return sorted(
        candidates,
        key=lambda item: (-item.importance_score, -item.confidence_score, item.processed_id),
    )


def select_unverified_auto_publish_ids(
    candidates: list[UnverifiedQuotaCandidate],
    *,
    per_topic: int,
    per_urgent: int = 0,
) -> list[int]:
    """Return topic quota ids, then extra urgent ids that the topic quota missed.

    A card already chosen for its topic is published once and does not consume
    an urgent slot. Urgent cards that lost the topic cut can still fill
    ``per_urgent``.
    """
    if not candidates:
        return []
    selected: list[int] = []
    if per_topic > 0:
        grouped: dict[str, list[UnverifiedQuotaCandidate]] = {}
        for candidate in candidates:
            grouped.setdefault(candidate.topic, []).append(candidate)
        for topic in sorted(grouped):
            ranked: list[UnverifiedQuotaCandidate] = _rank_quota_candidates(grouped[topic])
            selected.extend(item.processed_id for item in ranked[:per_topic])
    if per_urgent > 0:
        already: set[int] = set(selected)
        urgent_ranked: list[UnverifiedQuotaCandidate] = _rank_quota_candidates(
            [
                candidate
                for candidate in candidates
                if candidate.is_urgent and candidate.processed_id not in already
            ]
        )
        selected.extend(item.processed_id for item in urgent_ranked[:per_urgent])
    return selected


def select_incident_publish_ids(
    candidates: list[UnverifiedQuotaCandidate],
    *,
    limit: int,
) -> list[int]:
    """Return the highest-ranked violence or attack cards, up to ``limit``.

    These cards do not compete for a topic slot. One story still yields one card
    because follow-ups are removed before this ranking.
    """
    if limit <= 0 or not candidates:
        return []
    ranked: list[UnverifiedQuotaCandidate] = _rank_quota_candidates(candidates)
    return [item.processed_id for item in ranked[:limit]]
