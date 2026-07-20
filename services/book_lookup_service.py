# -*- coding: utf-8 -*-

import json
import re
import unicodedata
import urllib.parse
import urllib.request

from .rebeca_lookup_service import lookup_rebeca


OPENLIBRARY_BOOKS_API = "https://openlibrary.org/api/books"
OPENLIBRARY_SEARCH_API = "https://openlibrary.org/search.json"
USER_AGENT = "JocLectorBookLookup/0.1"


def clean_isbn(value):
    return re.sub(r"[^0-9Xx]", "", value or "").upper()


def isbn13_check_digit(first12):
    total = sum(
        int(char) * (1 if index % 2 == 0 else 3)
        for index, char in enumerate(first12)
    )
    return str((10 - (total % 10)) % 10)


def is_valid_isbn13(isbn):
    isbn = clean_isbn(isbn)
    return len(isbn) == 13 and isbn.isdigit() and isbn13_check_digit(isbn[:12]) == isbn[-1]


def suggest_isbn13(isbn):
    isbn = clean_isbn(isbn)
    if len(isbn) == 13 and isbn[:12].isdigit():
        return isbn[:12] + isbn13_check_digit(isbn[:12])
    return None


def extract_year(value):
    if not value:
        return None
    match = re.search(r"(19|20)\d{2}", str(value))
    return match.group(0) if match else None


def fold_text(value):
    value = value or ""
    value = unicodedata.normalize("NFD", value)
    value = "".join(char for char in value if unicodedata.category(char) != "Mn")
    return re.sub(r"\s+", " ", value).strip()


def normalized_text(value):
    return re.sub(r"[^a-z0-9]+", " ", fold_text(value).lower()).strip()


def clean_author(value):
    value = re.sub(r"[\s,;:(]+$", "", fold_text(value or "")).strip()
    if value.count(",") == 1:
        surname, given = (part.strip() for part in value.split(",", 1))
        if surname and given:
            value = "%s %s" % (given, surname)
    return value


def unique_values(values):
    unique = []
    seen = set()
    for value in values or []:
        value = fold_text(value)
        key = normalized_text(value)
        if value and key and key not in seen:
            seen.add(key)
            unique.append(value)
    return unique


def preferred_language(values):
    aliases = {
        "val": "val", "valencià": "val", "valencia": "val",
        "cat": "ca", "ca": "ca", "català": "ca", "catala": "ca",
        "spa": "es", "es": "es", "castellano": "es", "castellà": "es",
        "fre": "fr", "fra": "fr", "fr": "fr",
        "eng": "en", "en": "en",
    }
    normalized = [aliases.get(normalized_text(value), normalized_text(value)) for value in values or []]
    for preferred in ("val", "ca", "es"):
        if preferred in normalized:
            return preferred
    return next((value for value in normalized if value), None)


def preferred_isbn(values):
    cleaned = unique_values(clean_isbn(value) for value in values or [])
    return next((value for value in cleaned if len(value) == 13), None) or (
        cleaned[0] if cleaned else None
    )


def text_tokens(value):
    value = fold_text(value).lower()
    tokens = re.findall(r"[a-z0-9]+", value)
    stopwords = {
        "el", "la", "los", "las", "un", "una", "unos", "unas",
        "de", "del", "al", "y", "o", "en", "con", "por", "para",
        "the", "and", "of",
    }
    return [token for token in tokens if len(token) > 2 and token not in stopwords]


def book_haystack(book):
    parts = [
        book.get("title") or "",
        book.get("subtitle") or "",
        " ".join(book.get("authors") or []),
        book.get("publisher") or "",
        " ".join(book.get("subjects") or []),
    ]
    return fold_text(" ".join(parts)).lower()


