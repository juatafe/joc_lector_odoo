# -*- coding: utf-8 -*-

from odoo import api, fields, models


class JocLectorPuntsMoviment(models.Model):
    _name = "joc.lector.punts.moviment"
    _description = "Moviments de punts"
    _order = "data desc, id desc"

    alumne_id = fields.Many2one("joc.lector.alumne", string="Alumne", required=True, ondelete="cascade", index=True)
    classe_id = fields.Many2one("joc.lector.classe", string="Classe", ondelete="set null", index=True)
    centre_id = fields.Many2one("joc.lector.centre", string="Centre", ondelete="set null", index=True)

    origen = fields.Selection(
        [
            ("lectura", "Lectura"),
            ("repte", "Repte"),
            ("ajust_manual", "Ajust manual"),
        ],
        string="Origen",
        required=True,
        index=True,
    )

    tipus = fields.Selection(
        [
            ("lectura_validada", "Lectura validada"),
            ("linia_repte", "Línia de repte"),
            ("casella_repte", "Casella de repte"),
            ("repte_complet", "Repte complet"),
            ("ajust_docent", "Ajust docent"),
            ("anullacio", "Anul·lació"),
        ],
        string="Tipus",
        required=True,
        default="ajust_docent",
        index=True,
    )

    lectura_id = fields.Many2one("joc.lector.lectura", string="Lectura", ondelete="set null")
    repte_id = fields.Many2one("joc.lector.repte", string="Repte", ondelete="set null")
    repte_premi_id = fields.Many2one("joc.lector.repte.premi", string="Premi", ondelete="set null")

    punts = fields.Integer(string="Punts", required=True, default=0)
    motiu = fields.Char(string="Motiu")
    operation_uid = fields.Char(string="Identificador d'operació", index=True, copy=False)
    reference_key = fields.Char(string="Referència funcional", index=True, copy=False)
    professor_id = fields.Many2one(
        "joc.lector.professor", string="Docent responsable", ondelete="set null", index=True
    )
    active = fields.Boolean(default=True, index=True)
    data = fields.Datetime(string="Data", default=fields.Datetime.now, required=True, index=True)
    curs_academic = fields.Char(string="Curs acadèmic")

    _sql_constraints = [
        (
            "joc_lector_punts_lectura_unique",
            "unique(lectura_id)",
            "Ja existix un moviment de punts per a esta lectura.",
        ),
        (
            "joc_lector_punts_premi_unique",
            "unique(repte_premi_id)",
            "Ja existix un moviment de punts per a este premi.",
        ),
        (
            "joc_lector_punts_operation_uid_unique",
            "unique(operation_uid)",
            "Esta operació de punts ja ha sigut registrada.",
        ),
    ]

    @api.model
    def _refresh_passaport(self, alumne):
        passaport = self.env["joc.lector.passaport"].search([("alumne_id", "=", alumne.id)], limit=1)
        if not passaport:
            passaport = self.env["joc.lector.passaport"].create({"alumne_id": alumne.id})

        total = sum(self.search([
            ("alumne_id", "=", alumne.id),
            ("active", "=", True),
        ]).mapped("punts"))
        llibres = self.search_count([
            ("alumne_id", "=", alumne.id),
            ("origen", "=", "lectura"),
            ("active", "=", True),
            ("punts", ">", 0),
        ])
        nivell = max(1, (total // 100) + 1)

        passaport.write({
            "punts": total,
            "nivell": nivell,
            "llibres_llegits": llibres,
        })
        return passaport

    @api.model
    def create_from_lectura(self, lectura):
        target_points = self.env["joc.lector.scoring.service"].READING_POINTS
        reference = "reading_validated:%s" % lectura.id
        existing = self.search([("lectura_id", "=", lectura.id)], limit=1)
        if existing:
            if not existing.reference_key:
                existing.reference_key = reference
            related = self.search([
                ("alumne_id", "=", lectura.alumne_id.id),
                "|", ("reference_key", "=", reference), ("lectura_id", "=", lectura.id),
                ("active", "=", True),
            ])
            balance = sum(related.mapped("punts"))
            if balance >= target_points:
                return existing
            operation_uid = "%s:revalidated:%s" % (reference, len(related))
            movement = self.create({
                "alumne_id": lectura.alumne_id.id,
                "classe_id": lectura.classe_id.id if lectura.classe_id else False,
                "centre_id": lectura.centre_id.id if lectura.centre_id else False,
                "origen": "lectura",
                "tipus": "lectura_validada",
                "punts": target_points - balance,
                "motiu": "Nova validació de lectura",
                "operation_uid": operation_uid,
                "reference_key": reference,
                "professor_id": lectura.professor_validador_id.id or False,
                "curs_academic": lectura.curs_academic,
            })
            self._refresh_passaport(lectura.alumne_id)
            return movement

        movement = self.create({
            "alumne_id": lectura.alumne_id.id,
            "classe_id": lectura.classe_id.id if lectura.classe_id else False,
            "centre_id": lectura.centre_id.id if lectura.centre_id else False,
            "origen": "lectura",
            "tipus": "lectura_validada",
            "lectura_id": lectura.id,
            "punts": target_points,
            "motiu": "Validació lectura acceptada",
            "operation_uid": "%s:validated" % reference,
            "reference_key": reference,
            "professor_id": lectura.professor_validador_id.id or False,
            "curs_academic": lectura.curs_academic,
        })

        self._refresh_passaport(lectura.alumne_id)
        return movement

    @api.model
    def create_from_repte_participacio(self, participacio):
        movement = self.create({
            "alumne_id": participacio.alumne_id.id,
            "classe_id": participacio.classe_id.id if participacio.classe_id else False,
            "centre_id": participacio.centre_id.id if participacio.centre_id else False,
            "origen": "repte",
            "tipus": "repte_complet",
            "repte_id": participacio.repte_id.id,
            "punts": participacio.punts_generats,
            "motiu": "Repte completat",
            "operation_uid": "challenge:%s:student:%s:completed" % (
                participacio.repte_id.id, participacio.alumne_id.id,
            ),
            "reference_key": "challenge:%s" % participacio.repte_id.id,
            "curs_academic": participacio.repte_id.curs_academic,
        })

        self._refresh_passaport(participacio.alumne_id)
        return movement

    @api.model
    def create_from_repte_premi(self, premi):
        existing = self.search([("repte_premi_id", "=", premi.id)], limit=1)
        if existing:
            return existing
        movement = self.create({
            "alumne_id": premi.alumne_id.id,
            "classe_id": premi.classe_id.id if premi.classe_id else False,
            "centre_id": premi.centre_id.id if premi.centre_id else False,
            "origen": "repte",
            "tipus": "linia_repte" if premi.milestone == "line" else "repte_complet",
            "repte_id": premi.repte_id.id,
            "repte_premi_id": premi.id,
            "punts": premi.points,
            "motiu": "Bingo: %s" % dict(premi._fields["milestone"].selection)[premi.milestone],
            "operation_uid": "challenge_award:%s" % premi.id,
            "reference_key": "challenge:%s" % premi.repte_id.id,
            "curs_academic": premi.repte_id.curs_academic,
        })
        self._refresh_passaport(premi.alumne_id)
        return movement

    @api.model
    def cancel_lectura_points(self, lectura, professor=False, reason=None):
        reference = "reading_validated:%s" % lectura.id
        movements = self.search([
            ("alumne_id", "=", lectura.alumne_id.id),
            "|", ("reference_key", "=", reference), ("lectura_id", "=", lectura.id),
            ("active", "=", True),
        ])
        balance = sum(movements.mapped("punts"))
        operation_uid = "%s:cancellation:%s" % (reference, len(movements))
        existing = self.search([("operation_uid", "=", operation_uid)], limit=1)
        if existing or balance <= 0:
            return existing
        movement = self.create({
            "alumne_id": lectura.alumne_id.id,
            "classe_id": lectura.classe_id.id or False,
            "centre_id": lectura.centre_id.id or False,
            "origen": "ajust_manual",
            "tipus": "anullacio",
            "punts": -balance,
            "motiu": reason or "Anul·lació de la validació de la lectura",
            "operation_uid": operation_uid,
            "reference_key": reference,
            "professor_id": professor.id if professor else False,
            "curs_academic": lectura.curs_academic,
        })
        self._refresh_passaport(lectura.alumne_id)
        return movement
