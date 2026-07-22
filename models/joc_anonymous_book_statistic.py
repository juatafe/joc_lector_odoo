# -*- coding: utf-8 -*-

import hashlib
import re
import unicodedata

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from ..services.privacy import (
    get_privacy_config,
    serialize_anonymous_book_statistic,
)


def _plain_text(value):
    normalized = unicodedata.normalize("NFKC", str(value or "")).strip().lower()
    return re.sub(r"\s+", " ", normalized)


def _normalized_isbn(value):
    return "".join(char for char in str(value or "").upper() if char.isdigit() or char == "X")


class JocLectorAnonymousBookStatistic(models.Model):
    _name = "joc.lector.anonymous.book.statistic"
    _description = "Magatzem de recomptes bibliogràfics agregats"
    _order = "period desc, validated_reading_count desc, book_title"
    _log_access = False

    isbn = fields.Char(required=True, default="", index=True, readonly=True)
    bibliographic_key = fields.Char(required=True, index=True, readonly=True)
    book_title = fields.Char(required=True, readonly=True)
    book_author = fields.Char(required=True, default="", readonly=True)
    language = fields.Char(required=True, default="", readonly=True)
    category = fields.Char(required=True, default="", readonly=True)
    period = fields.Char(required=True, index=True, readonly=True)
    validated_reading_count = fields.Integer(required=True, default=0, readonly=True)

    _sql_constraints = [
        (
            "anonymous_book_period_unique",
            "unique(bibliographic_key, period)",
            "Ja existix un recompte per a este llibre i període.",
        ),
        (
            "anonymous_book_count_nonnegative",
            "CHECK(validated_reading_count >= 0)",
            "El recompte anònim no pot ser negatiu.",
        ),
    ]

    @api.model
    def _book_values(self, book, period):
        isbn = _normalized_isbn(book.isbn)
        title = _plain_text(book.name)
        author = _plain_text(book.autor)
        language = _plain_text(book.idioma)
        category = _plain_text(book.categoria)
        if isbn:
            bibliographic_key = "isbn:%s" % isbn
        else:
            material = "\x1f".join([title, author, language, category])
            bibliographic_key = "biblio:%s" % hashlib.sha256(
                material.encode("utf-8")
            ).hexdigest()
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", str(period or "")):
            raise ValidationError("El període estadístic ha de tindre format YYYY-MM.")
        return {
            "isbn": isbn,
            "bibliographic_key": bibliographic_key,
            "book_title": title,
            "book_author": author,
            "language": language,
            "category": category,
            "period": period,
        }

    @api.model
    def increment_for_book(self, book, period, amount=1):
        if amount not in (-1, 1):
            raise ValidationError("L'ajust del recompte ha de ser +1 o -1.")
        values = self._book_values(book, period)
        table = self._table
        if amount > 0:
            self.env.cr.execute(
                """
                INSERT INTO %s
                    (isbn, bibliographic_key, book_title, book_author, language,
                     category, period, validated_reading_count)
                VALUES (%%s, %%s, %%s, %%s, %%s, %%s, %%s, 1)
                ON CONFLICT (bibliographic_key, period)
                DO UPDATE SET
                    validated_reading_count = %s.validated_reading_count + 1
                """ % (table, table),
                [
                    values["isbn"], values["bibliographic_key"], values["book_title"],
                    values["book_author"], values["language"], values["category"],
                    values["period"],
                ],
            )
        else:
            self.env.cr.execute(
                """
                UPDATE %s
                   SET validated_reading_count = GREATEST(validated_reading_count - 1, 0)
                 WHERE bibliographic_key = %%s AND period = %%s
                """ % table,
                [values["bibliographic_key"], values["period"]],
            )
            self.env.cr.execute(
                "DELETE FROM %s WHERE bibliographic_key = %%s AND period = %%s "
                "AND validated_reading_count = 0" % table,
                [values["bibliographic_key"], values["period"]],
            )
        self.invalidate_cache()
        return True

    @api.model
    def _freeze_closed_period(self, period):
        """Create one immutable monthly snapshot; never expose the live counter."""
        current_period = fields.Date.context_today(self).strftime("%Y-%m")
        if period >= current_period:
            raise ValidationError("Només es poden tancar períodes mensuals finalitzats.")

        period_table = self.env[
            "joc.lector.book.statistic.snapshot.period"
        ].sudo()._table
        snapshot_table = self.env[
            "joc.lector.book.statistic.snapshot"
        ].sudo()._table
        self.env.cr.execute(
            "INSERT INTO %s (period) VALUES (%%s) "
            "ON CONFLICT (period) DO NOTHING RETURNING id" % period_table,
            [period],
        )
        if not self.env.cr.fetchone():
            return False

        self.env.cr.execute(
            """
            INSERT INTO %s
                (isbn, bibliographic_key, book_title, book_author, language,
                 category, period, validated_reading_count)
            SELECT isbn, bibliographic_key, book_title, book_author, language,
                   category, period, validated_reading_count
              FROM %s
             WHERE period = %%s AND validated_reading_count >= 10
            """ % (snapshot_table, self._table),
            [period],
        )
        return True

    @api.model
    def get_closed_period_snapshots(self):
        config = get_privacy_config(self.env)
        if not config["anonymous_book_statistics_enabled"]:
            return []
        current_period = fields.Date.context_today(self).strftime("%Y-%m")
        self.env.cr.execute(
            "SELECT DISTINCT period FROM %s WHERE period < %%s ORDER BY period"
            % self._table,
            [current_period],
        )
        for (period,) in self.env.cr.fetchall():
            self._freeze_closed_period(period)
        records = self.env["joc.lector.book.statistic.snapshot"].sudo().search([
            ("period", "<", current_period),
            ("validated_reading_count", ">=", 10),
        ])
        return [serialize_anonymous_book_statistic(record) for record in records]

    @api.model
    def read_group(self, domain, fields, groupby, offset=0, limit=None, orderby=False, lazy=True):
        raise ValidationError(
            "No es permet reagrupar estadístiques anònimes per dimensions educatives."
        )


