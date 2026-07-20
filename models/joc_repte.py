# -*- coding: utf-8 -*-

import unicodedata

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class JocLectorRepte(models.Model):
    _name = "joc.lector.repte"
    _description = "Reptes del Joc Lector"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "data_inici desc, id desc"

    name = fields.Char(string="Nom", required=True, index=True)
    descripcio = fields.Text(string="Descripció")

    centre_id = fields.Many2one("joc.lector.centre", string="Centre", ondelete="cascade")
    classe_id = fields.Many2one("joc.lector.classe", string="Classe", ondelete="cascade")

    curs_academic = fields.Char(string="Curs acadèmic")
    tipus = fields.Selection(
        [
            ("individual", "Individual"),
            ("classe", "Classe"),
            ("centre", "Centre"),
            ("global", "Global"),
            ("bingo", "Bingo lector"),
        ],
        string="Tipus",
        default="individual",
        required=True,
        index=True,
    )

    data_inici = fields.Date(string="Data inici", default=fields.Date.context_today, required=True)
    data_fi = fields.Date(string="Data fi")
    punts = fields.Integer(string="Punts", default=0)
    bingo_rows = fields.Integer(string="Files del bingo", default=1)
    bingo_columns = fields.Integer(string="Columnes del bingo", default=1)
    bingo_line_enabled = fields.Boolean(string="Premi de línia", default=False)
    bingo_line_points = fields.Integer(string="Punts per línia", default=0)
    bingo_line_award_mode = fields.Selection(
        [("all", "Totes les persones"), ("first", "Primera persona")],
        default="all", required=True,
    )
    bingo_line_scope = fields.Selection(
        [("class", "Classe"), ("centre", "Centre"), ("challenge", "Repte")],
        default="class", required=True,
    )
    bingo_full_enabled = fields.Boolean(string="Premi de cartó complet", default=False)
    bingo_full_points = fields.Integer(string="Punts per cartó", default=0)
    bingo_full_award_mode = fields.Selection(
        [("all", "Totes les persones"), ("first", "Primera persona")],
        default="all", required=True,
    )
    bingo_full_scope = fields.Selection(
        [("class", "Classe"), ("centre", "Centre"), ("challenge", "Repte")],
        default="class", required=True,
    )
    bingo_line_rows = fields.Boolean(string="Compten les files", default=True)
    bingo_line_columns = fields.Boolean(string="Compten les columnes", default=True)
    bingo_line_diagonals = fields.Boolean(string="Compten les diagonals", default=True)
    reward_policy = fields.Selection(
        [("legacy_manual", "Punts manuals històrics"), ("official", "Tarifa oficial")],
        default="legacy_manual", required=True, index=True,
    )
    reward_tariff_id = fields.Many2one("joc.lector.reward.tariff", ondelete="restrict", readonly=True)
    reward_tariff_version = fields.Char(readonly=True)
    reward_calculated_at = fields.Datetime(readonly=True)

    active = fields.Boolean(default=True)
    actiu = fields.Boolean(string="Actiu", related="active", store=True, readonly=False)
    public = fields.Boolean(string="Públic", default=False)
    status = fields.Selection(
        [
            ("draft", "Esborrany"),
            ("published", "Publicat"),
            ("hidden", "Ocult"),
            ("finished", "Finalitzat"),
        ],
        string="Estat",
        default="published",
        required=True,
        index=True,
        tracking=True,
    )
    published_at = fields.Datetime(string="Data de publicació", readonly=True)
    finished_at = fields.Datetime(string="Data de finalització", readonly=True)

    llibre_ids = fields.Many2many(
        "joc.lector.llibre",
        "joc_lector_repte_llibre_rel",
        "repte_id",
        "llibre_id",
        string="Llibres del catàleg",
        help="Si s'indiquen llibres, una lectura acceptada d'un d'estos llibres pot completar el repte.",
    )
    bingo_casella_ids = fields.One2many(
        "joc.lector.repte.casella",
        "repte_id",
        string="Caselles de bingo",
    )
    participacio_ids = fields.One2many("joc.lector.repte.participacio", "repte_id", string="Participacions")

    def _calculate_official_bingo_rewards(self):
        tariff = self.env["joc.lector.reward.tariff"].search(
            [("code", "=", "official_bingo"), ("active", "=", True)],
            order="version desc, id desc", limit=1,
        )
        if not tariff:
            raise ValidationError("No hi ha cap tarifa oficial activa per al bingo.")
        for repte in self:
            cells = max(1, repte.bingo_rows * repte.bingo_columns)

            def multiplier(mode, scope):
                if mode != "first":
                    return 1.0
                return {
                    "class": tariff.first_class_multiplier,
                    "centre": tariff.first_centre_multiplier,
                    "challenge": tariff.first_community_multiplier,
                }.get(scope, 1.0)

            repte.write({
                "reward_policy": "official",
                "reward_tariff_id": tariff.id,
                "reward_tariff_version": tariff.version,
                "reward_calculated_at": fields.Datetime.now(),
                "punts": 0,
                "bingo_line_points": int(round(
                    tariff.line_points_per_cell * max(repte.bingo_rows, repte.bingo_columns)
                    * multiplier(repte.bingo_line_award_mode, repte.bingo_line_scope)
                )) if repte.bingo_line_enabled else 0,
                "bingo_full_points": int(round(
                    tariff.full_points_per_cell * cells
                    * multiplier(repte.bingo_full_award_mode, repte.bingo_full_scope)
                )) if repte.bingo_full_enabled else 0,
            })

    def _matches_scope(self, lectura):
        self.ensure_one()
        if self.classe_id:
            return lectura.classe_id and lectura.classe_id.id == self.classe_id.id
        if self.centre_id:
            return lectura.centre_id and lectura.centre_id.id == self.centre_id.id
        return True

    def _is_active_for_date(self, date_value=None):
        self.ensure_one()
        today = date_value or fields.Date.context_today(self)
        return (
            self.active
            and self.status == "published"
            and self.data_inici <= today
            and (not self.data_fi or self.data_fi >= today)
        )

    def _book_matches(self, llibre):
        self.ensure_one()
        return bool(not self.llibre_ids or llibre in self.llibre_ids)

    @api.model
    def _active_auto_reptes_for_lectura(self, lectura):
        today = fields.Date.context_today(self)
        domain = [
            ("active", "=", True),
            ("status", "=", "published"),
            ("data_inici", "<=", today),
            "|",
            ("data_fi", "=", False),
            ("data_fi", ">=", today),
            "|",
            ("classe_id", "=", lectura.classe_id.id if lectura.classe_id else False),
            "|",
            ("classe_id", "=", False),
            ("centre_id", "=", lectura.centre_id.id if lectura.centre_id else False),
        ]
        candidates = self.search(domain)
        return candidates.filtered(lambda repte: repte._matches_scope(lectura) and repte._has_auto_criteria())

    def _has_auto_criteria(self):
        self.ensure_one()
        return bool(self.llibre_ids or self.bingo_casella_ids)

    @api.model
    def apply_accepted_reading(self, lectura):
        if not lectura or lectura.estat_validacio != "acceptada" or lectura.state != "finished":
            return self.env["joc.lector.repte.participacio"].browse()

        participacions = self.env["joc.lector.repte.participacio"].browse()
        for repte in self._active_auto_reptes_for_lectura(lectura):
            participacio = self.env["joc.lector.repte.participacio"]._apply_lectura_to_repte(repte, lectura)
            if participacio:
                participacions |= participacio
        return participacions


