# -*- coding: utf-8 -*-

from odoo import api, fields, models


class JocLectorLectura(models.Model):
    _name = "joc.lector.lectura"
    _description = "Lectura d'un llibre"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date_start desc, id desc"

    active = fields.Boolean(default=True, index=True)

    alumne_id = fields.Many2one(
        "joc.lector.alumne",
        string="Alumne",
        required=True,
        ondelete="cascade",
        tracking=True,
    )

    llibre_id = fields.Many2one(
        "joc.lector.llibre",
        string="Llibre",
        required=True,
        ondelete="restrict",
        tracking=True,
    )

    classe_id = fields.Many2one(
        "joc.lector.classe",
        string="Classe",
        ondelete="restrict",
    )

    centre_id = fields.Many2one(
        "joc.lector.centre",
        string="Centre",
        related="classe_id.centre_id",
        store=True,
        readonly=True,
    )

    curs_academic = fields.Char(
        related="classe_id.curs_academic",
        string="Curs acadèmic",
        store=True,
        readonly=True,
    )

    date_start = fields.Date(
        string="Data d'inici",
        default=fields.Date.context_today,
        required=True,
    )

    data_inici = fields.Date(
        string="Data inici",
        related="date_start",
        store=True,
        readonly=False,
    )

    date_end = fields.Date(string="Data de finalització")

    data_fi = fields.Date(
        string="Data fi",
        related="date_end",
        store=True,
        readonly=False,
    )

    state = fields.Selection(
        [
            ("pending", "Pendent"),
            ("reading", "Llegint"),
            ("finished", "Acabada"),
            ("abandoned", "Abandonada"),
        ],
        string="Estat",
        default="pending",
        required=True,
        tracking=True,
        index=True,
    )

    estat = fields.Selection(
        string="Estat (app)",
        related="state",
        store=True,
        readonly=False,
    )

    valoracio = fields.Integer(string="Valoració")
    ressenya = fields.Text(string="Ressenya")
    evidencia_url = fields.Char(string="Evidència URL")
    evidencia_text = fields.Text(string="Evidència text")
    visible_publicament = fields.Boolean(string="Visible públicament", default=False)

    estat_validacio = fields.Selection(
        [
            ("pendent", "Pendent"),
            ("cal_completar", "Cal completar"),
            ("acceptada", "Acceptada"),
            ("no_acceptada", "No acceptada"),
        ],
        string="Estat validació",
        default="pendent",
        required=True,
        index=True,
        tracking=True,
    )

    professor_validador_id = fields.Many2one(
        "joc.lector.professor",
        string="Professor validador",
        ondelete="set null",
    )

    repte_participacio_id = fields.Many2one(
        "joc.lector.repte.participacio", string="Participació vinculada",
        ondelete="set null", index=True, copy=False,
    )
    repte_casella_id = fields.Many2one(
        "joc.lector.repte.casella", string="Casella vinculada",
        ondelete="set null", index=True, copy=False,
    )
    created_by_teacher = fields.Boolean(default=False, copy=False, readonly=True)
    assisted_by_teacher_id = fields.Many2one(
        "joc.lector.professor", string="Assistida per docent",
        ondelete="set null", copy=False, readonly=True,
    )

    data_validacio = fields.Datetime(string="Data validació")
    punts_generats = fields.Integer(string="Punts generats", default=0)
    client_uid = fields.Char(string="Client UID", index=True, copy=False)
    anonymous_statistics_counted = fields.Boolean(
        string="Comptabilitzada en estadística anònima",
        default=False,
        copy=False,
        readonly=True,
    )
    anonymous_statistics_period = fields.Char(
        string="Període estadístic anònim",
        copy=False,
        readonly=True,
    )

    punts_obtinguts = fields.Integer(
        string="Punts obtinguts",
        default=10,
    )

    points_applied = fields.Boolean(
        string="Punts aplicats al passaport",
        default=False,
        copy=False,
        readonly=True,
    )

    notes = fields.Text(string="Notes internes")

    ressenya_ids = fields.One2many(
        "joc.lector.ressenya",
        "lectura_id",
        string="Ressenyes",
    )

    _sql_constraints = [
        (
            "joc_lector_lectura_client_uid_unique",
            "unique(client_uid)",
            "El client_uid de lectura ha de ser únic.",
        ),
    ]

    @api.onchange("alumne_id")
    def _onchange_alumne_id(self):
        for record in self:
            if record.alumne_id and not record.classe_id:
                record.classe_id = record.alumne_id.current_classe_id

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("alumne_id") and not vals.get("classe_id"):
                alumne = self.env["joc.lector.alumne"].browse(vals["alumne_id"])
                if alumne.current_classe_id:
                    vals["classe_id"] = alumne.current_classe_id.id

        records = super().create(vals_list)
        records._apply_passaport_rewards_if_needed()
        records._add_to_anonymous_statistics_if_needed()
        return records

    def write(self, vals):
        statistic_fields = {
            "estat_validacio", "llibre_id", "active", "data_validacio", "state",
        }
        reconcile_statistics = bool(statistic_fields.intersection(vals)) and not self.env.context.get(
            "skip_anonymous_statistics"
        )
        if reconcile_statistics:
            self._lock_anonymous_statistics_state()
            counted = self.filtered("anonymous_statistics_counted")
            counted._remove_from_anonymous_statistics()
        result = super().write(vals)
        if not self.env.context.get("skip_lectura_rewards"):
            self._apply_passaport_rewards_if_needed()
        if reconcile_statistics:
            self._add_to_anonymous_statistics_if_needed()
        return result

    def unlink(self):
        self._lock_anonymous_statistics_state()
        self.filtered("anonymous_statistics_counted")._remove_from_anonymous_statistics()
        return super().unlink()

    def _lock_anonymous_statistics_state(self):
        if not self.ids:
            return
        self.env.cr.execute(
            "SELECT id FROM joc_lector_lectura WHERE id IN %s FOR UPDATE",
            [tuple(self.ids)],
        )
        self.invalidate_recordset([
            "anonymous_statistics_counted",
            "anonymous_statistics_period",
            "estat_validacio",
            "llibre_id",
            "centre_id",
            "active",
            "data_validacio",
        ])

    def _statistics_are_enabled(self):
        self.ensure_one()
        from ..services.privacy import get_privacy_config

        return bool(
            get_privacy_config(self.env)["anonymous_book_statistics_enabled"]
            and self.centre_id
            and self.centre_id.anonymous_book_statistics_enabled
        )

    def _add_to_anonymous_statistics_if_needed(self):
        Statistic = self.env["joc.lector.anonymous.book.statistic"].sudo()
        for reading in self:
            if (
                reading.anonymous_statistics_counted
                or not reading.active
                or reading.estat_validacio != "acceptada"
                or reading.state != "finished"
                or not reading._statistics_are_enabled()
            ):
                continue
            period = fields.Date.to_string(
                fields.Date.start_of(
                    fields.Date.to_date(reading.data_validacio) or fields.Date.context_today(reading),
                    "month",
                )
            )[:7]
            Statistic.increment_for_book(reading.llibre_id, period, amount=1)
            reading.with_context(skip_anonymous_statistics=True).write({
                "anonymous_statistics_counted": True,
                "anonymous_statistics_period": period,
            })

    def _remove_from_anonymous_statistics(self):
        Statistic = self.env["joc.lector.anonymous.book.statistic"].sudo()
        for reading in self.filtered("anonymous_statistics_counted"):
            Statistic.increment_for_book(
                reading.llibre_id,
                reading.anonymous_statistics_period,
                amount=-1,
            )
            reading.with_context(skip_anonymous_statistics=True).write({
                "anonymous_statistics_counted": False,
                "anonymous_statistics_period": False,
            })

    def _get_or_create_passaport(self):
        self.ensure_one()
        Passaport = self.env["joc.lector.passaport"]
        passaport = Passaport.search([("alumne_id", "=", self.alumne_id.id)], limit=1)
        if not passaport:
            passaport = Passaport.create({"alumne_id": self.alumne_id.id})
        return passaport

    def _apply_passaport_rewards_if_needed(self):
        today = fields.Date.context_today(self)

        for lectura in self:
            if lectura.state != "finished" or lectura.points_applied:
                continue

            if lectura.estat_validacio != "acceptada":
                continue

            passaport = lectura._get_or_create_passaport()
            punts_nous = passaport.punts + lectura.punts_obtinguts
            nivell_nou = max(1, (punts_nous // 100) + 1)

            passaport.write({
                "punts": punts_nous,
                "nivell": nivell_nou,
                "llibres_llegits": passaport.llibres_llegits + 1,
            })

            vals = {"points_applied": True}
            if not lectura.date_end:
                vals["date_end"] = today

            lectura.with_context(skip_lectura_rewards=True).write(vals)

    def _compute_validation_points(self):
        self.ensure_one()
        return self.env["joc.lector.scoring.service"].READING_POINTS

    def action_validar_per_professor(self, professor, decisio, visible_publicament=False, comentari=None):
        self.ensure_one()
        estava_acceptada = self.estat_validacio == "acceptada"

        valid_decisions = {"acceptada", "cal_completar", "no_acceptada"}
        if decisio not in valid_decisions:
            raise ValueError("Decisió de validació no vàlida")

        vals = {
            "estat_validacio": decisio,
            "professor_validador_id": professor.id if professor else False,
            "data_validacio": (
                self.data_validacio
                if decisio == "acceptada" and estava_acceptada and self.data_validacio
                else fields.Datetime.now()
            ),
            "visible_publicament": bool(visible_publicament),
        }

        if comentari:
            note = (self.notes or "").strip()
            if note:
                note += "\n\n"
            vals["notes"] = f"{note}{comentari}"

        if decisio == "acceptada":
            points = self._compute_validation_points()
            vals["punts_generats"] = points
            vals["punts_obtinguts"] = points
            vals["state"] = "finished"
        else:
            vals["punts_generats"] = 0
            vals["punts_obtinguts"] = 0
            vals["points_applied"] = False

        self.write(vals)

        if decisio == "acceptada":
            self._sync_approved_review_from_reading(visible_publicament=visible_publicament)
            self.env["joc.lector.punts.moviment"].create_from_lectura(self)
            self.env["joc.lector.repte"].apply_accepted_reading(self)
        elif estava_acceptada:
            self.env["joc.lector.punts.moviment"].cancel_lectura_points(
                self,
                professor=professor,
                reason="La validació de la lectura ha sigut anul·lada: %s" % decisio,
            )

        return True

    def _sync_approved_review_from_reading(self, visible_publicament=False):
        self.ensure_one()
        text = (self.ressenya or "").strip()
        if not text:
            return False

        Ressenya = self.env["joc.lector.ressenya"].sudo()
        ressenya = Ressenya.search([
            ("lectura_id", "=", self.id),
            ("active", "=", True),
        ], limit=1)

        vals = {
            "alumne_id": self.alumne_id.id,
            "llibre_id": self.llibre_id.id,
            "lectura_id": self.id,
            "classe_id": self.classe_id.id if self.classe_id else False,
            "text": text,
            "valoracio": self.valoracio or 5,
            "publicable": False,
            "aprovada": False,
            "publication_state": "pending" if visible_publicament else "private",
        }

        if ressenya:
            ressenya.write(vals)
            return ressenya
        return Ressenya.create(vals)
