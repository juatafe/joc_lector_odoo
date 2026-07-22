from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests.common import TransactionCase

from ..services.privacy import (
    ANONYMOUS_BOOK_STATISTIC_FIELDS,
    FORBIDDEN_STATISTIC_TERMS,
    PUBLIC_REVIEW_FIELDS,
    aggregate_counts,
    build_research_aggregate,
    get_privacy_config,
)


class TestPrivacyGuards(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.centre = cls.env["joc.lector.centre"].create({"name": "Centre A"})
        cls.other_centre = cls.env["joc.lector.centre"].create({"name": "Centre B"})
        cls.user = cls.env["res.users"].create({
            "name": "Docent A",
            "login": "privacy-teacher-a@example.invalid",
            "groups_id": [(6, 0, [cls.env.ref("joc_lector.group_joc_lector_professor").id])],
        })
        cls.other_user = cls.env["res.users"].create({
            "name": "Docent B",
            "login": "privacy-teacher-b@example.invalid",
            "groups_id": [(6, 0, [cls.env.ref("joc_lector.group_joc_lector_professor").id])],
        })
        cls.professor = cls.env["joc.lector.professor"].create({
            "name": "Docent A",
            "user_id": cls.user.id,
            "centre_id": cls.centre.id,
        })
        cls.other_professor = cls.env["joc.lector.professor"].create({
            "name": "Docent B",
            "user_id": cls.other_user.id,
            "centre_id": cls.other_centre.id,
        })
        cls.classe = cls.env["joc.lector.classe"].create({
            "name": "Classe A",
            "centre_id": cls.centre.id,
            "professor_joc_ids": [(6, 0, cls.professor.ids)],
        })
        cls.alumne = cls.env["joc.lector.alumne"].create({"name": "Rabosa Verda"})
        cls.matricula = cls.env["joc.lector.matricula"].create({
            "alumne_id": cls.alumne.id,
            "classe_id": cls.classe.id,
        })
        cls.book = cls.env["joc.lector.llibre"].create({
            "name": "Llibre de prova",
            "autor": "Autoria pública",
            "isbn": "9780000000000",
        })
        cls.other_book = cls.env["joc.lector.llibre"].create({
            "name": "Un altre llibre",
            "autor": "Una altra autoria",
            "isbn": "9780000000001",
        })

    def _review(self, text="Una ressenya adequada i sense dades personals."):
        return self.env["joc.lector.ressenya"].create({
            "alumne_id": self.alumne.id,
            "classe_id": self.classe.id,
            "llibre_id": self.book.id,
            "text": text,
            "publicable": True,
            "aprovada": True,
        })

    def _reading(self, book=None):
        return self.env["joc.lector.lectura"].create({
            "alumne_id": self.alumne.id,
            "classe_id": self.classe.id,
            "llibre_id": (book or self.book).id,
            "state": "finished",
        })

    def test_new_review_is_private_and_student_cannot_publish(self):
        review = self._review()
        self.assertFalse(review.publicable)
        self.assertFalse(review.aprovada)
        self.assertEqual(review.publication_state, "private")
        self.assertFalse(review.slug.endswith("-%s" % review.id))
        with self.assertRaises(AccessError):
            review.write({"publicable": True})

    def test_only_assigned_teacher_can_publish(self):
        review = self._review()
        with self.assertRaises(AccessError):
            review.action_publish(self.other_professor)
        review.action_publish(self.professor)
        self.assertEqual(review.publication_state, "published")

    def test_automatic_findings_block_publication(self):
        review = self._review("Escriu-me a alumne@example.org o visita https://example.org")
        with self.assertRaises(ValidationError):
            review.action_publish(self.professor)

    def test_public_dto_has_exact_allowlist_and_no_identifiers(self):
        review = self._review()
        review.action_publish(self.professor)
        payload = review.to_public_dict()
        self.assertEqual(set(payload), PUBLIC_REVIEW_FIELDS)
        forbidden = {
            "id", "alumne_id", "pseudonym", "classe", "centre", "create_date",
            "write_date", "client_uid", "evidence", "points", "slug",
        }
        self.assertFalse(forbidden.intersection(payload))

    def test_evidence_is_not_in_public_dto(self):
        review = self._review()
        review.action_publish(self.professor)
        self.assertNotIn("evidence", review.to_public_dict())
        self.assertNotIn("evidencia_url", review.to_public_dict())

    def test_centre_can_withdraw_and_other_centre_cannot(self):
        review = self._review()
        review.action_publish(self.professor)
        with self.assertRaises(AccessError):
            review.action_withdraw_by_centre(self.other_centre)
        review.action_withdraw_by_centre(self.centre)
        self.assertFalse(review.publicable)
        self.assertEqual(review.publication_state, "withdrawn")
        with self.assertRaises(AccessError):
            review.to_public_dict()

    def test_research_disabled_by_default_and_small_cells_suppressed(self):
        config = get_privacy_config(self.env)
        self.assertFalse(config["research_enabled"])
        self.assertFalse(config["research_approved"])
        self.assertTrue(config["anonymous_book_statistics_enabled"])
        with self.assertRaises(PermissionError):
            build_research_aggregate(self.env, {"genre": ["novel·la"] * 12})
        self.assertEqual(
            aggregate_counts(["novel·la"] * 10 + ["poesia"] * 9),
            {"novel·la": 10},
        )

    def test_revoked_student_token_stops_working(self):
        raw, token = self.env["joc.lector.auth.token"].create_for_alumne(self.alumne)
        self.assertTrue(self.env["joc.lector.auth.token"].authenticate_raw_token(raw)[0])
        token.write({"active": False})
        self.assertFalse(self.env["joc.lector.auth.token"].authenticate_raw_token(raw)[0])

    def test_inactive_student_cannot_authenticate_or_open_a_new_session(self):
        student = self.env["joc.lector.alumne"].create({"name": "Teixó Blau"})
        raw, token = self.env["joc.lector.auth.token"].create_for_alumne(student)
        student.write({"active": False})
        self.assertFalse(self.env["joc.lector.auth.token"].authenticate_raw_token(raw)[0])
        self.assertFalse(token.active)
        with self.assertRaises(AccessError):
            self.env["joc.lector.auth.token"].create_for_alumne(student)

    def test_teacher_record_rules_hide_students_from_other_centres(self):
        other_class = self.env["joc.lector.classe"].create({
            "name": "Classe B",
            "centre_id": self.other_centre.id,
            "professor_joc_ids": [(6, 0, self.other_professor.ids)],
        })
        other_student = self.env["joc.lector.alumne"].create({"name": "Mussol Daurat"})
        self.env["joc.lector.matricula"].create({
            "alumne_id": other_student.id,
            "classe_id": other_class.id,
        })
        visible = self.env["joc.lector.alumne"].with_user(self.user).search([
            ("id", "in", [self.alumne.id, other_student.id]),
        ])
        self.assertEqual(visible, self.alumne)

    def test_anonymous_statistic_counts_validation_once(self):
        self.centre.write({"anonymous_book_statistics_enabled": True})
        reading = self._reading()
        reading.action_validar_per_professor(self.professor, "acceptada")
        reading.action_validar_per_professor(self.professor, "acceptada")
        statistic = self.env["joc.lector.anonymous.book.statistic"].search([])
        self.assertEqual(len(statistic), 1)
        self.assertEqual(statistic.validated_reading_count, 1)
        self.assertTrue(reading.anonymous_statistics_counted)

    def test_withdrawal_decrements_and_never_goes_negative(self):
        self.centre.write({"anonymous_book_statistics_enabled": True})
        reading = self._reading()
        reading.action_validar_per_professor(self.professor, "acceptada")
        reading.action_validar_per_professor(self.professor, "no_acceptada")
        self.assertFalse(reading.anonymous_statistics_counted)
        self.assertFalse(self.env["joc.lector.anonymous.book.statistic"].search([]))
        self.env["joc.lector.anonymous.book.statistic"].increment_for_book(
            self.book, "2026-06", amount=-1
        )
        self.assertFalse(self.env["joc.lector.anonymous.book.statistic"].search([]))

    def test_changing_book_moves_the_anonymous_count(self):
        self.centre.write({"anonymous_book_statistics_enabled": True})
        reading = self._reading()
        reading.action_validar_per_professor(self.professor, "acceptada")
        reading.write({"llibre_id": self.other_book.id})
        statistics = self.env["joc.lector.anonymous.book.statistic"].search([])
        self.assertEqual(len(statistics), 1)
        self.assertEqual(statistics.isbn, "9780000000001")
        self.assertEqual(statistics.validated_reading_count, 1)

    def test_threshold_allowlist_and_forbidden_dimensions(self):
        Statistic = self.env["joc.lector.anonymous.book.statistic"]
        for _index in range(9):
            Statistic.increment_for_book(self.book, "2026-06")
        self.assertEqual(Statistic.get_closed_period_snapshots(), [])
        # El període queda congelat sense revelar que tenia entre 1 i 9 casos.
        Statistic.increment_for_book(self.book, "2026-06")
        self.assertEqual(Statistic.get_closed_period_snapshots(), [])

        for _index in range(10):
            Statistic.increment_for_book(self.other_book, "2026-05")
        payload = Statistic.get_closed_period_snapshots()
        self.assertEqual(len(payload), 1)
        self.assertEqual(set(payload[0]), ANONYMOUS_BOOK_STATISTIC_FIELDS)
        self.assertNotIn("bibliographic_key", payload[0])
        serialized = str(payload).lower()
        self.assertFalse(any(term in serialized for term in FORBIDDEN_STATISTIC_TERMS))
        self.assertRegex(payload[0]["period"], r"^\d{4}-(0[1-9]|1[0-2])$")
        self.assertFalse(any(key == "id" or key.endswith("_id") for key in payload[0]))
        for forbidden_group in ("centre_id", "classe_id", "alumne_id"):
            with self.assertRaises(ValidationError):
                Statistic.read_group([], ["validated_reading_count"], [forbidden_group])

    def test_centre_opt_out_does_not_block_educational_validation(self):
        self.centre.write({"anonymous_book_statistics_enabled": False})
        reading = self._reading()
        reading.action_validar_per_professor(self.professor, "acceptada")
        self.assertEqual(reading.estat_validacio, "acceptada")
        self.assertFalse(reading.anonymous_statistics_counted)
        self.assertFalse(self.env["joc.lector.anonymous.book.statistic"].search([]))

    def test_global_statistic_flag_is_independent_from_education_and_research(self):
        self.centre.write({"anonymous_book_statistics_enabled": True})
        self.env["ir.config_parameter"].sudo().set_param(
            "joc_lector.privacy.anonymous_book_statistics_enabled", "0"
        )
        reading = self._reading()
        reading.action_validar_per_professor(self.professor, "acceptada")
        config = get_privacy_config(self.env)
        self.assertFalse(config["anonymous_book_statistics_enabled"])
        self.assertFalse(config["research_enabled"])
        self.assertFalse(config["research_approved"])
        self.assertEqual(reading.estat_validacio, "acceptada")
        self.assertFalse(reading.anonymous_statistics_counted)

    def test_student_deactivation_cannot_reconstruct_contribution(self):
        self.centre.write({"anonymous_book_statistics_enabled": True})
        reading = self._reading()
        reading.action_validar_per_professor(self.professor, "acceptada")
        self.alumne.write({"active": False})
        payload = self.env[
            "joc.lector.anonymous.book.statistic"
        ].get_closed_period_snapshots()
        self.assertEqual(payload, [])
        statistic_fields = self.env["joc.lector.anonymous.book.statistic"]._fields
        self.assertFalse({"alumne_id", "reading_id", "lectura_id"}.intersection(statistic_fields))

    def test_new_centres_opt_out_by_default(self):
        centre = self.env["joc.lector.centre"].create({"name": "Centre pilot"})
        self.assertFalse(centre.anonymous_book_statistics_enabled)

    def test_current_open_period_is_never_returned(self):
        Statistic = self.env["joc.lector.anonymous.book.statistic"]
        current_period = fields.Date.context_today(self.env.user).strftime("%Y-%m")
        for _index in range(10):
            Statistic.increment_for_book(self.book, current_period)
        self.assertEqual(Statistic.get_closed_period_snapshots(), [])
