# -*- coding: utf-8 -*-

import hashlib
import secrets
from datetime import timedelta

from odoo import api, fields, models


class JocLectorDelegatedStudentSession(models.Model):
    _name = "joc.lector.delegated.student.session"
    _description = "Sessió docent delegada d'accés a un espai lector"
    _order = "create_date desc, id desc"

    professor_id = fields.Many2one(
        "joc.lector.professor", required=True, ondelete="cascade", index=True
    )
    professor_token_id = fields.Many2one(
        "joc.lector.professor.auth.token", required=True, ondelete="cascade", index=True
    )
    alumne_id = fields.Many2one(
        "joc.lector.alumne", required=True, ondelete="cascade", index=True
    )
    matricula_id = fields.Many2one(
        "joc.lector.matricula", required=True, ondelete="cascade", index=True
    )
    classe_id = fields.Many2one(
        "joc.lector.classe", required=True, ondelete="cascade", index=True
    )
    centre_id = fields.Many2one(
        "joc.lector.centre", required=True, ondelete="cascade", index=True
    )
    token_hash = fields.Char(required=True, copy=False, index=True)
    token_hint = fields.Char(readonly=True)
    mode = fields.Selection(
        [("student_preview", "Vista de l'alumne"),
         ("student_assistance", "Assistència docent")],
        default="student_preview",
        required=True,
    )
    permission_codes = fields.Char(
        default="read_student_space", required=True,
        help="Permisos explícits separats per comes; mai substituïxen les comprovacions del servidor.",
    )
    active = fields.Boolean(default=True, index=True)
    date_created = fields.Datetime(default=fields.Datetime.now, required=True)
    date_expires = fields.Datetime(required=True, index=True)
    date_closed = fields.Datetime()

    _sql_constraints = [
        ("delegated_student_token_unique", "unique(token_hash)",
         "El token delegat ha de ser únic."),
    ]

    @api.model
    def _hash_token(self, raw_token):
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    @api.model
    def create_for_enrollment(self, professor, professor_token, matricula, minutes=30):
        self.sudo().search([
            ("professor_token_id", "=", professor_token.id),
            ("active", "=", True),
        ]).write({
            "active": False,
            "date_closed": fields.Datetime.now(),
        })
        raw_token = secrets.token_urlsafe(32)
        now = fields.Datetime.now()
        session = self.sudo().create({
            "professor_id": professor.id,
            "professor_token_id": professor_token.id,
            "alumne_id": matricula.alumne_id.id,
            "matricula_id": matricula.id,
            "classe_id": matricula.classe_id.id,
            "centre_id": matricula.centre_id.id,
            "token_hash": self._hash_token(raw_token),
            "token_hint": raw_token[-6:],
            "date_created": now,
            "date_expires": now + timedelta(minutes=minutes),
            "mode": "student_assistance",
            "permission_codes": "student_read,student_draft_create,student_draft_edit,student_draft_delete,student_submit",
        })
        return raw_token, session

    @api.model
    def authenticate_raw_token(self, raw_token, professor=False):
        if not raw_token:
            return False
        domain = [
            ("token_hash", "=", self._hash_token(raw_token)),
            ("active", "=", True),
        ]
        if professor:
            domain.append(("professor_id", "=", professor.id))
        session = self.sudo().search(domain, limit=1)
        now = fields.Datetime.now()
        teacher_still_authorized = bool(
            session
            and (
                session.professor_id in session.classe_id.professor_joc_ids
                or session.professor_id.user_id in session.classe_id.professor_ids
                or session.classe_id in session.professor_id.classe_ids
            )
        )
        valid = (
            session
            and (not session.date_expires or session.date_expires >= now)
            and session.professor_token_id.active
            and session.matricula_id.state == "active"
            and session.alumne_id.active
            and teacher_still_authorized
        )
        if valid:
            return session
        if session:
            session.write({"active": False, "date_closed": now})
        return False

    def close_session(self):
        self.write({"active": False, "date_closed": fields.Datetime.now()})


class JocLectorStudentAssistanceAudit(models.Model):
    _name = "joc.lector.student.assistance.audit"
    _description = "Auditoria d'accés i assistència docent"
    _order = "create_date desc, id desc"

    professor_id = fields.Many2one("joc.lector.professor", required=True, ondelete="restrict")
    alumne_id = fields.Many2one("joc.lector.alumne", required=True, ondelete="restrict")
    matricula_id = fields.Many2one("joc.lector.matricula", ondelete="set null")
    classe_id = fields.Many2one("joc.lector.classe", ondelete="set null")
    centre_id = fields.Many2one("joc.lector.centre", ondelete="set null")
    delegated_session_id = fields.Many2one(
        "joc.lector.delegated.student.session", ondelete="set null"
    )
    mode = fields.Selection(
        [("student_preview", "Vista de l'alumne"),
         ("student_assistance", "Assistència docent")],
        required=True,
    )
    action = fields.Char(required=True, index=True)
    target_model = fields.Char()
    target_record_id = fields.Integer()
    reason = fields.Char()
    result = fields.Selection(
        [("success", "Correcte"), ("denied", "Denegat"), ("failed", "Error")],
        default="success",
        required=True,
    )
    summary_before = fields.Char()
    summary_after = fields.Char()
