from datetime import timedelta

from odoo import fields
from odoo.tests.common import TransactionCase


class TestDelegatedStudentSession(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.centre = cls.env["joc.lector.centre"].create({
            "name": "Centre de prova",
        })
        cls.user = cls.env["res.users"].create({
            "name": "Docent de prova",
            "login": "delegated-test@example.invalid",
        })
        cls.professor = cls.env["joc.lector.professor"].create({
            "name": "Docent de prova",
            "user_id": cls.user.id,
            "centre_id": cls.centre.id,
        })
        cls.classe = cls.env["joc.lector.classe"].create({
            "name": "3r A",
            "centre_id": cls.centre.id,
            "professor_joc_ids": [(6, 0, cls.professor.ids)],
        })
        cls.alumne = cls.env["joc.lector.alumne"].create({
            "name": "Koala Verd",
        })
        cls.matricula = cls.env["joc.lector.matricula"].create({
            "alumne_id": cls.alumne.id,
            "classe_id": cls.classe.id,
        })
        cls.professor_raw_token, cls.professor_token = cls.env[
            "joc.lector.professor.auth.token"
        ].create_for_professor(cls.professor)

    def _session(self):
        return self.env[
            "joc.lector.delegated.student.session"
        ].create_for_enrollment(
            self.professor, self.professor_token, self.matricula
        )

    def test_session_is_separate_from_student_credentials(self):
        raw_token, session = self._session()
        self.assertNotEqual(raw_token, self.alumne.codi_alumne)
        self.assertFalse(self.env["joc.lector.auth.token"].search([
            ("token_hash", "=", session.token_hash),
        ]))
        self.assertEqual(session.mode, "student_assistance")
        self.assertEqual(session.matricula_id, self.matricula)
        self.assertEqual(
            self.env["joc.lector.delegated.student.session"].authenticate_raw_token(
                raw_token
            ),
            session,
        )

    def test_revoked_teacher_token_invalidates_delegated_access(self):
        raw_token, _session = self._session()
        self.professor_token.write({"active": False})
        self.assertFalse(
            self.env["joc.lector.delegated.student.session"].authenticate_raw_token(
                raw_token
            )
        )

    def test_revoked_class_permission_invalidates_delegated_access(self):
        raw_token, _session = self._session()
        self.classe.write({"professor_joc_ids": [(3, self.professor.id)]})
        self.assertFalse(
            self.env["joc.lector.delegated.student.session"].authenticate_raw_token(
                raw_token
            )
        )

    def test_close_invalidates_session(self):
        raw_token, session = self._session()
        self.assertTrue(
            self.env["joc.lector.delegated.student.session"].authenticate_raw_token(
                raw_token, self.professor
            )
        )
        session.close_session()
        self.assertFalse(
            self.env["joc.lector.delegated.student.session"].authenticate_raw_token(
                raw_token, self.professor
            )
        )

    def test_expired_or_closed_enrollment_invalidates_session(self):
        raw_token, session = self._session()
        session.write({
            "date_expires": fields.Datetime.now() - timedelta(seconds=1),
        })
        self.assertFalse(
            self.env["joc.lector.delegated.student.session"].authenticate_raw_token(
                raw_token, self.professor
            )
        )

        raw_token, _session = self._session()
        self.matricula.write({"state": "closed"})
        self.assertFalse(
            self.env["joc.lector.delegated.student.session"].authenticate_raw_token(
                raw_token, self.professor
            )
        )
