from app.models.news import CoverTag
from app.services.publisher_editorial import is_sensitive_incident
from app.services.urgent_news import cover_allows_urgent


def test_meisterkampf_is_not_a_sensitive_incident() -> None:
    assert (
        is_sensitive_incident(
            "BVB: Schwankende Stars werden zum Problem im Meisterkampf",
            "Dortmunds Kader ist nur dann gut genug für den Titel.",
        )
        is False
    )


def test_titel_kampf_hyphen_is_not_a_sensitive_incident() -> None:
    assert (
        is_sensitive_incident(
            "Kovac schwört den BVB auf den Meisterkampf ein",
            "Es hat Einfluss auf den Titel-Kampf.",
        )
        is False
    )


def test_wahlkampf_is_not_a_sensitive_incident() -> None:
    assert is_sensitive_incident("Start in den Wahlkampf", "Die Parteien touren durch das Land.") is False


def test_stichwahl_is_not_a_sensitive_incident() -> None:
    assert is_sensitive_incident("Stichwahl in Dresden", "Die Bürger stimmen erneut ab.") is False


def test_messerangriff_is_a_sensitive_incident() -> None:
    assert is_sensitive_incident("Messerangriff in Berlin", "Die Polizei sucht den Täter.") is True


def test_kampf_with_police_is_a_sensitive_incident() -> None:
    assert is_sensitive_incident("Kampf mit der Polizei", "Mehrere Beamte wurden verletzt.") is True


def test_strassenkampf_is_a_sensitive_incident() -> None:
    assert is_sensitive_incident("Straßenkampf in Leipzig", "Die Lage ist unübersichtlich.") is True


def test_sport_cover_cannot_be_urgent() -> None:
    assert cover_allows_urgent(CoverTag.SPORT) is False
    assert cover_allows_urgent(CoverTag.SECURITY) is True
    assert cover_allows_urgent(None) is True
