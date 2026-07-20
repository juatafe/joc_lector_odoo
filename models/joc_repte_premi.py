# -*- coding: utf-8 -*-

from odoo import fields, models


class JocLectorReptePremi(models.Model):
    _name = "joc.lector.repte.premi"
    _description = "Premis aconseguits en reptes"
    _order = "achieved_at desc, id desc"

    repte_id = fields.Many2one("joc.lector.repte", required=True, ondelete="cascade", index=True)
    participacio_id = fields.Many2one(
        "joc.lector.repte.participacio", required=True, ondelete="cascade", index=True
    )
    alumne_id = fields.Many2one("joc.lector.alumne", required=True, ondelete="cascade", index=True)
    classe_id = fields.Many2one("joc.lector.classe", ondelete="set null", index=True)
    centre_id = fields.Many2one("joc.lector.centre", ondelete="set null", index=True)
    milestone = fields.Selection(
        [("line", "Primera línia"), ("full", "Cartó complet")],
        required=True, index=True,
    )
    award_mode = fields.Selection(
        [("all", "Totes les persones"), ("first", "Primera persona")],
        required=True,
    )
    scope = fields.Selection(
        [("class", "Classe"), ("centre", "Centre"), ("challenge", "Repte")],
        required=True,
    )
    # Clau determinista: en modalitat first identifica l'àmbit; en all, l'alumne.
    # La restricció fa idempotent l'adjudicació fins i tot amb peticions concurrents.
    award_key = fields.Char(required=True, index=True)
    points = fields.Integer(required=True)
    achieved_at = fields.Datetime(required=True, default=fields.Datetime.now, index=True)
    tariff_id = fields.Many2one("joc.lector.reward.tariff", ondelete="restrict")
    tariff_version = fields.Char()
    calculated_at = fields.Datetime()

    _sql_constraints = [
        (
            "joc_lector_repte_premi_unique",
            "unique(repte_id, milestone, award_key)",
            "Esta recompensa ja ha sigut atorgada.",
        ),
    ]
