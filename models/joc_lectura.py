# -*- coding: utf-8 -*-

from odoo import api, fields, models


class JocLectorLectura(models.Model):
    _name = "joc.lector.lectura"
    _description = "Lectura d'un llibre"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date_start desc, id desc"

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

    date_end = fields.Date(string="Data de finalització")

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
        return records

    def write(self, vals):
        result = super().write(vals)
        if not self.env.context.get("skip_lectura_rewards"):
            self._apply_passaport_rewards_if_needed()
        return result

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