class JocLectorBookStatisticSnapshotPeriod(models.Model):
    _name = "joc.lector.book.statistic.snapshot.period"
    _description = "Període mensual tancat de recomptes bibliogràfics"
    _log_access = False

    period = fields.Char(required=True, readonly=True)

    _sql_constraints = [
        ("book_statistic_snapshot_period_unique", "unique(period)", "El període ja està tancat."),
    ]


class JocLectorBookStatisticSnapshot(models.Model):
    _name = "joc.lector.book.statistic.snapshot"
    _description = "Instantània consultable de recomptes bibliogràfics"
    _order = "period desc, validated_reading_count desc, book_title"
    _log_access = False

    isbn = fields.Char(required=True, default="", readonly=True)
    bibliographic_key = fields.Char(required=True, readonly=True)
    book_title = fields.Char(required=True, readonly=True)
    book_author = fields.Char(required=True, default="", readonly=True)
    language = fields.Char(required=True, default="", readonly=True)
    category = fields.Char(required=True, default="", readonly=True)
    period = fields.Char(required=True, index=True, readonly=True)
    validated_reading_count = fields.Integer(required=True, readonly=True)

    _sql_constraints = [
        (
            "book_statistic_snapshot_unique",
            "unique(bibliographic_key, period)",
            "La fila bibliogràfica del període ja està publicada.",
        ),
        (
            "book_statistic_snapshot_threshold",
            "CHECK(validated_reading_count >= 10)",
            "Una instantània consultable ha de superar el llindar de 10.",
        ),
    ]

    @api.model
    def read_group(self, domain, fields, groupby, offset=0, limit=None, orderby=False, lazy=True):
        raise ValidationError("La instantània no admet agrupacions ni granularitats alternatives.")
