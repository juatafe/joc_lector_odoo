# -*- coding: utf-8 -*-

from odoo import api, fields, models
from psycopg2 import IntegrityError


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
    lectura_ids = fields.Many2many(
        "joc.lector.lectura",
        "joc_lector_repte_participacio_lectura_rel",
        "participacio_id",
        "lectura_id",
        string="Lectures que compten",
    )
    bingo_casella_ids = fields.Many2many(
        "joc.lector.repte.casella",
        "joc_lector_repte_participacio_casella_rel",
        "participacio_id",
        "casella_id",
        string="Caselles completades",
    )
    bingo_line_achieved = fields.Boolean(default=False)
    bingo_line_achieved_at = fields.Datetime()
    bingo_full_achieved = fields.Boolean(default=False)
    bingo_full_achieved_at = fields.Datetime()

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
            record._notify_repte_completed()

    def _notify_repte_completed(self):
        for record in self:
            repte = record.repte_id
            partners = record.classe_id.professor_joc_ids.mapped("user_id.partner_id")
            partners |= record.classe_id.professor_ids.mapped("partner_id")
            if not partners and record.centre_id:
                professors = self.env["joc.lector.professor"].sudo().search([
                    ("centre_id", "=", record.centre_id.id),
                    ("active", "=", True),
                ])
                partners = professors.mapped("user_id.partner_id")
            body = (
                "<p><strong>%s</strong> ha completat el repte <strong>%s</strong>.</p>"
                "<p>Punts atorgats: <strong>%s</strong>.</p>"
            ) % (
                record.alumne_id.display_name,
                repte.display_name,
                record.punts_generats,
            )
            repte.message_post(
                body=body,
                subject="Repte completat: %s" % repte.display_name,
                partner_ids=partners.ids,
            )

    @staticmethod
    def _progress_percent(done, total):
        if not total:
            return 0.0
        return min(100.0, (float(done) / float(total)) * 100.0)

    def _apply_bingo_lectura(self, lectura):
        self.ensure_one()
        if lectura in self.lectura_ids:
            return False

        pending = (self.repte_id.bingo_casella_ids - self.bingo_casella_ids).sorted(key=lambda c: (c.sequence, c.id))
        explicit = lectura.repte_casella_id
        casella = (
            explicit
            if explicit in pending and explicit.repte_id == self.repte_id and explicit.matches_lectura(lectura)
            else next((cell for cell in pending if cell.matches_lectura(lectura)), False)
        )
        if not casella:
            return False

        if not lectura.repte_participacio_id:
            lectura.with_context(skip_lectura_rewards=True).write({
                "repte_participacio_id": self.id,
                "repte_casella_id": casella.id,
            })
        self.write({
            "lectura_ids": [(4, lectura.id)],
            "bingo_casella_ids": [(4, casella.id)],
            "progres": self._progress_percent(len(self.bingo_casella_ids) + 1, len(self.repte_id.bingo_casella_ids)),
        })
        self._check_and_award_bingo_milestones()
        required = self.repte_id.bingo_casella_ids.filtered("required")
        return bool(required and not (required - self.bingo_casella_ids))

    def _has_completed_bingo_line(self):
        self.ensure_one()
        repte = self.repte_id
        rows, columns = repte.bingo_rows, repte.bingo_columns
        cells = repte.bingo_casella_ids.sorted(key=lambda c: (c.sequence, c.id))
        if rows < 1 or columns < 1 or len(cells) != rows * columns:
            return False
        done = {index for index, cell in enumerate(cells) if cell in self.bingo_casella_ids}
        lines = []
        if repte.bingo_line_rows:
            lines += [{row * columns + col for col in range(columns)} for row in range(rows)]
        if repte.bingo_line_columns:
            lines += [{row * columns + col for row in range(rows)} for col in range(columns)]
        if repte.bingo_line_diagonals and rows == columns:
            lines += [
                {i * columns + i for i in range(rows)},
                {i * columns + (columns - i - 1) for i in range(rows)},
            ]
        return any(line <= done for line in lines)

    def _award_key(self, milestone, mode, scope):
        self.ensure_one()
        if mode == "all":
            return "student:%s" % self.alumne_id.id
        if scope == "class":
            return "class:%s" % (self.classe_id.id or 0)
        if scope == "centre":
            return "centre:%s" % (self.centre_id.id or 0)
        return "challenge:%s" % self.repte_id.id

    def _award_bingo_milestone(self, milestone):
        self.ensure_one()
        repte = self.repte_id
        prefix = "bingo_line" if milestone == "line" else "bingo_full"
        if not repte[prefix + "_enabled"]:
            return False
        mode, scope = repte[prefix + "_award_mode"], repte[prefix + "_scope"]
        vals = {
            "repte_id": repte.id,
            "participacio_id": self.id,
            "alumne_id": self.alumne_id.id,
            "classe_id": self.classe_id.id or False,
            "centre_id": self.centre_id.id or False,
            "milestone": milestone,
            "award_mode": mode,
            "scope": scope,
            "award_key": self._award_key(milestone, mode, scope),
            "points": repte[prefix + "_points"],
            "achieved_at": fields.Datetime.now(),
            "tariff_id": repte.reward_tariff_id.id or False,
            "tariff_version": repte.reward_tariff_version or False,
            "calculated_at": repte.reward_calculated_at or fields.Datetime.now(),
        }
        try:
            with self.env.cr.savepoint():
                premi = self.env["joc.lector.repte.premi"].create(vals)
        except IntegrityError:
            return False
        self.env["joc.lector.punts.moviment"].create_from_repte_premi(premi)
        return premi

    def _check_and_award_bingo_milestones(self):
        for record in self:
            now = fields.Datetime.now()
            if not record.bingo_line_achieved and record._has_completed_bingo_line():
                record.write({"bingo_line_achieved": True, "bingo_line_achieved_at": now})
                record._award_bingo_milestone("line")
            required = record.repte_id.bingo_casella_ids.filtered("required")
            if required and not record.bingo_full_achieved and not (required - record.bingo_casella_ids):
                record.write({"bingo_full_achieved": True, "bingo_full_achieved_at": now})
                record._award_bingo_milestone("full")

    def _apply_book_lectura(self, lectura):
        self.ensure_one()
        if lectura in self.lectura_ids or not self.repte_id._book_matches(lectura.llibre_id):
            return False
        self.write({
            "lectura_ids": [(4, lectura.id)],
            "progres": 100.0,
        })
        return True

    @api.model
    def _apply_lectura_to_repte(self, repte, lectura):
        if repte.status != "published":
            return self.browse()
        participacio = self.search([
            ("repte_id", "=", repte.id),
            ("alumne_id", "=", lectura.alumne_id.id),
        ], limit=1)
        if not participacio:
            participacio = self.create({
                "repte_id": repte.id,
                "alumne_id": lectura.alumne_id.id,
                "classe_id": lectura.classe_id.id if lectura.classe_id else False,
                "centre_id": lectura.centre_id.id if lectura.centre_id else False,
            })

        if participacio.completat:
            return participacio

        completed = (
            participacio._apply_bingo_lectura(lectura)
            if repte.bingo_casella_ids
            else participacio._apply_book_lectura(lectura)
        )
        if completed:
            participacio.action_marcar_completat()
        return participacio