def result_matches_query(book, query):
    if query.get("isbn"):
        return True

    haystack = book_haystack(book)
    title_text = fold_text(book.get("title") or "").lower()

    author = query.get("author")
    if author:
        author_tokens = text_tokens(author)
        if author_tokens and not all(token in haystack for token in author_tokens):
            return False

    query_text = query.get("title") or query.get("q")
    if query_text:
        query_tokens = text_tokens(query_text)
        if query_tokens:
            present = [token for token in query_tokens if token in haystack]
            present_in_title = [token for token in query_tokens if token in title_text]
            min_hits = max(1, (len(query_tokens) + 1) // 2)
            if len(present) < min_hits:
                return False
            if query.get("q") and not author and not present_in_title:
                return False
    return True


def http_get_json(url, params):
    full_url = "%s?%s" % (url, urllib.parse.urlencode(params))
    request = urllib.request.Request(
        full_url,
        headers={
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
    )
    with urllib.request.urlopen(request, timeout=12) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return json.loads(response.read().decode(charset))


def normalize_openlibrary_books_item(isbn13, item):
    cover = item.get("cover") or {}
    publish_date = item.get("publish_date")
    return {
        "source": "openlibrary_books",
        "source_id": item.get("key"),
        "isbn13": isbn13,
        "isbn": [isbn13],
        "title": item.get("title"),
        "subtitle": item.get("subtitle"),
        "authors": [
            author.get("name")
            for author in item.get("authors", [])
            if author.get("name")
        ],
        "publisher": ", ".join(
            publisher.get("name")
            for publisher in item.get("publishers", [])
            if publisher.get("name")
        ) or None,
        "publish_date": publish_date,
        "year": extract_year(publish_date),
        "pages": item.get("number_of_pages"),
        "subjects": [
            subject.get("name")
            for subject in item.get("subjects", [])
            if subject.get("name")
        ],
        "cover_url": cover.get("large") or cover.get("medium") or cover.get("small"),
        "source_url": item.get("url"),
    }


def openlibrary_by_isbn(isbn13):
    data = http_get_json(
        OPENLIBRARY_BOOKS_API,
        {
            "bibkeys": "ISBN:%s" % isbn13,
            "format": "json",
            "jscmd": "data",
        },
    )
    item = data.get("ISBN:%s" % isbn13)
    return [normalize_openlibrary_books_item(isbn13, item)] if item else []


def normalize_openlibrary_search_item(item):
    isbn_values = []
    for value in item.get("isbn") or []:
        isbn = clean_isbn(value)
        if isbn and isbn not in isbn_values:
            isbn_values.append(isbn)

    cover_i = item.get("cover_i")
    year = str(item.get("first_publish_year")) if item.get("first_publish_year") else None
    subjects = []
    for source in (item.get("subject_facet"), item.get("subject")):
        if isinstance(source, list):
            for subject in source:
                if subject and subject not in subjects:
                    subjects.append(subject)
    publishers = unique_values(item.get("publisher") or [])
    languages = unique_values(item.get("language") or [])
    return {
        "source": "openlibrary_search",
        "source_id": item.get("key"),
        "isbn13": next((isbn for isbn in isbn_values if len(isbn) == 13), None),
        "isbn": isbn_values[:10],
        "isbn_total_count": len(isbn_values),
        "title": item.get("title"),
        "subtitle": None,
        "authors": item.get("author_name") or [],
        # Search documents describe a work and may contain hundreds of values.
        # Keep one compact representative value; editions remain separate below.
        "publisher": publishers[0] if publishers else None,
        "publishers": publishers[:20],
        "publish_date": year,
        "year": year,
        "pages": None,
        # This list belongs to the whole Open Library work, not to a specific
        # edition. Only expose it as edition language when it is unambiguous.
        "language": preferred_language(languages) if len(languages) == 1 else None,
        "languages": languages[:10],
        "subjects": subjects,
        "cover_url": "https://covers.openlibrary.org/b/id/%s-L.jpg" % cover_i if cover_i else None,
        "source_url": "https://openlibrary.org%s" % item.get("key") if item.get("key") else None,
    }


def openlibrary_search(isbn=None, title=None, author=None, q=None, max_results=5):
    params = {
        "fields": "key,title,author_name,publisher,first_publish_year,isbn,language,cover_i,subject,subject_facet",
        "limit": max(1, int(max_results or 5)),
    }
    if isbn:
        params["isbn"] = isbn
    elif title or author:
        if title:
            params["title"] = title
        if author:
            params["author"] = author
    elif q:
        params["q"] = q
    else:
        return []

    data = http_get_json(OPENLIBRARY_SEARCH_API, params)
    return [normalize_openlibrary_search_item(item) for item in data.get("docs", [])]


def dedupe_key(book):
    isbn13 = clean_isbn(book.get("isbn13"))
    if isbn13:
        return "isbn:%s" % isbn13
    title = fold_text(book.get("title") or "").lower()
    author = fold_text((book.get("authors") or [""])[0]).lower()
    year = book.get("year") or ""
    return "text:%s|%s|%s" % (title, author, year)


def normalize_book(book):
    result = dict(book)
    result["title"] = fold_text(result.get("title"))
    result["authors"] = unique_values(clean_author(author) for author in result.get("authors") or [])
    publishers = result.get("publishers") or [result.get("publisher")]
    result["publishers"] = unique_values(publishers)[:20]
    result["publisher"] = result["publishers"][0] if result["publishers"] else None
    isbn_values = result.get("isbn") or []
    result["isbn"] = unique_values(clean_isbn(value) for value in isbn_values)[:20]
    result["isbn13"] = preferred_isbn(
        [result.get("isbn13")] + result["isbn"]
    )
    result["language"] = preferred_language([result.get("language")])
    return result


def work_key(book):
    title = normalized_text(book.get("title"))
    author = normalized_text((book.get("authors") or [""])[0])
    return "%s|%s" % (title, author)


def edition_score(book, query_text):
    language_scores = {"val": 500, "ca": 400, "es": 300}
    title = normalized_text(book.get("title"))
    query = normalized_text(query_text)
    score = language_scores.get(book.get("language"), 0)
    if query and title == query:
        score += 500
    elif query and title.startswith(query):
        score += 250
    elif query and query in title:
        score += 100
    score += 60 if book.get("isbn13") else 0
    score += 30 if book.get("publisher") else 0
    score += 20 if book.get("year") else 0
    score += 15 if book.get("cover_url") else 0
    return score


def group_works(results, query_text):
    groups = {}
    for raw_book in results:
        book = normalize_book(raw_book)
        key = work_key(book)
        editions = groups.setdefault(key, [])
        duplicate = next(
            (
                edition for edition in editions
                if book.get("isbn13") and edition.get("isbn13") == book.get("isbn13")
            ),
            None,
        )
        if duplicate is None:
            editions.append(book)
        else:
            duplicate["sources"] = unique_values(
                (duplicate.get("sources") or [duplicate.get("source")])
                + (book.get("sources") or [book.get("source")])
            )

    grouped = []
    normalized_query = normalized_text(query_text)
    for editions in groups.values():
        editions.sort(key=lambda item: edition_score(item, query_text), reverse=True)
        best = dict(editions[0])
        best["editions"] = editions
        best["edition_count"] = len(editions)
        best["match_type"] = (
            "exact" if normalized_text(best.get("title")) == normalized_query else "related"
        )
        best["relevance_score"] = edition_score(best, query_text)
        grouped.append(best)
    grouped.sort(key=lambda item: item["relevance_score"], reverse=True)
    return grouped


def merge_results(results):
    merged = {}
    for book in results:
        key = dedupe_key(book)
        source = book.get("source")
        if key not in merged:
            merged[key] = dict(book)
            merged[key]["sources"] = [source] if source else []
            continue

        existing = merged[key]
        if source and source not in existing["sources"]:
            existing["sources"].append(source)

        for field in [
            "isbn13", "title", "subtitle", "publisher", "publish_date",
            "year", "pages", "source_url",
        ]:
            if not existing.get(field) and book.get(field):
                existing[field] = book[field]

        if not existing.get("cover_url") and book.get("cover_url"):
            existing["cover_url"] = book["cover_url"]

        if not existing.get("authors") and book.get("authors"):
            existing["authors"] = book["authors"]

        existing_isbn = existing.get("isbn") or []
        for isbn in book.get("isbn") or []:
            if isbn not in existing_isbn:
                existing_isbn.append(isbn)
        existing["isbn"] = existing_isbn[:10]
        if book.get("isbn_total_count"):
            existing["isbn_total_count"] = max(
                int(existing.get("isbn_total_count") or len(existing_isbn)),
                int(book.get("isbn_total_count") or 0),
            )

        if book.get("subjects"):
            subjects = existing.get("subjects") or []
            for subject in book["subjects"]:
                if subject not in subjects:
                    subjects.append(subject)
            existing["subjects"] = subjects
    return list(merged.values())


def _add_warning(warnings, warning):
    if warning not in warnings:
        warnings.append(warning)


def _append_rebeca_results(all_results, warnings, **kwargs):
    try:
        result = lookup_rebeca(**kwargs)
    except Exception as exc:
        _add_warning(warnings, {"source": "rebeca", "code": "rebeca_error", "error": str(exc)})
        return []

    if result.get("error") == "rebeca_unavailable":
        _add_warning(warnings, {"source": "rebeca", "code": "rebeca_unavailable"})
    elif result.get("error"):
        _add_warning(warnings, {"source": "rebeca", "code": "rebeca_error", "error": result.get("error")})

    records = result.get("records") or []
    all_results.extend(records)
    return records


def lookup_books(isbn=None, title=None, author=None, q=None, max_results=5):
    try:
        max_results = max(1, min(int(max_results or 5), 20))
    except Exception:
        max_results = 5

    query = {
        "isbn": isbn or None,
        "title": title or None,
        "author": author or None,
        "q": q or None,
        "max": max_results,
    }
    all_results = []
    warnings = []

    if isbn:
        isbn_clean = clean_isbn(isbn)
        if not is_valid_isbn13(isbn_clean):
            return {
                "ok": False,
                "error": "ISBN-13 invàlid",
                "isbn_input": isbn,
                "isbn_clean": isbn_clean,
                "suggested_isbn13": suggest_isbn13(isbn_clean),
                "results": [],
            }

        try:
            all_results.extend(openlibrary_by_isbn(isbn_clean))
        except Exception as exc:
            warnings.append({"source": "openlibrary_books", "code": "openlibrary_error", "error": str(exc)})

        try:
            all_results.extend(openlibrary_search(isbn=isbn_clean, max_results=max_results))
        except Exception as exc:
            warnings.append({"source": "openlibrary_search", "code": "openlibrary_error", "error": str(exc)})

        rebeca_records = _append_rebeca_results(
            all_results,
            warnings,
            isbn=isbn_clean,
            max_results=max_results,
        )
        if not rebeca_records and all_results:
            first = all_results[0]
            fallback_title = first.get("title")
            authors = first.get("authors") or []
            fallback_author = authors[0] if authors else None
            if fallback_title:
                _append_rebeca_results(
                    all_results,
                    warnings,
                    title=fold_text(fallback_title),
                    author=fallback_author,
                    max_results=max_results,
                )
    else:
        try:
            all_results.extend(
                openlibrary_search(
                    title=title,
                    author=author,
                    q=q,
                    max_results=max_results,
                )
            )
        except Exception as exc:
            warnings.append({"source": "openlibrary_search", "code": "openlibrary_error", "error": str(exc)})

        _append_rebeca_results(
            all_results,
            warnings,
            title=fold_text(title) if title else None,
            author=author,
            q=fold_text(q) if q else None,
            max_results=max_results,
        )

    filtered = [book for book in all_results if result_matches_query(book, query)]
    merged = merge_results(filtered)
    results = group_works(merged, query.get("title") or query.get("q") or "")

    return {
        "ok": bool(results),
        "query": query,
        "count": len(results),
        "results": results,
        "warnings": warnings,
    }
