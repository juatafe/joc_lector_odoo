# -*- coding: utf-8 -*-

import re
from collections import Counter


PRIVACY_DEFAULTS = {
    "controller_name": "",
    "controller_contact": "",
    "controller_address": "",
    "dpd_contact": "",
    "technical_provider_name": "Juan Bautista Talens Felis",
    "technical_contact": "juatafe@upv.es",
    "research_institution": "",
    "research_protocol_reference": "",
    "research_approved": False,
    "research_enabled": False,
    "evidence_upload_enabled": False,
    "legacy_api_enabled": False,
    "anonymous_book_statistics_enabled": True,
    "privacy_policy_version": "pendent d'aprovació",
    "privacy_policy_effective_date": "pendent d'aprovació",
}

SENSITIVE_REVIEW_PATTERNS = {
    "email": re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I),
    "telefon": re.compile(r"(?<!\d)(?:\+?34[ .-]?)?(?:\d[ .-]?){9}(?!\d)"),
    "url": re.compile(r"\b(?:https?://|www\.)\S+", re.I),
    "xarxa_social": re.compile(r"(?<!\w)@[A-Z0-9_\.]{2,30}\b", re.I),
    "possible_codi_acces": re.compile(r"\b(?=[A-Z0-9-]{6,16}\b)(?=.*[A-Z])(?=.*\d)[A-Z0-9-]+\b"),
}

PUBLIC_REVIEW_FIELDS = frozenset({
    "book_title",
    "book_author",
    "book_cover_url",
    "isbn",
    "review_text",
})

ANONYMOUS_BOOK_STATISTIC_FIELDS = frozenset({
    "isbn",
    "book_title",
    "book_author",
    "language",
    "category",
    "period",
    "validated_reading_count",
})

FORBIDDEN_STATISTIC_TERMS = frozenset({
    "student", "alumne", "nickname", "pseudonym", "class", "classe",
    "centre", "teacher", "professor", "review", "ressenya", "reading_id",
    "client_uid", "ip", "user_agent",
})


def get_privacy_config(env):
    parameters = env["ir.config_parameter"].sudo()
    values = {}
    for key, default in PRIVACY_DEFAULTS.items():
        raw = parameters.get_param("joc_lector.privacy.%s" % key)
        if isinstance(default, bool):
            values[key] = default if raw in (None, False) else (
                str(raw).strip().lower() in {"1", "true", "yes", "on"}
            )
        else:
            values[key] = raw if raw not in (None, False) else default
    if not values["research_approved"]:
        values["research_enabled"] = False
    return values


def detect_sensitive_review_content(text):
    value = (text or "").strip()
    return [name for name, pattern in SENSITIVE_REVIEW_PATTERNS.items() if pattern.search(value)]


def serialize_public_review(review):
    book = review.llibre_id
    payload = {
        "book_title": book.name or "",
        "book_author": book.autor or "",
        "book_cover_url": book.portada_url or "",
        "isbn": book.isbn or "",
        "review_text": review.text or "",
    }
    assert set(payload) == PUBLIC_REVIEW_FIELDS
    return payload


def serialize_anonymous_book_statistic(statistic):
    payload = {
        "isbn": statistic.isbn or "",
        "book_title": statistic.book_title or "",
        "book_author": statistic.book_author or "",
        "language": statistic.language or "",
        "category": statistic.category or "",
        "period": statistic.period or "",
        "validated_reading_count": statistic.validated_reading_count or 0,
    }
    assert set(payload) == ANONYMOUS_BOOK_STATISTIC_FIELDS
    return payload


def aggregate_counts(values, minimum_group_size=10):
    """Return non-reversible counts, suppressing every small cell."""
    counts = Counter(value for value in values if value not in (None, ""))
    return {
        str(label): count
        for label, count in sorted(counts.items(), key=lambda item: str(item[0]))
        if count >= minimum_group_size
    }


def build_research_aggregate(env, dimensions):
    config = get_privacy_config(env)
    if not config["research_enabled"] or not config["research_approved"]:
        raise PermissionError("La investigació no està autoritzada ni activada.")
    return {
        "minimum_group_size": 10,
        "dimensions": {
            key: aggregate_counts(values, minimum_group_size=10)
            for key, values in dimensions.items()
        },
    }