class JocLectorRepteCasella(models.Model):
    _name = "joc.lector.repte.casella"
    _description = "Casella de bingo lector"
    _order = "repte_id, sequence, id"

    repte_id = fields.Many2one("joc.lector.repte", string="Repte", required=True, ondelete="cascade", index=True)
    sequence = fields.Integer(string="Ordre", default=10)
    name = fields.Char(string="Nom", required=True)
    descripcio = fields.Text(string="Descripció")
    condition_type = fields.Selection(
        [
            ("book", "Llibre concret"), ("genre", "Gènere"),
            ("author", "Autor o autora"), ("language", "Idioma"),
            ("min_pages", "Nombre mínim de pàgines"), ("comic", "Còmic"),
            ("poetry", "Poesia"), ("recommendation", "Recomanació"),
            ("free", "Condició lliure"),
        ],
        string="Tipus de condició", default="free", required=True,
    )
    condition_value = fields.Char(string="Valor de la condició")
    required = fields.Boolean(string="Obligatòria", default=True)
    llibre_ids = fields.Many2many(
        "joc.lector.llibre",
        "joc_lector_repte_casella_llibre_rel",
        "casella_id",
        "llibre_id",
        string="Llibres acceptats",
        help="Si està buit, qualsevol llibre acceptat pot completar esta casella.",
    )

    def matches_lectura(self, lectura):
        self.ensure_one()
        llibre = lectura.llibre_id
        if self.llibre_ids:
            return llibre in self.llibre_ids
        def normalize(text):
            return "".join(
                char for char in unicodedata.normalize("NFKD", (text or "").lower())
                if not unicodedata.combining(char)
            )

        value = normalize(self.condition_value).strip()
        if self.condition_type == "author":
            return value in normalize(llibre.autor)
        if self.condition_type == "language":
            language = normalize(llibre.idioma)
            aliases = {
                "val": ("val", "valencia", "ca-valencia"),
                "es": ("es", "castella", "spanish", "espanol"),
                "en": ("en", "angles", "english"),
                "fr": ("fr", "frances", "french"),
            }
            return any(alias == language or alias in language for alias in aliases.get(value, (value,)))
        if self.condition_type == "genre":
            return value in normalize(llibre.categoria)
        if self.condition_type == "min_pages":
            try:
                return llibre.pagines >= int(value)
            except (TypeError, ValueError):
                return False
        if self.condition_type in ("comic", "poetry"):
            needle = "comic" if self.condition_type == "comic" else "poesia"
            return needle in normalize(" ".join([llibre.categoria or "", llibre.name or ""]))
        # Recomanació i condició lliure necessiten validació humana en futures
        # iteracions; de moment una lectura acceptada les pot completar.
        return self.condition_type in ("recommendation", "free")
