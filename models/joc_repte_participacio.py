# -*- coding: utf-8 -*-

from odoo import fields, models


class JocLectorRepteParticipacio(models.Model):
    _name = "joc.lector.repte.participacio"
    _description = "Participació en reptes"
    _order = "id desc"

    repte_id = fields.Many2one("joc.lector.repte", string="Repte", required=True, ondelete="cascade")
    alumne_id = fields.Many2one("joc.lector.alumne", string="Alumne", required=True, ondelete="cascade", index=True)
    classe_id = fields.Many2one("joc.lector.classe", string="Classe", ondelete="set null", index=True)
    centre_id = fields.Many2one("joc.lector.centre", string="Centre", ondelete="set null", index=True)

    progres = fields.Float(string="Progrés", default=0.0)
    completat = fields.Boolean(string="Completat", default=False)
    data_completat = fields.Datetime(string="Data completat")

    punts_generats = fields.Integer(string="Punts generats", default=0)
    validat = fields.Boolean(string="Validat", default=False)

    _sql_constraints = [
        (
            "joc_lector_repte_participacio_unique",
            "unique(repte_id, alumne_id)",
            "L'alumne ja participa en este repte.",
        ),
    ]

    def action_marcar_completat(self):
        for record in self:
            if record.completat:
                continue
            record.write({
                "completat": True,
                "data_completat": fields.Datetime.now(),
                "punts_generats": record.repte_id.punts,
                "validat": True,
            })
            self.env["joc.lector.punts.moviment"].create_from_repte_participacio(record)
