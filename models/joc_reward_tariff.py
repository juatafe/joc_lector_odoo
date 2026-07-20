# -*- coding: utf-8 -*-

from odoo import fields, models


class JocLectorRewardTariff(models.Model):
    _name = "joc.lector.reward.tariff"
    _description = "Tarifa oficial de recompenses lectores"
    _order = "version desc, id desc"

    name = fields.Char(required=True)
    code = fields.Char(required=True, index=True)
    version = fields.Char(required=True)
    active = fields.Boolean(default=True)
    line_points_per_cell = fields.Float(default=5.0, required=True)
    full_points_per_cell = fields.Float(default=10.0, required=True)
    first_class_multiplier = fields.Float(default=1.20, required=True)
    first_centre_multiplier = fields.Float(default=1.35, required=True)
    first_community_multiplier = fields.Float(default=1.50, required=True)

    _sql_constraints = [
        ("reward_tariff_code_version_unique", "unique(code, version)", "La tarifa i versió han de ser úniques."),
    ]
