# -*- coding: utf-8 -*-

import re
import secrets

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError

from ..services.privacy import detect_sensitive_review_content, serialize_public_review


def slugify(value):
    value = (value or "").strip().lower()
    value = re.sub(r"[^\w\s-]", "", value, flags=re.UNICODE)
    value = re.sub(r"[\s_-]+", "-", value)
    value = re.sub(r"^-+|-+$", "", value)
    return value or "ressenya"


class JocLectorRessenya(models.Model):
    _name = "joc.lector.ressenya"
    _description = "Ressenya de lectura"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc, id desc"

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

    lectura_id = fields.Many2one(
        "joc.lector.lectura",
        string="Lectura relacionada",
        ondelete="set null",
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

    text = fields.Text(string="Text de la ressenya", required=True)
    valoracio = fields.Integer(string="Valoració", default=5, required=True)

    publicable = fields.Boolean(
        string="Es pot publicar",
        default=False,
        help="Indica si la ressenya pot aparéixer en la web pública de manera anonimitzada.",
    )

    aprovada = fields.Boolean(
        string="Aprovada",
        default=False,
        tracking=True,
    )

    publication_state = fields.Selection(
        [
            ("private", "Privada"),
            ("pending", "Pendent de revisió"),
            ("published", "Publicada"),
            ("correction_requested", "Cal corregir"),
            ("withdrawn", "Retirada"),
            ("blocked", "Bloquejada"),
        ],
        string="Estat de publicació",
        default="private",
        required=True,
        index=True,
        tracking=True,
    )
    validated_by_id = fields.Many2one(
        "joc.lector.professor",
        string="Validada per",
        ondelete="set null",
        readonly=True,
    )
    publication_reviewed_at = fields.Datetime(
        string="Revisió de publicació",
        readonly=True,
    )

    slug = fields.Char(string="Slug públic", copy=False, index=True)

    active = fields.Boolean(default=True)

    _sql_constraints = [
        (
            "slug_ressenya_unique",
            "unique(slug)",
            "El slug públic de la ressenya ha de ser únic.",
        ),
    ]

    @api.constrains("valoracio")
    def _check_valoracio(self):
        for record in self:
            if record.valoracio < 1 or record.valoracio > 5:
                raise ValidationError("La valoració ha d'estar entre 1 i 5.")

    @api.onchange("alumne_id")
    def _onchange_alumne_id(self):
        for record in self:
            if record.alumne_id and not record.classe_id:
                record.classe_id = record.alumne_id.current_classe_id

    @api.onchange("lectura_id")
    def _onchange_lectura_id(self):
        for record in self:
            if record.lectura_id:
                record.alumne_id = record.lectura_id.alumne_id
                record.llibre_id = record.lectura_id.llibre_id
                record.classe_id = record.lectura_id.classe_id

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals["publicable"] = False
            vals["aprovada"] = False
            vals["publication_state"] = "private"
            if vals.get("lectura_id"):
                lectura = self.env["joc.lector.lectura"].browse(vals["lectura_id"])
                vals.setdefault("alumne_id", lectura.alumne_id.id)
                vals.setdefault("llibre_id", lectura.llibre_id.id)
                vals.setdefault("classe_id", lectura.classe_id.id)

            if vals.get("alumne_id") and not vals.get("classe_id"):
                alumne = self.env["joc.lector.alumne"].browse(vals["alumne_id"])
                if alumne.current_classe_id:
                    vals["classe_id"] = alumne.current_classe_id.id

        records = super().create(vals_list)
        for record in records:
            if not record.slug:
                record.slug = "%s-%s" % (
                    slugify(record.llibre_id.name),
                    secrets.token_urlsafe(12),
                )
        return records

    def write(self, vals):
        if vals.get("publicable") or vals.get("publication_state") == "published":
            if not self.env.context.get("joc_lector_authorized_publication"):
                raise AccessError("La publicació requerix una validació docent explícita.")
        return super().write(vals)

    def _check_professor_can_review(self, professor):
        self.ensure_one()
        if not professor or not professor.active or not self.classe_id:
            raise AccessError("No hi ha un docent autoritzat per a esta classe.")
        has_profile_assignment = professor in self.classe_id.professor_joc_ids
        has_user_assignment = (
            professor.user_id and professor.user_id in self.classe_id.professor_ids
        )
        if not has_profile_assignment and not has_user_assignment:
            raise AccessError("El docent no està autoritzat en la classe de la ressenya.")

    def action_publish(self, professor):
        self.ensure_one()
        self._check_professor_can_review(professor)
        findings = detect_sensitive_review_content(self.text)
        if findings:
            raise ValidationError(
                "Revisa el text abans de publicar. Elements detectats: %s."
                % ", ".join(findings)
            )
        if not self.active or self.publication_state in {"withdrawn", "blocked"}:
            raise ValidationError("Una ressenya retirada, bloquejada o eliminada no es pot publicar.")
        if self.lectura_id and self.lectura_id.evidencia_url:
            raise ValidationError("Les ressenyes amb adjunts o evidències no es publiquen.")
        attachment_count = self.env["ir.attachment"].sudo().search_count([
            ("res_model", "=", self._name),
            ("res_id", "=", self.id),
        ])
        if attachment_count:
            raise ValidationError("Les ressenyes amb adjunts no es publiquen.")
        self.with_context(joc_lector_authorized_publication=True).write({
            "publicable": True,
            "aprovada": True,
            "publication_state": "published",
            "validated_by_id": professor.id,
            "publication_reviewed_at": fields.Datetime.now(),
        })
        return True

    def action_unpublish(self, state="withdrawn"):
        if state not in {"private", "correction_requested", "withdrawn", "blocked"}:
            raise ValidationError("Estat de retirada no vàlid.")
        self.with_context(joc_lector_authorized_publication=True).write({
            "publicable": False,
            "publication_state": state,
            "publication_reviewed_at": fields.Datetime.now(),
        })
        return True

    def action_withdraw_by_centre(self, centre):
        for review in self:
            if not centre or review.classe_id.centre_id != centre:
                raise AccessError("La ressenya no pertany al centre administrador.")
        return self.action_unpublish(state="withdrawn")

    def to_public_dict(self):
        self.ensure_one()
        if not (
            self.active
            and self.publicable
            and self.aprovada
            and self.publication_state == "published"
        ):
            raise AccessError("La ressenya no és pública.")
        return serialize_public_review(self)
