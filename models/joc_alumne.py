# -*- coding: utf-8 -*-

import secrets
from uuid import uuid4

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from psycopg2 import IntegrityError


class JocLectorAlumne(models.Model):
    _name = "joc.lector.alumne"
    _description = "Alumne lector"
    _order = "name"

    name = fields.Char(string="Nom visible", required=True, index=True)
    nom_visible = fields.Char(
        string="Nom visible app",
        related="name",
        store=True,
        readonly=False,
    )

    app_uid = fields.Char(
        string="Identificador intern app",
        required=True,
        copy=False,
        default=lambda self: uuid4().hex,
        index=True,
    )
    codi_alumne = fields.Char(
        string="Codi alumne",
        required=True,
        copy=False,
        default=lambda self: self._generate_unique_student_code(),
        index=True,
    )

    passaport_exported_to_id = fields.Many2one(
        "joc.lector.alumne",
        string="Passaport exportat a",
        copy=False,
        ondelete="set null",
    )
    passaport_exported_at = fields.Datetime(
        string="Data exportació passaport",
        copy=False,
    )
    passaport_export_reason = fields.Text(
        string="Motiu exportació passaport",
        copy=False,
    )

    avatar_128 = fields.Image(
        string="Avatar",
        max_width=128,
        max_height=128,
    )

    matricula_ids = fields.One2many(
        "joc.lector.matricula",
        "alumne_id",
        string="Historial de classes",
    )

    current_classe_id = fields.Many2one(
        "joc.lector.classe",
        string="Classe actual",
        compute="_compute_current_classe_id",
        store=True,
    )

    classe_actual_id = fields.Many2one(
        "joc.lector.classe",
        string="Classe actual (app)",
        related="current_classe_id",
        store=True,
        readonly=True,
    )

    centre_actual_id = fields.Many2one(
        "joc.lector.centre",
        string="Centre actual",
        compute="_compute_centre_actual_id",
        store=True,
    )

    data_alta = fields.Date(
        string="Data alta",
        compute="_compute_data_alta",
        store=True,
    )

    codi_recuperacio_hash = fields.Char(string="Hash codi recuperació")
    token_hash_ultim = fields.Char(string="Hash últim token", compute="_compute_token_hash_ultim")

    passaport_id = fields.Many2one(
        "joc.lector.passaport",
        string="Passaport lector",
        compute="_compute_passaport_id",
        store=False,
    )

    active = fields.Boolean(default=True)

    actiu = fields.Boolean(
        string="Actiu",
        related="active",
        store=True,
        readonly=False,
    )

    _sql_constraints = [
        (
            "app_uid_unique",
            "unique(app_uid)",
            "L'identificador intern de l'app ha de ser únic.",
        ),
        (
            "codi_alumne_unique",
            "unique(codi_alumne)",
            "El codi d'alumne ha de ser únic.",
        ),
    ]

    @api.model
    def _generate_student_code(self, size=8):
        alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
        return "".join(secrets.choice(alphabet) for _ in range(size))

    @api.model
    def _generate_unique_student_code(self):
        for _attempt in range(50):
            code = self._generate_student_code()
            if not self.sudo().search_count([("codi_alumne", "=", code)]):
                return code
        return secrets.token_hex(4).upper()

    @api.model_create_multi
    def create(self, vals_list):
        records = self.browse()
        for vals in vals_list:
            base_vals = dict(vals)
            for _attempt in range(50):
                candidate = dict(base_vals)
                candidate.setdefault("app_uid", uuid4().hex)
                candidate.setdefault("codi_alumne", self._generate_unique_student_code())
                try:
                    with self.env.cr.savepoint():
                        records |= super(JocLectorAlumne, self).create([candidate])
                    break
                except IntegrityError:
                    base_vals["app_uid"] = uuid4().hex
                    base_vals["codi_alumne"] = self._generate_unique_student_code()
            else:
                raise ValidationError("No s'ha pogut generar un alumne amb codis únics.")
        return records

    @api.depends("matricula_ids", "matricula_ids.state", "matricula_ids.classe_id")
    def _compute_current_classe_id(self):
        for alumne in self:
            matricula = alumne.matricula_ids.filtered(lambda m: m.state == "active")[:1]
            alumne.current_classe_id = matricula.classe_id if matricula else False

    @api.depends("current_classe_id", "current_classe_id.centre_id")
    def _compute_centre_actual_id(self):
        for alumne in self:
            alumne.centre_actual_id = alumne.current_classe_id.centre_id if alumne.current_classe_id else False

    @api.depends("create_date")
    def _compute_data_alta(self):
        for alumne in self:
            alumne.data_alta = fields.Date.to_date(alumne.create_date) if alumne.create_date else False

    def _compute_passaport_id(self):
        Passaport = self.env["joc.lector.passaport"]
        for alumne in self:
            passaport = Passaport.search([("alumne_id", "=", alumne.id)], limit=1)
            alumne.passaport_id = passaport

    def _compute_token_hash_ultim(self):
        Token = self.env["joc.lector.auth.token"].sudo()
        for alumne in self:
            token = Token.search([
                ("alumne_id", "=", alumne.id),
                ("active", "=", True),
            ], order="date_created desc, id desc", limit=1)
            alumne.token_hash_ultim = token.token_hash if token else False

    def get_ranking_snapshot(self):
        self.ensure_one()
        summary = self.get_points_summary()
        return {
            "punts_totals": summary["total_points"],
            "posicio_classe": summary["position"] if summary["ranking_visible"] else 0,
            "total_classe": summary["participants"] if summary["ranking_visible"] else 0,
            "posicio_centre": 0,
            "total_centre": 0,
            "posicio_global": 0,
            "total_global": 0,
            **summary,
        }

    def _class_ranking_rows(self):
        self.ensure_one()
        classe = self.current_classe_id
        if not classe:
            return []
        students = classe.matricula_ids.filtered(
            lambda enrollment: enrollment.state == "active" and enrollment.alumne_id.active
        ).mapped("alumne_id")
        Mov = self.env["joc.lector.punts.moviment"].sudo()
        grouped = Mov.read_group([
            ("alumne_id", "in", students.ids),
            ("classe_id", "=", classe.id),
            ("active", "=", True),
        ], ["punts:sum"], ["alumne_id"])
        totals = {
            row["alumne_id"][0]: row.get("punts_sum", row.get("punts", 0))
            for row in grouped if row.get("alumne_id")
        }
        readings = self.env["joc.lector.lectura"].sudo().read_group([
            ("alumne_id", "in", students.ids),
            ("classe_id", "=", classe.id),
            ("active", "=", True),
            ("state", "=", "finished"),
            ("estat_validacio", "=", "acceptada"),
        ], ["alumne_id"], ["alumne_id"])
        reading_counts = {
            row["alumne_id"][0]: row.get("alumne_id_count", 0)
            for row in readings if row.get("alumne_id")
        }
        challenges = self.env["joc.lector.repte.participacio"].sudo().read_group([
            ("alumne_id", "in", students.ids),
            ("classe_id", "=", classe.id),
            ("completat", "=", True),
        ], ["alumne_id"], ["alumne_id"])
        challenge_counts = {
            row["alumne_id"][0]: row.get("alumne_id_count", 0)
            for row in challenges if row.get("alumne_id")
        }
        ordered = sorted(students, key=lambda student: (-totals.get(student.id, 0), student.id))
        dense_position = 0
        previous_points = None
        result = []
        for student in ordered:
            points = totals.get(student.id, 0)
            if previous_points is None or points != previous_points:
                dense_position += 1
                previous_points = points
            result.append({
                "student_id": student.app_uid,
                "reader_alias": student.name,
                "position": dense_position,
                "total_points": points,
                "validated_books": reading_counts.get(student.id, 0),
                "completed_challenges": challenge_counts.get(student.id, 0),
                "is_current": student.id == self.id,
            })
        return result

    def get_points_summary(self):
        self.ensure_one()
        Mov = self.env["joc.lector.punts.moviment"].sudo()
        movements = Mov.search([("alumne_id", "=", self.id), ("active", "=", True)])
        reading_points = sum(movements.filtered(lambda item: item.tipus == "lectura_validada").mapped("punts"))
        challenge_points = sum(movements.filtered(
            lambda item: item.tipus in ("linia_repte", "casella_repte", "repte_complet")
        ).mapped("punts"))
        adjustment_points = sum(movements.filtered(
            lambda item: item.tipus in ("ajust_docent", "anullacio")
        ).mapped("punts"))
        readings = self.env["joc.lector.lectura"].sudo().search([
            ("alumne_id", "=", self.id), ("active", "=", True),
            ("state", "=", "finished"), ("estat_validacio", "=", "acceptada"),
        ])
        completed_challenges = self.env["joc.lector.repte.participacio"].sudo().search_count([
            ("alumne_id", "=", self.id), ("completat", "=", True),
        ])
        ranking = self._class_ranking_rows()
        current = next((row for row in ranking if row["is_current"]), None)
        higher = [row for row in ranking if current and row["total_points"] > current["total_points"]]
        next_points = min((row["total_points"] for row in higher), default=None)
        classe = self.current_classe_id
        ranking_visible = bool(
            classe and (classe.ranking_classe_actiu or classe.centre_id.ranking_public)
        )
        return {
            "student_id": self.app_uid,
            "reader_alias": self.name,
            "validated_books": len(readings),
            "validated_pages": sum(readings.mapped("llibre_id.pagines")),
            "reading_points": reading_points,
            "challenge_points": challenge_points,
            "adjustment_points": adjustment_points,
            "total_points": sum(movements.mapped("punts")),
            "completed_challenges": completed_challenges,
            "position": current["position"] if current else 0,
            "participants": len(ranking),
            "points_to_next_position": max(0, next_points - current["total_points"]) if next_points is not None else 0,
            "ranking_visible": ranking_visible,
        }
