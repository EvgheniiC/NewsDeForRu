from __future__ import annotations

import re

PUBLISHER_EDITORIAL_SOURCE_NAMES: dict[str, str] = {
    "bild": "BILD",
    "die_zeit": "ZEIT",
    "spiegel": "SPIEGEL",
    "tagesschau": "Tagesschau",
    "welt": "WELT",
    "zdf": "ZDF heute",
}

PUBLISHER_EDITORIAL_SOURCE_KEYS: frozenset[str] = frozenset(
    PUBLISHER_EDITORIAL_SOURCE_NAMES
)

_SENSITIVE_INCIDENT_TERMS: tuple[str, ...] = (
    "amok",
    "anschlag",
    "attacke",
    "explosion",
    "messer",
    "mord",
    "schlägerei",
    "schiesserei",
    "schießerei",
    "spreng",
    "töt",
    "überfahr",
)

# Bare "kampf" matches Meisterkampf, Titelkampf and Wahlkampf. Those are not attacks.
_NON_VIOLENT_KAMPF_TOKENS: frozenset[str] = frozenset(
    {
        "meisterkampf",
        "meisterkampfes",
        "meisterkampfs",
        "titelkampf",
        "titelkampfes",
        "titelkampfs",
        "wahlkampf",
        "wahlkampfes",
        "wahlkampfs",
        "wahlkämpfen",
        "abstiegskampf",
        "aufstiegskampf",
        "pokalkampf",
        "endkampf",
        "zweikampf",
        "zweikämpfe",
        "machtkampf",
        "konkurrenzkampf",
        "preiskampf",
        "existenzkampf",
        "überlebenskampf",
        "ueberlebenskampf",
    }
)
_STANDALONE_KAMPF_TOKENS: frozenset[str] = frozenset(
    {
        "kampf",
        "kämpfe",
        "kämpfen",
        "kampfes",
        "kampfs",
    }
)
_KAMPF_VIOLENCE_NEIGHBORS: frozenset[str] = frozenset(
    {
        "polizei",
        "messer",
        "schuss",
        "schüsse",
        "verletzt",
        "verletzte",
        "angriff",
        "schlägerei",
        "festgenommen",
    }
)
_NON_INCIDENT_STICH_TOKENS: frozenset[str] = frozenset(
    {
        "stichwahl",
        "stichwahlen",
        "stichprobe",
        "stichproben",
        "stichwort",
        "stichworte",
        "stichworten",
        "stichwörter",
        "stichwoerter",
    }
)
_WORD_RE: re.Pattern[str] = re.compile(r"[0-9a-zäöüß]+")


def normalize_source_key(source_key: str | None) -> str:
    """Return a stable source key for source-aware editorial rules."""
    return (source_key or "").strip().casefold()


def is_publisher_editorial_source(source_key: str | None) -> bool:
    """Whether a source requires the publisher-specific editorial workflow."""
    return normalize_source_key(source_key) in PUBLISHER_EDITORIAL_SOURCE_KEYS


def publisher_source_name(source_key: str | None) -> str:
    """Return a human-readable publisher name without trusting model input."""
    normalized: str = normalize_source_key(source_key)
    return PUBLISHER_EDITORIAL_SOURCE_NAMES.get(normalized, normalized or "источник")


def _incident_tokens(text: str) -> tuple[str, ...]:
    return tuple(_WORD_RE.findall(text))


def _token_has_kampf(token: str) -> bool:
    return "kampf" in token or "kämpf" in token


def _kampf_indicates_violence(tokens: tuple[str, ...]) -> bool:
    """True for a fight or street battle, not for a title race or election campaign."""
    kampf_tokens: tuple[str, ...] = tuple(token for token in tokens if _token_has_kampf(token))
    if not kampf_tokens:
        return False
    violent_compound: bool = any(
        token not in _NON_VIOLENT_KAMPF_TOKENS and token not in _STANDALONE_KAMPF_TOKENS
        for token in kampf_tokens
    )
    if violent_compound:
        return True
    standalone: bool = any(token in _STANDALONE_KAMPF_TOKENS for token in kampf_tokens)
    if not standalone:
        return False
    return any(token in _KAMPF_VIOLENCE_NEIGHBORS for token in tokens)


def _stich_indicates_violence(tokens: tuple[str, ...]) -> bool:
    """True for a stabbing. Stichwahl and Stichprobe stay ordinary news."""
    for token in tokens:
        if "stich" not in token:
            continue
        if token in _NON_INCIDENT_STICH_TOKENS:
            continue
        return True
    return False


def is_sensitive_incident(title: str, summary: str) -> bool:
    """Detect violence and major public-safety incidents in German RSS text."""
    text: str = f"{title}\n{summary}".casefold()
    if any(term in text for term in _SENSITIVE_INCIDENT_TERMS):
        return True
    tokens: tuple[str, ...] = _incident_tokens(text)
    if _kampf_indicates_violence(tokens):
        return True
    return _stich_indicates_violence(tokens)


def publisher_editorial_instructions(
    source_key: str | None,
    *,
    sensitive: bool,
) -> str:
    """Build instructions for an unlicensed publisher draft.

    The publisher has not sent written permission. The card names no source and
    contains no link. A per-topic quota may publish it; the rest stay in
    moderation. The title stays as short as a licensed card. The body is twice
    the previous moderation draft: eight or ten connected sentences, and four
    plain-language paragraphs.
    """
    source_name: str = publisher_source_name(source_key)
    sensitive_rules: str = ""
    if sensitive:
        sensitive_rules = (
            "Это сообщение о насилии или угрозе общественной безопасности. "
            "Не используй кликбейт и графические подробности. Не называй подозреваемого "
            "преступником до решения суда. Не предполагай мотив, гражданство, религию, "
            "миграционный статус, психическое состояние или терроризм. Сохраняй оговорки "
            "«предположительно» и «подозреваемый» и явно отмечай неизвестное. "
        )
    return (
        f"Входные данные — RSS-анонс издателя {source_name}, а не разрешение на цитирование. "
        "Создай самостоятельный редакционный черновик на русском языке только по явно "
        "указанным проверяемым фактам. Не переводи и не перефразируй текст предложение за "
        "предложением; не сохраняй исходную структуру, стиль или уникальные выводы. "
        "Не добавляй факты, контекст, цитаты или причинно-следственные связи, которых нет во "
        "входных данных. Не называй СМИ, полицию, партию, ведомство или другой источник. "
        "Не пиши «по данным», «сообщает» и «источник». Не вставляй ссылки и адреса сайтов. "
        "Заголовок оставь одной короткой строкой, без второго предложения. "
        "one_sentence_summary — 8–10 связных предложений: что произошло, кого это касается "
        "и что из этого следует. Это вдвое длиннее прежней сводки из 4–5 предложений. "
        "Раскрой все проверяемые факты из анонса, не сжимай их в короткий пересказ. "
        "Порядок фактов должен быть логичным. "
        "plain_language — те же факты простым языком, четырьмя абзацами, не короче "
        "one_sentence_summary. "
        "Если данных недостаточно, снизь confidence_score и прямо напиши, что сведения неполные. "
        f"{sensitive_rules}"
        "Не добавляй пометку, что карточка является черновиком."
    )
