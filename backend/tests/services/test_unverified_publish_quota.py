from app.services.unverified_publish_quota import (
    UnverifiedQuotaCandidate,
    select_incident_publish_ids,
    select_unverified_auto_publish_ids,
    unverified_quota_is_due,
)


def _candidate(
    processed_id: int,
    topic: str,
    importance: float,
    confidence: float = 0.5,
    *,
    is_urgent: bool = False,
) -> UnverifiedQuotaCandidate:
    return UnverifiedQuotaCandidate(
        processed_id=processed_id,
        topic=topic,
        importance_score=importance,
        confidence_score=confidence,
        is_urgent=is_urgent,
    )


def test_quota_keeps_three_highest_per_topic() -> None:
    selected: list[int] = select_unverified_auto_publish_ids(
        [
            _candidate(1, "politics", 4),
            _candidate(2, "politics", 9),
            _candidate(3, "politics", 7),
            _candidate(4, "politics", 8),
            _candidate(5, "economy", 6),
            _candidate(6, "life", 2, 0.2),
            _candidate(7, "life", 2, 0.9),
        ],
        per_topic=3,
    )

    assert selected == [5, 7, 6, 2, 4, 3]


def test_quota_publishes_fewer_when_a_topic_is_short() -> None:
    selected: list[int] = select_unverified_auto_publish_ids(
        [_candidate(1, "economy", 5)],
        per_topic=3,
    )

    assert selected == [1]


def test_quota_adds_urgent_cards_the_topic_cut_left_behind() -> None:
    selected: list[int] = select_unverified_auto_publish_ids(
        [
            _candidate(1, "politics", 10),
            _candidate(2, "politics", 9, is_urgent=True),
            _candidate(3, "politics", 8, is_urgent=True),
            _candidate(4, "politics", 7, is_urgent=True),
            _candidate(5, "politics", 6, is_urgent=True),
        ],
        per_topic=1,
        per_urgent=3,
    )

    assert selected == [1, 2, 3, 4]


def test_quota_skips_urgent_cards_already_chosen_for_a_topic() -> None:
    selected: list[int] = select_unverified_auto_publish_ids(
        [
            _candidate(1, "politics", 10, is_urgent=True),
            _candidate(2, "economy", 4, is_urgent=True),
        ],
        per_topic=1,
        per_urgent=3,
    )

    assert selected == [2, 1]


def test_quota_is_due_only_on_every_fifth_run() -> None:
    due: list[int] = [
        index for index in range(1, 18) if unverified_quota_is_due(index, every_n_runs=5)
    ]

    assert due == [5, 10, 15]


def test_incident_selection_keeps_the_highest_only() -> None:
    selected: list[int] = select_incident_publish_ids(
        [
            _candidate(1, "life", 4),
            _candidate(2, "politics", 9),
            _candidate(3, "economy", 7),
            _candidate(4, "life", 8),
        ],
        limit=3,
    )

    assert selected == [2, 4, 3]


def test_quota_zero_publishes_nothing() -> None:
    selected: list[int] = select_unverified_auto_publish_ids(
        [_candidate(1, "politics", 10)],
        per_topic=0,
    )

    assert selected == []
