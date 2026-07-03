# -*- coding: utf-8 -*-

from odoo import fields, models


class JocLectorRepte(models.Model):
    _name = "joc.lector.repte"
    _description = "Reptes del Joc Lector"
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
        ],
        string="Tipus",
        default="individual",
        required=True,
        index=True,
    )

    data_inici = fields.Date(string="Data inici", default=fields.Date.context_today, required=True)
    data_fi = fields.Date(string="Data fi")
    punts = fields.Integer(string="Punts", default=0)

    active = fields.Boolean(default=True)
    actiu = fields.Boolean(string="Actiu", related="active", store=True, readonly=False)
    public = fields.Boolean(string="Públic", default=False)

    participacio_ids = fields.One2many("joc.lector.repte.participacio", "repte_id", string="Participacions")
