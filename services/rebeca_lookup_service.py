# -*- coding: utf-8 -*-

import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
from pathlib import Path


REBECA_HOST = "catalogos.cultura.gob.es:220/ABNET_DB"


def _pymarc_reader():
    try:
        from pymarc import MARCReader
    except Exception as exc:
        raise RuntimeError("pymarc no disponible") from exc
    return MARCReader


def is_available():
    return bool(shutil.which("yaz-client"))


def decode_value(value):
    if value is None:
        return None
    if isinstance(value, bytes):
        for encoding in ("latin-1", "cp1252", "utf-8"):
            try:
                return value.decode(encoding)
            except UnicodeDecodeError:
                continue
        return value.decode("latin-1", errors="replace")
    return str(value)


def clean_text(value):
    if value is None:
        return None
    value = unicodedata.normalize("NFC", decode_value(value))
    value = re.sub(r"\s+", " ", value).strip()
    value = value.strip(" /:;,.")
    return value or None


def clean_subject(value):
    value = clean_text(value)
    if not value:
        return None
    value = value.strip(" -.")
    return value or None


def field_first(record, tag, code):
    fields = record.get_fields(tag)
    if not fields:
        return None
    values = fields[0].get_subfields(code)
    if not values:
        return None
    return clean_text(values[0])


def field_all(record, tag, code, cleaner=clean_text):
    values = []
    for field in record.get_fields(tag):
        for value in field.get_subfields(code):
            value = cleaner(value)
            if value and value not in values:
                values.append(value)
    return values


def normalize_isbn_value(value):
    value = clean_text(value)
    if not value:
        return None
    isbn = re.sub(r"[^0-9Xx]", "", value).upper()
    return isbn or None


def publisher_from_place_field(value):
    value = clean_text(value)
    if not value:
        return None
    if ":" in value:
        return clean_text(value.split(":")[-1])
    return None


def extract_year(value):
    value = clean_text(value)
    if not value:
        return None
    match = re.search(r"(19|20)\d{2}", value)
    return match.group(0) if match else None


def control_field_data(record, tag):
    fields = record.get_fields(tag)
    if not fields:
        return None
    return clean_text(getattr(fields[0], "data", None))


def normalize_record(record):
    raw_isbn_values = field_all(record, "020", "a")
    isbn_values = []
    for value in raw_isbn_values:
        isbn = normalize_isbn_value(value)
        if isbn and isbn not in isbn_values:
            isbn_values.append(isbn)

    publisher = (
        field_first(record, "264", "b")
        or field_first(record, "260", "b")
        or publisher_from_place_field(field_first(record, "264", "a"))
        or publisher_from_place_field(field_first(record, "260", "a"))
    )
    publish_date = field_first(record, "264", "c") or field_first(record, "260", "c")
    main_author = field_first(record, "100", "a")
    language_values = field_all(record, "041", "a")
    if not language_values:
        control_008 = control_field_data(record, "008") or ""
        if len(control_008) >= 38:
            language_values = [control_008[35:38]]

    authors = []
    if main_author:
        authors.append(main_author)
    for author in field_all(record, "700", "a"):
        if author not in authors:
            authors.append(author)

    subjects = field_all(record, "650", "a", cleaner=clean_subject)
    for subject in field_all(record, "653", "a", cleaner=clean_subject):
        if subject not in subjects:
            subjects.append(subject)

    return {
        "source": "rebeca",
        "source_id": control_field_data(record, "001"),
        "isbn": isbn_values,
        "isbn13": next((isbn for isbn in isbn_values if len(isbn) == 13), None),
        "isbn10": next((isbn for isbn in isbn_values if len(isbn) == 10), None),
        "title": field_first(record, "245", "a"),
        "subtitle": field_first(record, "245", "b"),
        "authors": authors,
        "responsibility": field_first(record, "245", "c"),
        "publisher": publisher,
        "publish_date": publish_date,
        "year": extract_year(publish_date),
        "pages": field_first(record, "300", "a"),
        "language": language_values[0] if language_values else None,
        "languages": language_values,
        "subjects": subjects,
    }


def run_yaz(script_text):
    if not shutil.which("yaz-client"):
        raise RuntimeError("rebeca_unavailable")

    with tempfile.NamedTemporaryFile("w", suffix=".yaz", delete=False, encoding="utf-8") as tmp:
        tmp.write(script_text)
        tmp_path = tmp.name

    try:
        process = subprocess.run(
            ["yaz-client", "-f", tmp_path],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            timeout=20,
        )
        return process.stdout + "\n" + process.stderr
    finally:
        try:
            os.unlink(tmp_path)
        except FileNotFoundError:
            pass


def build_query(isbn=None, title=None, author=None, q=None):
    if isbn:
        isbn = re.sub(r"[^0-9Xx]", "", isbn)
        return "@attr 1=7 %s" % isbn
    if author and title:
        return '@and @attr 1=1016 "%s" @attr 1=1003 "%s"' % (title, author)
    if author:
        return '@attr 1=1003 "%s"' % author
    if title:
        return '@attr 1=1016 "%s"' % title
    if q:
        return '@attr 1=1016 "%s"' % q
    raise ValueError("Cal indicar isbn, title, author o q")


def get_hits(query):
    script = """
charset utf-8 utf-8 marc-8
format usmarc
elements F
open %s
find %s
quit
""" % (REBECA_HOST, query)
    output = run_yaz(script)
    match = re.search(r"Number of hits:\s+(\d+)", output)
    return (int(match.group(1)) if match else 0), output


def lookup_rebeca(isbn=None, title=None, author=None, q=None, max_results=5):
    if not is_available():
        return {
            "ok": False,
            "source": "rebeca",
            "error": "rebeca_unavailable",
            "records": [],
        }

    MARCReader = _pymarc_reader()
    query = build_query(isbn=isbn, title=title, author=author, q=q)
    hits, probe_output = get_hits(query)
    if hits <= 0:
        return {
            "ok": False,
            "source": "rebeca",
            "hits": 0,
            "records": [],
            "query": query,
            "debug": probe_output,
        }

    count = min(hits, max(1, int(max_results or 5)))
    with tempfile.TemporaryDirectory() as tmpdir:
        marc_path = Path(tmpdir) / "rebeca.mrc"
        script = """
charset utf-8 utf-8 marc-8
format usmarc
elements F
set_marcdump %s
open %s
find %s
show 1+%s
quit
""" % (marc_path, REBECA_HOST, query, count)
        output = run_yaz(script)

        records = []
        if marc_path.exists() and marc_path.stat().st_size > 0:
            with marc_path.open("rb") as fh:
                reader = MARCReader(
                    fh,
                    to_unicode=False,
                    force_utf8=False,
                    utf8_handling="ignore",
                )
                for record in reader:
                    if record:
                        records.append(normalize_record(record))

        return {
            "ok": bool(records),
            "source": "rebeca",
            "hits": hits,
            "returned": len(records),
            "records": records,
            "query": query,
            "debug": output if not records else None,
        }
